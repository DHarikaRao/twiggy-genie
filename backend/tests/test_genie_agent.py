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
    cart_payload=None,
    search_payload=None,
    view_cart_payload=None,
):
    """Install fake Gemini and MCP clients for agent tests."""

    calls = {
        "gemini": 0,
        "menu": 0,
        "cart": 0,
        "search": 0,
        "view_cart": 0,
        "search_arguments": [],
    }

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
                        name="search_restaurants",
                        description="Search restaurants",
                        inputSchema={
                            "type": "object",
                            "properties": {
                                "city": {"type": "string"},
                                "cuisine": {"type": "string"},
                                "q": {"type": "string"},
                                "veg_only": {"type": "boolean"},
                                "max_price": {"type": "integer"},
                            },
                        },
                    ),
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
                    ),
                    SimpleNamespace(
                        name="add_to_cart",
                        description="Add a dish to the cart",
                        inputSchema={
                            "type": "object",
                            "properties": {
                                "dish_id": {
                                    "type": "string"
                                },
                                "quantity": {
                                    "type": "integer"
                                },
                            },
                            "required": ["dish_id"],
                        },
                    ),
                    SimpleNamespace(
                        name="view_cart",
                        description="View the authenticated user's cart",
                        inputSchema={
                            "type": "object",
                            "properties": {},
                        },
                    ),
                ]
            )

        async def call_tool(self, name, arguments):
            if name == "search_restaurants":
                calls["search"] += 1
                calls["search_arguments"].append(
                    dict(arguments)
                )

                payload = (
                    search_payload
                    if search_payload is not None
                    else {"restaurants": []}
                )

                return SimpleNamespace(
                    isError=False,
                    content=[
                        SimpleNamespace(
                            text=json.dumps(payload)
                        )
                    ],
                )

            if name == "get_menu":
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

            if name == "add_to_cart":
                assert arguments["dish_id"] == "D1"
                assert arguments.get("quantity", 1) == 1

                calls["cart"] += 1

                return SimpleNamespace(
                    isError=False,
                    content=[
                        SimpleNamespace(
                            text=json.dumps(cart_payload)
                        )
                    ],
                )

            if name == "view_cart":
                calls["view_cart"] += 1

                payload = (
                    view_cart_payload
                    if view_cart_payload is not None
                    else {
                        "id": None,
                        "restaurant_id": None,
                        "items": [],
                        "item_count": 0,
                        "total_amount": 0,
                    }
                )

                return SimpleNamespace(
                    isError=False,
                    content=[
                        SimpleNamespace(
                            text=json.dumps(payload)
                        )
                    ],
                )

            raise AssertionError(
                f"Unexpected MCP tool call: {name}"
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

    assert "Price: ₹319" in result["reply"]
    assert "Price: ₹399" in result["reply"]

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


def test_menu_action_is_not_classified_as_menu_display():
    assert genie_agent._is_menu_display_request(
        "Show me the menu of Sweet Express 40"
    )

    assert not genie_agent._is_menu_display_request(
        "Add the first item from the menu to my cart"
    )

    assert not genie_agent._is_menu_display_request(
        "Put the first menu item in my cart"
    )

    assert not genie_agent._is_menu_display_request(
        "Remove this item from my cart"
    )


def test_add_first_menu_item_to_cart_returns_cart_confirmation(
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

    cart_payload = {
        "success": True,
        "items": [
            {
                "dish_id": "D1",
                "name": "Veg Thali",
                "quantity": 1,
                "price": 319,
            }
        ],
        "total": 319,
    }

    get_menu_response = SimpleNamespace(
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
                            text="Retrieving the menu"
                        )
                    ],
                )
            )
        ],
    )

    add_to_cart_response = SimpleNamespace(
        function_calls=[
            SimpleNamespace(
                name="add_to_cart",
                args={
                    "dish_id": "D1",
                    "quantity": 1,
                },
            )
        ],
        candidates=[
            SimpleNamespace(
                content=types.Content(
                    role="model",
                    parts=[
                        types.Part.from_text(
                            text="Adding the selected dish"
                        )
                    ],
                )
            )
        ],
    )

    final_response = SimpleNamespace(
        function_calls=[],
        text="Added Veg Thali (D1) to your cart. Your cart total is ₹319.",
    )

    calls = _install_agent_mocks(
        monkeypatch,
        [
            get_menu_response,
            add_to_cart_response,
            final_response,
        ],
        menu_payload=menu_payload,
        cart_payload=cart_payload,
    )

    result = asyncio.run(
        genie_agent.run_genie_agent(
            message=(
                "Add the first item from the menu "
                "of Sweet Express 40 to my cart."
            ),
            access_token="test-token",
        )
    )

    assert calls["gemini"] == 3
    assert calls["menu"] == 1
    assert calls["cart"] == 1

    assert "Added Veg Thali" in result["reply"]
    assert "₹319" in result["reply"]

    # The menu must not replace the cart confirmation.
    assert "Menu options at Sweet Express 40" not in result["reply"]

    assert result["tool_trace"] == [
        {
            "tool": "get_menu",
            "status": "success",
        },
        {
            "tool": "add_to_cart",
            "status": "success",
        },
    ]


def test_system_instruction_enforces_profile_safety_and_budget_rules():
    prompt = genie_agent.SYSTEM_INSTRUCTION

    required_rules = [
        "authenticated user's profile",
        "saved city",
        "Backend safety checks are authoritative",
        "safe field is explicitly",
        "Never relax dietary or allergen restrictions",
        "order-level checkout limit",
        "per-dish search filter",
        "Jain is a dietary restriction",
        'Do not pass cuisine="Jain"',
        "jain_friendly=true",
    ]

    for rule in required_rules:
        assert rule.lower() in prompt.lower(), (
            f"Missing agent instruction: {rule}"
        )


def test_gemini_tools_include_profile_guidance_and_block_order_actions():
    mcp_tools = [
        SimpleNamespace(
            name="search_restaurants",
            description="Search restaurants",
            inputSchema={"type": "object", "properties": {}},
        ),
        SimpleNamespace(
            name="get_menu",
            description="Retrieve a menu",
            inputSchema={"type": "object", "properties": {}},
        ),
        SimpleNamespace(
            name="add_to_cart",
            description="Add an item",
            inputSchema={"type": "object", "properties": {}},
        ),
        SimpleNamespace(
            name="place_order",
            description="Place an order",
            inputSchema={"type": "object", "properties": {}},
        ),
        SimpleNamespace(
            name="cancel_order",
            description="Cancel an order",
            inputSchema={"type": "object", "properties": {}},
        ),
    ]

    gemini_tools = genie_agent._build_gemini_tools(mcp_tools)

    declarations = gemini_tools.function_declarations

    declaration_names = {
        declaration.name for declaration in declarations
    }

    # Order placement and cancellation must remain unavailable to Gemini.
    assert declaration_names == {
        "search_restaurants",
        "get_menu",
        "add_to_cart",
    }

    search_declaration = next(
        declaration
        for declaration in declarations
        if declaration.name == "search_restaurants"
    )

    assert "saved city" in search_declaration.description.lower()
    assert "dietary/allergen profile" in search_declaration.description.lower()
    assert "do not ask for a city" in search_declaration.description.lower()

    # Verify authoritative dish-ID instructions reach Gemini.
    menu_declaration = next(
        declaration
        for declaration in declarations
        if declaration.name == "get_menu"
    )

    menu_description = menu_declaration.description.lower()

    assert "authoritative dish id" in menu_description
    assert "exact id" in menu_description
    assert "never infer" in menu_description
    assert "never" in menu_description and "invent" in menu_description
    assert "duplicate dish names" in menu_description
    assert "safe field" in menu_description
    assert "explicitly true" in menu_description

    # Verify cart instructions continue to require exact menu IDs.
    cart_declaration = next(
        declaration
        for declaration in declarations
        if declaration.name == "add_to_cart"
    )

    cart_description = cart_declaration.description.lower()

    assert "explicit user approval" in cart_description
    assert "exact dish_id returned by get_menu" in cart_description


def test_system_instruction_requires_exact_ids_for_recommendations():
    instruction = genie_agent.SYSTEM_INSTRUCTION.lower()

    assert "recommendation response format" in instruction
    assert "exact dataset dish id" in instruction
    assert "never infer, substitute or invent an id" in instruction
    assert "separate ids" in instruction
    assert "backend safe field is true" in instruction


def test_menu_formatter_enforces_restaurant_identity():
    menu_results = [
        {
            "restaurant": {"id": "R2", "name": "Chaat Hub 1"},
            "menu": [
                {
                    "id": "D1",
                    "name": "Veg Chaat",
                    "price": 80,
                    "safe": True,
                    "veg_type": "veg",
                    "allergens": [],
                }
            ],
        }
    ]

    reply = genie_agent._format_menu_results(
        menu_results,
        message="Show me the menu for Sweet Express 40",
    )

    assert "Sweet Express 40" in reply
    assert "Chaat Hub 1" not in reply
    assert "Veg Chaat" not in reply
    assert "won't substitute" in reply.lower()


def test_menu_formatter_matches_restaurant_with_city_suffix():
    menu_results = [
        {
            "restaurant": {
                "id": "R058",
                "name": "Dosa Darbar 58",
                "city": "Hyderabad",
            },
            "menu": [
                {
                    "id": "D1438",
                    "name": "Idli Sambar (Large)",
                    "price": 272,
                    "safe": True,
                    "veg_type": "veg",
                    "jain_friendly": True,
                    "allergens": [],
                }
            ],
        }
    ]

    message = (
        "Show me the vegetarian menu at "
        "Dosa Darbar 58 in Hyderabad. "
        "Include dish names, prices, and Jain-friendly status."
    )

    assert (
        genie_agent._extract_requested_restaurant(message)
        == "Dosa Darbar 58"
    )

    reply = genie_agent._format_menu_results(
        menu_results,
        message=message,
    )

    assert "Menu options at Dosa Darbar 58" in reply
    assert "Idli Sambar (Large)" in reply
    assert "Dish ID: D1438" in reply
    assert f"Price: {chr(0x20B9)}272" in reply
    assert "Jain-friendly: Yes" in reply
    assert "couldn't retrieve" not in reply.lower()


def test_menu_formatter_applies_strict_price_and_vegetarian_filters():
    menu_results = [
        {
            "restaurant": {"id": "R1", "name": "Sweet Express 40"},
            "menu": [
                {
                    "id": "D1",
                    "name": "Veg Under Budget",
                    "price": 99,
                    "safe": True,
                    "veg_type": "veg",
                    "allergens": [],
                },
                {
                    "id": "D2",
                    "name": "Exactly One Hundred",
                    "price": 100,
                    "safe": True,
                    "veg_type": "veg",
                    "allergens": [],
                },
                {
                    "id": "D3",
                    "name": "Over Budget",
                    "price": 120,
                    "safe": True,
                    "veg_type": "veg",
                    "allergens": [],
                },
                {
                    "id": "D4",
                    "name": "Non Vegetarian",
                    "price": 80,
                    "safe": True,
                    "veg_type": "non-veg",
                    "allergens": [],
                },
                {
                    "id": "D5",
                    "name": "Not Verified Safe",
                    "price": 50,
                    "safe": False,
                    "veg_type": "veg",
                    "allergens": [],
                },
            ],
        }
    ]

    reply = genie_agent._format_menu_results(
        menu_results,
        message=(
            "Show me the menu for Sweet Express 40. "
            "Only vegetarian dishes costing less than ₹100."
        ),
    )

    assert "Veg Under Budget" in reply
    assert "Dish ID: D1" in reply

    assert "Exactly One Hundred" not in reply
    assert "Over Budget" not in reply
    assert "Non Vegetarian" not in reply
    assert "Not Verified Safe" not in reply


def test_menu_formatter_returns_exact_no_results_message():
    expected = "No dishes meet all your safety and price requirements."

    menu_results = [
        {
            "restaurant": {"id": "R1", "name": "Sweet Express 40"},
            "menu": [
                {
                    "id": "D1",
                    "name": "Expensive Veg Dish",
                    "price": 250,
                    "safe": True,
                    "veg_type": "veg",
                    "allergens": [],
                }
            ],
        }
    ]

    reply = genie_agent._format_menu_results(
        menu_results,
        message=(
            "Show me the menu for Sweet Express 40. "
            "Only show dishes costing less than ₹100. "
            'If none qualify, say: "' + expected + '"'
        ),
    )

    assert reply.strip() == expected


def test_menu_request_extractors_handle_common_price_phrases():
    cases = [
        (
            "Show me the menu for Sweet Express 40. "
            "Only vegetarian dishes costing less than ₹100.",
            "Sweet Express 40",
            (100.0, False),
        ),
        (
            "Show me dishes at Sweet Express 40 below Rs. 250.",
            "Sweet Express 40",
            (250.0, False),
        ),
        (
            "Show me options for Dosa Darbar 58 at most 300.",
            "Dosa Darbar 58",
            (300.0, True),
        ),
        (
            "Show me the menu for Sweet Express 40 under 1,000.",
            "Sweet Express 40",
            (1000.0, False),
        ),
    ]

    for message, expected_restaurant, expected_price in cases:
        assert (
            genie_agent._extract_requested_restaurant(message)
            == expected_restaurant
        )
        assert (
            genie_agent._extract_requested_price_limit(message)
            == expected_price
        )


def test_jain_restaurant_search_returns_mcp_results_to_gemini(
    monkeypatch,
):
    search_payload = {
        "restaurants": [
            {
                "id": "R074",
                "name": "Desi Kitchen 74",
                "city": "Mumbai",
                "rating": 4.5,
                "safe_dishes_count": 5,
            },
            {
                "id": "R038",
                "name": "Dosa Point 38",
                "city": "Mumbai",
                "rating": 4.4,
                "safe_dishes_count": 5,
            },
        ]
    }

    function_call_response = SimpleNamespace(
        function_calls=[
            SimpleNamespace(
                name="search_restaurants",
                args={"city": "Mumbai"},
            )
        ],
        candidates=[
            SimpleNamespace(
                content=types.Content(
                    role="model",
                    parts=[
                        types.Part.from_text(
                            text="Searching for Jain-friendly restaurants."
                        )
                    ],
                )
            )
        ],
    )

    final_response = SimpleNamespace(
        function_calls=[],
        text=(
            "I found Desi Kitchen 74 and Dosa Point 38 "
            "in Mumbai. Both have Jain-safe options."
        ),
    )

    captured_responses = []
    original_from_function_response = (
        types.Part.from_function_response
    )

    def capture_function_response(*, name, response):
        captured_responses.append(
            {"name": name, "response": response}
        )
        return original_from_function_response(
            name=name,
            response=response,
        )

    monkeypatch.setattr(
        types.Part,
        "from_function_response",
        capture_function_response,
    )

    calls = _install_agent_mocks(
        monkeypatch,
        [function_call_response, final_response],
        search_payload=search_payload,
    )

    result = asyncio.run(
        genie_agent.run_genie_agent(
            message="Get me a light Jain lunch.",
            access_token="test-token",
        )
    )

    assert calls["search"] == 1
    assert calls["gemini"] == 2

    search_arguments = calls["search_arguments"][0]

    assert search_arguments.get("city") in (None, "Mumbai")
    assert search_arguments.get("cuisine") != "Jain"
    assert search_arguments.get("veg_only") is not True

    assert len(captured_responses) == 1
    assert captured_responses[0]["name"] == "search_restaurants"

    returned_output = captured_responses[0]["response"]["output"]
    assert returned_output == search_payload

    assert "Desi Kitchen 74" in result["reply"]
    assert "Dosa Point 38" in result["reply"]

    assert result["tool_trace"][0] == {
        "tool": "search_restaurants",
        "status": "success",
        "arguments": {
            "city": "Mumbai",
        },
    }


def test_vague_food_request_is_clarified_without_gemini_or_mcp(
    monkeypatch,
):
    """Vague requests must not trigger AI generation or MCP calls."""

    def unexpected_gemini_call(**kwargs):
        raise AssertionError(
            "Gemini must not be called for a vague food request."
        )

    def unexpected_mcp_call(*args, **kwargs):
        raise AssertionError(
            "MCP must not be called for a vague food request."
        )

    monkeypatch.setattr(
        genie_agent.genai,
        "Client",
        unexpected_gemini_call,
    )

    monkeypatch.setattr(
        genie_agent,
        "streamablehttp_client",
        unexpected_mcp_call,
    )

    result = asyncio.run(
        genie_agent.run_genie_agent(
            message="something nice",
            access_token="test-token",
        )
    )

    assert "what kind of food or meal" in result["reply"].lower()
    assert result["tool_trace"] == []
    assert result["model"] == genie_agent.GEMINI_MODEL


def test_vague_request_with_meal_context_is_not_rejected():
    """A usable meal request should proceed to restaurant discovery."""

    assert genie_agent._is_vague_food_discovery_request(
        "something nice"
    )

    assert genie_agent._is_vague_food_discovery_request(
        "surprise me"
    )

    assert not genie_agent._is_vague_food_discovery_request(
        "something nice for lunch"
    )

    assert not genie_agent._is_vague_food_discovery_request(
        "suggest something for dinner"
    )

    assert not genie_agent._is_vague_food_discovery_request(
        "recommend something Indian"
    )

    assert not genie_agent._is_vague_food_discovery_request(
        "Get me a light Jain lunch"
    )


def test_make_it_two_with_empty_cart_asks_which_dish(
    monkeypatch,
):
    """An empty cart must trigger clarification without another Gemini call."""

    view_cart_response = SimpleNamespace(
        function_calls=[
            SimpleNamespace(name="view_cart", args={})
        ],
        candidates=[
            SimpleNamespace(
                content=SimpleNamespace(
                    parts=[
                        SimpleNamespace(
                            function_call=SimpleNamespace(
                                name="view_cart",
                                args={},
                            )
                        )
                    ]
                )
            )
        ],
    )

    calls = _install_agent_mocks(
        monkeypatch,
        [view_cart_response],
        view_cart_payload={
            "id": None,
            "restaurant_id": None,
            "items": [],
            "item_count": 0,
            "total_amount": 0,
        },
    )

    result = asyncio.run(
        genie_agent.run_genie_agent(
            message="make it two",
            access_token="test-token",
        )
    )

    assert calls["view_cart"] == 1
    assert calls["gemini"] == 1
    assert len(result["tool_trace"]) == 1

    assert result["tool_trace"][0] == {
        "tool": "view_cart",
        "status": "success",
    }

    assert "which dish" in result["reply"].lower()
    assert "empty" in result["reply"].lower()


def test_quantity_followup_detector_recognizes_common_phrases():
    """Recognize quantity changes without guessing which item is intended."""

    assert genie_agent._is_ambiguous_quantity_followup(
        "make it two"
    )

    assert genie_agent._is_ambiguous_quantity_followup(
        "make it 2"
    )

    assert genie_agent._is_ambiguous_quantity_followup(
        "double it"
    )

    assert genie_agent._is_ambiguous_quantity_followup(
        "double that"
    )

    assert not genie_agent._is_ambiguous_quantity_followup(
        "show me two restaurants"
    )

def test_gemini_cart_tool_descriptions_explain_exact_operations():
    tool_names = [
        "add_to_cart",
        "view_cart",
        "update_cart_item",
        "remove_cart_item",
    ]

    mcp_tools = [
        SimpleNamespace(
            name=name,
            description=f"{name} description",
            inputSchema={
                "type": "object",
                "properties": {},
            },
        )
        for name in tool_names
    ]

    gemini_tools = genie_agent._build_gemini_tools(mcp_tools)

    declarations = gemini_tools.function_declarations
    descriptions = {
        declaration.name: declaration.description
        for declaration in declarations
    }

    assert set(tool_names).issubset(descriptions)
    assert "does not replace" in descriptions["add_to_cart"]
    assert "authoritative" in descriptions["view_cart"]
    assert "exact new quantity" in descriptions["update_cart_item"]
    assert "Do not use add_to_cart" in descriptions["update_cart_item"]
    assert "exact item_id" in descriptions["remove_cart_item"]