# Recruiter Quickstart — Twiggy Genie

This guide is for a reviewer who wants to run Twiggy Genie locally, inspect the API, and verify the main user flow. It uses the repository's supplied dataset and does not require a production account.

## 1. What you will run

- **Frontend:** React 19 + Vite
- **Backend:** Python 3.11 + FastAPI
- **AI agent:** Google Gemini API
- **MCP:** authenticated Streamable HTTP endpoint at `/mcp`
- **Local database:** SQLite by default

The backend seeds the local database from the supplied dataset when `SEED_ON_STARTUP=1`. The original files under `dataset/twiggy_genie_v1` are used as source data and should not be edited.

## 2. Prerequisites

Install:

- Git
- Python 3.11
- Node.js 22.12 or later (recommended for the Vite 8 toolchain)
- npm (included with Node.js)

A Gemini API key is required for conversational AI requests. Backend tests and basic API startup can be run without exposing a key, but agent requests need a valid `GEMINI_API_KEY`.

## 3. Clone the repository

```bash
git clone https://github.com/DHarikaRao/twiggy-genie.git
cd twiggy-genie
```

## 4. Configure and start the backend

### Windows PowerShell

Run from the repository root:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r backend\requirements.txt
Copy-Item backend\.env.example backend\.env
notepad backend\.env
```

### macOS / Linux

Run from the repository root:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r backend/requirements.txt
cp backend/.env.example backend/.env
${EDITOR:-nano} backend/.env
```

In `backend/.env`, set:

- `GEMINI_API_KEY`: your own Google Gemini API key.
- `JWT_SECRET_KEY`: a private random secret of at least 32 characters.
- `DATABASE_URL`: leave blank to use local SQLite.
- `MCP_SERVER_URL=http://127.0.0.1:8000/mcp`: point the local agent to the local MCP server instead of the hosted endpoint.
- `SEED_ON_STARTUP=1`: seed the local database from the supplied dataset.
- `CORS_ORIGINS`: keep the local Vite origins shown in the example unless you change the frontend host.

Do not commit `backend/.env`, API keys, JWT secrets, passwords, or bearer tokens.

Start the backend from the `backend` directory:

```bash
cd backend
uvicorn main:app --reload
```

The backend should be available at:

- API: http://127.0.0.1:8000/
- Health: http://127.0.0.1:8000/health
- Interactive API docs: http://127.0.0.1:8000/docs
- MCP Streamable HTTP endpoint: http://127.0.0.1:8000/mcp

The health endpoint should return JSON with `"status": "healthy"`.

## 5. Start the frontend

Keep the backend terminal running. Open a **second terminal** at the repository root.

### Windows PowerShell

```powershell
cd frontend
npm ci
$env:VITE_API_BASE_URL = "http://127.0.0.1:8000"
npm run dev
```

### macOS / Linux

```bash
cd frontend
npm ci
VITE_API_BASE_URL=http://127.0.0.1:8000 npm run dev
```

Open the local URL printed by Vite (normally http://localhost:5173).

## 6. Access the hosted demo

The hosted frontend is protected by an evaluation access token. A reviewer can generate their own token; no developer-provided secret is required.

1. Open the hosted [Swagger API docs](https://twiggy-genie-api-oxq8.onrender.com/docs).
2. Locate **POST `/api/eval/token`**, expand it, and select **Try it out**.
3. Follow the request schema displayed by Swagger, fill any required fields, and select **Execute**.
4. Copy the evaluation token returned in the response.
5. Open the [hosted frontend](https://twiggy-genie-frontend-yyp8.onrender.com/), paste the token into **Evaluation Access Token**, and begin chatting.

The frontend keeps this token in the current browser session only; it is not persisted to local storage. A fresh browser/private session may therefore ask for a token again. You should not need to paste it for every message within the same active session. Evaluation tokens expire after 14 days; generate a replacement through the same endpoint when needed. Keep tokens private and do not commit them or include them in screenshots.

If the API docs do not load immediately, check [backend health](https://twiggy-genie-api-oxq8.onrender.com/health) and allow the hosted service time to wake.

## 7. Recommended reviewer smoke test

Use the web application and try these prompts in order:

1. `Find vegetarian restaurants in Hyderabad under ₹500.`
2. `Show me the menu for [a restaurant returned above].`
3. `Add [a dish returned in that menu] to my cart.`
4. `Show my cart.`
5. `Change the quantity of [that dish] to 2.`
6. `Remove [that dish] from my cart.`
7. `Preview my order.`

For a safe demonstration, stop at the preview. **Do not confirm or place a real order.** The preview demonstrates the review boundary without creating a purchase.

The backend remains authoritative for authenticated user identity, dish IDs, prices, dietary/allergen checks, cart ownership, budget validation, restaurant availability, and order confirmation.

## 8. Run automated checks

From the repository root:

### Windows PowerShell

```powershell
$env:PYTHONPATH = "backend"
python -m pytest backend\tests -q
cd frontend
npm ci
npm run lint
npm run build
```

### macOS / Linux

```bash
PYTHONPATH=backend python -m pytest backend/tests -q
cd frontend
npm ci
npm run lint
npm run build
```

Recorded verification for the submitted codebase:

- Backend: **240 tests passed** in the latest full-suite run recorded on 27 December 2026.
- GitHub Actions workflows are configured to run backend tests and frontend lint/build checks on the `main` branch.
- 40-intent evaluation: 40 chat requests completed; objective results were **3 PASS, 0 FAIL, 37 INCONCLUSIVE**. HTTP completion is not the same as objective task success.
- The evaluation runner does not place or cancel real orders.

Evaluation evidence is under `evaluations/runs/`; see the JSON and Markdown report linked from the main README.

## 9. MCP inspection

The local MCP endpoint is `http://127.0.0.1:8000/mcp`. The server exposes 10 typed tools:

- `search_restaurants`
- `get_menu`
- `add_to_cart`
- `view_cart`
- `update_cart_item`
- `remove_cart_item`
- `preview_order`
- `place_order`
- `track_order`
- `cancel_order`

MCP calls require a valid bearer token. Use the application's signup/login flow or the documented evaluation-token endpoint to obtain a token for authorized testing. Do not paste a real token into a public issue, README, recording, or submission form. Do not treat opening `/mcp` in an ordinary browser tab as a complete MCP client test.

## 10. Hosted links and troubleshooting

- Live frontend: https://twiggy-genie-frontend-yyp8.onrender.com/
- Backend health: https://twiggy-genie-api-oxq8.onrender.com/health
- API docs: https://twiggy-genie-api-oxq8.onrender.com/docs
- MCP endpoint: https://twiggy-genie-api-oxq8.onrender.com/mcp

Hosted free-tier services may take time to wake. If the backend returns **502 Bad Gateway**, the hosted demo is temporarily unavailable; use the local setup above rather than assuming the application is broken. Recheck the health endpoint before a live walkthrough. A browser request to the protected MCP endpoint may return an authentication error unless a bearer token and an MCP-compatible client are used.

Common local issues:

- **PowerShell blocks environment activation:** run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` in that terminal, then activate `.venv` again.
- **Frontend cannot reach the API:** confirm the backend is running and `VITE_API_BASE_URL` is set to `http://127.0.0.1:8000`.
- **CORS error:** ensure `CORS_ORIGINS` includes the exact local Vite origin, normally `http://localhost:5173`.
- **Agent reports an AI service error:** check that `GEMINI_API_KEY` is valid and that the key has access to the configured model.
- **Missing Python imports:** activate the virtual environment and reinstall `backend/requirements.txt`.

## 11. Further documentation

- [Project overview and evaluation results](../README.md)
- [System architecture](../ARCHITECTURE.md)
- [AI usage and human verification log](../AI_USAGE_LOG.md)
- [Demo walkthrough](DEMO_WALKTHROUGH.md)

