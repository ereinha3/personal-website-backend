from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from contextlib import asynccontextmanager
import uvicorn

from app.config import get_settings
from app.routers import health, projects, github, linkedin, contact


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await github.github_service.close()


settings = get_settings()

app = FastAPI(
    title="Portfolio Backend",
    description="Backend API for Ethan Reinhart's portfolio website",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router, tags=["health"])
app.include_router(projects.router, prefix="/api", tags=["projects"])
app.include_router(github.router, prefix="/api/github", tags=["github"])
app.include_router(linkedin.router, prefix="/api/linkedin", tags=["linkedin"])
app.include_router(contact.router, prefix="/api", tags=["contact"])


class Query(BaseModel):
    text: str


@app.get("/")
async def root():
    return {"message": "Portfolio Backend API", "docs": "/docs", "health": "/health"}


@app.post("/query")
async def process_query(query: Query):
    """Legacy endpoint for chatbot - still available."""
    try:
        from rag_agent import RAGAgent
        from llm_agent import LLMAgent

        rag_agent = RAGAgent()
        llm_agent = LLMAgent()

        context_data = rag_agent.process_query(query.text)
        formatted_context = llm_agent.format_context(context_data)
        response = llm_agent.generate_response(query.text, formatted_context)

        return {
            "query": query.text,
            "response": response,
            "context": context_data["context"],
            "relevant_docs": context_data["relevant_docs"],
        }
    except ImportError:
        raise HTTPException(
            status_code=503,
            detail="RAG agent not available. Please install dependencies.",
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    uvicorn.run("main:app", host=settings.host, port=settings.port, reload=True)
