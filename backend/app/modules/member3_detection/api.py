
"""Member 3 detection router integrated with the central API."""

from pathlib import Path
import json
import re

import pandas as pd
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.app.modules.member1_dataset.service import (
    ORIGINAL_DIR,
    PROCESSED_DIR,
)
from .detector import DetectionConfig, detect_records
from .simulations import simulate_attack


router = APIRouter(
    prefix="/api/datasets",
    tags=["Member 3 - Detection"],
)


class DetectRequest(BaseModel):
    threshold: float = Field(default=0.60, ge=0, le=1)
    contamination: float = Field(default=0.08, gt=0, le=0.5)
    neighbors: int = Field(default=5, ge=1)
    weight_anomaly: float = Field(default=0.50, ge=0, le=1)
    weight_label: float = Field(default=0.35, ge=0, le=1)
    weight_missing: float = Field(default=0.15, ge=0, le=1)
    attack_simulation: str | None = None
    attack_fraction: float = Field(default=0.1, gt=0, le=1)


@router.post("/{dataset_id}/detect")
def detect_dataset(
    dataset_id: str,
    request: DetectRequest | None = None,
):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", dataset_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid dataset ID",
        )

    meta_path = ORIGINAL_DIR / f"{dataset_id}.meta.json"
    processed_path = PROCESSED_DIR / f"{dataset_id}_processed.csv"

    if not meta_path.exists():
        raise HTTPException(status_code=404, detail="Dataset not found")

    if not processed_path.exists():
        raise HTTPException(
            status_code=409,
            detail="Preprocess the dataset before running detection",
        )

    req = request or DetectRequest()

    try:
        metadata = json.loads(meta_path.read_text())
        data = pd.read_csv(processed_path)

        if req.attack_simulation:
            data = simulate_attack(
                 data,
                 req.attack_simulation,
                 fraction=req.attack_fraction,
                 label_column=metadata["target_column"],
             )

        config = DetectionConfig(
            contamination=req.contamination,
            neighbors=req.neighbors,
            threshold=req.threshold,
            weight_anomaly=req.weight_anomaly,
            weight_label=req.weight_label,
            weight_missing=req.weight_missing,
        )

        records = detect_records(
            data,
            id_column="record_id",
            label_column=metadata["target_column"],
            config=config,
        )

        return {
            "dataset_id": dataset_id,
            "record_count": len(records),
            "review_required_count": sum(
                record["review_status"] == "review_required"
                for record in records
            ),
            "simulation": req.attack_simulation,
            "records": records,
        }

    except (ValueError, KeyError, pd.errors.ParserError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
