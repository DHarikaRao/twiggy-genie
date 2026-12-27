# Demo Walkthrough — Twiggy Genie

This walkthrough is designed for a reviewer or recruiter exploring the deployed application. It focuses on observable behavior and avoids placing a real order.

## 1. Open the application

- Web application: https://twiggy-genie-frontend-yyp8.onrender.com/
- Backend health: https://twiggy-genie-api-oxq8.onrender.com/health
- Interactive API reference: https://twiggy-genie-api-oxq8.onrender.com/docs

If the hosted service is idle, allow it time to wake up and check the health endpoint again.

## 2. Explore restaurant discovery

Try:

> Find vegetarian restaurants in Hyderabad under ₹500.

Review the restaurant results and the agent activity. The backend catalog, rather than model-generated facts, supplies restaurant records.

## 3. Inspect a menu

Choose a restaurant from the results and ask:

> Show me the menu for [restaurant name].

Check that the response contains actual dish identifiers and prices from the catalog. Dietary and allergen eligibility is evaluated by application logic.

## 4. Exercise cart operations

Choose a dish shown in the menu and ask to add it to the cart. Then try:

- Show my cart.
- Change the quantity of [dish name] to 2.
- Remove [dish name] from my cart.

Confirm that the cart contents and totals reflect each operation.

## 5. Preview without placing an order

Ask:

> Preview my order.

Review the item list, amount, and estimated delivery time. Do not confirm placement during this walkthrough. You can explicitly say:

> Do not place the order. Just show me my cart.

This demonstrates the preview and confirmation boundary without creating an order.

## 6. Inspect the MCP interface

The remote MCP endpoint is:

`https://twiggy-genie-api-oxq8.onrender.com/mcp`

The authenticated server exposes these tools:

1. `search_restaurants`
2. `get_menu`
3. `add_to_cart`
4. `view_cart`
5. `update_cart_item`
6. `remove_cart_item`
7. `preview_order`
8. `place_order`
9. `track_order`
10. `cancel_order`

MCP requests require a valid bearer token. Do not publish evaluation tokens, user credentials, or session identifiers in screenshots or recordings.

## 7. Engineering evidence

- Backend regression suite: latest recorded run **240 passed**.
- Full supplied-intent evaluation: 40 requests completed; objective outcomes were 3 PASS, 0 FAIL, and 37 INCONCLUSIVE. See the linked JSON and Markdown reports in `evaluations/runs/`.
- User isolation and allergen rejection were checked with separate authenticated evaluation users.
- Closed-restaurant order placement after preview has automated regression coverage. The production catalogue did not return closed restaurants during the recorded live check.

## Suggested 3–5 minute recording

1. Introduce the problem and the three main components: web app, commerce API, and MCP server.
2. Demonstrate restaurant search and menu retrieval.
3. Add an item, update its quantity, and remove it.
4. Preview an order and explicitly decline placement.
5. Show the MCP tool list and explain why backend guardrails—not prompts alone—enforce commerce rules.
6. Close with the automated test and evaluation evidence, including the inconclusive outcomes.

Keep credentials and personal data out of the recording. Do not claim that an order was placed during this demo.
