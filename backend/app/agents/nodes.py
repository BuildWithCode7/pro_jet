import logging
import time
from typing import Any
from sqlalchemy.ext.asyncio import AsyncSession
from app.agents.schemas import ProposalOutline
from app.config import get_settings
from app.tools.extraction import extract_requirements
from app.tools.retrieval import search_knowledge_base
from app.tools.drafting import draft_section
from app.tools.reviewing import review_document
from app.tools.templates import get_template
from app.services.citations import validate_citations
from app.services.observability import observability
from app.llm.base import LLMService

logger = logging.getLogger(__name__)


class AgentNodes:
    def __init__(self, db: AsyncSession, llm: LLMService, embedder=None):
        self.db = db
        self.llm = llm
        self.embedder = embedder

    async def extract_node(self, state: dict[str, Any]) -> dict[str, Any]:
        """Extract requirements from RFP text or user brief."""
        start = time.perf_counter()
        source_text = state.get("source_text") or state.get("request", "")
        requirements = await extract_requirements(source_text, self.llm)
        observability.log_workflow_step(
            step="extract",
            document_id=state.get("document_id"),
            thread_id=state.get("thread_id"),
            duration_ms=(time.perf_counter() - start) * 1000,
            metadata={"mandatory_sections_count": len(requirements.mandatory_sections)},
        )
        return {
            "requirements": requirements.model_dump(),
            "workflow_status": "extracted",
        }

    async def planning_node(self, state: dict[str, Any]) -> dict[str, Any]:
        """Construct outline and detect missing client information."""
        start = time.perf_counter()
        prompt = f"""Create a comprehensive proposal outline.
Requirements: {state.get('requirements', {})}
User-provided inputs: {state.get('user_inputs', {})}
Document request: {state.get('request', '')}

Include all mandatory sections. Identify any missing client-specific details (e.g. budget, exact timeline).
Do not invent business details.
"""
        outline = await self.llm.generate_structured(prompt, ProposalOutline)

        user_inputs = state.get("user_inputs", {})
        filtered_missing = [
            item
            for item in outline.missing_information
            if item not in user_inputs
            and not any(k.lower() in item.lower() for k in user_inputs.keys())
        ]

        observability.log_workflow_step(
            step="plan",
            document_id=state.get("document_id"),
            thread_id=state.get("thread_id"),
            duration_ms=(time.perf_counter() - start) * 1000,
            metadata={
                "sections_count": len(outline.sections),
                "missing_count": len(filtered_missing),
            },
        )
        return {
            "outline": [item.model_dump() for item in outline.sections],
            "missing_information": filtered_missing,
            "workflow_status": "planned",
        }

    async def retrieval_node(self, state: dict[str, Any]) -> dict[str, Any]:
        """Retrieve approved knowledge chunks for outline sections."""
        start = time.perf_counter()
        settings = get_settings()
        outline = state.get("outline", [])
        org_id = state["organization_id"]

        queries = [f"{item['title']} {item.get('purpose', '')}" for item in outline]
        if not queries:
            queries = [state.get("request", "Proposal evidence")]

        retrieved = []
        for q in queries:
            emb = await self.embedder(q) if self.embedder else None
            chunks = await search_knowledge_base(
                self.db,
                organization_id=org_id,
                query_text=q,
                query_embedding=emb,
                limit=5,
                embedding_model=settings.EMBEDDING_MODEL,
            )
            retrieved.extend(chunks)

        unique_chunks = {}
        for c in retrieved:
            unique_chunks[str(c["chunk_id"])] = c

        observability.log_workflow_step(
            step="retrieve",
            document_id=state.get("document_id"),
            thread_id=state.get("thread_id"),
            duration_ms=(time.perf_counter() - start) * 1000,
            metadata={"chunks_retrieved": len(unique_chunks)},
        )
        return {
            "retrieved_chunks": list(unique_chunks.values()),
            "workflow_status": "retrieved",
        }

    async def drafting_node(self, state: dict[str, Any]) -> dict[str, Any]:
        """Draft proposal sections grounded in retrieved company knowledge."""
        start = time.perf_counter()
        evidence = state.get("retrieved_chunks", [])
        outline = state.get("outline", [])
        user_inputs = state.get("user_inputs", {})

        sections = []
        all_claims = []

        for sec in outline:
            draft_sec = await draft_section(
                section=sec,
                evidence=evidence,
                user_inputs=user_inputs,
                llm=self.llm,
            )
            sec_dict = draft_sec.model_dump()
            sections.append(sec_dict)
            all_claims.extend(sec_dict.get("claims", []))

        for k, v in user_inputs.items():
            all_claims.append({
                "claim_id": f"claim_user_{k.replace(' ', '_')}",
                "text": f"{k}: {v}",
                "evidence_chunk_ids": [],
                "provenance": "user_input",
            })

        draft_doc = {
            "title": state.get("title")
            or state.get("requirements", {}).get("client_name", "Business") + " Proposal",
            "sections": sections,
        }

        observability.log_workflow_step(
            step="draft",
            document_id=state.get("document_id"),
            thread_id=state.get("thread_id"),
            duration_ms=(time.perf_counter() - start) * 1000,
            metadata={"sections_drafted": len(sections), "claims_count": len(all_claims)},
        )
        return {
            "sections": sections,
            "citations": all_claims,
            "draft": draft_doc,
            "workflow_status": "drafted",
        }

    async def review_node(self, state: dict[str, Any]) -> dict[str, Any]:
        """Perform dual-layer review: LLM narrative evaluation + deterministic citation verification."""
        start = time.perf_counter()
        llm_report = await review_document(
            draft=state.get("draft", {}),
            requirements=state.get("requirements", {}),
            llm=self.llm,
        )

        citation_checks = await validate_citations(
            self.db,
            organization_id=state["organization_id"],
            claims=state.get("citations", []),
        )

        unsupported = [
            c["claim_id"]
            for c in citation_checks
            if not c["supported"] and c.get("status") != "user_provided"
        ]

        report_data = llm_report.model_dump()
        all_unsupported = list(set(report_data.get("unsupported_claim_ids", []) + unsupported))
        report_data["unsupported_claim_ids"] = all_unsupported

        has_critical_failures = (
            len(all_unsupported) > 0 or len(report_data.get("missing_sections", [])) > 0
        )
        report_data["passed"] = report_data.get("passed", True) and not has_critical_failures

        observability.log_workflow_step(
            step="review",
            document_id=state.get("document_id"),
            thread_id=state.get("thread_id"),
            duration_ms=(time.perf_counter() - start) * 1000,
            metadata={
                "passed": report_data["passed"],
                "unsupported_count": len(all_unsupported),
            },
        )
        return {
            "review_report": report_data,
            "review_attempts": state.get("review_attempts", 0) + 1,
            "workflow_status": "reviewed",
        }

    async def template_node(self, state: dict[str, Any]) -> dict[str, Any]:
        """Verify and fetch approved corporate template if specified."""
        template_id = state.get("template_id")
        if not template_id:
            return {"template": None}

        template = await get_template(
            self.db,
            organization_id=state["organization_id"],
            template_id=template_id,
        )
        if not template:
            raise ValueError(f"Approved template {template_id} not found for this organization.")
        return {"template": template}
