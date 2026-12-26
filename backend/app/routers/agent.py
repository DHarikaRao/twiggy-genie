
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from app.auth.dependencies import get_current_user
from app.models import User
from app.services.genie_agent import run_genie_agent


router = APIRouter(
    prefix="/api/agent",
    tags=["Genie Agent"],
)

bearer_scheme = HTTPBearer()


class ChatMessage(BaseModel):
    role: Literal["user", "model"]
    content: str = Field(min_length=1, max_length=12000)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    history: list[ChatMessage] = Field(
        default_factory=list,
        max_length=20,
    )


class ChatResponse(BaseModel):
    reply: str
    tool_trace: list[dict]
    model: str


@router.post("/chat", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    current_user: User = Depends(get_current_user),
):
    """Process a chat message using the authenticated user's MCP session."""

    try:
        result = await run_genie_agent(
            message=request.message,
            access_token=credentials.credentials,
            history=[
                item.model_dump()
                for item in request.history
            ],
        )

        return ChatResponse(**result)

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        # Do not expose internal errors, credentials, or provider details.
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Genie agent could not process the request. Please try again.",
        ) from exc
