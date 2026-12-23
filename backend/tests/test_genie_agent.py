
import asyncio
import json
from contextlib import asynccontextmanager
from types import SimpleNamespace

from google.genai import types

from app.services import genie_agent


class TemporaryGeminiError(Exception):
    code = 503


def test_gemini_generation_retries_temporary_503():
    calls = {"count": 0}

    async def generate_content(**kwargs):
        calls["count"] += 1

        if calls["count"] == 1:
            raise TemporaryGeminiError("Service unavailable")

        return SimpleNamespace(
            text="Gemini recovered",
            function_calls=[],
        )

    fake_client = SimpleNamespace(
        aio=SimpleNamespace(
            models=SimpleNamespace(
                generate_content=generate_content
            )
        )
    )

    result = asyncio.run(
        genie_agent._generate_gemini_response(
            fake_client,
            [],
            types.Tool(function_declarations=[]),
        )
    )

    assert result.text == "Gemini recovered"
    assert calls["count"] == 2


def _install_agent_mocks(
    monkeypatch,
    gemini_responses,
    menu_payload=None,
):
    """Install fake Gemini and MCP clients for agent tests."""

    calls = {"gemini": 0, "menu": 0}

    async def generate_content(**kwargs):
        index = calls["gemini"]
        calls["gemini"] += 1

        response = gemini_responses[index]

        if isinstance(response, Exception):
            raise response

        return response

    fake_client = SimpleNamespace(
        aio=SimpleNamespace(
            models=SimpleNamespace(
                generate_content=generate_content
            )
        ),
        close=lambda: None,
    )

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")

    monkeypatch.setattr(
        genie_agent.genai,
        "Client",
        lambda **kwargs: fake_client,
    )

    class FakeSession:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def initialize(self):
            pass

        async def list_tools(self):
            return SimpleNamespace(
                tools=[
                    SimpleNamespace(
                        name="get_menu",
                        description="Retrieve a restaurant menu",
                        inputSchema={
                            "type": "object",
                            "properties": {
                                "restaurant_id": {
                                    "type": "string"
                                }
                            },
                            "required": ["restaurant_id"],
                        },
                    )
                ]
            )

        async def call_tool(self, name, arguments):
            assert name == "get_menu"
            assert arguments["restaurant_id"] == "R1"

            calls["menu"] += 1

            return SimpleNamespace(
                isError=False,
                content=[
                    SimpleNamespace(
                        text=json.dumps(menu_payload)
                    )
                ],
            )

    monkeypatch.setattr(
        genie_agent,
        "ClientSession",
        FakeSession,
    )

    @asynccontextmanager
    async def fake_streamablehttp_client(*args, **kwargs):
        yield None, None, lambda: "fake-session"

    monkeypatch.setattr(
        genie_agent,
        "streamablehttp_client",
        fake_streamablehttp_client,
    )

    monkeypatch.setattr(
        genie_agent,
        "GEMINI_MODEL",
        "test-model",
    )

    monkeypatch.setattr(
        genie_agent,
        "MAX_MODEL_TURNS",
        3,
    )

    # Preserve the original sleep function to avoid recursive mocking.
    original_sleep = asyncio.sleep

    async def fast_sleep(delay):
        await original_sleep(0)

    monkeypatch.setattr(
        genie_agent.asyncio,
        "sleep",
        fast_sleep,
    )

    return calls


def test_menu_is_returned_when_gemini_fails_after_get_menu(
    monkeypatch,
):
    menu_payload = {
        "restaurant": {
            "id": "R1",
            "name": "Sweet Express 40",
        },
        "menu": [
            {
                "id": "D1",
                "name": "Veg Thali",
                "price": 319,
                "safe": True,
                "veg_type": "veg",
                "allergens": [],
            },
            {
                "id": "D2",
                "name": "Veg Thali",
                "price": 399,
                "safe": True,
                "veg_type": "veg",
                "allergens": [],
            },
        ],
    }

    function_call_response = SimpleNamespace(
        function_calls=[
            SimpleNamespace(
                name="get_menu",
                args={"restaurant_id": "R1"},
            )
        ],
        candidates=[
            SimpleNamespace(
                content=types.Content(
                    role="model",
                    parts=[
                        types.Part.from_text(
                            text="Retrieving menu"
                        )
                    ],
                )
            )
        ],
    )

    calls = _install_agent_mocks(
        monkeypatch,
        [
            function_call_response,
            TemporaryGeminiError("503 unavailable"),
            TemporaryGeminiError("503 unavailable"),
            TemporaryGeminiError("503 unavailable"),
        ],
        menu_payload=menu_payload,
    )

    result = asyncio.run(
        genie_agent.run_genie_agent(
            message="Show me the menu of Sweet Express 40",
            access_token="test-token",
        )
    )

    assert calls["menu"] == 1
    assert calls["gemini"] == 4

    assert "Sweet Express 40" in result["reply"]
    assert "Dish ID: D1" in result["reply"]
    assert "Dish ID: D2" in result["reply"]

    assert result["reply"].count("Veg Thali") == 2

    assert "Price: \u20b9319" in result["reply"]
    assert "Price: \u20b9399" in result["reply"]

    assert result["tool_trace"] == [
        {
            "tool": "get_menu",
            "status": "success",
        }
    ]


def test_gemini_failure_without_menu_returns_friendly_message(
    monkeypatch,
):
    calls = _install_agent_mocks(
        monkeypatch,
        [
            RuntimeError("Gemini unavailable"),
        ],
    )

    result = asyncio.run(
        genie_agent.run_genie_agent(
            message="Show me the menu of Sweet Express 40",
            access_token="test-token",
        )
    )

    assert "temporarily unable" in result["reply"]
    assert "try again" in result["reply"].lower()
    assert calls["menu"] == 0
    assert calls["gemini"] == 1
