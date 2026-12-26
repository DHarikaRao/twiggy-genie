from pydantic import ValidationError
import pytest

from app.routers.agent import ChatMessage, ChatRequest


def test_chat_history_accepts_12000_characters():
    message = ChatMessage(role="model", content="x" * 12000)
    assert len(message.content) == 12000


def test_chat_history_rejects_more_than_12000_characters():
    with pytest.raises(ValidationError):
        ChatMessage(role="model", content="x" * 12001)


def test_chat_request_accepts_eight_history_messages():
    request = ChatRequest(
        message="Show my cart",
        history=[
            {"role": "user", "content": "Hello"},
            {"role": "model", "content": "Hi"},
        ] * 4,
    )
    assert len(request.history) == 8
