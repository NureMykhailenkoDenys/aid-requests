"""Прогалини T0 (ЛР3): апостроф, межі позицій, PATCH трьох полів, перепризначення. Чернетка AI після рев'ю."""
import pytest

ITEM = {"name": "Ковдра", "quantity": 20, "unit": "pcs"}
THREE_FIELDS = ("category", "urgency", "responsible_id")


def read(client, url):
    r = client.get(url)
    assert r.status_code == 200, r.text
    return r.json()


def patch(client, url, body):
    r = client.patch(url, json=body)
    assert r.status_code == 200, r.text


def set_status(client, url, status, volunteer_id):
    return client.patch(f"{url}/status", json={"status": status, "volunteer_id": volunteer_id})


def test_title_with_apostrophe(client, make):  # AC-01-06
    for title in ("Save button", "O'Brien", "П'ять наборів для сім’ї"):
        request = make(title=title)
        assert read(client, f"/requests/{request['id']}")["title"] == title


def test_item_and_comment_with_apostrophe(client, make):  # AC-01-06, AC-07-01
    name, text = "Взуття з м'якою устілкою", "Зв'язалися, об’єм уточнимо в п'ятницю"
    url = f"/requests/{make(items=[{**ITEM, 'name': name}])['id']}"
    r = client.post(f"{url}/comments", json={"author_id": 1, "text": text})
    assert r.status_code == 201, r.text
    assert [i["name"] for i in read(client, url)["items"]] == [name]
    assert [c["text"] for c in read(client, f"{url}/comments")] == [text]


def test_item_accepted_boundaries(client, make):  # AC-01-07
    items = [{**ITEM, "name": "  " + "н" * 120 + "  ", "quantity": 1},
             {**ITEM, "quantity": 100_000},
             *({**ITEM, "name": f"Позиція {n}"} for n in range(3, 51))]
    expected = [{**items[0], "name": "н" * 120}, *items[1:]]

    created = make(items=items)
    saved = read(client, f"/requests/{created['id']}")

    assert len(saved["items"]) == 50
    assert [{k: i[k] for k in ITEM} for i in saved["items"]] == expected


def test_item_name_121_is_rejected(client):  # AC-01-07
    body = {"title": "Теплі ковдри", "author_id": 1,
            "items": [ITEM, {**ITEM, "name": "н" * 121}]}

    r = client.post("/requests", json=body)

    assert r.status_code == 422
    assert read(client, "/requests") == []


@pytest.mark.parametrize("responsible_id, code", [(2, 200), (4, 422)],
                         ids=["all_valid", "last_invalid"])
def test_patch_three_fields(client, make, responsible_id, code):  # AC-04-05
    url = f"/requests/{make()['id']}"
    initial = {"category": "food", "urgency": "low", "responsible_id": 1}
    patch(client, url, initial)
    before = read(client, url)
    assert {k: before[k] for k in THREE_FIELDS} == initial

    change = {"category": "clothes", "urgency": "high", "responsible_id": responsible_id}
    r = client.patch(url, json=change)

    assert r.status_code == code, r.text
    after = read(client, url)
    expected = change if code == 200 else initial
    assert {k: after[k] for k in THREE_FIELDS} == expected
    assert after == {**before, **expected}


@pytest.mark.parametrize("steps, target", [([], "APPROVED"), (["APPROVED"], "PACKED")],
                         ids=["from_new", "from_approved"])
def test_status_right_moves_to_new_responsible(client, make, steps, target):  # AC-06-06
    url = f"/requests/{make()['id']}"
    patch(client, url, {"responsible_id": 1})
    for step in steps:
        r = set_status(client, url, step, 1)
        assert r.status_code == 200, r.text
    patch(client, url, {"responsible_id": 2})
    before = read(client, url)

    r = set_status(client, url, target, 1)
    assert r.status_code == 403
    assert r.json() == {"detail": "Only the responsible volunteer can change status"}
    assert read(client, url) == before

    r = set_status(client, url, target, 2)
    assert r.status_code == 200, r.text
    assert read(client, url) == {**before, "status": target}


def test_status_right_is_lost_after_unassign(client, make):  # AC-06-06
    url = f"/requests/{make()['id']}"
    patch(client, url, {"responsible_id": 1})
    patch(client, url, {"responsible_id": None})
    before = read(client, url)

    r = set_status(client, url, "APPROVED", 1)

    assert r.status_code == 403
    assert r.json() == {"detail": "Only the responsible volunteer can change status"}
    assert read(client, url) == before
