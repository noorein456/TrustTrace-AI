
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
    threshold: float = Field(default=0.60, ge=0, le=1)
    contamination: float = Field(default=0.08, gt=0, le=0.5)
    neighbors: int = Field(default=5, ge=1)

    weight_anomaly: float = Field(default=0.50, ge=0)
    weight_label: float = Field(default=0.35, ge=0)
    weight_missing: float = Field(default=0.15, ge=0)

    # Supplied only when the user selects label flipping.
    target_column: str | None = None

    attack_simulation: str | None = None
    attack_fraction: float = Field(default=0.10, gt=0, le=1)


def _restore_original_target(
    dataset_id: str,
    data: pd.DataFrame,
    target_column: str,
) -> pd.DataFrame:
    """Restore original target values using preprocessing record IDs."""

    original_path = ORIGINAL_DIR / f"{dataset_id}.csv"

    if not original_path.exists():
        raise HTTPException(
            status_code=404,
            detail="Original uploaded CSV could not be found.",
        )

    original = pd.read_csv(original_path)

    if target_column not in original.columns:
        raise HTTPException(
            status_code=400,
            detail=f"Target column '{target_column}' does not exist in the uploaded CSV.",
        )

    if "record_id" not in data.columns:
        raise HTTPException(
            status_code=400,
            detail="Processed records are missing their record IDs. Preprocess the dataset again.",
        )

    # Preprocessing assigns record_id before removing duplicate rows.
    # Therefore each processed row can be matched to its original row.
    original_target = original[target_column].copy()
    original_target.index = original_target.index.astype(str)

    record_ids = data["record_id"].astype(str)

    restored_values = record_ids.map(original_target)

    if restored_values.isna().all():
        raise HTTPException(
            status_code=400,
            detail="Could not match processed records to their original target values.",
        )

    result = data.copy(deep=True)

    # Remove one-hot columns generated from this categorical target.
    # The original target values are restored below.
    if not pd.api.types.is_numeric_dtype(original[target_column]):
        categories = original[target_column].dropna().unique()

        encoded_columns = [
            f"{target_column}_{category}"
            for category in categories
        ]

        result = result.drop(
            columns=[
                column
                for column in encoded_columns
                if column in result.columns
            ],
            errors="ignore",
        )

    # Restore the original target values, including categorical labels.
    result[target_column] = restored_values.to_numpy()

    return result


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

        # Restore the original target only for label-flipping simulation.
        if req.attack_simulation == "label_flipping":

            if not target_column:
                raise HTTPException(
                    status_code=400,
                    detail="Select a target column to run label flipping.",
                )

            data = _restore_original_target(
                dataset_id,
                data,
                target_column,
            )

            if data[target_column].nunique(dropna=True) < 2:
                raise HTTPException(
                    status_code=400,
                    detail=(
                        "Label flipping requires at least two "
                        "distinct non-null values in the selected column."
                    ),
                )

        # Simulations operate on copies and never overwrite uploaded files.
        if req.attack_simulation:
            data = simulate_attack(
                data,
                req.attack_simulation,
                fraction=req.attack_fraction,
                label_column=target_column or "label",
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
            round(review_required_count / len(records) * 100, 1)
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
