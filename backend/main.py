from fastapi import FastAPI

app = FastAPI(
    title="Twiggy Genie",
    description="AI-powered food ordering platform",
    version="1.0.0"
)

@app.get("/")
def home():
    return {
        "message": "Welcome to Twiggy Genie!",
        "status": "running"
    }

@app.get("/health")
def health():
    return {"status": "healthy"}