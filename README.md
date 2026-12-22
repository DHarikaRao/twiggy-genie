
# Twiggy Genie

**Order food from any AI assistant, over MCP.**

Twiggy Genie is an AI-powered food ordering platform that enables users to discover restaurants, explore menus, manage carts, and place orders through natural-language AI assistants.

## Project Information

- Program: AccioJob India - AI Engineer Build Track
- Status: In Development
- Development Period: December 2026
- Repository: https://github.com/DHarikaRao/twiggy-genie

## Project Goals

- Discover restaurants and explore their menus.
- Support user-specific dietary preferences and restrictions.
- Manage shopping carts and food orders.
- Connect AI assistants through the Model Context Protocol (MCP).
- Require explicit user confirmation before placing orders.
- Enforce server-side dietary and allergen safety checks.
- Provide order tracking through an AI-powered interface.

## Technology Stack

| Component | Technology |
|---|---|
| Programming Language | Python 3.11 |
| Backend Framework | FastAPI |
| Database | SQLite |
| ORM | SQLAlchemy |
| Authentication | JWT |
| Password Hashing | Argon2 |
| Data Validation | Pydantic |
| Automated Testing | Pytest |
| HTTP Testing | HTTPX |
| MCP Integration | Planned |
| Frontend | Planned |

## Implemented Features

### Backend Foundation

- [x] Project structure and dataset integration
- [x] Restaurant listing API
- [x] Restaurant menu API
- [x] SQLite database integration
- [x] SQLAlchemy models

### Authentication and User Profiles

- [x] User signup
- [x] User login
- [x] Secure password hashing using Argon2
- [x] JWT-based authentication
- [x] Authenticated user profile endpoint
- [x] Dietary preference support
- [x] Allergen preference support
- [x] Profile data normalisation

### Evaluator Integration

- [x] Evaluator token endpoint
- [x] Fresh user creation for every evaluator token request
- [x] JWT token generation for evaluator users
- [x] Evaluator token authentication

### Testing and Development

- [x] Automated authentication tests
- [x] Evaluator endpoint tests
- [x] Profile normalisation tests
- [x] Backend CI workflow
- [x] Environment variable example file

### Upcoming Features

- [ ] Cart management
- [ ] Order management and lifecycle
- [ ] Order tracking and cancellation
- [ ] Server-side safety guardrails
- [ ] MCP server integration
- [ ] Authenticated MCP tools
- [ ] AI-powered ordering interface
- [ ] Evaluation framework
- [ ] Deployment

## Local Setup

### 1. Clone the Repository

```bash
git clone https://github.com/DHarikaRao/twiggy-genie.git
cd twiggy-genie
```

### 2. Create a Virtual Environment

```powershell
python -m venv backend/venv
```

### 3. Activate the Virtual Environment

For Windows PowerShell:

```powershell
.\backend\venv\Scripts\Activate.ps1
```

### 4. Install Dependencies

```powershell
cd backend
pip install -r requirements.txt
```

### 5. Configure Environment Variables

Create a `.env` file inside the `backend` directory.

Use `.env.example` as a reference and configure:

```env
JWT_SECRET_KEY=your-secure-secret-key
```

Use a strong, randomly generated secret in your local environment.

Never commit your actual `.env` file or expose secret keys.

### 6. Start the Backend Server

From the `backend` directory:

```powershell
uvicorn main:app --reload
```

The backend will run at:

http://127.0.0.1:8000

### API Documentation

- Swagger UI: http://127.0.0.1:8000/docs
- OpenAPI Schema: http://127.0.0.1:8000/openapi.json
- Health Check: http://127.0.0.1:8000/health

## Running Automated Tests

From the `backend` directory:

```powershell
python -m pytest -v
```

The current automated test suite covers:

- User registration and duplicate email validation
- User login and authentication
- Authenticated profile retrieval
- Evaluator token generation
- Fresh evaluator user creation
- Evaluator token authentication
- Dietary preference normalisation
- Allergen normalisation
- City normalisation

## Project Structure

```text
twiggy-genie/
|
|-- backend/
|   |-- app/
|   |   |-- auth/
|   |   |-- guardrails/
|   |   |-- mcp/
|   |   |-- models/
|   |   |-- routers/
|   |   |-- schemas/
|   |   |-- services/
|   |
|   |-- tests/
|   |-- main.py
|   |-- requirements.txt
|   |-- seed_database.py
|
|-- dataset/
|-- evaluations/
|-- scripts/
|-- frontend/
|
|-- .github/
|   |-- workflows/
|
|-- README.md
|-- ARCHITECTURE.md
|-- .gitignore
```

## Development Roadmap

1. Backend foundation, dataset integration, and authentication.
2. Commerce APIs, shopping carts, and order lifecycle.
3. MCP server and authenticated tools.
4. AI ordering interface and server-side safety guardrails.
5. Evaluation, documentation, and deployment.

## Engineering Principles

- Secure authentication and user-specific data isolation.
- Strict validation of user inputs.
- Server-side enforcement of dietary and allergen restrictions.
- Explicit confirmation before order placement.
- Modular and maintainable backend architecture.
- Automated testing and continuous integration.
- Clear documentation and meaningful Git commits.

## License

Developed as part of the AccioJob India AI Engineer Build Track.
