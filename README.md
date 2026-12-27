# Twiggy Genie

<p align="center">
  <strong>A conversational food-commerce platform with a real commerce backend and an MCP interface.</strong>
  <br />
  Discover restaurants, inspect menus, manage a cart, and review an order using natural language—or connect an external AI client through the Model Context Protocol.
</p>

<p align="center">
  <a href="https://twiggy-genie-frontend-yyp8.onrender.com/"><strong>Live application</strong></a> ·
  <a href="https://twiggy-genie-api-oxq8.onrender.com/docs">API reference</a> ·
  <a href="https://twiggy-genie-api-oxq8.onrender.com/health">Service health</a> ·
  <a href="docs/RECRUITER_QUICKSTART.md">Recruiter quickstart</a> ·
  <a href="ARCHITECTURE.md">Architecture</a> ·
  <a href="AI_USAGE_LOG.md">AI usage log</a>
</p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white" />
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-API-009688?logo=fastapi&logoColor=white" />
  <img alt="React" src="https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=222" />
  <img alt="Gemini" src="https://img.shields.io/badge/AI-Google%20Gemini-4285F4?logo=googlegemini&logoColor=white" />
  <img alt="MCP" src="https://img.shields.io/badge/Protocol-MCP-6E56CF" />
  <img alt="Tests" src="https://img.shields.io/badge/Backend%20tests-240%20passed-success" />
  <a href="https://github.com/DHarikaRao/twiggy-genie/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/DHarikaRao/twiggy-genie/actions/workflows/ci.yml/badge.svg?branch=main" /></a>
  <img alt="Deployment" src="https://img.shields.io/badge/Deployment-Render-46E3B7" />
</p>

---

## What is Twiggy Genie?

Twiggy Genie explores a practical engineering question: **what does it take to make a conversational AI agent operate a real commerce workflow safely?**

It is more than a chat interface. The project combines a Gemini-powered agent, a reusable FastAPI commerce layer, and an authenticated MCP server. The agent interprets food requests and coordinates tools; the backend remains responsible for identity, catalog data, cart state, pricing, eligibility checks, and order transitions.

The same commerce capabilities are available to the web experience and external MCP clients. This separation keeps business rules out of prompt-only logic and makes the system easier to test.

## Try it

| Resource | Link |
|---|---|
| Live web app | [Open Twiggy Genie](https://twiggy-genie-frontend-yyp8.onrender.com/) |
| Backend API | [Open API service](https://twiggy-genie-api-oxq8.onrender.com/) |
| Interactive API docs | [Swagger / OpenAPI](https://twiggy-genie-api-oxq8.onrender.com/docs) |
| Health endpoint | [Check service health](https://twiggy-genie-api-oxq8.onrender.com/health) |
| MCP endpoint | <code>https://twiggy-genie-api-oxq8.onrender.com/mcp</code> |

> The deployed services may take a short time to wake up on a free hosting tier. The health endpoint is the quickest way to check backend availability.

## Live demo access — evaluation token

The hosted web app uses an evaluation access token before enabling AI chat. This is intentional: the frontend does not create a token automatically, and reviewers can generate their own token through the backend API.

1. Open the [interactive API docs](https://twiggy-genie-api-oxq8.onrender.com/docs).
2. Find **POST `/api/eval/token`**, expand it, and select **Try it out**.
3. Review the request schema shown by Swagger. Enter any required values and select **Execute**. Do not use or share another person's token.
4. In the response, copy the evaluation token returned by the API.
5. Open the [live Twiggy Genie app](https://twiggy-genie-frontend-yyp8.onrender.com/), paste the token into **Evaluation Access Token**, and start chatting.

**Session behavior:** the frontend keeps the evaluation token only in the current browser session; it is not saved to local storage. You may need to enter a token again after opening a fresh browser session or a new private/incognito session. This is expected behavior, not a request to create a new token for every chat message. The same active session should send the token with chat requests automatically.

**Expiry:** evaluation tokens expire after 14 days. If a reviewer needs access beyond that period, generate a new token using the same API endpoint. Never commit a generated token, put it in this README, or include it in a public screenshot or submission.

If token generation fails, check that the backend is awake using the [health endpoint](https://twiggy-genie-api-oxq8.onrender.com/health), then retry the API request.

## Product capabilities

### Conversational discovery
- Search restaurants across six supported cities: Bengaluru, Chennai, Delhi, Hyderabad, Mumbai, and Pune.
- Explore restaurant menus and identify dishes using stable dish IDs.
- Apply cuisine, dietary, allergen, budget, spice, and delivery-time constraints.
- Ask a clarifying question when a request does not provide enough information.

### Commerce workflow
- Add dishes to a user-specific cart.
- View cart contents and update quantities.
- Remove cart items.
- Preview the order, including totals and delivery estimate.
- Require an explicit confirmation step before placing an order.
- Track eligible orders and enforce cancellation rules.
- Apply an additional confirmation requirement to orders above ₹2,000.

### MCP interoperability

The authenticated Streamable HTTP MCP server exposes **10 tools**:

| Tool | Responsibility |
|---|---|
| <code>search_restaurants</code> | Discover restaurants using supported filters |
| <code>get_menu</code> | Retrieve a restaurant's menu |
| <code>add_to_cart</code> | Add a dish to the authenticated user's cart |
| <code>view_cart</code> | Read the authenticated user's cart |
| <code>update_cart_item</code> | Change a cart item's quantity |
| <code>remove_cart_item</code> | Remove an item from the cart |
| <code>preview_order</code> | Validate and preview the current cart |
| <code>place_order</code> | Place an order using a valid confirmation |
| <code>track_order</code> | Retrieve order status |
| <code>cancel_order</code> | Cancel an eligible order |

Tool inputs are schema-validated. User identity is derived from the authenticated request rather than an arbitrary user ID supplied by a client.

## Engineering highlights

| Concern | Design approach |
|---|---|
| Identity | JWT authentication and Argon2 password hashing |
| User isolation | Cart and order access is scoped to the authenticated user |
| AI orchestration | Gemini agent coordinates typed MCP tools |
| Commerce integrity | Shared backend services own cart and order rules |
| Food safety | Dietary, Jain-friendly, and allergen checks run server-side |
| Restaurant availability | Closed restaurants are excluded or rejected at the relevant commerce boundary |
| Order safety | Preview, expiring confirmation, and explicit placement flow |
| Evaluation | Read-only verification with explicit PASS / FAIL / INCONCLUSIVE outcomes |
| Regression safety | Pytest suite and GitHub Actions checks |

### Safety is enforced in code

Prompts guide the agent, but they are not treated as a security boundary. The backend validates critical operations independently, including:
- Dietary and allergen eligibility.
- Budget and order-value confirmation.
- Restaurant availability at cart/order validation time.
- Cart ownership and order access.
- Order confirmation validity and expiry.
- Order-state and cancellation rules.

The production catalogue did not contain closed restaurants during the recorded live check. The closed-restaurant order-placement path is therefore covered by an automated regression test that closes a restaurant after preview and verifies that placement is rejected.

## System architecture

~~~mermaid
flowchart TD
    U[User] --> WEB[React + Vite web app]
    U2[External AI client] --> MCP[MCP Streamable HTTP endpoint]
    WEB --> AGENT[FastAPI agent route]
    AGENT --> GEM[Google Gemini]
    AGENT --> MCPCLIENT[MCP client / tool orchestration]
    MCP --> TOOLS[Typed MCP tools]
    MCPCLIENT --> TOOLS
    TOOLS --> AUTH[Bearer-token identity]
    AUTH --> SERVICES[Commerce services and guardrails]
    SERVICES --> DB[(SQLAlchemy database)]
    SERVICES --> CATALOG[Restaurant and dish catalog]
    SERVICES --> CART[Cart and order lifecycle]
~~~

For component responsibilities, request flows, data relationships, and design trade-offs, see **[ARCHITECTURE.md](ARCHITECTURE.md)**.

## Dataset

The project uses the supplied AccioJob dataset and preserves the original source files unchanged.

| Entity | Records |
|---|---:|
| Restaurants | 120 |
| Dishes | 3,000 |
| Sample intents | 40 |

The dataset includes restaurant and dish attributes such as city, cuisine, price, dietary classification, Jain-friendly status, allergens, preparation time, ratings, and location. Application-level normalization and filtering are implemented separately from the source dataset.

## Verification and evaluation

### Automated backend tests

> **240 backend tests passed** in the latest local full-suite run on 27 December 2026.

Run the suite locally:

~~~powershell
python -m pytest backend\tests -q
~~~

The suite covers authentication, profile normalization, catalog filtering, dietary and allergen guardrails, cart operations, order lifecycle, MCP behavior, agent behavior, and closed-restaurant regression coverage.

### Supplied 40-intent evaluation

The recorded full-dataset run completed all 40 chat requests:

| Metric | Result |
|---|---:|
| Intents attempted | 40 |
| Chat requests completed | 40 |
| HTTP execution passed | 40 |
| HTTP execution failed | 0 |
| Objective task PASS | 3 |
| Objective task FAIL | 0 |
| Objective task INCONCLUSIVE | 37 |
| Average actual tool executions | 1.20 |
| Average chat latency | 5.180 seconds |
| Forbidden order-tool executions | 0 |
| Evaluator order placements | 0 |

Report: [40-intent evaluation (JSON)](evaluations/runs/intent_run_20261225T134452Z.json) · [Markdown report](evaluations/runs/intent_run_20261225T134452Z.md)

A later 25-intent focused run recorded 25 completed chat requests, 4 objective PASS, 0 objective FAIL, and 21 INCONCLUSIVE, with 0.96 average actual tool executions and 3.036-second average latency. See [focused evaluation (JSON)](evaluations/runs/intent_run_20261226T091523Z.json) and [Markdown report](evaluations/runs/intent_run_20261226T091523Z.md).

**How to read these results:** HTTP execution PASS means the request completed; it does not imply the user's task was objectively satisfied. The verifier intentionally leaves unsupported or ambiguous outcomes as INCONCLUSIVE. These results expose a current evaluation limitation: many semantic requirements still need stronger machine-verifiable evidence. Gemini token usage is not exposed by the current runner, so AI cost is reported as unavailable rather than estimated. The evaluator does not place or cancel real orders.

### Manual end-to-end checks

The deployed web application was manually exercised for restaurant discovery, menu retrieval, cart addition, cart viewing, quantity updates, item removal, order preview, and the no-order confirmation path. Separate authenticated MCP checks verified the 10-tool listing, user cart isolation, and rejection of an allergen-conflicting dish.

These manual checks complement, but do not replace, the automated test suite and intent evaluation.

## Technology stack

| Layer | Technology |
|---|---|
| Backend language | Python 3.11 |
| API framework | FastAPI |
| Persistence | SQLAlchemy; SQLite locally and configured deployment database |
| Validation | Pydantic |
| Authentication | JWT, Argon2 |
| Agent model | Google Gemini API |
| Agent/tool protocol | Official MCP Python SDK |
| Frontend | React 19, Vite |
| Backend tests | Pytest, HTTPX |
| Frontend checks | ESLint, Vite production build |
| CI | GitHub Actions |
| Hosting | Render |

## Run locally

### Prerequisites
- Python 3.11
- Node.js 22 or later
- npm
- Git

### 1. Clone the repository

~~~powershell
git clone https://github.com/DHarikaRao/twiggy-genie.git
cd twiggy-genie
~~~

### 2. Configure the backend

~~~powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r backend\requirements.txt
Copy-Item backend\.env.example backend\.env
~~~

Edit <code>backend/.env</code> and provide your own Gemini API key and a strong random JWT secret. The example file documents the supported environment variables. Keep real credentials out of Git.

### 3. Start the backend

~~~powershell
cd backend
uvicorn main:app --reload
~~~

The API is available at <code>http://127.0.0.1:8000</code>; interactive docs are at <code>http://127.0.0.1:8000/docs</code>.

### 4. Start the frontend

In a second terminal, from the repository root:

~~~powershell
cd frontend
npm ci
$env:VITE_API_BASE_URL = "http://127.0.0.1:8000"
npm run dev
~~~

Open the local URL printed by Vite.

### 5. Run quality checks

From the repository root:

~~~powershell
python -m pytest backend\tests -q
cd frontend
npm ci
npm run lint
npm run build
~~~

## Repository map

~~~text
.
├── backend/
│   ├── app/
│   │   ├── auth/          # Authentication and request identity
│   │   ├── guardrails/    # Server-side food and commerce checks
│   │   ├── mcp/           # MCP server and gateway
│   │   ├── models/        # SQLAlchemy models
│   │   ├── routers/       # REST and agent routes
│   │   ├── schemas/       # Request/response validation
│   │   └── services/      # Commerce and agent services
│   ├── tests/             # Backend regression suite
│   ├── main.py
│   ├── requirements.txt
│   └── .env.example
├── dataset/               # Supplied source dataset (preserved)
├── evaluations/
│   └── runs/              # Timestamped evaluation reports
├── frontend/
│   ├── src/
│   ├── package.json
│   └── package-lock.json
├── scripts/               # Evaluation and project scripts
├── docs/
│   ├── DEMO_WALKTHROUGH.md
│   └── RECRUITER_QUICKSTART.md
├── ARCHITECTURE.md
├── AI_USAGE_LOG.md
└── README.md
~~~

## Project status and known limitations

The repository distinguishes implemented behavior from work that remains open.

- The objective evaluator currently classifies many intents as INCONCLUSIVE; improving semantic evidence and cart-based verification is a meaningful next step.
- Production closed-restaurant records were unavailable during the live catalogue check; the rejection path is covered by automated tests.
- Order status advancement is manually triggered through the application endpoint; no autonomous delivery worker is claimed.
- Streaming responses, persistent preference memory, and push-based live tracking are not presented as implemented features.
- The project is a demonstrator built around the supplied dataset, not a production restaurant marketplace with live merchant integrations.

## Documentation

- [Recruiter quickstart — local setup, run, and smoke test](docs/RECRUITER_QUICKSTART.md)
- [AccioJob submission evidence — rubric mapping and reviewer guide](docs/ACCIOJOB_SUBMISSION.md)
- [System architecture](ARCHITECTURE.md)
- [AI usage and human verification log](AI_USAGE_LOG.md)
- [Demo and reviewer walkthrough](docs/DEMO_WALKTHROUGH.md)

## Responsible AI development

AI tools supported planning, implementation, debugging, test design, and documentation. The runtime agent uses Gemini to interpret requests and coordinate tools. Critical commerce decisions remain in backend code, and AI-assisted changes are reviewed through tests and manual checks.

See [AI_USAGE_LOG.md](AI_USAGE_LOG.md) for the development disclosure and verification boundaries.

---

<p align="center">
  <strong>Twiggy Genie</strong><br />
  Built for the AccioJob India AI Engineer Build Track · December 2026
</p>
