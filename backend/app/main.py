
from fastapi import FastAPI

from backend.app.modules.member4_model_impact.routers.model_impact_routes import (
    router as model_impact_router,
)

app = FastAPI(
    title="TrustTrace AI",
    description=(
        "A provenance-aware framework for detecting and "
        "assessing silent data manipulation in ML pipelines."
    ),
    version="1.0.0",
)

app.include_router(model_impact_router, tags=["Model Impact"])


@app.get("/")
def root():
    return {
        "message": "TrustTrace AI API is running",
        "status": "healthy",
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}
