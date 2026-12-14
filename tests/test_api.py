import uuid

BASE = "/api/v1/pass-requests"
PAYLOAD = {
    "visitor_name": "Петров Пётр",
    "visitor_company": "ООО Ромашка",
    "purpose": "Переговоры",
    "visit_date": "2099-01-01",
    "host_name": "Иванов Иван",
    "visitor_count": 1,
    "has_vehicle": False,
}


def h(role: str) -> dict:
    return {"X-Role": role, "X-Actor": f"{role}-user"}


def create(client) -> str:
    r = client.post(BASE, json=PAYLOAD, headers=h("host"))
    assert r.status_code == 201
    return r.json()["id"]


def act(client, item_id, action, role, body=None):
    return client.post(
        f"{BASE}/{item_id}/actions/{action}", json=body or {}, headers=h(role)
    )


def test_create(client):
    r = client.post(BASE, json=PAYLOAD, headers=h("host"))
    assert r.status_code == 201
    data = r.json()
    assert data["status"] == "draft"
    assert data["number"].startswith("PASS-")
    history = client.get(f"{BASE}/{data['id']}/history").json()
    assert len(history) == 1
    assert history[0]["from_status"] is None and history[0]["to_status"] == "draft"


def test_action_submit_and_start_check(client):
    item_id = create(client)
    r = act(client, item_id, "submit", "host")
    assert r.status_code == 200 and r.json()["status"] == "submitted"
    r = act(client, item_id, "start_check", "system")
    assert r.json()["status"] == "checking"


def test_forbidden_role(client):
    item_id = create(client)
    r = act(client, item_id, "submit", "visitor")
    assert r.status_code == 403
    assert r.json()["error"] == "forbidden"


def test_action_not_allowed_in_state(client):
    item_id = create(client)
    r = act(client, item_id, "start_check", "system")
    assert r.status_code == 409
    assert set(r.json()) == {"error", "detail"}


def test_not_found(client):
    r = client.get(f"{BASE}/{uuid.uuid4()}")
    assert r.status_code == 404
    assert r.json()["error"] == "not_found"


def test_condition_failed(client):
    item_id = create(client)
    act(client, item_id, "submit", "host")
    act(client, item_id, "start_check", "system")
    r = act(client, item_id, "security_reject", "security")  # без комментария
    assert r.status_code == 422


def test_full_flow_to_issued(client):
    item_id = create(client)
    act(client, item_id, "submit", "host")
    act(client, item_id, "start_check", "system")
    assert act(client, item_id, "security_approve", "security").json()["status"] == "checking"
    assert act(client, item_id, "office_approve", "pass_office").json()["status"] == "approved"
    assert act(client, item_id, "issue", "pass_office").status_code == 422  # не прибыл
    act(client, item_id, "confirm_arrival", "visitor")
    assert act(client, item_id, "issue", "pass_office").json()["status"] == "issued"
    assert len(client.get(f"{BASE}/{item_id}/history").json()) == 7
    r = client.get(BASE, params={"status": ["issued"], "limit": 5})
    assert r.status_code == 200 and r.json()["total"] >= 1


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "db": "fail"}
