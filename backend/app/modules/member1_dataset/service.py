
import json
import uuid
import hashlib
from pathlib import Path
from io import BytesIO

import pandas as pd
from sqlalchemy.orm import Session
from .insights import build_dataset_insights
from backend.app.database.models import (
    Dataset,
    DatasetVersion,
    ProvenanceEvent,
)

ROOT = Path(__file__).resolve().parents[4]
ORIGINAL_DIR = ROOT / "storage" / "uploads" / "original"
PROCESSED_DIR = ROOT / "storage" / "uploads" / "processed"


class DatasetError(Exception):
    def __init__(self, message, status=400):
        self.message = message
        self.status = status


def _paths(dataset_id):
    return (
        ORIGINAL_DIR / f"{dataset_id}.csv",
        ORIGINAL_DIR / f"{dataset_id}.meta.json"
    )


def _load(dataset_id):
    csv_path, meta_path = _paths(dataset_id)

    if not csv_path.exists() or not meta_path.exists():
        raise DatasetError("Dataset not found", 404)

    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    return meta, pd.read_csv(csv_path)


def save_upload(filename, content: bytes, target_column=None, db: Session = None):
    if not filename or not filename.lower().endswith(".csv"):
        raise DatasetError("Only .csv files are supported")

    if not content.strip():
        raise DatasetError("File is empty")

    try:
        df = pd.read_csv(BytesIO(content))
    except Exception:
        raise DatasetError("File is not a valid CSV")

    if df.empty or len(df.columns) < 2:
        raise DatasetError("CSV needs at least 2 columns and 1 row")

    if target_column:
        if target_column not in df.columns:
            raise DatasetError(
                f"Column '{target_column}' was not found in the uploaded dataset."
            )

    ORIGINAL_DIR.mkdir(parents=True, exist_ok=True)

    dataset_id = uuid.uuid4().hex[:12]
    csv_path, meta_path = _paths(dataset_id)

    csv_path.write_bytes(content)

    meta = {
        "dataset_id": dataset_id,
        "filename": filename,
        "target_column": target_column or None,
        "rows": len(df),
        "columns": len(df.columns),
        "column_names": [str(c) for c in df.columns],
        "original_path": str(csv_path),
    }

    meta_path.write_text(json.dumps(meta), encoding="utf-8")

    try:
        file_hash = hashlib.sha256(content).hexdigest()

        dataset = Dataset(
            dataset_id=dataset_id,
            filename=filename
        )
        db.add(dataset)
        db.flush()

        version = DatasetVersion(
            dataset_id=dataset_id,
            version_number=1,
            file_hash=file_hash,
            hash_algorithm="SHA-256"
        )
        db.add(version)
        db.flush()

        event = ProvenanceEvent(
            dataset_id=dataset_id,
            version_id=version.id,
            event_type="UPLOAD",
            description="Original CSV uploaded and SHA-256 fingerprint generated"
        )
        db.add(event)
        db.commit()

    except Exception:
        db.rollback()
        csv_path.unlink(missing_ok=True)
        meta_path.unlink(missing_ok=True)
        raise

    meta["sha256"] = file_hash
    meta["version_number"] = 1

    return meta


def get_profile(dataset_id):
    meta, df = _load(dataset_id)

    target_column = meta.get("target_column")
    insights = build_dataset_insights(df, target_column)

    profile = {
        "dataset_id": dataset_id,
        "filename": meta.get("filename"),
        "rows": len(df),
        "columns": len(df.columns),
        "dataset_summary": insights["dataset_summary"],
        "improvement_suggestions": insights["improvement_suggestions"],
        "column_names": [str(c) for c in df.columns],
        "column_types": {
            c: str(df[c].dtype) for c in df.columns
        },
        "missing_values": {
            c: int(df[c].isna().sum()) for c in df.columns
        },
        "duplicate_rows": int(df.duplicated().sum()),
        "target_column": target_column,
        "target_column_available": bool(
            target_column and target_column in df.columns
        ),
    }

    if target_column and target_column in df.columns:
        profile["class_distribution"] = {
            str(k): int(v)
            for k, v in df[target_column].value_counts().items()
        }
    else:
        profile["class_distribution"] = None

    return profile


def preprocess(dataset_id):
    meta, df = _load(dataset_id)

    target_column = meta.get("target_column")
    df = df.copy()

    # Preserve the original target column separately.
    original_target = None

    if target_column and target_column in df.columns:
        original_target = df[target_column].copy()

    df.insert(0, "record_id", range(len(df)))

    original_rows = len(df)

    # Only remove rows with missing target values when a target
    # column was explicitly provided.
    if target_column and target_column in df.columns:
        df = df.dropna(subset=[target_column])

    df = df.drop_duplicates(
        subset=[c for c in df.columns if c != "record_id"]
    )

    # Keep the target column separate from feature preprocessing.
    feature_columns = [
        c for c in df.columns
        if c not in ("record_id", target_column)
    ]

    # Preserve missing-value information before filling values.
    for column in feature_columns:
        missing_column = f"missing__{column}"

        if missing_column not in df.columns:
            df[missing_column] = df[column].isna().astype(int)

    # Fill missing values in the original feature columns.
    for column in feature_columns:
        if pd.api.types.is_numeric_dtype(df[column]):
            median = df[column].median()

            df[column] = df[column].fillna(
                median if pd.notna(median) else 0
            )
        else:
            mode = df[column].mode()
            fill_value = mode.iloc[0] if len(mode) else "unknown"

            df[column] = df[column].fillna(fill_value)

    categorical_columns = [
        c for c in feature_columns
        if not pd.api.types.is_numeric_dtype(df[c])
    ]

    # One-hot encode features only.
    # The original target column is deliberately excluded.
    if categorical_columns:
        df = pd.get_dummies(
            df,
            columns=categorical_columns
        )

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    output_path = PROCESSED_DIR / f"{dataset_id}_processed.csv"
    df.to_csv(output_path, index=False)

    final_features = [
        c for c in df.columns
        if c != "record_id" and c != target_column
    ]

    notes = [
        "The original uploaded CSV was preserved.",
        "Duplicate records were removed.",
        "Missing-value indicators were preserved for integrity analysis.",
        "Numeric missing values were filled using the column median.",
        "Categorical missing values were filled using the most frequent value.",
        "Categorical feature columns were converted into numeric indicators.",
        "The original target column was preserved without one-hot encoding."
        if target_column
        else "No target column was required for integrity scanning.",
    ]

    if target_column:
        notes.insert(
            1,
            "Rows with missing target values were removed."
        )

    return {
        "dataset_id": dataset_id,
        "processed_path": str(output_path),
        "target_column": target_column,
        "record_id_column": "record_id",
        "feature_columns": final_features,
        "rows_before": original_rows,
        "rows_after": len(df),
        "notes": notes,
    }
