
"""
Member 4: Model Impact API Schemas

Defines the structure of model comparison results.
"""

from typing import Literal

from pydantic import BaseModel, Field


class ModelMetrics(BaseModel):
    """Performance metrics for one trained model."""

    accuracy: float
    precision: float
    recall: float
    f1_score: float
    confusion_matrix: list[list[int]]


class MetricImpact(BaseModel):
    """Difference between manipulated and clean model metrics."""

    accuracy: float
    precision: float
    recall: float
    f1_score: float


class ModelComparisonResult(BaseModel):
    """Results for one algorithm."""

    clean_model: ModelMetrics
    manipulated_model: ModelMetrics
    impact: MetricImpact


class ModelImpactResponse(BaseModel):
    """Complete response from the model impact comparison."""

    target_column: str
    test_samples: int = Field(ge=1)
    clean_training_samples: int = Field(ge=1)
    manipulated_training_samples: int = Field(ge=1)

    evaluation_method: Literal[
        "same_untouched_test_dataset"
    ]

    classes: list[str]

    models: dict[
        Literal["logistic_regression", "random_forest"],
        ModelComparisonResult,
    ]
