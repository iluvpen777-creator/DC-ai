from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV, calibration_curve
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import (
    GradientBoostingRegressor,
    HistGradientBoostingRegressor,
    IsolationForest,
    RandomForestClassifier,
    RandomForestRegressor,
)
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_score,
    r2_score,
    recall_score,
    roc_auc_score,
)
from sklearn.neighbors import NearestNeighbors
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


@dataclass
class TrainArtifacts:
    bundle: dict[str, Any]
    report: dict[str, Any]


def _temporal_split(
    X: pd.DataFrame,
    y: pd.Series,
    test_ratio: float,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.Series, pd.Series, str]:
    split_note = "index_order_split"
    tmp = X.copy()
    tmp["target"] = y.values

    if "date" in tmp.columns and pd.api.types.is_datetime64_any_dtype(tmp["date"]):
        tmp = tmp.sort_values("date")
        split_note = "date_time_split"
    elif "year" in tmp.columns:
        tmp = tmp.sort_values("year")
        split_note = "year_order_split"

    cut = int(len(tmp) * (1 - test_ratio))
    train = tmp.iloc[:cut]
    test = tmp.iloc[cut:]

    X_train = train.drop(columns=["target"])
    y_train = train["target"]
    X_test = test.drop(columns=["target"])
    y_test = test["target"]
    return X_train, X_test, y_train, y_test, split_note


def _build_regression_preprocessor(feature_cols: list[str]) -> tuple[ColumnTransformer, list[str], list[str]]:
    categorical_cols = [c for c in ["region", "weekday", "road_type"] if c in feature_cols]
    numeric_cols = [c for c in ["month", "hour", "year"] if c in feature_cols]

    preprocessor = ColumnTransformer(
        transformers=[
            (
                "cat",
                Pipeline(
                    steps=[
                        ("imputer", SimpleImputer(strategy="most_frequent")),
                        ("encoder", OneHotEncoder(handle_unknown="ignore")),
                    ]
                ),
                categorical_cols,
            ),
            (
                "num",
                Pipeline(
                    steps=[
                        ("imputer", SimpleImputer(strategy="median")),
                        ("scaler", StandardScaler()),
                    ]
                ),
                numeric_cols,
            ),
        ],
        remainder="drop",
    )
    return preprocessor, categorical_cols, numeric_cols


def _evaluate_regression(y_true: pd.Series, y_pred: np.ndarray) -> dict[str, float]:
    return {
        "mae": float(mean_absolute_error(y_true, y_pred)),
        "rmse": float(np.sqrt(mean_squared_error(y_true, y_pred))),
        "r2": float(r2_score(y_true, y_pred)),
    }


def _derive_risk_thresholds(y_train: pd.Series, quantiles: list[float]) -> dict[str, float]:
    q = y_train.quantile(quantiles).to_dict()
    return {
        "low_max": float(q[quantiles[0]]),
        "medium_max": float(q[quantiles[1]]),
        "high_max": float(q[quantiles[2]]),
    }


def train_all_models(
    X: pd.DataFrame,
    y: pd.Series,
    model_config: dict[str, Any],
) -> TrainArtifacts:
    feature_cols = ["region", "month", "weekday", "hour", "road_type"]
    if "year" in X.columns:
        feature_cols.append("year")

    X_model = X[feature_cols].copy()

    X_train, X_test, y_train, y_test, split_note = _temporal_split(
        X_model,
        y,
        test_ratio=float(model_config["test_recent_ratio"]),
    )

    preprocessor, categorical_cols, numeric_cols = _build_regression_preprocessor(feature_cols)

    seed = int(model_config["random_seed"])
    regressors: dict[str, Any] = {
        "random_forest_regressor": RandomForestRegressor(
            n_estimators=250,
            random_state=seed,
            n_jobs=-1,
            min_samples_leaf=2,
        ),
        "gradient_boosting_regressor": GradientBoostingRegressor(random_state=seed),
        "hist_gradient_boosting_regressor": HistGradientBoostingRegressor(random_state=seed),
    }

    model_scores: dict[str, dict[str, float]] = {}
    fitted_models: dict[str, Pipeline] = {}

    for model_name, model in regressors.items():
        pipe = Pipeline(steps=[("preprocess", preprocessor), ("model", model)])
        pipe.fit(X_train, y_train)
        pred = pipe.predict(X_test)
        metrics = _evaluate_regression(y_test, pred)
        model_scores[model_name] = metrics
        fitted_models[model_name] = pipe

    best_name = sorted(model_scores.items(), key=lambda x: x[1]["rmse"])[0][0]
    best_model = fitted_models[best_name]

    test_pred = best_model.predict(X_test)
    risk_thresholds = _derive_risk_thresholds(y_train, list(model_config["risk_quantiles"]))

    high_risk_cut = risk_thresholds["medium_max"]
    y_high_train = (y_train >= high_risk_cut).astype(int)
    y_high_test = (y_test >= high_risk_cut).astype(int)

    clf_preprocessor, _, _ = _build_regression_preprocessor(feature_cols)
    clf_base = Pipeline(
        steps=[
            ("preprocess", clf_preprocessor),
            (
                "model",
                RandomForestClassifier(
                    n_estimators=250,
                    random_state=seed,
                    class_weight="balanced_subsample",
                    n_jobs=-1,
                ),
            ),
        ]
    )
    calibrated_clf = CalibratedClassifierCV(estimator=clf_base, method="isotonic", cv=3)
    calibrated_clf.fit(X_train, y_high_train)

    high_risk_proba = calibrated_clf.predict_proba(X_test)[:, 1]
    high_risk_pred = (high_risk_proba >= 0.5).astype(int)

    calibration_y, calibration_x = calibration_curve(
        y_high_test,
        high_risk_proba,
        n_bins=10,
        strategy="quantile",
    )

    classification_metrics = {
        "accuracy": float(accuracy_score(y_high_test, high_risk_pred)),
        "precision": float(precision_score(y_high_test, high_risk_pred, zero_division=0)),
        "recall": float(recall_score(y_high_test, high_risk_pred, zero_division=0)),
        "f1": float(f1_score(y_high_test, high_risk_pred, zero_division=0)),
        "roc_auc": float(roc_auc_score(y_high_test, high_risk_proba)),
        "confusion_matrix": confusion_matrix(y_high_test, high_risk_pred).tolist(),
        "false_negative": int(((y_high_test == 1) & (high_risk_pred == 0)).sum()),
    }

    calibration_metrics = {
        "brier_score": float(brier_score_loss(y_high_test, high_risk_proba)),
        "curve": {
            "mean_predicted_prob": calibration_x.tolist(),
            "fraction_of_positives": calibration_y.tolist(),
        },
    }

    train_feature_frame = X_train.copy()
    cat_counts: dict[str, dict[str, int]] = {}
    for c in categorical_cols:
        vc = train_feature_frame[c].astype(str).value_counts()
        cat_counts[c] = {str(k): int(v) for k, v in vc.to_dict().items()}

    combo_counts = (
        train_feature_frame[["region", "weekday", "road_type"]]
        .astype(str)
        .value_counts()
        .reset_index(name="count")
    )

    preprocessor_ref = best_model.named_steps["preprocess"]
    x_train_enc = preprocessor_ref.transform(X_train)
    if hasattr(x_train_enc, "toarray"):
        x_train_dense = x_train_enc.toarray()
    else:
        x_train_dense = x_train_enc

    ood_detector = IsolationForest(
        n_estimators=200,
        contamination=0.05,
        random_state=seed,
    )
    ood_detector.fit(x_train_dense)
    ood_train_scores = ood_detector.decision_function(x_train_dense)

    nn = NearestNeighbors(n_neighbors=min(25, len(X_train)))
    nn.fit(x_train_dense)
    nn_dist, _ = nn.kneighbors(x_train_dense)
    nn_train_distance = nn_dist[:, 0]

    feature_importance = None
    model_obj = best_model.named_steps["model"]
    if hasattr(model_obj, "feature_importances_"):
        feature_names = preprocessor_ref.get_feature_names_out().tolist()
        vals = model_obj.feature_importances_.tolist()
        fi_df = pd.DataFrame({"feature": feature_names, "importance": vals}).sort_values(
            "importance", ascending=False
        )
        feature_importance = fi_df.head(20).to_dict(orient="records")

    residuals = np.abs(y_test.values - test_pred)
    residual_q90 = float(np.quantile(residuals, 0.9))

    report = {
        "split_strategy": split_note,
        "model_candidates": model_scores,
        "best_model": best_name,
        "best_model_metrics": _evaluate_regression(y_test, test_pred),
        "classification_metrics": classification_metrics,
        "calibration": calibration_metrics,
        "risk_thresholds": risk_thresholds,
        "sample_count": {
            "train": int(len(X_train)),
            "test": int(len(X_test)),
        },
        "feature_importance_top": feature_importance,
    }

    bundle = {
        "regression_model": best_model,
        "classification_model": calibrated_clf,
        "feature_cols": feature_cols,
        "categorical_cols": categorical_cols,
        "numeric_cols": numeric_cols,
        "risk_thresholds": risk_thresholds,
        "model_report": report,
        "train_stats": {
            "categorical_value_counts": cat_counts,
            "combo_counts": combo_counts.to_dict(orient="records"),
            "numeric_bounds": {
                c: {
                    "min": float(X_train[c].min()),
                    "max": float(X_train[c].max()),
                    "mean": float(X_train[c].mean()),
                    "std": float(X_train[c].std() if X_train[c].std() > 0 else 1.0),
                }
                for c in numeric_cols
            },
            "ood_detector": ood_detector,
            "ood_score_train": {
                "min": float(np.min(ood_train_scores)),
                "max": float(np.max(ood_train_scores)),
                "mean": float(np.mean(ood_train_scores)),
            },
            "nn_model": nn,
            "nn_distance_train": {
                "p95": float(np.quantile(nn_train_distance, 0.95)),
                "max": float(np.max(nn_train_distance)),
            },
            "residual_q90": residual_q90,
        },
    }

    return TrainArtifacts(bundle=bundle, report=report)
