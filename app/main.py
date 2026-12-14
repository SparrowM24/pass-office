from datetime import date, datetime
from uuid import UUID

from fastapi import Depends, FastAPI, Header, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.db import SessionLocal
from app.errors import AppError
from app.models import STATUSES, History, PassRequest, now, number_seq
from app.schemas import (
    ActionIn,
    ActionsOut,
    HistoryOut,
    PassRequestCreate,
    PassRequestList,
    PassRequestOut,
)
from app.states import state_for

app = FastAPI(title="Бюро пропусков")
P = "/api/v1/pass-requests"


def get_db():
    with SessionLocal() as session:
        yield session


# ---------- единый формат ошибок ----------
@app.exception_handler(AppError)
async def app_error_handler(_: Request, exc: AppError):
    return JSONResponse(
        status_code=exc.status_code, content={"error": exc.error, "detail": exc.detail}
    )


@app.exception_handler(RequestValidationError)
async def validation_handler(_: Request, exc: RequestValidationError):
    detail = "; ".join(
        f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors()
    )
    return JSONResponse(
        status_code=422, content={"error": "validation_error", "detail": detail}
    )


@app.exception_handler(StarletteHTTPException)
async def http_handler(_: Request, exc: StarletteHTTPException):
    code = "not_found" if exc.status_code == 404 else "http_error"
    return JSONResponse(
        status_code=exc.status_code, content={"error": code, "detail": str(exc.detail)}
    )


# ---------- вспомогательное ----------
def get_or_404(db: Session, item_id: UUID, lock: bool = False) -> PassRequest:
    req = db.get(PassRequest, item_id, with_for_update=lock)
    if req is None:
        raise AppError(404, "not_found", "Заявка на пропуск не найдена")
    return req


# ---------- эндпоинты ----------
@app.get("/health")
def health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        return JSONResponse(status_code=503, content={"status": "error", "db": "down"})
    return {"status": "ok", "db": "ok"}


@app.post(P, response_model=PassRequestOut, status_code=201)
def create_item(
    body: PassRequestCreate,
    x_role: str = Header(...),
    x_actor: str = Header("anonymous"),
    db: Session = Depends(get_db),
):
    if x_role != "host":
        raise AppError(403, "forbidden", "Создавать заявку может только роль host")
    num = db.execute(select(number_seq.next_value())).scalar_one()
    req = PassRequest(number=f"PASS-{num:06d}", status="draft", **body.model_dump())
    db.add(req)
    db.flush()
    db.add(
        History(
            request_id=req.id,
            action="create",
            from_status=None,
            to_status="draft",
            actor_role=x_role,
            actor=x_actor,
        )
    )
    db.commit()
    return req


@app.get(P, response_model=PassRequestList)
def list_items(
    status: list[str] | None = Query(None),
    created_from: datetime | None = None,
    created_to: datetime | None = None,
    visitor_name: str | None = None,
    host_name: str | None = None,
    visit_date: date | None = None,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    conds = []
    if status:
        bad = [s for s in status if s not in STATUSES]
        if bad:
            raise AppError(422, "validation_error", f"Неизвестный статус: {bad}")
        conds.append(PassRequest.status.in_(status))
    if created_from:
        conds.append(PassRequest.created_at >= created_from)
    if created_to:
        conds.append(PassRequest.created_at <= created_to)
    if visitor_name:
        conds.append(PassRequest.visitor_name.ilike(f"%{visitor_name}%"))
    if host_name:
        conds.append(PassRequest.host_name.ilike(f"%{host_name}%"))
    if visit_date:
        conds.append(PassRequest.visit_date == visit_date)
    total = db.execute(
        select(func.count()).select_from(PassRequest).where(*conds)
    ).scalar_one()
    items = (
        db.execute(
            select(PassRequest)
            .where(*conds)
            .order_by(PassRequest.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        .scalars()
        .all()
    )
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@app.get(P + "/{item_id}", response_model=PassRequestOut)
def get_item(item_id: UUID, db: Session = Depends(get_db)):
    return get_or_404(db, item_id)


@app.get(P + "/{item_id}/actions", response_model=ActionsOut)
def list_actions(
    item_id: UUID, x_role: str = Header(...), db: Session = Depends(get_db)
):
    req = get_or_404(db, item_id)
    return {
        "role": x_role,
        "status": req.status,
        "actions": state_for(req).available(x_role),
    }


@app.post(P + "/{item_id}/actions/{action}", response_model=PassRequestOut)
def do_action(
    item_id: UUID,
    action: str,
    body: ActionIn | None = None,
    x_role: str = Header(...),
    x_actor: str = Header("anonymous"),
    db: Session = Depends(get_db),
):
    req = get_or_404(db, item_id, lock=True)
    data = body.model_dump(exclude_unset=True) if body else {}
    old_status = req.status
    new_status = state_for(req).perform(action, x_role, data)
    req.status = new_status
    req.updated_at = now()
    db.add(
        History(
            request_id=req.id,
            action=action,
            from_status=old_status,
            to_status=new_status,
            actor_role=x_role,
            actor=x_actor,
            comment=data.get("comment"),
        )
    )
    db.commit()  # поля, статус и история — одной транзакцией
    return req


@app.get(P + "/{item_id}/history", response_model=list[HistoryOut])
def get_history(item_id: UUID, db: Session = Depends(get_db)):
    get_or_404(db, item_id)
    return (
        db.execute(
            select(History)
            .where(History.request_id == item_id)
            .order_by(History.occurred_at)
        )
        .scalars()
        .all()
    )
