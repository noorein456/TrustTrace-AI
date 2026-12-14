
import json
import numpy as np
import pandas as pd

from sklearn.model_selection import train_test_split
from urllib.request import Request, urlopen
from urllib.error import HTTPError

# Your actual uploaded dataset
CSV_PATH = (
    r"C:\Users\noore\OneDrive\Documents\GitHub"
    r"\TrustTrace-AI\storage\uploads\original"
    r"\a0f9ac805d30.csv"
)

API_URL = "http://127.0.0.1:8000/model-impact/compare"
TARGET = "recovery_performance"

# Load the original dataset
df = pd.read_csv(CSV_PATH)

if TARGET not in df.columns:
    raise ValueError(f"Missing target column: {TARGET}")

df = df.dropna(subset=[TARGET]).copy()

# Create a reproducible, stratified 80/20 split.
# Stratification ensures all target classes occur in both datasets.
clean_train, test_data = train_test_split(
    df,
    test_size=0.20,
    random_state=42,
    stratify=df[TARGET]
)

clean_train = clean_train.reset_index(drop=True)
test_data = test_data.reset_index(drop=True)

# Create a separate manipulated training copy.
# Flip 10% of training labels to simulate label manipulation.
manipulated_train = clean_train.copy(deep=True)

rng = np.random.default_rng(42)
classes = sorted(clean_train[TARGET].unique())

flip_count = max(1, int(len(manipulated_train) * 0.10))

flip_indices = rng.choice(
    len(manipulated_train),
    size=flip_count,
    replace=False
)

for idx in flip_indices:
    current_label = manipulated_train.at[idx, TARGET]
    alternatives = [c for c in classes if c != current_label]

    manipulated_train.at[idx, TARGET] = rng.choice(alternatives)

# Convert actual dataset rows into JSON-compatible records
payload = {
    "clean_train_data": json.loads(
        clean_train.to_json(orient="records")
    ),
    "manipulated_train_data": json.loads(
        manipulated_train.to_json(orient="records")
    ),
    "test_data": json.loads(
        test_data.to_json(orient="records")
    ),
    "target_column": TARGET
}

# Save a copy of the complete request
with open(
    "member4_model_impact_payload.json",
    "w",
    encoding="utf-8"
) as file:
    json.dump(payload, file, indent=2, ensure_ascii=False)

print("Dataset preparation completed.")
print("Clean training rows:", len(clean_train))
print("Manipulated training rows:", len(manipulated_train))
print("Test rows:", len(test_data))
print("Labels manipulated:", flip_count)
print("Clean training classes:", clean_train[TARGET].value_counts().to_dict())
print("Test classes:", test_data[TARGET].value_counts().to_dict())

# Submit directly to Member 4
body = json.dumps(payload, ensure_ascii=False).encode("utf-8")

request = Request(
    API_URL,
    data=body,
    headers={"Content-Type": "application/json"},
    method="POST"
)

try:
    with urlopen(request, timeout=180) as response:
        print("\nMEMBER 4 RESPONSE:")
        print(response.status)
        print(response.read().decode("utf-8"))

except HTTPError as error:
    print("\nMEMBER 4 ERROR:")
    print(error.code)
    print(error.read().decode("utf-8"))

except Exception as error:
    print("\nREQUEST FAILED:")
    print(str(error))
