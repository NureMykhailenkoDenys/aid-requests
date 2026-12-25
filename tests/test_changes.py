"""Зріз B: зміни й стани (US-03, US-04, US-06)."""
from concurrent.futures import ThreadPoolExecutor

import pytest

STATUSES = ["NEW", "APPROVED", "PACKED", "DELIVERED", "REJECTED"]
# шлях з NEW до кожного статусу
PATHS = {
    "NEW": [],
    "APPROVED": ["APPROVED"],
    "PACKED": ["APPROVED", "PACKED"],
    "DELIVERED": ["APPROVED", "PACKED", "DELIVERED"],
    "REJECTED": ["REJECTED"],
}
ALLOWED = {("NEW", "APPROVED"), ("NEW", "REJECTED"), ("APPROVED", "PACKED"),
           ("APPROVED", "REJECTED"), ("PACKED", "DELIVERED")}


def set_status(client, request_id, status, volunteer_id=1):
    return client.patch(f"/requests/{request_id}/status",
                        json={"status": status, "volunteer_id": volunteer_id})


def read(client, request_id):
    return client.get(f"/requests/{request_id}").json()


@pytest.fixture
def make_in(client, make):
    """Запит із відповідальним 1, доведений до потрібного статусу."""
    def _make_in(status):
        request_id = make()["id"]
        r = client.patch(f"/requests/{request_id}", json={"responsible_id": 1})
        assert r.status_code == 200, r.text
        for step in PATHS[status]:
            r = set_status(client, request_id, step)
            assert r.status_code == 200, r.text
        return read(client, request_id)
    return _make_in


def test_assign_and_unassign(client, make):  # T08, AC-03-01, AC-03-02
    url = f"/requests/{make()['id']}"
    for value in (2, None):
        r = client.patch(url, json={"responsible_id": value})
        assert r.status_code == 200
        assert r.json()["responsible_id"] == value
        assert client.get(url).json() == r.json()


@pytest.mark.parametrize("value", [0, 4, "2", True])
def test_assign_unknown_volunteer_422(client, make_in, value):  # T08, AC-03-03
    before = make_in("NEW")
    r = client.patch(f"/requests/{before['id']}", json={"responsible_id": value})
    assert r.status_code == 422
    assert read(client, before["id"]) == before


def test_patch_partial(client, make):  # T07, AC-04-01
    url = f"/requests/{make()['id']}"
    before = client.patch(url, json={"category": "food"}).json()
    assert before["category"] == "food" and before["urgency"] is None
    for _ in range(2):  # повтор тих самих значень теж 200
        r = client.patch(url, json={"urgency": "high"})
        assert r.status_code == 200
        assert r.json() == {**before, "urgency": "high"}
        assert client.get(url).json() == r.json()


@pytest.mark.parametrize("body", [
    {"urgency": "high", "category": None},
    {"category": "food", "urgency": None},
    {"category": "food", "responsible_id": 4},
    {"urgency": "high", "status": "APPROVED"},
])
def test_patch_atomic_on_null(client, make, body):  # T07, AC-04-02
    before = make()
    assert client.patch(f"/requests/{before['id']}", json=body).status_code == 422
    assert read(client, before["id"]) == before


@pytest.mark.parametrize("body", [
    {}, {"status": "APPROVED"}, {"title": "Нова назва"}, {"foo": 1}, {"description": "x"},
    {"items": []}, {"author_id": 2}, {"id": 5}, {"created_at": "2020-01-01T00:00:00Z"},
    {"category": "FOOD"}, {"urgency": "urgent"}, [],
])
def test_patch_rejects_bad_body(client, make, body):  # T14, AC-04-03
    before = make()
    r = client.patch(f"/requests/{before['id']}", json=body)
    assert r.status_code == 422
    assert r.json()["detail"]
    assert read(client, before["id"]) == before


@pytest.mark.parametrize("status", ["DELIVERED", "REJECTED"])
def test_patch_completed_conflict(client, make_in, status):  # T07, T08, AC-03-04, AC-04-04
    before = make_in(status)
    url = f"/requests/{before['id']}"
    for body in ({"category": "clothes"}, {"urgency": "low"}, {"responsible_id": 2},
                 {"responsible_id": 1}, {"responsible_id": None}):
        r = client.patch(url, json=body)
        assert r.status_code == 409, body
        assert r.json()["detail"]
    assert read(client, before["id"]) == before
    assert client.patch(url, json={}).status_code == 422  # форма раніше за стан


def test_status_forward_path(client, make_in):  # T09, AC-06-01
    request_id = make_in("NEW")["id"]
    for status in ("APPROVED", "PACKED", "DELIVERED"):
        r = set_status(client, request_id, status)
        assert r.status_code == 200
        assert r.json()["status"] == status
        assert read(client, request_id) == r.json()


def test_delivered_cannot_reopen(client, make_in):  # T10, AC-06-02
    before = make_in("DELIVERED")
    r = set_status(client, before["id"], "NEW")
    assert r.status_code == 409
    assert r.json() == {"detail": "Transition DELIVERED -> NEW is not allowed"}
    assert read(client, before["id"]) == before


@pytest.mark.parametrize("status", STATUSES)
def test_status_repeat_is_ok(client, make_in, status):  # T09, AC-06-03
    before = make_in(status)
    r = set_status(client, before["id"], status)
    assert r.status_code == 200
    assert r.json() == before == read(client, before["id"])


def test_status_only_by_responsible(client, make, make_in):  # T10, AC-06-04
    forbidden = {"detail": "Only the responsible volunteer can change status"}
    # без відповідального, чужий відповідальний, завершений запит (403 раніше за 409)
    for before, volunteer_id in ((make(), 2), (make_in("NEW"), 2), (make_in("DELIVERED"), 2)):
        r = set_status(client, before["id"], "APPROVED", volunteer_id)
        assert r.status_code == 403
        assert r.json() == forbidden
        assert read(client, before["id"]) == before
    assert set_status(client, 999, "APPROVED").status_code == 404
    assert client.patch("/requests/999", json={"urgency": "low"}).status_code == 404
    assert set_status(client, 999, "approved").status_code == 422  # форма раніше за існування
    assert set_status(client, 999, "APPROVED", 4).status_code == 422
    assert client.patch("/requests/999/status", json={"status": "NEW"}).status_code == 422


def test_reject_from_approved_not_packed(client, make_in):  # T10, AC-06-05
    approved, packed = make_in("APPROVED"), make_in("PACKED")
    assert set_status(client, approved["id"], "REJECTED").status_code == 200
    assert set_status(client, packed["id"], "REJECTED").status_code == 409
    assert read(client, packed["id"]) == packed


@pytest.mark.parametrize("new", STATUSES)
@pytest.mark.parametrize("current", STATUSES)
def test_transition_matrix(client, make_in, current, new):  # T09, T10, розділ 5.1
    before = make_in(current)
    ok = current == new or (current, new) in ALLOWED
    assert set_status(client, before["id"], new).status_code == (200 if ok else 409)
    assert read(client, before["id"])["status"] == (new if ok else current)


def test_concurrent_status_changes(client, make_in):  # V-05: перевірка і запис неподільні
    for _ in range(10):
        request_id = make_in("APPROVED")["id"]
        with ThreadPoolExecutor(2) as pool:
            codes = pool.map(lambda s: set_status(client, request_id, s).status_code, ["PACKED", "REJECTED"])
        assert sorted(codes) == [200, 409]
