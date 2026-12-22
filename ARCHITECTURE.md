

\# Twiggy Genie - System Architecture



\## 1. Overview



Twiggy Genie is an AI-powered food ordering platform designed to connect natural-language AI assistants with restaurant discovery, menu browsing, cart management, and order processing.



The backend is being developed using Python, FastAPI, SQLAlchemy, and SQLite.



The architecture is modular so that the commerce backend, MCP server, and AI-powered frontend can evolve independently.



\## 2. Current Architecture



The current implementation focuses on the backend foundation, restaurant catalog, authentication, and evaluator integration.



\### Request Flow



```text

Client

&#x20; |

&#x20; v

FastAPI Application

&#x20; |

&#x20; v

API Router

&#x20; |

&#x20; v

Pydantic Validation

&#x20; |

&#x20; v

Authentication / Business Logic

&#x20; |

&#x20; v

SQLAlchemy ORM

&#x20; |

&#x20; v

SQLite Database

&#x20; |

&#x20; v

API Response

```



\## 3. Backend Components



\### Application Entry Point



File: `backend/main.py`



Responsibilities:



\- Create the FastAPI application.

\- Configure application metadata.

\- Register API routers.

\- Expose the root and health-check endpoints.



\### Restaurant Catalog



Files:



\- `backend/app/models/catalog.py`

\- `backend/app/routers/catalog.py`

\- `backend/seed\_database.py`



Responsibilities:



\- Define restaurant and dish database models.

\- Load restaurant and menu data from the supplied dataset.

\- Provide restaurant listing and filtering.

\- Provide restaurant-specific menu information.



\### Authentication



Files:



\- `backend/app/models/user.py`

\- `backend/app/auth/security.py`

\- `backend/app/auth/dependencies.py`

\- `backend/app/routers/auth.py`

\- `backend/app/schemas/auth.py`



Responsibilities:



\- Register new users.

\- Hash passwords using Argon2.

\- Authenticate users.

\- Generate and validate JWT access tokens.

\- Retrieve the currently authenticated user.

\- Provide user profile information.



\### Evaluator Integration



Files:



\- `backend/app/routers/eval.py`

\- `backend/app/schemas/eval.py`



Responsibilities:



\- Accept evaluator profile information.

\- Create a fresh evaluation user for each request.

\- Generate an authentication token.

\- Return the token using the required response format.



\### Profile Normalisation



File: `backend/app/services/profile\_normalizer.py`



Responsibilities:



\- Standardise dietary preference values.

\- Normalise allergen labels.

\- Standardise known city names.

\- Preserve unrecognised allergen labels instead of silently discarding them.



\### Automated Testing



Directory: `backend/tests/`



Responsibilities:



\- Test authentication endpoints.

\- Test evaluator token generation.

\- Test profile normalisation.

\- Use an isolated in-memory SQLite database for tests.



\## 4. Database Models



\### User



The User model stores:



\- Unique user ID

\- Name

\- Email

\- Hashed password

\- City

\- Address

\- Dietary preference

\- Allergen restrictions

\- Default food budget

\- Account status

\- Creation timestamp



\### Restaurant



The Restaurant model stores:



\- Restaurant ID

\- Name

\- City

\- Cuisine

\- Description

\- Geographic coordinates

\- Rating

\- Opening hours

\- Availability status

\- Price band



\### Dish



The Dish model stores:



\- Dish ID

\- Restaurant ID

\- Name

\- Vegetarian classification

\- Jain-friendly classification

\- Spice level

\- Allergen information

\- Price

\- Preparation time

\- Rating



\## 5. Authentication Flow



1\. A user submits signup credentials.

2\. The API validates the request.

3\. The password is hashed using Argon2.

4\. The user is saved in the database.

5\. During login, the submitted password is verified.

6\. A JWT access token is generated.

7\. Protected endpoints validate the bearer token.

8\. The authenticated user's database record is retrieved.



The evaluator endpoint follows a separate flow and creates a fresh user for every token request.



\## 6. Security Design



Current security measures:



\- Password hashing with Argon2.

\- JWT-based authentication.

\- Protected endpoints using bearer authentication.

\- Input validation using Pydantic.

\- Environment-based JWT secret configuration.

\- Git exclusion of local environment files.



Planned security measures:



\- User-specific cart and order isolation.

\- Server-side dietary and allergen validation.

\- Confirmation-based order placement.

\- Expiring, user-bound order confirmation IDs.

\- Protection against duplicate order placement.

\- Validation of untrusted restaurant and menu content.



\## 7. Planned Architecture



The following components are part of the project roadmap and are not yet implemented.



\### Commerce Layer



\- Shopping cart management.

\- Order creation and lifecycle management.

\- Order tracking and cancellation.

\- Delivery-time estimation.



\### MCP Integration



\- Official MCP Python SDK.

\- Streamable HTTP transport.

\- MCP endpoint at `/mcp`.

\- Bearer-token authentication.

\- Typed tool input and output schemas.

\- User-specific MCP operations.



\### AI Ordering Interface



\- Natural-language restaurant discovery.

\- Menu recommendations.

\- Multi-turn ordering conversations.

\- Visible MCP tool execution.

\- Live cart updates.

\- Explicit order confirmation.



\### Guardrails



\- Dietary restriction enforcement.

\- Allergen filtering.

\- Budget confirmation.

\- Restaurant availability checks.

\- Protection against prompt injection through restaurant data.



\## 8. Testing Strategy



The backend uses Pytest and FastAPI TestClient.



Tests run against an isolated in-memory SQLite database so that automated tests do not depend on the local development database.



Run tests from the backend directory:



```powershell

python -m pytest -v

```



\## 9. Future Architecture Goal



The target architecture separates the system into three major components:



1\. Twiggy Commerce API - restaurant discovery, menus, carts, and orders.

2\. Twiggy MCP Server - authenticated tools exposed through the Model Context Protocol.

3\. Genie Web App - conversational ordering interface with streaming responses and live cart updates.



This separation allows external AI assistants and the web application to use the same commerce capabilities through a consistent interface.
