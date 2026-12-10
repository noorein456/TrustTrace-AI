
"""
Member 4: Model Impact API Routes

Compares clean and manipulated datasets,
saves reports to MySQL, and retrieves saved reports.
"""

import pandas as pd

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.database.connection import get_db
from backend.app.modules.member4_model_impact.models import (
    ModelImpactReport,
)

from ..schemas import ModelImpactResponse
from ..services.model_impact_service import generate_model_impact_report


router = APIRouter(
    prefix="/model-impact",
    tags=["Member 4 - Model Impact"],
)


class ModelImpactRequest(BaseModel):
    """Input datasets required for model comparison."""

    clean_train_data: list[dict] = Field(min_length=1)
    manipulated_train_data: list[dict] = Field(min_length=1)
    test_data: list[dict] = Field(min_length=1)
    target_column: str = Field(min_length=1)


@router.post(
    "/compare",
    response_model=ModelImpactResponse,
)
def compare_model_impact_route(
    request: ModelImpactRequest,
    db: Session = Depends(get_db),
):
    """Compare models and save the result to MySQL."""

    try:
        clean_df = pd.DataFrame(request.clean_train_data)
        manipulated_df = pd.DataFrame(request.manipulated_train_data)
        test_df = pd.DataFrame(request.test_data)

        result = generate_model_impact_report(
            clean_train_df=clean_df,
            manipulated_train_df=manipulated_df,
            test_df=test_df,
            target_column=request.target_column,
        )

        report = ModelImpactReport(
            target_column=result.target_column,
            report_data=result.model_dump(),
        )

        db.add(report)
        db.commit()

        return result

    except (ValueError, TypeError) as error:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error

    except Exception as error:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Model impact comparison or report storage failed.",
        ) from error


@router.get("/reports")
def get_model_impact_reports(
    db: Session = Depends(get_db),
):
    """Retrieve previously saved model impact reports."""

    try:
        reports = (
            db.query(ModelImpactReport)
            .order_by(ModelImpactReport.created_at.desc())
            .all()
        )

        return [
            {
                "id": report.id,
                "target_column": report.target_column,
                "report_data": report.report_data,
                "created_at": report.created_at.isoformat(),
            }
            for report in reports
        ]

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail="Could not retrieve model impact reports.",
        ) from error
