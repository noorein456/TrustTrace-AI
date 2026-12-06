import json
import uuid
from pathlib import Path

import pandas as pd

# project root = 4 levels above this file
ROOT = Path(__file__).resolve().parents[4]
ORIGINAL_DIR = ROOT / "storage" / "uploads" / "original"
PROCESSED_DIR = ROOT / "storage" / "uploads" / "processed"


class DatasetError(Exception):
    def __init__(self, message, status=400):
        self.message = message
        self.status = status


def _paths(dataset_id):
    return (ORIGINAL_DIR / f"{dataset_id}.csv",
            ORIGINAL_DIR / f"{dataset_id}.meta.json")


def _load(dataset_id):
    csv_path, meta_path = _paths(dataset_id)
    if not csv_path.exists() or not meta_path.exists():
        raise DatasetError("Dataset not found", 404)
    meta = json.loads(meta_path.read_text())
    return meta, pd.read_csv(csv_path)


def save_upload(filename, content: bytes, target_column: str):
    if not filename or not filename.lower().endswith(".csv"):
        raise DatasetError("Only .csv files are supported")
    if not content.strip():
        raise DatasetError("File is empty")

    # check the file is readable BEFORE saving anything
    try:
        from io import BytesIO
        df = pd.read_csv(BytesIO(content))
    except Exception:
        raise DatasetError("File is not a valid CSV")
    if df.empty or len(df.columns) < 2:
        raise DatasetError("CSV needs at least 2 columns and 1 row")
    if target_column not in df.columns:
        raise DatasetError(
            f"Target column '{target_column}' not found. "
            f"Available columns: {list(df.columns)}")

    ORIGINAL_DIR.mkdir(parents=True, exist_ok=True)
    dataset_id = uuid.uuid4().hex[:12]
    csv_path, meta_path = _paths(dataset_id)
    csv_path.write_bytes(content)  # saved exactly as uploaded, never changed

    meta = {"dataset_id": dataset_id, "filename": filename,
            "target_column": target_column,
            "rows": len(df), "columns": len(df.columns),
            "original_path": str(csv_path)}
    meta_path.write_text(json.dumps(meta))
    return meta


def get_profile(dataset_id):
    meta, df = _load(dataset_id)
    t = meta["target_column"]
    return {
        "dataset_id": dataset_id,
        "rows": len(df),
        "columns": len(df.columns),
        "column_types": {c: str(df[c].dtype) for c in df.columns},
        "missing_values": {c: int(df[c].isna().sum()) for c in df.columns},
        "duplicate_rows": int(df.duplicated().sum()),
        "target_column": t,
        "class_distribution": {str(k): int(v)
                               for k, v in df[t].value_counts().items()},
    }


def preprocess(dataset_id):
    meta, df = _load(dataset_id)  # original is only READ, never changed
    t = meta["target_column"]
    df = df.copy()
    df.insert(0, "record_id", range(len(df)))  # stable ID = original row number

    df = df.dropna(subset=[t])
    df = df.drop_duplicates(subset=[c for c in df.columns if c != "record_id"])

    features = [c for c in df.columns if c not in ("record_id", t)]
    for c in features:
        if pd.api.types.is_numeric_dtype(df[c]):
            df[c] = df[c].fillna(df[c].median())
        else:
            mode = df[c].mode()
            df[c] = df[c].fillna(mode.iloc[0] if len(mode) else "unknown")

    cat = [c for c in features if not pd.api.types.is_numeric_dtype(df[c])]
    df = pd.get_dummies(df, columns=cat)

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    out = PROCESSED_DIR / f"{dataset_id}_processed.csv"
    df.to_csv(out, index=False)

    return {
        "dataset_id": dataset_id,
        "processed_path": str(out),
        "target_column": t,
        "record_id_column": "record_id",
        "feature_columns": [c for c in df.columns
                            if c not in ("record_id", t)],
        "rows_before": meta["rows"],
        "rows_after": len(df),
        "notes": [
            "Rows with missing target dropped",
            "Duplicate rows dropped",
            "Numeric missing values filled with median",
            "Categorical missing values filled with most frequent value",
            "Categorical columns one-hot encoded",
        ],
    }