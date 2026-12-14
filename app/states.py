"""Паттерн «Состояние»: один класс на состояние заявки на пропуск.

rules: действие -> (роли, имя метода-обработчика).
Обработчик проверяет условия перехода, меняет поля заявки и возвращает новый статус.
"""

from datetime import date

from app.errors import AppError
from app.models import PassRequest

ROLES = {"host", "pass_office", "security", "visitor", "system"}

EDITABLE = (
    "visitor_name",
    "visitor_company",
    "purpose",
    "visit_date",
    "host_name",
    "visitor_count",
    "has_vehicle",
    "vehicle_number",
)


def need_comment(data: dict) -> None:
    if not (data.get("comment") or "").strip():
        raise AppError(422, "condition_failed", "Для действия нужен комментарий")


class State:
    code = ""
    rules: dict[str, tuple[set[str], str]] = {}

    def __init__(self, req: PassRequest):
        self.req = req

    def available(self, role: str) -> list[str]:
        return [a for a, (roles, _) in self.rules.items() if role in roles]

    def perform(self, action: str, role: str, data: dict) -> str:
        if action not in self.rules:
            raise AppError(
                409,
                "action_not_allowed",
                f"Действие '{action}' недопустимо в состоянии '{self.code}'",
            )
        roles, method = self.rules[action]
        if role not in roles:
            raise AppError(
                403, "forbidden", f"Роль '{role}' не может выполнить '{action}'"
            )
        return getattr(self, method)(data)

    # --- общие действия ---
    def cancel(self, data: dict) -> str:
        return "cancelled"

    def expire(self, data: dict) -> str:
        return "expired"

    def _apply(self, data: dict) -> None:
        for field in EDITABLE:
            if data.get(field) is not None:
                setattr(self.req, field, data[field])

    def _reset_branches(self) -> None:
        self.req.security_result = "pending"
        self.req.office_result = "pending"
        self.req.arrived = False


class Draft(State):
    code = "draft"
    rules = {
        "submit": ({"host"}, "submit"),
        "cancel": ({"host"}, "cancel"),
    }

    def submit(self, data: dict) -> str:
        self._apply(data)
        return "submitted"


class Submitted(State):
    code = "submitted"
    rules = {
        "start_check": ({"system"}, "start_check"),
        "cancel": ({"host"}, "cancel"),
        "expire": ({"system"}, "expire"),
    }

    def start_check(self, data: dict) -> str:
        self._reset_branches()
        return "checking"


class Checking(State):
    code = "checking"
    rules = {
        "security_approve": ({"security"}, "security_approve"),
        "office_approve": ({"pass_office"}, "office_approve"),
        "security_reject": ({"security"}, "security_reject"),
        "office_reject": ({"pass_office"}, "office_reject"),
        "request_rework": ({"security", "pass_office"}, "request_rework"),
        "cancel": ({"host"}, "cancel"),
        "expire": ({"system"}, "expire"),
    }

    def _join(self) -> str:
        # слияние параллельных веток: статус меняется, когда завершены обе
        if (
            self.req.security_result == "approved"
            and self.req.office_result == "approved"
        ):
            return "approved"
        return "checking"

    def security_approve(self, data: dict) -> str:
        r = self.req
        if r.security_result == "approved":
            raise AppError(409, "branch_done", "Проверка СБ уже выполнена")
        if r.has_vehicle and not r.vehicle_number:
            raise AppError(
                422, "condition_failed", "Для въезда авто нужен номер автомобиля"
            )
        if r.visitor_count > 5:
            need_comment(data)  # группа более 5 человек — нужно обоснование
        r.security_result = "approved"
        return self._join()

    def office_approve(self, data: dict) -> str:
        r = self.req
        if r.office_result == "approved":
            raise AppError(409, "branch_done", "Проверка бюро уже выполнена")
        if r.visit_date < date.today():
            raise AppError(422, "condition_failed", "Дата визита уже прошла")
        r.office_result = "approved"
        return self._join()

    def security_reject(self, data: dict) -> str:
        need_comment(data)
        self.req.security_result = "rejected"
        return "rejected"

    def office_reject(self, data: dict) -> str:
        need_comment(data)
        self.req.office_result = "rejected"
        return "rejected"

    def request_rework(self, data: dict) -> str:
        need_comment(data)
        return "on_rework"


class OnRework(State):
    code = "on_rework"
    rules = {
        "resubmit": ({"host"}, "resubmit"),
        "cancel": ({"host"}, "cancel"),
        "expire": ({"system"}, "expire"),
    }

    def resubmit(self, data: dict) -> str:
        self._apply(data)
        self._reset_branches()
        return "submitted"


class Approved(State):
    code = "approved"
    rules = {
        "confirm_arrival": ({"visitor"}, "confirm_arrival"),
        "issue": ({"pass_office"}, "issue"),
        "cancel": ({"host"}, "cancel"),
        "expire": ({"system"}, "expire"),
    }

    def confirm_arrival(self, data: dict) -> str:
        self.req.arrived = True
        return "approved"

    def issue(self, data: dict) -> str:
        if not self.req.arrived:
            raise AppError(
                422, "condition_failed", "Посетитель ещё не подтвердил прибытие"
            )
        return "issued"


class Issued(State):
    code = "issued"


class Rejected(State):
    code = "rejected"


class Expired(State):
    code = "expired"


class Cancelled(State):
    code = "cancelled"


STATES = {
    cls.code: cls
    for cls in (
        Draft,
        Submitted,
        Checking,
        OnRework,
        Approved,
        Issued,
        Rejected,
        Expired,
        Cancelled,
    )
}


def state_for(req: PassRequest) -> State:
    """Восстановить объект состояния по значению status."""
    return STATES[req.status](req)
