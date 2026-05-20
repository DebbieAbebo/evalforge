from fastapi import APIRouter

from app.api.v1.endpoints import datasets, eval_runs, health

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(datasets.router)
api_router.include_router(eval_runs.router)
