"""Offline experimental Scikit-learn career classification benchmark pipeline.

IMPORTANT:
This module is strictly for offline experimentation and evaluation on labelled datasets.
Production career recommendations use `app.ml.recommender` (deterministic weighted scoring)
until a trained model is validated on real labelled student outcome data and explicitly approved.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_validate
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

FEATURE_COLUMNS = [
    "programming_score",
    "data_analytics_score",
    "ai_ml_score",
    "design_ux_score",
    "cybersecurity_score",
    "cloud_infra_score",
]


@dataclass(frozen=True)
class ExperimentMetrics:
    cv_folds: int
    mean_accuracy: float
    mean_f1_macro: float
    sample_count: int


def build_synthetic_benchmark_dataset(samples_per_class: int = 20, seed: int = 42) -> pd.DataFrame:
    """Create a deterministic synthetic benchmark dataset for pipeline validation tests."""
    rng = np.random.default_rng(seed)
    prototypes = {
        "software-developer": [85, 45, 35, 50, 30, 45],
        "data-analyst": [50, 92, 45, 40, 20, 25],
        "ai-ml-engineer": [80, 82, 94, 30, 25, 40],
        "frontend-developer": [75, 35, 25, 92, 20, 30],
        "cybersecurity-analyst": [55, 40, 30, 20, 94, 65],
        "cloud-engineer": [60, 35, 30, 20, 60, 92],
    }

    records: list[dict[str, float | str]] = []
    for label, means in prototypes.items():
        for _ in range(samples_per_class):
            noise = rng.normal(0.0, 8.0, size=len(FEATURE_COLUMNS))
            values = np.clip(np.array(means, dtype=float) + noise, 0.0, 100.0)
            row: dict[str, float | str] = {
                col: float(round(val, 2)) for col, val in zip(FEATURE_COLUMNS, values, strict=True)
            }
            row["career_slug"] = label
            records.append(row)

    return pd.DataFrame(records)


def evaluate_experimental_classifier(df: pd.DataFrame, cv_folds: int = 5) -> ExperimentMetrics:
    """Evaluate a Scikit-learn LogisticRegression pipeline via StratifiedKFold CV."""
    X = df[FEATURE_COLUMNS]
    y = df["career_slug"]

    pipeline = Pipeline(
        [
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(max_iter=500, random_state=42)),
        ]
    )

    cv = StratifiedKFold(n_splits=cv_folds, shuffle=True, random_state=42)
    scores = cross_validate(
        pipeline,
        X,
        y,
        cv=cv,
        scoring={"accuracy": "accuracy", "f1_macro": "f1_macro"},
        return_train_score=False,
    )

    return ExperimentMetrics(
        cv_folds=cv_folds,
        mean_accuracy=round(float(np.mean(scores["test_accuracy"])), 4),
        mean_f1_macro=round(float(np.mean(scores["test_f1_macro"])), 4),
        sample_count=len(df),
    )
