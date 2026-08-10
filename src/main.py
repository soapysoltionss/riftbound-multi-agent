from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from src.agents.orchestrator import run_agent_mesh

app = FastAPI(title="Riftbound Multi-Agent System")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://tcgtimes.blog",
        "https://www.tcgtimes.blog",
        "http://localhost:5173",   # local Vite dev
        "http://localhost:5174",
    ],
    allow_methods=["POST", "GET"],
    allow_headers=["Content-Type"],
)


@app.get("/api/health")
async def health():
    return {"status": "ok"}


class QueryRequest(BaseModel):
    prompt: str


@app.post("/api/v1/agent/predict")
async def execute_agent_mesh(request: QueryRequest):
    try:
        result = run_agent_mesh(request.prompt)
        return {"status": "success", "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
