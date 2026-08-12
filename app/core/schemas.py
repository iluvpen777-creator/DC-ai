from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class TrainRequest(BaseModel):
    force: bool = Field(default=False)


class PredictRequest(BaseModel):
    values: dict[str, Any]


class MappingUpdateRequest(BaseModel):
    column_mapping: dict[str, str | None]
    target_column: str | None = None
    time_column: str | None = None


class ApiMessage(BaseModel):
    message: str
