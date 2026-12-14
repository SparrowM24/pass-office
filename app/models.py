import uuid
from datetime import date, datetime, timezone

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Sequence,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

STATUSES = [
    "draft",
    "submitted",
    "checking",
    "on_rework",
    "approved",
    "issued",
    "rejected",
    "expired",
    "cancelled",
]
FINAL_STATUSES = ["issued", "rejected", "expired", "cancelled"]
BRANCH_RESULTS = ["pending", "approved", "rejected"]


def now() -> datetime:
    return datetime.now(timezone.utc)


def _in(column: str, values: list[str]) -> str:
    return f"{column} IN (" + ", ".join(f"'{v}'" for v in values) + ")"


class Base(DeclarativeBase):
    pass


number_seq = Sequence("pass_request_number_seq", metadata=Base.metadata)


class PassRequest(Base):
    __tablename__ = "pass_requests"
    __table_args__ = (
        CheckConstraint(_in("status", STATUSES), name="ck_pass_requests_status"),
        CheckConstraint(
            _in("security_result", BRANCH_RESULTS), name="ck_pass_requests_security"
        ),
        CheckConstraint(
            _in("office_result", BRANCH_RESULTS), name="ck_pass_requests_office"
        ),
        CheckConstraint("visitor_count >= 1", name="ck_pass_requests_count"),
        Index("ix_pass_requests_status", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    number: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=now, onupdate=now
    )

    visitor_name: Mapped[str] = mapped_column(String(200), nullable=False)
    visitor_company: Mapped[str | None] = mapped_column(String(200))
    purpose: Mapped[str] = mapped_column(String(500), nullable=False)
    visit_date: Mapped[date] = mapped_column(Date, nullable=False)
    host_name: Mapped[str] = mapped_column(String(200), nullable=False)
    visitor_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    has_vehicle: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    vehicle_number: Mapped[str | None] = mapped_column(String(20))

    # результаты параллельных веток проверки и факт прибытия посетителя
    security_result: Mapped[str] = mapped_column(
        String(10), nullable=False, default="pending"
    )
    office_result: Mapped[str] = mapped_column(
        String(10), nullable=False, default="pending"
    )
    arrived: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class History(Base):
    __tablename__ = "pass_request_history"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    request_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("pass_requests.id"), nullable=False, index=True
    )
    action: Mapped[str] = mapped_column(String(40), nullable=False)
    from_status: Mapped[str | None] = mapped_column(String(20))
    to_status: Mapped[str] = mapped_column(String(20), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(20), nullable=False)
    actor: Mapped[str] = mapped_column(String(200), nullable=False)
    comment: Mapped[str | None] = mapped_column(Text)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=now
    )
