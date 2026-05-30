from fastapi import FastAPI, HTTPException

from app.agent import AgentError, route_message_with_agent
from app.schemas import RouteMessageRequest, RouteMessageResponse


app = FastAPI(
    title="AI Message Router PoC",
    description="PoC microservice that routes messages through an Ollama-based AI agent and sends emails via a tool call.",
    version="0.1.0",
    docs_url="/api/v1/docs",
    openapi_url="/api/v1/openapi.json",
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/v1/messages/route", response_model=RouteMessageResponse)
async def route_message(payload: RouteMessageRequest) -> RouteMessageResponse:
    try:
        result = await route_message_with_agent(
            sender_email=str(payload.email),
            user_message=payload.message,
        )
    except AgentError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    return RouteMessageResponse(**result)