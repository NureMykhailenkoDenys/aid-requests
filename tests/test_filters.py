"""Зріз D: фільтри й подання термінових запитів (US-08), предикати мікроексперименту.

Перевірки предикатів однакові для обох полів."""
import pytest

from app.services import matches_status, matches_urgency

REQUEST = {"id": 1, "title": "Теплі ковдри", "status": "PACKED", "urgency": "high"}
CASES = [(matches_status, "PACKED", "NEW"), (matches_urgency, "high", "low")]


@pytest.mark.parametrize("matches, same, other", CASES)
def test_predicate_none_means_no_filter(matches, same, other):
    assert matches(REQUEST, None) is True


@pytest.mark.parametrize("matches, same, other", CASES)
def test_predicate_exact_match(matches, same, other):
    assert matches(REQUEST, same) is True
    assert matches(REQUEST, other) is False
    assert matches(REQUEST, same.swapcase()) is False


@pytest.mark.parametrize("matches, same, other", CASES)
def test_predicate_does_not_modify_input(matches, same, other):
    request = dict(REQUEST)
    matches(request, same)
    matches(request, other)
    assert request == REQUEST


STEPS = {"NEW": [], "APPROVED": ["APPROVED"], "PACKED": ["APPROVED", "PACKED"],
         "DELIVERED": ["APPROVED", "PACKED", "DELIVERED"], "REJECTED": ["REJECTED"]}


@pytest.fixture
def make_with(client, make):
    def _make_with(status, urgency=None):
        request_id = make()["id"]
        body = {"responsible_id": 1, **({"urgency": urgency} if urgency else {})}
        assert client.patch(f"/requests/{request_id}", json=body).status_code == 200
        for step in STEPS[status]:
            r = client.patch(f"/requests/{request_id}/status", json={"status": step, "volunteer_id": 1})
            assert r.status_code == 200
        return request_id
    return _make_with


def ids(client, query):
    r = client.get(f"/requests{query}")
    assert r.status_code == 200
    return [i["id"] for i in r.json()]


def test_filters_and_intersection(client, make_with):  # T04, T05, T06, AC-08-01
    new_high, new_low, approved_high = (make_with("NEW", "high"), make_with("NEW", "low"),
                                        make_with("APPROVED", "high"))
    assert ids(client, "?status=NEW") == [new_high, new_low]
    assert ids(client, "?urgency=high") == [new_high, approved_high]
    assert ids(client, "?status=NEW&urgency=high") == [new_high]
    assert ids(client, "") == [new_high, new_low, approved_high]


def test_filter_status_empty_list(client, make_with):  # T04, AC-08-02
    make_with("NEW")
    assert ids(client, "?status=PACKED") == []


@pytest.mark.parametrize("query", ["urgency=urgent", "urgency=HIGH", "status=new", "view=foo", "urgency="])
def test_filter_invalid_value_422(client, query):  # T05, AC-08-03
    assert client.get(f"/requests?{query}").status_code == 422


def test_view_urgent(client, make_with):  # T06, AC-08-04
    high = {status: make_with(status, "high") for status in STEPS}
    make_with("NEW", "low")
    make_with("NEW")
    assert ids(client, "?view=urgent") == [high["NEW"], high["APPROVED"], high["PACKED"]]
    assert ids(client, "?view=urgent&status=NEW") == [high["NEW"]]
    assert len(ids(client, "?view=all")) == 7
