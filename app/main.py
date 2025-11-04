from __future__ import annotations

from fastapi import FastAPI, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text

from app.core.config import get_settings
from app.db.base import get_async_session
from app.api import auth as auth_router 
from app.api import projects as projects_router
from app.api import documents as documents_router

settings = get_settings()
app = FastAPI(title="PM Dashboard API", version="0.1.0")

app.include_router(auth_router.router)  
app.include_router(projects_router.router)
app.include_router(documents_router.router)

@app.get("/health")
def health():
    return {"status": "ok", "env": settings.app_env}

@app.get("/db-ping")
async def db_ping(session: AsyncSession = Depends(get_async_session)):
    result = await session.execute(text("SELECT 1"))
    return {"db": result.scalar() == 1}
