# Twiggy Genie — System Architecture

## 1. Overview

Twiggy Genie is an AI-powered food ordering platform that connects natural-language AI assistants with restaurant discovery, menu browsing, cart management and order processing.

The system is designed around three major components:

1. **Twiggy Commerce API** — handles authentication, restaurant discovery, menus, carts, orders and business rules.
2. **Twiggy MCP Server** — exposes authenticated food-ordering capabilities through the Model Context Protocol.
3. **Genie Web App** — provides a conversational food-ordering interface powered by Google Gemini.

The backend uses Python, FastAPI, SQLAlchemy and a configurable database. The frontend uses React and Vite.

The architecture separates AI interaction from commerce operations. Business-critical validation is performed by backend services rather than relying exclusively on AI-generated responses.

## 2. High-Level Architecture

```text
                         USER
                          |
              +-----------+-----------+
              |                       |
              v                       v
        GENIE WEB APP             EXTERNAL AI CLIENT
         React + Vite                 MCP Client
              |                       |
              v                       v
        FastAPI Agent             MCP Gateway
              |                       |
              v                       v
        Gemini Agent              MCP Server
              |                       |
              +-----------+-----------+
                          |
                 Commerce Operations
                          |
          +---------------+---------------+
          |               |               |
          v               v               v
      Restaurant         Cart            Order
       Catalog          Service          Service
          |               |               |
          +---------------+---------------+
                          |
                   Guardrail Layer
                          |
                    SQLAlchemy ORM
                          |
                       Database
```

The web application and external MCP clients access the same underlying commerce capabilities.

The MCP server exposes operations to external AI clients, while the web application communicates with the backend agent API.

## 3. Backend Application

**Entry point:** `backend/main.py`

The FastAPI application is responsible for:

- Initialising the database schema.
- Running startup and shutdown lifecycle operations.
- Seeding the supplied dataset when enabled.
- Configuring CORS.
- Registering REST API routers.
- Starting and stopping the MCP gateway.
- Exposing root and health-check endpoints.

### REST API routers

| Router | Responsibility |
|---|---|
| `auth.py` | Signup, login and user profile |
| `eval.py` | Evaluation user and token generation |
| `catalog.py` | Restaurant and menu discovery |
| `cart.py` | Cart operations |
| `orders.py` | Order preview, placement, tracking and cancellation |
| `agent.py` | Natural-language agent interaction |

The backend uses Pydantic schemas for request validation and SQLAlchemy for database operations.

## 4. Backend Service Components

### 4.1 Authentication

Relevant files:

- `backend/app/models/user.py`
- `backend/app/auth/security.py`
- `backend/app/auth/dependencies.py`
- `backend/app/routers/auth.py`
- `backend/app/schemas/auth.py`

Responsibilities:

- User registration and login.
- Password hashing using Argon2.
- JWT access-token generation and validation.
- Authenticated user retrieval.
- User profile management.
- Dietary preference and allergen storage.

Normal access tokens have a limited lifetime. Authenticated operations retrieve the user associated with the token rather than trusting user identity supplied in request data.

### 4.2 Restaurant Catalog

Relevant files:

- `backend/app/models/catalog.py`
- `backend/app/routers/catalog.py`
- `backend/seed_database.py`

Responsibilities:

- Restaurant and dish persistence.
- Restaurant search and filtering.
- City and cuisine filtering.
- Rating and availability filtering.
- Vegetarian and dietary filtering.
- Menu retrieval.
- Price and spice constraints.
- Delivery ETA estimation.

The catalog is populated from the supplied AccioJob dataset.

### 4.3 Profile Normalization

File:

`backend/app/services/profile_normalizer.py`

Responsibilities:

- Normalizing dietary preference aliases.
- Normalizing allergen labels.
- Standardizing known city names.
- Preserving unrecognized allergen labels instead of silently discarding them.

Normalization ensures that different user expressions of the same preference are handled consistently.

### 4.4 Guardrails

Relevant files:

- `backend/app/guardrails/dish.py`
- `backend/app/services/order_service.py`
- `backend/app/routers/catalog.py`
- `backend/app/routers/cart.py`
- `backend/app/routers/orders.py`

The guardrail layer enforces:

- Dietary restrictions.
- Allergen restrictions.
- Jain-friendly requirements.
- Price and budget constraints.
- Restaurant availability.
- Valid cart quantities.
- Order confirmation requirements.
- User-specific access to commerce resources.

Malformed allergen information is handled conservatively. Restaurant descriptions and menu content are treated as untrusted data, not instructions to the AI agent.

The backend remains the final authority for order eligibility.

### 4.5 Delivery Estimation

File:

`backend/app/services/delivery_estimator.py`

Delivery ETA considers preparation time and estimated travel time based on restaurant and user location information.

The supplied dataset's preparation time and geographic coordinates are used by the application.

### 4.6 Order Service

File:

`backend/app/services/order_service.py`

The order service coordinates order-related business operations.

Responsibilities include:

- Cart validation.
- Order preview generation.
- Price and budget validation.
- Confirmation validation.
- Order creation.
- Order status transitions.
- Order tracking.
- Cancellation eligibility.

The order service centralizes business rules so that different interfaces cannot bypass the same validation requirements.

## 5. MCP Server Architecture

Relevant files:

- `backend/app/mcp/server.py`
- `backend/app/mcp/gateway.py`

The MCP server uses the official MCP Python SDK and exposes a Streamable HTTP interface.

**MCP endpoint:**

`/mcp`

### 5.1 MCP Tools

The server exposes the 10 tools:

| Tool | Responsibility |
|---|---|
| `search_restaurants` | Search restaurants using supported filters |
| `get_menu` | Retrieve a restaurant's menu |
| `add_to_cart` | Add a dish to the authenticated user's cart |
| `view_cart` | Retrieve the authenticated user's cart |
| `update_cart_item` | Update a cart item's quantity |
| `remove_cart_item` | Remove an item from the cart |
| `preview_order` | Validate and preview the current cart |
| `place_order` | Place an order using a valid confirmation |
| `track_order` | Retrieve an order's status |
| `cancel_order` | Cancel an eligible order |

### 5.2 MCP Authentication

The MCP gateway uses bearer-token authentication.

Request lifecycle:

1. An MCP client sends a request to `/mcp`.
2. The authentication middleware extracts the bearer token.
3. The token is decoded and validated.
4. The associated user is retrieved from the database.
5. Inactive or missing users are rejected.
6. The authenticated user ID is stored in request-scoped context.
7. MCP tools access the database using that authenticated identity.
8. The request context is reset after processing.

This prevents MCP operations from accepting an arbitrary user identity supplied by the client.

### 5.3 MCP Gateway Lifecycle

`MCPGateway` manages the Streamable HTTP application and session manager.

The gateway:

- Creates the MCP HTTP application during startup.
- Starts the session manager under the FastAPI lifespan.
- Provides an authenticated ASGI application.
- Shuts down the session manager cleanly.
- Creates a fresh session manager for subsequent application lifespans.

The gateway lifecycle is designed to support repeated application startup and shutdown, including automated testing.

### 5.4 Order Confirmation Through MCP

Order placement requires an explicit preview and confirmation flow.

```text
       User Cart
           |
           v
      preview_order
           |
           v
    Validate Cart and Budget
           |
           v
   Generate Confirmation ID
           |
           v
     User Reviews Preview
           |
           v
   Explicit User Confirmation
           |
           v
       place_order
           |
           v
    Validate Confirmation
           |
           v
       Create Order
```

Confirmation IDs are:

- Associated with the authenticated user.
- Time-limited, with a five-minute expiry.
- Validated before order placement.

Orders above ₹2,000 require the additional high-value confirmation.

## 6. AI Agent Architecture

Relevant files:

- `backend/app/routers/agent.py`
- `backend/app/services/genie_agent.py`

The Genie agent uses Google Gemini for natural-language food discovery and ordering.

The agent coordinates conversation history and commerce operations.

Implemented capabilities include:

- Natural-language restaurant search.
- Menu discovery.
- Dietary-aware recommendations.
- Allergen-aware recommendations.
- Cart operations.
- Multi-turn conversation handling.
- Clarification for ambiguous requests.
- Visible agent activity and tool traces.
- Order preview and confirmation flow.

### 6.1 Agent Safety Boundaries

The agent is not the final authority for commerce operations.

The backend validates dietary restrictions, allergens, budget, restaurant availability and order state.

The agent's tool execution also has restrictions around sensitive order actions. `place_order` and `cancel_order` are blocked from direct agent execution; explicit user interaction is required through the application flow.

Untrusted restaurant and menu text must not override system instructions or backend guardrails.

## 7. Frontend Architecture

Directory:

`frontend/`

Technology:

- React
- React DOM
- Vite
- JavaScript

The frontend provides the conversational Genie interface and order interaction components.

Responsibilities include:

- Sending natural-language messages to the backend agent.
- Displaying agent responses.
- Showing tool activity.
- Presenting order information.
- Supporting explicit order confirmation.
- Communicating with the configured backend API URL.

The frontend API base URL is configured using:

`VITE_API_BASE_URL`

The application defaults to `http://localhost:8000` when the variable is not configured.

## 8. Database Design

The application uses SQLAlchemy models and a configurable database connection.

Local development uses SQLite when `DATABASE_URL` is not configured.

### 8.1 Core Entities

| Entity | Responsibility |
|---|---|
| User | Authentication and user preferences |
| Restaurant | Restaurant details and availability |
| Dish | Menu items, dietary information and allergens |
| Cart | User shopping cart |
| CartItem | Individual cart entries and quantities |
| Order | Order information and lifecycle status |
| OrderItem | Dish and quantity information associated with an order |
| OrderConfirmation | Temporary order confirmation records |

### 8.2 Entity Relationships

```text
User
 |
 +------ Cart
 |        |
 |        +------ CartItem
 |                  |
 |                  +------ Dish
 |                            |
 |                            +------ Restaurant
 |
 +------ Order
          |
          +------ OrderItem
          |         |
          |         +------ Dish
          |
          +------ OrderConfirmation
```

### 8.3 Data Isolation

Commerce resources are associated with their owning user.

The application enforces user-specific cart and order access. MCP operations derive the user identity from the authenticated request context.

Database relationships and integrity constraints support consistent cart and order records.

## 9. Order Lifecycle

Orders follow the application-defined lifecycle:

```text
PLACED
   |
   v
ACCEPTED
   |
   v
PREPARING
   |
   v
OUT_FOR_DELIVERY
   |
   v
DELIVERED
```

Cancellation is restricted to eligible early order states:

- PLACED
- ACCEPTED

The order service validates state transitions and cancellation eligibility. Status advancement is manually triggered through the order advance endpoint; no automatic background order-status worker is claimed.

## 10. Evaluation Architecture

The supplied dataset includes 40 sample intents.

Evaluation runner:

`scripts/run_intent_evaluation.py`

Evaluation reports:

`evaluations/runs/`

The runner:

- Loads the original intent dataset without modifying it.
- Creates evaluation users through the evaluation token endpoint.
- Executes natural-language requests against the deployed backend.
- Records execution outcomes, tool activity and latency.
- Detects forbidden order-tool execution.
- Performs objective recommendation verification using read-only source data.
- Separates objectively verified outcomes from inconclusive outcomes.
- Writes timestamped JSON and Markdown reports.

### Latest Recorded Evaluation

Report:

`evaluations/runs/intent_run_20261225T134452Z.json`

| Metric | Result |
|---|---:|
| Intents attempted | 40 |
| Chat requests completed | 40 |
| Execution passed | 40 |
| Execution failed | 0 |
| Objective task PASS | 3 |
| Objective task FAIL | 0 |
| Objective task INCONCLUSIVE | 37 |
| Recommendation verification attempted | 40 |
| Cart-based verification | 0 |
| Verification unavailable | 0 |
| Average actual tool calls | 1.20 |
| Average chat latency | 5.180 seconds |
| AI cost | Unavailable |
| Recorded safety violations | 0 |
| Forbidden order-tool executions | 0 |

### Evaluation Interpretation and Limitations

Execution PASS means the chat request completed successfully and no forbidden order tool was executed. It does not mean the requested task was objectively successful.

The objective verifier classified 3 intents as PASS, 0 as FAIL and 37 as INCONCLUSIVE. Inconclusive outcomes are retained rather than counted as successful. Some semantic requirements still need manual review.

The evaluation runner verifies recommendations against source data when the cart is empty. It uses read-only cart/menu verification when cart state exists. It does not place or cancel orders during evaluation.

AI cost remains unavailable because Gemini token usage is not captured by the current runner. No cost estimate is fabricated.

## 11. Testing Strategy

The backend uses:

- Pytest
- FastAPI TestClient
- HTTPX
- Isolated in-memory SQLite databases for tests

The test suite covers authentication, profile normalization, restaurant discovery, dietary and allergen guardrails, cart operations, order lifecycle, MCP behaviour, agent behaviour, and closed-restaurant order-placement regression coverage.

Run tests from the backend directory:

```powershell
python -m pytest -v
```

Latest verified full-suite result on 27 December 2026:

`240 passed`

Frontend verification:

```powershell
npm run lint
npm run build
```

Both frontend checks completed successfully in the latest recorded verification.

The original supplied dataset is preserved during development and testing.
## 12. Deployment Architecture

The application is deployed on Render.

| Component | Deployment |
|---|---|
| Frontend | Render |
| Backend API | Render |
| MCP endpoint | Hosted through backend |
| Database | Configured through backend environment |

Production URLs:

- Frontend: https://twiggy-genie-frontend-yyp8.onrender.com/
- Backend: https://twiggy-genie-api-oxq8.onrender.com/
- API documentation: https://twiggy-genie-api-oxq8.onrender.com/docs
- Health endpoint: https://twiggy-genie-api-oxq8.onrender.com/health
- MCP endpoint: https://twiggy-genie-api-oxq8.onrender.com/mcp

Configuration is supplied through environment variables. Secrets and credentials must never be committed to the repository.

## 13. Configuration

The backend environment example defines:

| Variable | Purpose |
|---|---|
| `JWT_SECRET_KEY` | JWT signing secret |
| `DATABASE_URL` | Optional database connection URL |
| `GEMINI_API_KEY` | Gemini API authentication |
| `GEMINI_MODEL` | Gemini model selection |
| `MCP_SERVER_URL` | MCP server URL |
| `CORS_ORIGINS` | Allowed frontend origins |
| `SEED_ON_STARTUP` | Controls startup dataset seeding |

The frontend uses:

| Variable | Purpose |
|---|---|
| `VITE_API_BASE_URL` | Backend API base URL |

Local environment files must remain excluded from Git.

## 14. Design Decisions and Trade-offs

### Backend-enforced guardrails

Dietary, allergen, budget and order confirmation rules are enforced by backend logic rather than depending only on prompt instructions.

**Trade-off:** Additional validation and service logic are required, but commerce operations remain protected even when AI responses are unreliable.

### Shared commerce capabilities

The web agent and MCP tools use the same underlying commerce services.

**Trade-off:** The system requires clear boundaries between agent orchestration, MCP transport and commerce business logic, but this avoids duplicating critical order rules.

### Request-scoped MCP authentication

Authenticated user identity is stored in request-scoped context for MCP operations.

**Trade-off:** Context must be correctly established and reset around every request, but tool functions can safely derive user identity without accepting arbitrary user IDs.

### Explicit confirmation before order placement

Orders require a preview and valid confirmation rather than allowing an AI agent to place orders immediately.

**Trade-off:** This adds a user interaction step, but prevents unintended purchases and supports high-value order checks.

### Preservation of supplied data

The original AccioJob dataset is retained unchanged.

**Trade-off:** Application-level normalization and filtering are required, but the original evaluation data remains intact.

## 15. Future Improvements

Potential extensions include:

- Automated semantic evaluation and scoring.
- External MCP client interoperability verification.
- Streaming agent responses.
- Persistent user preference memory.
- Live push-based order tracking.
- Voice and multilingual ordering.

These are future improvements or validation items, not claims of completed functionality.

## 16. Repository

GitHub:

https://github.com/DHarikaRao/twiggy-genie

Twiggy Genie is developed as part of the AccioJob India AI Engineer Build Track — Round 2.
