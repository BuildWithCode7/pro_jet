import asyncio
import logging
from celery import Celery
from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

celery_app = Celery(
    "docops_worker",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
)


@celery_app.task(name="tasks.run_document_workflow", bind=True, max_retries=3)
def run_document_workflow(
    self,
    document_id: str,
    organization_id: str,
    user_id: str,
    request: str = "Generate formal proposal",
    template_id: str | None = None,
    user_inputs: dict | None = None,
):
    """
    Background worker task to orchestrate long-running document generation asynchronously.
    Uses configured free-resource-first LLM and local Sentence Transformers embeddings.
    """
    logger.info(f"Starting Celery background workflow for doc {document_id}")

    async def _run():
        from app.database import AsyncSessionLocal
        from app.llm.base import LLMService
        from app.agents.nodes import AgentNodes
        from app.agents.graph import build_graph
        from app.services.embeddings import get_embedding_service
        from app.services.versioning import VersionService
        from app.services.audit import AuditService
        from app.dependencies import global_memory_checkpointer

        async with AsyncSessionLocal() as session:
            llm = LLMService()
            embedder = get_embedding_service()
            version_service = VersionService()
            audit_service = AuditService()
            nodes = AgentNodes(db=session, llm=llm, embedder=embedder)
            graph = build_graph(
                nodes=nodes,
                version_service=version_service,
                audit_service=audit_service,
                checkpointer=global_memory_checkpointer,
            )
            thread_id = f"celery_{document_id}"
            config = {"configurable": {"thread_id": thread_id}}
            initial_state = {
                "organization_id": organization_id,
                "user_id": user_id,
                "document_id": document_id,
                "thread_id": thread_id,
                "request": request,
                "template_id": template_id,
                "user_inputs": user_inputs or {},
                "review_attempts": 0,
                "workflow_status": "running",
            }
            return await graph.ainvoke(initial_state, config=config)

    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

    try:
        result = loop.run_until_complete(_run())
        return {"status": "success", "result": result}
    except Exception as exc:
        logger.error(f"Worker task error for doc {document_id}: {exc}")
        raise self.retry(exc=exc, countdown=10)
