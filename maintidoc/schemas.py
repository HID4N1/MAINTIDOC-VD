from __future__ import annotations

from typing import Literal, TypedDict
from pydantic import BaseModel, Field


class Citation(BaseModel):
    document_id: str
    evidence_id: str
    page: int = Field(ge=1)
    document_name: str | None = None
    figure: str | None = None


class Answer(BaseModel):
    status: Literal["answered", "needs_clarification"]
    answer: str = Field(min_length=1)
    citations: list[Citation] = Field(default_factory=list)
    incident_ids: list[str] = Field(default_factory=list)
    uncertainties: list[str] = Field(default_factory=list)


class GraphState(TypedDict, total=False):
    thread_id: str
    action: str
    query: str
    equipment_id: str | None
    title: str
    description: str
    references: list[str]
    image_reference: str | None
    evidence: list[dict]
    operational_context: dict
    answer: dict
    draft_id: str | None
    draft_version: int | None
    outcome: str | None


class TurnRequest(BaseModel):
    thread_id: str
    query: str
    equipment_id: str | None = None
    photo_path: str | None = None
    action: Literal["question", "prepare_ticket", "lookup"] = "question"
    title: str | None = None
    description: str | None = None


class ReviewRequest(BaseModel):
    thread_id: str
    draft_id: str
    version: int
    decision: Literal["approve", "reject"]
