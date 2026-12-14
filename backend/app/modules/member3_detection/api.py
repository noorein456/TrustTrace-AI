
"""Member 3 detection API."""

import json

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
    threshold: float = Field(default=0.6, ge=0, le=1)
    contamination: float = Field(default=0.08, gt=0, le=0.5)
    neighbors: int = Field(default=5, ge=1)

    weight_anomaly: float = Field(default=0.5, ge=0)
    weight_label: float = Field(default=0.35, ge=0)
    weight_missing: float = Field(default=0.15, ge=0)

    attack_simulation: str | None = None
    attack_fraction: float = Field(default=0.1, gt=0, le=1)


@router.post("/{dataset_id}/detect")
def detect_dataset(
    dataset_id: str,
    request: DetectRequest | None = None,
):
    """Run detection on a preprocessed dataset."""

    metadata_path = ORIGINAL_DIR / f"{dataset_id}.meta.json"
    processed_path = PROCESSED_DIR / f"{dataset_id}_processed.csv"

    if not metadata_path.exists():
        raise HTTPException(
            status_code=404,
            detail="Dataset metadata not found. Upload the dataset first.",
        )

    if not processed_path.exists():
        raise HTTPException(
            status_code=400,
            detail="Preprocess the dataset before running detection.",
        )

    try:
        metadata = json.loads(
            metadata_path.read_text(encoding="utf-8")
        )

        target_column = metadata.get("target_column")

        if not target_column:
            raise HTTPException(
                status_code=400,
                detail="Target column is missing from dataset metadata.",
            )

        data = pd.read_csv(processed_path)

        if data.empty:
            raise HTTPException(
                status_code=400,
                detail="The processed dataset is empty.",
            )

        if target_column not in data.columns:
            raise HTTPException(
                status_code=400,
                detail=f"Target column '{target_column}' not found in processed dataset.",
            )

        if "record_id" not in data.columns:
            raise HTTPException(
                status_code=400,
                detail="Stable record_id column is missing. Preprocess the dataset again.",
            )

        req = request or DetectRequest()

        original_record_count = len(data)

        # Simulations operate on a copy and do not overwrite the CSV.
        if req.attack_simulation:
            data = simulate_attack(
                data,
                req.attack_simulation,
                fraction=req.attack_fraction,
                label_column=target_column,
            )

        config = DetectionConfig(
            threshold=req.threshold,
            contamination=req.contamination,
            neighbors=req.neighbors,
            weight_anomaly=req.weight_anomaly,
            weight_label=req.weight_label,
            weight_missing=req.weight_missing,
        )

        config.validate()

        records = detect_records(
            data,
            id_column="record_id",
            label_column=target_column,
            config=config,
        )

        review_required_count = sum(
            1
            for record in records
            if record.get("review_status") == "review_required"
        )

        return {
            "dataset_id": dataset_id,
            "target_column": target_column,
            "record_count": len(records),
            "original_record_count": original_record_count,
            "review_required_count": review_required_count,
            "simulation": req.attack_simulation,
            "records": records,
        }

    except HTTPException:
        raise

    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Detection failed: {str(exc)}",
        ) from exc
