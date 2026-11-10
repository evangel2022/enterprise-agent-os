from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.routes import agents, execution, health, me, operations, runs
from app.core.security import require_authenticated_principal

api_router = APIRouter()

# Health is deliberately public and keeps its existing contract.
public_router = APIRouter()
public_router.include_router(health.router)

# Every business route is default-deny. New business routers belong here.
protected_router = APIRouter(dependencies=[Depends(require_authenticated_principal)])
protected_router.include_router(me.router)
protected_router.include_router(agents.router)
protected_router.include_router(execution.router)
protected_router.include_router(runs.router)
protected_router.include_router(operations.router)

api_router.include_router(public_router)
api_router.include_router(protected_router)
