from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.auth.dependencies import get_current_user
from app.models.user import User

from app.auth.service import (UserAlreadyExistsError,authenticate_user,register_user)
from app.core.database import get_db
from app.core.security import create_access_token
from app.schemas.auth import (AuthTokenResponse,CurrentUserResponse,UserLogin,UserRegister)


router = APIRouter(prefix="/auth",tags=["Authentication"])


@router.post("/register",response_model=CurrentUserResponse,status_code=status.HTTP_201_CREATED)

def register_endpoint(payload: UserRegister,db: Session = Depends(get_db)):
    try:
        return register_user(db=db, data=payload)
    except UserAlreadyExistsError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,detail=str(exc))


@router.post("/login",response_model=AuthTokenResponse)

def login_endpoint(payload: UserLogin,db: Session = Depends(get_db)):

    user = authenticate_user(
        db=db,
        email=str(payload.email),
        password=payload.password)

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"})

    return {
        "access_token": create_access_token(str(user.id)),
        "token_type": "bearer"}

@router.get("/me",response_model=CurrentUserResponse)
def get_current_user_endpoint(
    current_user: User = Depends(get_current_user)):
    return current_user