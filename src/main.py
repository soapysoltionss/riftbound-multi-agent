from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from src.agents.orchestrator import run_agent_mesh

app = FastAPI(title="Riftbound Multi-Agent System")


class QueryRequest(BaseModel):
    prompt: str


@app.post("/api/v1/agent/predict")
async def execute_agent_mesh(request: QueryRequest):
    try:
        result = run_agent_mesh(request.prompt)
        return {"status": "success", "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
