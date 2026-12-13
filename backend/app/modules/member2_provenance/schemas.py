
from pydantic import BaseModel, ConfigDict
from typing import Optional, List, Dict, Any
from datetime import datetime


class ProvenanceEvent(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    event_id: int
    dataset_id: str
    version_id: Optional[int] = None
    event_type: str
    description: Optional[str] = None
    timestamp: datetime


class DatasetVersion(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    version_id: int
    dataset_id: str
    version_number: int
    file_hash: str
    hash_algorithm: str = "SHA-256"
    created_at: datetime


class VersionComparison(BaseModel):
    dataset_id: str
    version_1: int
    version_2: int
    hashes_match: bool
    message: str


class ProvenanceGraph(BaseModel):
    dataset_id: str
    nodes: List[Dict[str, Any]]
    edges: List[Dict[str, Any]]

