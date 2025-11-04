from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token
from app.db.base import get_async_session
from app.db import crud
from app.schemas.auth import LoginRequest, Token, UserCreate, UserOut

router = APIRouter(tags=["auth"])


@router.post("/auth", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def register_user(payload: UserCreate, session: AsyncSession = Depends(get_async_session)):
    existing = await crud.get_user_by_login(session, payload.login)
    if existing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Login already exists")
    try:
        user = await crud.create_user(
            session, login=payload.login, password=payload.password, email=payload.email
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return UserOut.model_validate(user.__dict__)


@router.post("/login", response_model=Token)
async def login(payload: LoginRequest, session: AsyncSession = Depends(get_async_session)):
    user = await crud.authenticate_user(session, login=payload.login, password=payload.password)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    token, expires_in = create_access_token(subject=user.id, extra={"login": user.login})
    return Token(access_token=token, expires_in=expires_in)
