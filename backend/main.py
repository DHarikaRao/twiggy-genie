from fastapi import FastAPI
from app.routers import catalog, auth

app = FastAPI(
    title="Twiggy Genie",
    description="AI-powered food ordering platform",
    version="1.0.0"
)

app.include_router(catalog.router)
app.include_router(auth.router)


@app.get("/")
def home():
    return {
        "message": "Welcome to Twiggy Genie!",
        "status": "running"
    }


@app.get("/health")
def health():
    return {"status": "healthy"}
