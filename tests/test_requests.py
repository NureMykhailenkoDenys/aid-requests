"""Зріз A: створення й читання (US-01, US-02)."""
import re

import pytest
from fastapi.testclient import TestClient

from app.main import create_app

ITEM = {"name": "Ковдра", "quantity": 20, "unit": "pcs"}
BODY = {"title": "Теплі ковдри", "author_id": 1, "items": [ITEM]}


def test_create_minimal_defaults(client):  # T01, AC-01-01
    r = client.post("/requests", json=BODY)
    assert r.status_code == 201
    request = r.json()
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", request.pop("created_at"))
    assert request == {
        "id": 1, "title": "Теплі ковдри", "description": "", "items": [{"id": 1, **ITEM}],
        "status": "NEW", "category": None, "urgency": None, "responsible_id": None, "author_id": 1}


@pytest.mark.parametrize("length, code", [(2, 422), (3, 201), (120, 201), (121, 422)])
def test_title_length_boundaries(client, length, code):  # T02, AC-01-02
    r = client.post("/requests", json={**BODY, "title": "  " + "x" * length + "  "})
    assert r.status_code == code
    titles = [i["title"] for i in client.get("/requests").json()]
    assert titles == (["x" * length] if code == 201 else [])


def test_description_is_not_trimmed(client):  # П-02
    r = client.post("/requests", json={**BODY, "description": "  до п'ятниці  "})
    assert r.json()["description"] == "  до п'ятниці  "
    assert client.post("/requests", json={**BODY, "description": "x" * 2000}).status_code == 201
    assert client.post("/requests", json={**BODY, "description": "x" * 2001}).status_code == 422


@pytest.mark.parametrize("items", [
    [],
    [ITEM, {**ITEM, "quantity": 0}],
    [ITEM, {**ITEM, "quantity": 100_001}],
    [ITEM, {**ITEM, "quantity": "5"}],
    [ITEM, {**ITEM, "quantity": True}],
    [ITEM, {**ITEM, "unit": "box"}],
    [ITEM, {**ITEM, "name": "   "}],
    [ITEM, {**ITEM, "price": 10}],
    [ITEM] * 51,
])
def test_items_validation_creates_nothing(client, items):  # T02, AC-01-03
    assert client.post("/requests", json={**BODY, "items": items}).status_code == 422
    assert client.get("/requests").json() == []


@pytest.mark.parametrize("field, value", [
    ("status", "APPROVED"), ("category", "food"), ("urgency", "high"), ("responsible_id", 1),
    ("id", 5), ("created_at", "2020-01-01T00:00:00Z")])
def test_create_rejects_system_fields(client, field, value):  # T14, AC-01-04
    assert client.post("/requests", json={**BODY, field: value}).status_code == 422
    assert client.get("/requests").json() == []


@pytest.mark.parametrize("author_id", [0, 4, None, "1", True])
def test_create_unknown_author_422(client, author_id):
    assert client.post("/requests", json={**BODY, "author_id": author_id}).status_code == 422


@pytest.mark.parametrize("raw", [
    b'{"title": "\\ud800\\ud800\\ud800", "author_id": 1, "items": []}',
    b'{"title": "abc", "author_id": 1, "description": "\\ud800",'
    b' "items": [{"name": "a", "quantity": 1, "unit": "pcs"}]}',
    b'{"title": "abc", "author_id": NaN, "items": []}',
    b'{"\\ud800": 1}', b"[]", b"{"])
def test_malformed_body_is_422_without_input(client, raw):  # NFR-02
    r = client.post("/requests", content=raw, headers={"Content-Type": "application/json"})
    assert r.status_code == 422
    assert all(set(e) == {"loc", "msg", "type"} for e in r.json()["detail"])


def test_data_survives_restart(client, db_path, make):  # T13, AC-01-05
    request = make(items=[ITEM, {"name": "Подушка", "quantity": 5, "unit": "set"}])
    with TestClient(create_app(db_path)) as restarted:
        assert restarted.get(f"/requests/{request['id']}").json() == request


def test_list_in_creation_order(client, make):  # T03, AC-02-01
    first, second = make(title="Перший запит"), make(title="Другий запит")
    r = client.get("/requests")
    assert (r.status_code, r.json()) == (200, [first, second])


def test_items_order_kept(client, make):  # T03, AC-02-02
    names = ["Ямкова лопата", "Аптечка"]
    request = make(items=[{"name": n, "quantity": 1, "unit": "pcs"} for n in names])
    r = client.get(f"/requests/{request['id']}")
    assert r.status_code == 200
    assert [i["name"] for i in r.json()["items"]] == names


def test_get_unknown_request_404(client):  # T03, AC-02-03
    r = client.get("/requests/999")
    assert (r.status_code, r.json()) == (404, {"detail": "Request not found"})


@pytest.mark.parametrize("request_id", ["0", "-1", "abc", str(2**63)])
def test_invalid_id_422(client, request_id):  # V-04
    assert client.get(f"/requests/{request_id}").status_code == 422
