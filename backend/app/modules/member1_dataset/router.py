
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from backend.app.database.connection import get_db
from . import service

router = APIRouter(
    prefix="/api/datasets",
    tags=["Member 1 - Dataset"]
)


def _run(fn, *args):
    try:
        return fn(*args)
    except service.DatasetError as e:
        raise HTTPException(
            status_code=e.status,
            detail=e.message
        )


@router.post("/upload")
async def upload_dataset(
    file: UploadFile = File(...),
    target_column: str | None = Form(default=None),
    db: Session = Depends(get_db)
):
    content = await file.read()

    selected_target = target_column.strip() if target_column else None

    return _run(
        service.save_upload,
        file.filename,
        content,
        selected_target,
        db
    )


@router.get("/{dataset_id}/profile")
def dataset_profile(dataset_id: str):
    return _run(
        service.get_profile,
        dataset_id
    )


@router.post("/{dataset_id}/preprocess")
def preprocess_dataset(dataset_id: str):
    return _run(
        service.preprocess,
        dataset_id
    )
