import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class PassRequestCreate(BaseModel):
    visitor_name: str = Field(min_length=1, max_length=200)
    visitor_company: str | None = Field(default=None, max_length=200)
    purpose: str = Field(min_length=1, max_length=500)
    visit_date: date
    host_name: str = Field(min_length=1, max_length=200)
    visitor_count: int = Field(default=1, ge=1, le=100)
    has_vehicle: bool = False
    vehicle_number: str | None = Field(default=None, max_length=20)


class PassRequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    number: str
    status: str
    created_at: datetime
    updated_at: datetime
    visitor_name: str
    visitor_company: str | None
    purpose: str
    visit_date: date
    host_name: str
    visitor_count: int
    has_vehicle: bool
    vehicle_number: str | None
    security_result: str
    office_result: str
    arrived: bool


class PassRequestList(BaseModel):
    items: list[PassRequestOut]
    total: int
    limit: int
    offset: int


class ActionIn(BaseModel):
    comment: str | None = None
    visitor_name: str | None = Field(default=None, min_length=1, max_length=200)
    visitor_company: str | None = Field(default=None, max_length=200)
    purpose: str | None = Field(default=None, min_length=1, max_length=500)
    visit_date: date | None = None
    host_name: str | None = Field(default=None, min_length=1, max_length=200)
    visitor_count: int | None = Field(default=None, ge=1, le=100)
    has_vehicle: bool | None = None
    vehicle_number: str | None = Field(default=None, max_length=20)


class ActionsOut(BaseModel):
    role: str
    status: str
    actions: list[str]


class HistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    action: str
    from_status: str | None
    to_status: str
    actor_role: str
    actor: str
    comment: str | None
    occurred_at: datetime
