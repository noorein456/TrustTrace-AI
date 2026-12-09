"""FastAPI application exposing dataset detection."""
from __future__ import annotations
from pathlib import Path
from typing import Optional
import re
import pandas as pd
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from .detector import DetectionConfig, detect_records
from .simulations import simulate_attack

app = FastAPI(title="TrustTrace AI — Suspicious Data Detection", version="1.0.0",
              description="Member 3 module: anomaly and label-consistency scoring.")
DATA_DIR = Path(__file__).resolve().parent.parent / "data"

class DetectRequest(BaseModel):
    threshold: float = Field(default=0.60, ge=0, le=1)
    contamination: float = Field(default=0.08, gt=0, le=0.5)
    neighbors: int = Field(default=5, ge=1)
    weight_anomaly: float = Field(default=0.50, ge=0, le=1)
    weight_label: float = Field(default=0.35, ge=0, le=1)
    weight_missing: float = Field(default=0.15, ge=0, le=1)
    attack_simulation: Optional[str] = Field(default=None, description="Optional simulation on an in-memory copy")
    attack_fraction: float = Field(default=0.1, gt=0, le=1)

@app.get("/health")
def health():
    return {"status": "ok", "module": "trusttrace-member3"}

@app.post("/api/datasets/{dataset_id}/detect")
def detect_dataset(dataset_id: str, request: Optional[DetectRequest] = None):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", dataset_id):
        raise HTTPException(status_code=400, detail="dataset_id may contain only letters, numbers, underscore, and hyphen")
    path = DATA_DIR / f"{dataset_id}.csv"
    if not path.is_file():
        raise HTTPException(status_code=404, detail=f"dataset '{dataset_id}' was not found")
    req = request or DetectRequest()
    try:
        data = pd.read_csv(path)
        # If requested, simulate on an isolated copy. The source CSV is read-only.
        if req.attack_simulation:
            data = simulate_attack(data, req.attack_simulation, fraction=req.attack_fraction)
        cfg = DetectionConfig(contamination=req.contamination, neighbors=req.neighbors, threshold=req.threshold,
                              weight_anomaly=req.weight_anomaly, weight_label=req.weight_label,
                              weight_missing=req.weight_missing)
        records = detect_records(data, config=cfg)
        return {
            "dataset_id": dataset_id,
            "record_count": len(records),
            "review_required_count": sum(r["review_status"] == "review_required" for r in records),
            "scoring": {"formula": f"{cfg.weight_anomaly}*anomaly + {cfg.weight_label}*label_inconsistency + {cfg.weight_missing}*missingness",
                        "weights": {"isolation_forest_anomaly": cfg.weight_anomaly,
                                    "knn_label_inconsistency": cfg.weight_label, "missingness": cfg.weight_missing},
                        "threshold": req.threshold},
            "simulation": req.attack_simulation,
            "records": records,
        }
    except (ValueError, pd.errors.ParserError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"detection failed: {exc}") from exc
