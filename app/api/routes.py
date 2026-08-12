from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.core.config import load_config, save_config
from app.core.schemas import MappingUpdateRequest, PredictRequest, TrainRequest
from app.ml.model_registry import load_model_bundle
from app.services.analytics_service import build_basic_trends
from app.services.prediction_service import predict_with_dc_ai
from app.services.training_service import refresh_profile_report, run_training

router = APIRouter(prefix="/api", tags=["dc-road-ai"])


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/config")
def get_config() -> dict:
    return load_config()


@router.post("/config/mapping")
def update_mapping(req: MappingUpdateRequest) -> dict:
    cfg = load_config()
    cfg["schema"]["column_mapping"].update(req.column_mapping)
    if req.target_column is not None:
        cfg["schema"]["target_column"] = req.target_column
    if req.time_column is not None:
        cfg["schema"]["time_column"] = req.time_column
    save_config(cfg)
    return {"message": "매핑이 업데이트되었습니다.", "schema": cfg["schema"]}


@router.get("/profile")
def profile() -> dict:
    try:
        return refresh_profile_report(force=False)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/profile/refresh")
def profile_refresh() -> dict:
    try:
        return refresh_profile_report(force=True)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/train")
def train(req: TrainRequest) -> dict:
    try:
        return run_training(force=req.force)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/predict")
def predict(req: PredictRequest) -> dict:
    try:
        return predict_with_dc_ai(req.values)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/model/report")
def model_report() -> dict:
    try:
        return load_model_bundle()["model_report"]
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/trends")
def trends() -> dict:
    try:
        return build_basic_trends()
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
