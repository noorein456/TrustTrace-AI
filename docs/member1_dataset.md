# Member 1: Dataset Upload and Preprocessing

## Endpoints

### POST /api/datasets/upload
Uploads a CSV and the name of the target column.
- Form fields: `file` (.csv), `target_column` (text)
- Success (200):
```json
{
  "dataset_id": "553dd98f1126",
  "filename": "sample.csv",
  "target_column": "bought",
  "rows": 6,
  "columns": 4,
  "original_path": "storage/uploads/original/553dd98f1126.csv"
}
```

### GET /api/datasets/{dataset_id}/profile
Returns rows, columns, column types, missing values, duplicate count and class distribution.

### POST /api/datasets/{dataset_id}/preprocess
Creates a cleaned copy and returns feature and record ID information.
```json
{
  "dataset_id": "553dd98f1126",
  "processed_path": "storage/uploads/processed/553dd98f1126_processed.csv",
  "target_column": "bought",
  "record_id_column": "record_id",
  "feature_columns": ["age", "income", "city_Belagavi", "city_Hubli", "city_Pune"],
  "rows_before": 6,
  "rows_after": 5
}
```

## Error format
Errors return JSON: `{"detail": "message"}`

| Status | Reason |
|---|---|
| 400 | Not a .csv, empty file, invalid CSV, fewer than 2 columns, target column not found |
| 404 | Dataset ID not found |

## Preprocessing choices
- The original file is never modified. It stays in `storage/uploads/original/`.
- The processed copy is saved in `storage/uploads/processed/`.
- `record_id` = row number in the original file (starting from 0), kept stable for detection results.
- Rows with a missing target value are dropped.
- Duplicate rows are dropped (record_id is ignored when checking duplicates).
- Numeric missing values are filled with the median.
- Categorical missing values are filled with the most frequent value.
- Categorical columns are one-hot encoded.

## Handover notes
- For Member 3: use the processed CSV; columns are `record_id`, the feature columns, and the target column.
- For Member 2: `dataset_id` is a 12-character hex string; the metadata is in `storage/uploads/original/{dataset_id}.meta.json`.
- For Member 4: register `router` from `backend/app/modules/member1_dataset/router.py` in `main.py`.

## Known limitations
- CSV files only.
- Whole file is loaded in memory, so very large files are not supported.
- Files are stored on local disk, not in the database.
- No authentication.

## How to run the tests
```
python -m pytest tests/test_member1_dataset.py -v
```