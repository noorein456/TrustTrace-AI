
"""
Member 4: Model Impact Service

Connects the model comparison engine with the API layer.
"""

import pandas as pd

from ..schemas import ModelImpactResponse
from .model_comparison import compare_model_impact


def generate_model_impact_report(
    clean_train_df: pd.DataFrame,
    manipulated_train_df: pd.DataFrame,
    test_df: pd.DataFrame,
    target_column: str,
) -> ModelImpactResponse:
    """
    Generate and validate a model impact comparison report.

    Args:
        clean_train_df: Original, clean training dataset.
        manipulated_train_df: Manipulated training dataset.
        test_df: Shared untouched evaluation dataset.
        target_column: Classification target column.

    Returns:
        Validated ModelImpactResponse.
    """

    comparison_results = compare_model_impact(
        clean_train_df=clean_train_df,
        manipulated_train_df=manipulated_train_df,
        test_df=test_df,
        target_column=target_column,
    )

    return ModelImpactResponse(**comparison_results)
