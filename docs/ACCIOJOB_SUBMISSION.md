# AccioJob India AI Open — Submission Evidence

## Project

**Twiggy Genie** is a conversational food-commerce application built around a Gemini-powered agent, a FastAPI commerce backend, and an authenticated Model Context Protocol (MCP) server. Users can discover restaurants, inspect menus, manage a cart, and preview an order through natural language. The backend—not the language model—owns identity, catalog facts, prices, eligibility checks, cart state, and order validation.

- Repository: https://github.com/DHarikaRao/twiggy-genie
- Live application: https://twiggy-genie-frontend-yyp8.onrender.com/
- API reference: https://twiggy-genie-api-oxq8.onrender.com/docs
- Health check: https://twiggy-genie-api-oxq8.onrender.com/health
- MCP endpoint: https://twiggy-genie-api-oxq8.onrender.com/mcp

## Rubric-to-evidence map

The competition rubric below is mapped to implementation evidence. This is an evidence index, not a self-awarded score.

| Rubric area | What Twiggy Genie implements | Evidence to inspect |
|---|---|---|
| Authentication and data model (10) | JWT-based identity, Argon2 password hashing, profile data, authenticated user scoping, persistent commerce entities | `backend/app/auth/`, `backend/app/models/`, `backend/app/routers/auth.py`, auth and user-isolation tests |
| Commerce API (15) | Restaurant/menu discovery, cart add/view/update/remove, order preview, order placement, tracking and cancellation rules | `backend/app/routers/`, `backend/app/services/cart.py`, `backend/app/services/order_service.py`, API tests |
| MCP integration (20) | Authenticated Streamable HTTP MCP server with 10 typed tools sharing the commerce services | `backend/app/mcp/server.py`, `backend/app/mcp/gateway.py`, MCP tests, `/mcp` |
| Agent quality (20) | Gemini orchestration, multi-turn tool use, tool-result handling, visible tool trace, clarification and bounded tool/model attempts | `backend/app/services/genie_agent.py`, agent tests, live demo walkthrough |
| Guardrails (15) | Backend validation for dietary and allergen eligibility, Jain-friendly filtering, user isolation, budget, restaurant availability, expiring preview confirmation, order lifecycle and cancellation eligibility | `backend/app/guardrails/`, commerce services, guardrail and regression tests |
| Evaluation (10) | Supplied 40-intent runner, read-only verification, explicit PASS/FAIL/INCONCLUSIVE classifications and saved machine-readable reports | `scripts/run_intent_evaluation.py`, `evaluations/runs/`, README evaluation section |
| Engineering (10) | Modular backend/frontend, documented architecture, automated tests, reproducible setup, CI for backend tests and frontend lint/build | `ARCHITECTURE.md`, `docs/RECRUITER_QUICKSTART.md`, `.github/workflows/ci.yml` |

## Data and dataset integrity

The application uses the supplied AccioJob dataset. The original source directory `dataset/twiggy_genie_v1` is preserved unchanged. The recorded source contains 120 restaurants, 3,000 dishes, and 40 sample intents across Bengaluru, Chennai, Delhi, Hyderabad, Mumbai, and Pune. Derived application behavior is implemented separately from the original source data.

## Verified engineering evidence

- The latest recorded full backend test run on 27 December 2026 completed with **240 passed**.
- The latest recorded full supplied-intent run completed 40 chat requests. Its objective outcomes were **3 PASS, 0 FAIL, and 37 INCONCLUSIVE**. HTTP success is not presented as proof that the requested task was objectively completed.
- The live walkthrough demonstrated restaurant search, menu retrieval, dietary filtering, add-to-cart, cart retrieval, quantity replacement, budget enforcement, and order preview without placing an order.
- Authenticated user isolation and allergen rejection were separately tested.
- The evaluator did not place or cancel real orders.
- The production catalogue did not return a closed restaurant during the recorded live check; the closed-after-preview rejection path is covered by an automated regression test.

## Recommended reviewer walkthrough

1. Open the live application and search: `Find vegetarian restaurants in Hyderabad under ₹500.`
2. Open a returned restaurant's menu and inspect dish IDs, prices, allergens, and safety labels.
3. Add a listed dish, view the cart, and change its quantity to demonstrate deterministic cart updates.
4. Exceed the saved budget and observe the backend block checkout preview.
5. Reduce the cart to fit the budget and preview the itemized bill.
6. Stop at preview. Do not place a real order during the review.
7. Inspect the MCP tool list and explain that all tools use authenticated identity and shared backend commerce rules.

Detailed prompts and setup instructions are in [DEMO_WALKTHROUGH.md](DEMO_WALKTHROUGH.md) and [RECRUITER_QUICKSTART.md](RECRUITER_QUICKSTART.md).

## Reproducible CI checks

The GitHub Actions workflow runs on pushes to `main` and `docs/**`, and on pull requests targeting `main`.

- Backend: Python 3.11 dependency installation, syntax compilation, and the complete pytest suite.
- Frontend: Node.js 22, locked dependency installation with `npm ci`, ESLint, and Vite production build.
- Backend JUnit XML is uploaded as a workflow artifact when generated.

Latest workflow status: https://github.com/DHarikaRao/twiggy-genie/actions/workflows/ci.yml

## Honest limitations

- The objective evaluator still has a high INCONCLUSIVE rate. This is an acknowledged evaluation-quality gap, not hidden or counted as a pass.
- The project is a dataset-backed demonstrator; it does not claim live restaurant-partner integrations or real payment processing.
- Order status advancement is manually triggered; no autonomous delivery worker is claimed.
- The evaluator is read-only and avoids real purchases.
- Gemini token usage/cost is not currently captured by the evaluation runner.

This document maps the submitted implementation to the rubric and points reviewers to reproducible evidence. It does not claim an official competition score or guarantee a ranking.
