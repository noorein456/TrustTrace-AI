
"""
Member 4: Model Impact API Routes

Provides an endpoint for comparing clean and manipulated
machine-learning training datasets.
"""

import pandas as pd

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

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
):
    """Compare model performance on clean and manipulated data."""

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

        return result

    except (ValueError, TypeError) as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail="Model impact comparison failed.",
        ) from error
