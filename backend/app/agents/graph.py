import logging
from typing import Any
from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt
from app.agents.state import DocumentState
from app.agents.nodes import AgentNodes
from app.agents.routing import (
    route_after_planning,
    route_after_review,
    route_approval,
)
from app.tools.exporting import export_docx
from app.services.versioning import VersionService
from app.services.audit import AuditService

logger = logging.getLogger(__name__)

def build_graph(
    nodes: AgentNodes,
    version_service: VersionService,
    audit_service: AuditService,
    checkpointer=None,
):
    """
    Constructs the LangGraph controlled document operations workflow.
    Implements interrupt-based human-in-the-loop for missing info and immutable approval.
    """
    builder = StateGraph(DocumentState)

    async def extract(state: DocumentState) -> dict[str, Any]:
        return await nodes.extract_node(state)

    async def plan(state: DocumentState) -> dict[str, Any]:
        return await nodes.planning_node(state)

    async def collect_information(state: DocumentState) -> dict[str, Any]:
        """
        Interrupt node: pauses execution until an authorized human supplies missing details.
        """
        answers = interrupt({
            "type": "missing_information",
            "document_id": state.get("document_id"),
            "fields": state.get("missing_information", []),
            "message": "Mandatory RFP parameters missing. Please supply required answers."
        })
        user_answers = answers if isinstance(answers, dict) else {"details": str(answers)}
        merged_inputs = {**state.get("user_inputs", {}), **user_answers}
        return {
            "user_inputs": merged_inputs,
            "missing_information": []
        }

    async def retrieve(state: DocumentState) -> dict[str, Any]:
        return await nodes.retrieval_node(state)

    async def draft(state: DocumentState) -> dict[str, Any]:
        return await nodes.drafting_node(state)

    async def review(state: DocumentState) -> dict[str, Any]:
        return await nodes.review_node(state)

    async def create_version(state: DocumentState) -> dict[str, Any]:
        """Create an immutable database version before human sign-off."""
        version = await version_service.create_immutable(
            db=nodes.db,
            document_id=state["document_id"],
            organization_id=state["organization_id"],
            content=state["draft"],
            citations=state.get("citations", []),
            template=state.get("template"),
            user_id=state.get("user_id")
        )
        await audit_service.record(
            db=nodes.db,
            organization_id=state["organization_id"],
            document_id=state["document_id"],
            actor_id=state.get("user_id"),
            action="version_created",
            details={
                "version_number": version.version_number,
                "version_hash": version.content_hash
            }
        )
        return {
            "version_id": str(version.id),
            "version_hash": version.content_hash,
            "workflow_status": "version_created"
        }

    async def approval(state: DocumentState) -> dict[str, Any]:
        """
        Interrupt node: pauses execution until an authorized human approver signs off
        on the exact immutable content hash.
        """
        decision = interrupt({
            "type": "human_approval",
            "document_id": state["document_id"],
            "version_id": state["version_id"],
            "version_hash": state["version_hash"],
            "review_report": state.get("review_report", {}),
            "message": f"Approve proposal version {state['version_hash'][:12]}?"
        })

        if not isinstance(decision, dict):
            raise ValueError("Approval payload must be a dictionary.")

        # Cryptographically verify version hash binding
        provided_hash = decision.get("version_hash")
        if provided_hash != state["version_hash"]:
            raise ValueError(
                f"Approval hash mismatch! Expected: {state['version_hash']}, got: {provided_hash}"
            )

        is_approved = decision.get("approved") is True
        comments = decision.get("comments", "")

        await audit_service.record(
            db=nodes.db,
            organization_id=state["organization_id"],
            document_id=state["document_id"],
            actor_id=decision.get("approver_id") or state.get("user_id"),
            action="human_approval_recorded",
            details={
                "approved": is_approved,
                "version_hash": state["version_hash"],
                "comments": comments
            }
        )

        if not is_approved:
            return {
                "approval": {"approved": False, "comments": comments},
                "workflow_status": "rejected"
            }

        return {
            "approval": {"approved": True, "comments": comments},
            "approved_version_hash": state["version_hash"],
            "workflow_status": "approved"
        }

    async def export(state: DocumentState) -> dict[str, Any]:
        """
        Exports branded DOCX file after verifying approval hash match.
        """
        if (
            state.get("approval", {}).get("approved") is not True
            or state.get("approved_version_hash") != state.get("version_hash")
        ):
            raise PermissionError("Export prohibited: Exact document version has not been approved.")

        output_path = await version_service.prepare_export(
            document_id=state["document_id"],
            version_id=state["version_id"]
        )

        metadata = {
            "client_name": state.get("requirements", {}).get("client_name", "Enterprise Client"),
            "date": state.get("requirements", {}).get("deadline", "Immediate"),
        }

        template_storage_key = None
        if state.get("template") and state["template"].get("storage_key"):
            template_storage_key = state["template"]["storage_key"]

        export_docx(
            title=state["draft"].get("title", "Business Proposal"),
            sections=state["draft"].get("sections", []),
            output_path=output_path,
            metadata=metadata,
            citations=state.get("citations", []),
            template_path=template_storage_key
        )

        await audit_service.record(
            db=nodes.db,
            organization_id=state["organization_id"],
            document_id=state["document_id"],
            actor_id=state.get("user_id"),
            action="document_exported",
            details={
                "version_id": state["version_id"],
                "version_hash": state["version_hash"],
                "output_file": output_path
            }
        )

        return {
            "exported_file": output_path,
            "workflow_status": "completed"
        }

    async def rejected(state: DocumentState) -> dict[str, Any]:
        return {"workflow_status": "rejected"}

    async def manual_review(state: DocumentState) -> dict[str, Any]:
        return {"workflow_status": "manual_review_required"}

    # Register Nodes
    builder.add_node("extract", extract)
    builder.add_node("plan", plan)
    builder.add_node("collect_information", collect_information)
    builder.add_node("retrieve", retrieve)
    builder.add_node("draft", draft)
    builder.add_node("review", review)
    builder.add_node("create_version", create_version)
    builder.add_node("approval", approval)
    builder.add_node("export", export)
    builder.add_node("rejected", rejected)
    builder.add_node("manual_review", manual_review)

    # Configure Edges
    builder.add_edge(START, "extract")
    builder.add_edge("extract", "plan")

    builder.add_conditional_edges(
        "plan",
        route_after_planning,
        {
            "collect_information": "collect_information",
            "retrieve": "retrieve"
        }
    )
    builder.add_edge("collect_information", "plan")

    builder.add_edge("retrieve", "draft")
    builder.add_edge("draft", "review")

    builder.add_conditional_edges(
        "review",
        route_after_review,
        {
            "draft": "draft",
            "create_version": "create_version",
            "manual_review": "manual_review"
        }
    )

    builder.add_edge("create_version", "approval")

    builder.add_conditional_edges(
        "approval",
        route_approval,
        {
            "export": "export",
            "rejected": "rejected"
        }
    )

    builder.add_edge("export", END)
    builder.add_edge("rejected", END)
    builder.add_edge("manual_review", END)

    if checkpointer is not None:
        return builder.compile(checkpointer=checkpointer)
    return builder.compile()
