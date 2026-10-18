
import os
from dotenv import load_dotenv
from fastapi.middleware.cors import CORSMiddleware
from fastapi import Depends, FastAPI, HTTPException, status
from app.api.interview import router as interview_router
from app.api.auth import  router as auth_router
from app.api.admin import router as admin_router
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.core.database import get_db

load_dotenv()
allowed_origins = [origin.strip()
                   for origin in os.getenv("CORS_ORIGINS", "http://localhost:3000,http://localhost:5173").split(",")
                   if origin.strip()]

app = FastAPI(
    title = "AURA API",
    description = "Developed By Shailove Singh",
    version = "1.0.0",
)
app.include_router(interview_router, prefix="/api/v1")
app.include_router(auth_router, prefix="/api/v1")
app.include_router(admin_router, prefix="/api/v1")
app.add_middleware(CORSMiddleware,
                   allow_origins=allowed_origins,
                   allow_credentials=True,
                   allow_methods=["GET","POST","PATCH","OPTIONS"],
                   allow_headers=["Authorization","Content-Type"])


@app.get("/")
async def root():
    return{
        "message": "Welcome to AURA API",
        "status" : "running",
    }

@app.get("/health")
def health_check(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is unavailable",
        )

    return {
        "status": "healthy",
        "service": "aura-backend",
        "database": "connected",
    }