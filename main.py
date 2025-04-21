from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from rag_agent import RAGAgent
from llm_agent import LLMAgent
import uvicorn

app = FastAPI(title="RAG LLM Agent")

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",  # Local development
        "https://ethanreinhart.com",  # Main
        "https://www.ethanreinhart.com",  # WWW + Main
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

rag_agent = RAGAgent()
llm_agent = LLMAgent()

class Query(BaseModel):
    text: str

@app.post("/query")
async def process_query(query: Query):
    try:
        # Get relevant context from RAG agent
        context_data = rag_agent.process_query(query.text)
        
        # Format context for LLM
        formatted_context = llm_agent.format_context(context_data)
        
        # Generate response using LLM
        response = llm_agent.generate_response(query.text, formatted_context)
        
        return {
            "query": query.text,
            "response": response,
            "context": context_data["context"],
            "relevant_docs": context_data["relevant_docs"]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000) 