"""Зріз C: коментарі (US-07)."""
import re

import pytest


def test_add_comments_and_list(client, make):  # T11, AC-07-01
    first, other = make(), make()
    url = f"/requests/{first['id']}/comments"
    assert client.get(url).json() == []
    sent = [{"author_id": 1, "text": "Зібрали половину"}, {"author_id": 3, "text": "Решта завтра"}]
    for body in sent:
        r = client.post(url, json=body)
        assert r.status_code == 201
        assert r.json()["request_id"] == first["id"]
        assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", r.json()["created_at"])
    comments = client.get(url).json()
    assert [{k: c[k] for k in ("author_id", "text")} for c in comments] == sent
    assert client.get(f"/requests/{other['id']}/comments").json() == []


@pytest.mark.parametrize("body, code", [
    ({"author_id": 1, "text": ""}, 422),
    ({"author_id": 1, "text": "  \n "}, 422),
    ({"author_id": 1, "text": "x" * 1001}, 422),
    ({"author_id": 4, "text": "ок"}, 422),
    ({"text": "ок"}, 422),
    ({"author_id": 1, "text": "ок", "created_at": "2020-01-01T00:00:00Z"}, 422),
    ({"author_id": 1, "text": "  " + "x" * 1000 + "  "}, 201),
])
def test_comment_invalid_422(client, make, body, code):  # T11, AC-07-02
    url = f"/requests/{make()['id']}/comments"
    assert client.post(url, json=body).status_code == code
    assert len(client.get(url).json()) == (code == 201)


def test_comment_unknown_request_404(client):  # T12, AC-07-03
    assert client.post("/requests/999/comments", json={"author_id": 1, "text": "ок"}).status_code == 404
    assert client.get("/requests/999/comments").status_code == 404


@pytest.mark.parametrize("path", [["REJECTED"], ["APPROVED", "PACKED", "DELIVERED"]])
def test_comment_on_completed_allowed(client, make, path):  # T12, AC-07-04
    url = f"/requests/{make()['id']}"
    client.patch(url, json={"responsible_id": 1})
    for status in path:
        assert client.patch(f"{url}/status", json={"status": status, "volunteer_id": 1}).status_code == 200
    r = client.post(f"{url}/comments", json={"author_id": 2, "text": "Дякуємо"})
    assert r.status_code == 201
