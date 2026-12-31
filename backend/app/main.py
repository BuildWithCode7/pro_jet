from contextlib import asynccontextmanager, AsyncExitStack
from app import dependencies
from app.services import tracing
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import get_settings
from app.database import engine, Base
from app.agents.order_agent.routes import router as order_agent_router
from app.agents.returns_agent.routes import router as returns_agent_router
from app.agents.search_agent.routes import router as search_agent_router
from app.agents.supervisor.routes import router as supervisor_router
from app.api.routes import auth, ecommerce, knowledge, support, local_tryon

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.validate_deployment()
    async with AsyncExitStack() as stack:
        stack.push_async_callback(engine.dispose)
        if settings.demo:
            download = local_tryon.prepare_models()
            if download:
                stack.enter_context(download)
                stack.callback(lambda: download.terminate() if download.poll() is None else None)
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
        else:
            from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
            uri = settings.DATABASE_URL.replace("postgresql+psycopg:", "postgresql:", 1)
            saver = await stack.enter_async_context(AsyncPostgresSaver.from_conn_string(uri))
            await saver.setup()
            dependencies.global_memory_checkpointer = saver
        tracing.initialize(settings)
        stack.push_async_callback(tracing.shutdown)
        yield


app = FastAPI(
    title="ShopSphere E-Commerce & Customer Support API",
    description="Multi-category Amazon/Flipkart-style storefront backend paired with governed RAG Customer Support Bot.",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS Middleware for Next.js frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if settings.demo else [settings.STOREFRONT_URL],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API Routers
if settings.demo:
    app.include_router(local_tryon.router, prefix="/api/v1/store", tags=["Local try-on"])
app.include_router(auth.router, prefix="/api/v1/auth", tags=["Authentication"])
app.include_router(ecommerce.router, prefix="/api/v1/store", tags=["E-Commerce Store"])
app.include_router(search_agent_router, prefix="/api/v1/agents", tags=["AI Agents"])
app.include_router(order_agent_router, prefix="/api/v1/agents", tags=["AI Agents"])
app.include_router(returns_agent_router, prefix="/api/v1/agents", tags=["AI Agents"])
app.include_router(supervisor_router, prefix="/api/v1/agents", tags=["AI Agents"])
app.include_router(support.router, prefix="/api/v1/support", tags=["Customer Support"])
app.include_router(knowledge.router, prefix="/api/v1/knowledge", tags=["Knowledge"])


@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "service": "shopsphere-ecommerce-support",
        "environment": settings.APP_ENV,
        "version": "1.0.0",
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=settings.APP_PORT, reload=True)
