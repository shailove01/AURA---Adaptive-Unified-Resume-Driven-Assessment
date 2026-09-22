from fastapi import FastAPI
from app.api.interview import router as interview_router


app = FastAPI(
    title = "AURA API",
    description = "AI-Powered Adaptive Interview & Student Practice Platform",
    version = "1.0.0",
)
app.include_router(interview_router, prefix="/api/v1")


@app.get("/")
async def root():
    return{
        "message": "Welcome to AURA API",
        "status" : "running",
    }

@app.get("/health")
async def health_check():
    return{
        "status" : "healthy",
        "service" : "aura-backend",
    }