"""Власні наскрізні сценарії учасників (ЛР3)."""


def test_urgent_view_follows_status(client, make):  # AC-08-04: зрізи B і D разом
    first, second = make(title="Аптечки")["id"], make(title="Генератор")["id"]
    for request_id in (first, second):
        client.patch(f"/requests/{request_id}", json={"urgency": "high", "responsible_id": 1})

    def urgent():
        return [r["id"] for r in client.get("/requests?view=urgent").json()]

    for status in ("APPROVED", "PACKED"):
        client.patch(f"/requests/{first}/status", json={"status": status, "volunteer_id": 1})
        assert urgent() == [first, second]
    client.patch(f"/requests/{first}/status", json={"status": "DELIVERED", "volunteer_id": 1})
    assert urgent() == [second]
    client.patch(f"/requests/{second}", json={"urgency": "low"})
    assert urgent() == []


def test_comment_error_order(client, make):  # розділ 7: форма (422) перевіряється до існування (404)
    bad, good = {"author_id": 1, "text": " "}, {"author_id": 1, "text": "ок"}
    assert client.post("/requests/999/comments", json=bad).status_code == 422
    assert client.post("/requests/999/comments", json=good).status_code == 404
    url = f"/requests/{make()['id']}/comments"
    assert client.post(url, json=bad).status_code == 422
    assert client.get(url).json() == []


def test_errors_reveal_no_internals(client, make):  # NFR-02
    url = f"/requests/{make()['id']}"
    client.patch(url, json={"responsible_id": 1})
    responses = {
        422: client.patch(url, json={"urgency": "' OR 1=1 --"}),
        404: client.get("/requests/999"),
        403: client.patch(f"{url}/status", json={"status": "APPROVED", "volunteer_id": 2}),
        409: client.patch(f"{url}/status", json={"status": "DELIVERED", "volunteer_id": 1}),
    }
    for code, r in responses.items():
        assert r.status_code == code
        assert set(r.json()) == {"detail"}
        assert not any(word in r.text for word in ("Traceback", "sqlite", "SELECT", "UPDATE", ".py", "OR 1=1"))
