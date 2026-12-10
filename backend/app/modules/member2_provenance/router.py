from fastapi import APIRouter

router = APIRouter(
    prefix="/api/datasets",
    tags=["Provenance"]
)


@router.get("/{dataset_id}/provenance")
def get_provenance(dataset_id: str):
    return {
        "dataset_id": dataset_id,
        "provenance": []
    }


@router.get("/{dataset_id}/versions")
def get_versions(dataset_id: str):
    return {
        "dataset_id": dataset_id,
        "versions": []
    }


@router.get("/{dataset_id}/compare")
def compare_versions(dataset_id: str):
    return {
        "dataset_id": dataset_id,
        "comparison": {}
    }


@router.get("/{dataset_id}/graph")
def get_provenance_graph(dataset_id: str):
    return {
        "dataset_id": dataset_id,
        "nodes": [],
        "edges": []
    }
