
import networkx as nx

from sqlalchemy.orm import Session
from backend.app.database.models import Dataset, DatasetVersion, ProvenanceEvent


def create_dataset(db: Session, dataset_id: str, filename: str):
    dataset = Dataset(
        dataset_id=dataset_id,
        filename=filename
    )

    db.add(dataset)
    db.commit()
    db.refresh(dataset)

    return dataset


def create_dataset_version(
    db: Session,
    dataset_id: str,
    file_hash: str
):
    existing = db.query(Dataset).filter(
        Dataset.dataset_id == dataset_id
    ).first()

    if not existing:
        raise ValueError("Dataset not found")

    last_version = db.query(DatasetVersion).filter(
        DatasetVersion.dataset_id == dataset_id
    ).order_by(DatasetVersion.version_number.desc()).first()

    version_number = (
        last_version.version_number + 1
        if last_version else 1
    )

    try:
        version = DatasetVersion(
            dataset_id=dataset_id,
            version_number=version_number,
            file_hash=file_hash,
            hash_algorithm="SHA-256"
        )

        db.add(version)
        db.flush()

        event = ProvenanceEvent(
            dataset_id=dataset_id,
            version_id=version.id,
            event_type="VERSION_CREATED",
            description=f"Created dataset version {version_number}"
        )

        db.add(event)
        db.commit()
        db.refresh(version)

        return version

    except Exception:
        db.rollback()
        raise


def record_provenance_event(
    db: Session,
    dataset_id: str,
    event_type: str,
    description: str = None,
    version_id: int = None
):
    event = ProvenanceEvent(
        dataset_id=dataset_id,
        version_id=version_id,
        event_type=event_type,
        description=description
    )

    db.add(event)
    db.commit()
    db.refresh(event)

    return event


def get_dataset_versions(db: Session, dataset_id: str):
    return db.query(DatasetVersion).filter(
        DatasetVersion.dataset_id == dataset_id
    ).order_by(DatasetVersion.version_number).all()


def get_provenance_events(db: Session, dataset_id: str):
    return db.query(ProvenanceEvent).filter(
        ProvenanceEvent.dataset_id == dataset_id
    ).order_by(ProvenanceEvent.timestamp).all()


def compare_hashes(hash1: str, hash2: str):
    return {
        "hashes_match": hash1 == hash2,
        "message": (
            "Both versions have identical fingerprints."
            if hash1 == hash2
            else "The fingerprints are different."
        )
    }


def create_provenance_graph(events: list):
    graph = nx.DiGraph()

    for event in events:
        event_id = event.get("event_id")
        event_type = event.get("event_type")

        graph.add_node(
            event_id,
            event_type=event_type,
            timestamp=str(event.get("timestamp"))
        )

    for i in range(len(events) - 1):
        graph.add_edge(
            events[i].get("event_id"),
            events[i + 1].get("event_id")
        )

    return {
        "nodes": [
            {"id": node, **data}
            for node, data in graph.nodes(data=True)
        ],
        "edges": [
            {"source": source, "target": target}
            for source, target in graph.edges()
        ]
    }


