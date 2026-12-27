"""Authenticated session API for the Genie LLM-to-MCP orchestration service."""
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field

from app.api.deps import current_user_claims
from app.services.agent import AgentError

router = APIRouter(prefix="/api/v1/agent", tags=["genie-agent"])


class AgentMessageIn(BaseModel):
    message: str = Field(min_length=1, max_length=10_000)


class AgentConfirmIn(BaseModel):
    confirmation_id: str = Field(min_length=32, max_length=100)


def _bearer_value(authorization: str | None) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Bearer token required.", headers={"WWW-Authenticate": "Bearer"})
    return authorization[7:]


def _agent(request: Request):
    return request.app.state.genie_agent


@router.post("/sessions", status_code=201)
def create_session(request: Request, claims: dict = Depends(current_user_claims)):
    try:
        session = _agent(request).create_session(claims.get("sub", ""), claims.get("profile"))
        return {"session_id": session.id}
    except AgentError as exc:
        raise HTTPException(exc.status_code, exc.detail) from exc


@router.post("/sessions/{session_id}/messages")
async def send_message(session_id: str, body: AgentMessageIn, request: Request,
                       authorization: str | None = Header(default=None),
                       claims: dict = Depends(current_user_claims)):
    try:
        return await _agent(request).send_message(session_id, claims.get("sub", ""),
                                                  _bearer_value(authorization), body.message)
    except AgentError as exc:
        raise HTTPException(exc.status_code, exc.detail) from exc


@router.post("/sessions/{session_id}/confirm")
async def confirm_order(session_id: str, body: AgentConfirmIn, request: Request,
                        authorization: str | None = Header(default=None),
                        claims: dict = Depends(current_user_claims)):
    try:
        return await _agent(request).confirm_order(session_id, claims.get("sub", ""),
                                                   _bearer_value(authorization), body.confirmation_id)
    except AgentError as exc:
        raise HTTPException(exc.status_code, exc.detail) from exc
