
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Shared database
from backend.app.database.connection import Base, engine

# Import all database models before create_all()
from backend.app.database.models import (
    Dataset,
    DatasetVersion,
    ProvenanceEvent,
)
from backend.app.modules.member4_model_impact.models import ModelImpactReport

# Member 1 - Dataset
from backend.app.modules.member1_dataset.router import (
    router as dataset_router,
)

# Member 2 - Provenance
from backend.app.modules.member2_provenance.router import (
    router as provenance_router,
)

# Member 3 - Detection
from backend.app.modules.member3_detection.api import (
    router as detection_router,
)

# Member 4 - Model Impact
from backend.app.modules.member4_model_impact.routers.model_impact_routes import (
    router as model_impact_router,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="TrustTrace AI",
    description=(
        "A provenance-aware framework for detecting and "
        "assessing silent data manipulation in ML training pipelines."
    ),
    version="1.0.0",
    lifespan=lifespan,
)
# Allow the local frontend to communicate with the backend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5500",
        "http://localhost:5500",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
# Register all module routers
app.include_router(dataset_router)
app.include_router(provenance_router)
app.include_router(detection_router)
app.include_router(model_impact_router)


@app.get("/")
def root():
    return {"message": "Welcome to TrustTrace AI API"}


@app.get("/health")
def health():
    return {"status": "healthy"}
