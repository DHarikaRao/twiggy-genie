
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.database import Base, engine, SessionLocal
from app.models import User, Restaurant, Dish
from app.routers import catalog, auth, eval
from seed_database import seed_database


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create database tables when the application starts.
    Base.metadata.create_all(bind=engine)

    # Skip automatic dataset seeding during automated tests.
    if os.getenv("PYTEST_CURRENT_TEST") is None:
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

    yield


app = FastAPI(
    title="Twiggy Genie",
    description="AI-powered food ordering platform",
    version="1.0.0",
    lifespan=lifespan
)

app.include_router(catalog.router)
app.include_router(auth.router)
app.include_router(eval.router)


@app.get("/")
def home():
    return {
        "message": "Welcome to Twiggy Genie!",
        "status": "running"
    }


@app.get("/health")
def health():
    return {"status": "healthy"}
