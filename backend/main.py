
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.database import Base, engine, SessionLocal
from app.models import User, Restaurant, Dish
from app.routers import catalog, auth, eval, cart, orders
from app.mcp.server import mcp
from app.mcp.gateway import MCPGateway
from seed_database import seed_database


mcp_gateway = MCPGateway(mcp)


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)

    if os.getenv("SEED_ON_STARTUP", "1") == "1":
        db = SessionLocal()
        try:
            result = seed_database(db)
            print(
                "Twiggy Genie database ready: "
                f"{result['restaurants']} restaurants, "
                f"{result['dishes']} dishes."
            )
        finally:
            db.close()

    await mcp_gateway.startup()

    try:
        yield
    finally:
        await mcp_gateway.shutdown()


app = FastAPI(
    title="Twiggy Genie",
    description="AI-powered food ordering platform with MCP support",
    version="1.0.0",
    lifespan=lifespan,
)


# Existing REST API routes
app.include_router(catalog.router)
app.include_router(auth.router)
app.include_router(eval.router)
app.include_router(cart.router)
app.include_router(orders.router)


@app.get("/")
def home():
    return {
        "message": "Welcome to Twiggy Genie!",
        "status": "running",
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "service": "Twiggy Genie",
    }


# Mount MCP last so existing REST endpoints remain accessible.
app.mount("/", mcp_gateway)
