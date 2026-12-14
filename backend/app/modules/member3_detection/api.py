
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
    # Internal detection defaults.
    threshold: float = Field(default=0.60, ge=0, le=1)
    contamination: float = Field(default=0.08, gt=0, le=0.5)
    neighbors: int = Field(default=5, ge=1)

    weight_anomaly: float = Field(default=0.50, ge=0)
    weight_label: float = Field(default=0.35, ge=0)
    weight_missing: float = Field(default=0.15, ge=0)

    # Optional target column supplied for label-flipping simulations.
    target_column: str | None = None

    attack_simulation: str | None = None
    attack_fraction: float = Field(default=0.10, gt=0, le=1)


@router.post("/{dataset_id}/detect")
def detect_dataset(
    dataset_id: str,
    request: DetectRequest | None = None,
):
    """Analyze a preprocessed dataset and identify records for review."""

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

        req = request or DetectRequest()

        # Prefer a target column supplied in this request.
        # Otherwise, use the target column saved in dataset metadata.
        target_column = (
            req.target_column
            if req.target_column
            else metadata.get("target_column")
        )

        data = pd.read_csv(processed_path)

        if data.empty:
            raise HTTPException(
                status_code=400,
                detail="The processed dataset is empty.",
            )

        if "record_id" not in data.columns:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Record identifiers are missing. "
                    "Preprocess the dataset again."
                ),
            )

        original_record_count = len(data)

        # Validate the target column only when label flipping is requested.
        if req.attack_simulation == "label_flipping":

            if not target_column:
                raise HTTPException(
                    status_code=400,
                    detail=(
                        "Select a target column to run label flipping."
                    ),
                )

            if target_column not in data.columns:
                raise HTTPException(
                    status_code=400,
                    detail=(
                        f"Target column '{target_column}' was not found "
                        "in the prepared dataset."
                    ),
                )

        # Simulations work on a copy and do not overwrite the saved CSV.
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
            record.get("review_status") == "review_required"
            for record in records
        )

        not_flagged_count = len(records) - review_required_count

        review_percentage = (
            round(
                review_required_count / len(records) * 100,
                1
            )
            if records else 0
        )

        return {
            "dataset_id": dataset_id,
            "target_column": target_column,

            "label_consistency_available": bool(
                target_column and target_column in data.columns
            ),

            "record_count": len(records),
            "original_record_count": original_record_count,

            "review_required_count": review_required_count,
            "not_flagged_count": not_flagged_count,
            "review_required_percentage": review_percentage,

            "threshold_used": config.threshold,
            "simulation": req.attack_simulation,

            "summary": {
                "review_required": (
                    f"{review_required_count} records were flagged "
                    "for closer inspection."
                ),

                "not_flagged": (
                    f"{not_flagged_count} records did not cross "
                    "the review threshold."
                ),

                "score_explanation": (
                    "The suspiciousness score is an analysis score, "
                    "not a probability or proof of manipulation."
                ),

                "label_explanation": (
                    "Label consistency was evaluated."
                    if target_column
                    else (
                        "Label consistency was not evaluated because "
                        "no target column was provided."
                    )
                ),
            },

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
