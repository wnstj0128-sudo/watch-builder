from typing import Any

from pydantic import BaseModel, Field

from app.models.enums import ImportTargetType, SourceType


class ImportBatchCreate(BaseModel):
    target_type: ImportTargetType
    source: str = Field(min_length=2, max_length=180)
    source_type: SourceType
    rows: list[dict[str, Any]] = Field(min_length=1, max_length=1000)


class ReviewAction(BaseModel):
    note: str | None = Field(default=None, max_length=1000)


class WatchSelectionEvent(BaseModel):
    watch_id: int
    source: str = Field(pattern=r"^(AUTOCOMPLETE|SEARCH)$")
