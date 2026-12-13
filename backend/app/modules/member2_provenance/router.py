from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.app.database.connection import get_db
from backend.app.database.models import DatasetVersion
from backend.app.modules.member2_provenance.services import (
    get_dataset_versions,
    get_provenance_events,
    compare_hashes,
    create_provenance_graph
)

router = APIRouter(
    prefix="/api/datasets",
    tags=["Provenance"]
)


@router.get("/{dataset_id}/provenance")
def get_provenance(
    dataset_id: str,
    db: Session = Depends(get_db)
):
    events = get_provenance_events(db, dataset_id)

    return {
        "dataset_id": dataset_id,
        "provenance": [
            {
                "event_id": event.id,
                "event_type": event.event_type,
                "description": event.description,
                "timestamp": str(event.timestamp),
                "version_id": event.version_id
            }
            for event in events
        ]
    }


@router.get("/{dataset_id}/versions")
def get_versions(
    dataset_id: str,
    db: Session = Depends(get_db)
):
    versions = get_dataset_versions(db, dataset_id)

    return {
        "dataset_id": dataset_id,
        "versions": [
            {
                "version_id": version.id,
                "version_number": version.version_number,
                "file_hash": version.file_hash,
                "hash_algorithm": version.hash_algorithm,
                "created_at": str(version.created_at)
            }
            for version in versions
        ]
    }


@router.get("/{dataset_id}/compare")
def compare_versions(
    dataset_id: str,
    version_1: int,
    version_2: int,
    db: Session = Depends(get_db)
):
    first = db.query(DatasetVersion).filter_by(
        dataset_id=dataset_id,
        version_number=version_1
    ).first()

    second = db.query(DatasetVersion).filter_by(
        dataset_id=dataset_id,
        version_number=version_2
    ).first()

    if not first or not second:
        raise HTTPException(
            status_code=404,
            detail="One or both versions not found"
        )

    result = compare_hashes(first.file_hash, second.file_hash)

    return {
        "dataset_id": dataset_id,
        "version_1": version_1,
        "version_2": version_2,
        **result
    }


@router.get("/{dataset_id}/graph")
def get_provenance_graph(
    dataset_id: str,
    db: Session = Depends(get_db)
):
    events = get_provenance_events(db, dataset_id)

    event_data = [
        {
            "event_id": event.id,
            "event_type": event.event_type,
            "timestamp": event.timestamp
        }
        for event in events
    ]

    graph = create_provenance_graph(event_data)

    return {
        "dataset_id": dataset_id,
        **graph
    }
