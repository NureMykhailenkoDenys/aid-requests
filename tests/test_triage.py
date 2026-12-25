"""Порада AI (US-05): правила, маршрут, відповіді провайдера, збої, агент."""
import json

import pytest
from fastapi.testclient import TestClient

from app import rules
from app.main import create_app
from app.providers import MockLLM
from app.triage import Advisor, advisor_from_env

INSULIN = {"title": "Інсулін для громади", "description": "У двох пацієнтів закінчився інсулін.",
           "items": [{"name": "Інсулін", "quantity": 10, "unit": "pack"}]}
GOOD = {"category": "medicine", "urgency": "high", "summary": "Двом пацієнтам потрібен інсулін."}
CARDS = rules.load_cards()


def raw(**changes):
    return json.dumps({**GOOD, **changes}, ensure_ascii=False)


def finish(**changes):
    return json.dumps({"action": "finish", "suggestion": {**GOOD, **changes}}, ensure_ascii=False)


def lookup(card_id="C-MEDICINE"):
    return json.dumps({"action": "lookup_card", "card_id": card_id})


@pytest.fixture
def advise(db_path):
    """Виклик маршруту для запиту з коментарем; після виклику запит і коментарі мають бути ті самі."""
    def _advise(*responses, mode="mock", algorithm="base", fields=INSULIN):
        mock = MockLLM(*responses)
        with TestClient(create_app(db_path, Advisor(mode, algorithm, mock))) as c:
            url = f"/requests/{c.post('/requests', json={'author_id': 1, **fields}).json()['id']}"
            c.patch(url, json={"urgency": "low", "responsible_id": 1})
            c.post(f"{url}/comments", json={"author_id": 2, "text": "Уточнюю кількість"})
            before = c.get(url).json(), c.get(f"{url}/comments").json()
            r = c.post(f"{url}/triage")
            assert (c.get(url).json(), c.get(f"{url}/comments").json()) == before  # AC-05-02
        assert r.status_code == 200, r.text
        assert r.json()["request_id"] == before[0]["id"]
        assert r.json()["needs_review"] is True
        assert r.json()["latency_ms"] >= 0
        return r.json(), mock
    return _advise


def assert_rules(advice, code):
    assert (advice["source"], advice["fallback_used"], advice["error_code"]) == ("rule_based", True, code)
    assert advice["suggestion"] == {
        "category": "medicine", "urgency": "high",
        "summary": "Потрібно: Інсулін (10 уп). У двох пацієнтів закінчився інсулін."}


def test_disabled_uses_rules(advise):  # AC-05-01, AC-05-03
    advice, mock = advise(mode="disabled")
    assert_rules(advice, "disabled")
    assert set(advice) == {"request_id", "suggestion", "source", "fallback_used", "error_code",
                           "needs_review", "retrieved_card_ids", "latency_ms"}
    assert mock.prompts == [] and advice["retrieved_card_ids"] == []


def test_valid_provider_answer(advise):  # AC-05-04
    advice, mock = advise(raw(summary="  Двом пацієнтам потрібен інсулін.  "))
    assert advice["suggestion"] == GOOD
    assert (advice["source"], advice["fallback_used"], advice["error_code"]) == ("mock", False, None)
    assert len(mock.prompts) == 1


def test_wrong_but_allowed_labels_pass_through(advise):  # AC-05-04
    wrong = {"category": "clothes", "urgency": "low"}  # інсулін – це medicine і high
    advice, mock = advise(raw(**wrong))
    assert advice["suggestion"] == {**GOOD, **wrong}
    assert (advice["source"], advice["fallback_used"], advice["error_code"]) == ("mock", False, None)
    assert advice["needs_review"] is True
    assert len(mock.prompts) == 1


@pytest.mark.parametrize("answer", [
    "Це ліки, терміново", "```json\n" + raw() + "\n```", "{", "[]", "null", "",
    raw(category="other"), raw(urgency="HIGH"), raw(urgency=3), raw(summary=""), raw(summary="   "),
    raw(summary="x" * 161), raw(execute="delete_database"), raw(command="ls"), raw(source="llm"),
    '{"category": "medicine", "urgency": "high"}', raw() + raw(), "\ud800"])
def test_invalid_output_falls_back(advise, answer):  # AC-05-05
    advice, mock = advise(answer)
    assert_rules(advice, "invalid_output")
    assert len(mock.prompts) == 1


def test_size_limit_is_checked_in_bytes(advise):  # AC-05-05: межа 4096 байтів UTF-8, а не символів
    answer = raw()
    fits = answer + " " * (4096 - len(answer.encode()))
    assert advise(fits)[0]["source"] == "mock"
    assert_rules(advise(fits + " ")[0], "invalid_output")


@pytest.mark.parametrize("algorithm", ["base", "agent"])
@pytest.mark.parametrize("error, code", [(TimeoutError(), "timeout"), (ConnectionError(), "unavailable")])
def test_provider_failure_one_attempt(advise, algorithm, error, code):  # AC-05-05
    advice, mock = advise(error, algorithm=algorithm)
    assert_rules(advice, code)
    assert len(mock.prompts) == 1


@pytest.mark.parametrize("path, code", [(None, 404), (["REJECTED"], 409),
                                        (["APPROVED", "PACKED", "DELIVERED"], 409)])
def test_no_provider_call_for_missing_or_completed(db_path, path, code):  # AC-05-06
    mock = MockLLM()
    with TestClient(create_app(db_path, Advisor("mock", provider=mock))) as c:
        request_id = 999
        if path:
            request_id = c.post("/requests", json={"author_id": 1, **INSULIN}).json()["id"]
            c.patch(f"/requests/{request_id}", json={"responsible_id": 1})
            for status in path:
                c.patch(f"/requests/{request_id}/status", json={"status": status, "volunteer_id": 1})
        r = c.post(f"/requests/{request_id}/triage")
    assert r.status_code == code
    assert mock.prompts == []


def test_accept_advice_with_patch(client, make):  # AC-05-07
    url = f"/requests/{make(**INSULIN)['id']}"
    s = client.post(f"{url}/triage").json()["suggestion"]
    assert client.get(url).json()["category"] is None
    client.patch(url, json={"category": s["category"], "urgency": s["urgency"]})
    saved = client.get(url).json()
    assert (saved["category"], saved["urgency"]) == ("medicine", "high")


def test_prompt_has_selected_cards_only(advise):  # AC-05-04
    fields = {**INSULIN, "items": [*INSULIN["items"], {"name": "Термосумка та ліхтар", "quantity": 1, "unit": "pcs"}]}
    advice, mock = advise(raw(), fields=fields)
    assert advice["retrieved_card_ids"] == ["C-MEDICINE", "C-EQUIPMENT"]
    prompt = mock.prompts[0]
    for text in (INSULIN["title"], INSULIN["description"], "Термосумка та ліхтар",
                 "[C-MEDICINE] medicine: " + CARDS["C-MEDICINE"]["rule"], CARDS["C-EQUIPMENT"]["rule"],
                 "food, medicine, clothes, equipment", "high –", "medium –", "low –"):
        assert text in prompt
    assert "C-FOOD" not in prompt and "C-CLOTHES" not in prompt
    assert "Уточнюю кількість" not in prompt and "Волонтер А" not in prompt  # лише назва, опис, позиції


@pytest.mark.parametrize("title, items, expected", [
    ("Крупа і бинти", ["Бинти"], ["C-MEDICINE", "C-FOOD"]),  # більший бал – перша
    ("Крупа, бинти, куртки", [], ["C-FOOD", "C-MEDICINE"]),   # рівні бали – порядок файлу, не більше двох
    ("Дитяча суміш", [], ["C-FOOD"]),
    ("Стелаж для ліків і бинтів", ["Стелаж"], ["C-EQUIPMENT", "C-MEDICINE"]),  # позиція важить більше
    ("Настільні ігри", ["Олівці"], ["C-EQUIPMENT"])])           # збігів немає: «олівці» – не «олія»
def test_card_selection(title, items, expected):
    request = {"title": title, "description": "", "items": [{"name": n} for n in items]}
    assert rules.select_cards(request, CARDS) == expected


def test_rules_summary_is_limited():
    request = {"title": "Ліки", "description": "слово " * 300, "items": [{"name": "Бинт", "quantity": 1, "unit": "pcs"}]}
    summary = rules.summary_of(request)
    assert summary.startswith("Потрібно: Бинт (1 шт). слово") and summary.endswith("слово…") and len(summary) <= 160
    long_word = {**request, "description": "", "items": [{"name": "я" * 120}, {"name": "ю" * 120}]}
    assert 0 < len(rules.summary_of(long_word)) <= 160


# --- агент ---

def test_agent_finishes_at_once(advise):  # AC-05-08
    advice, mock = advise(finish(), algorithm="agent")
    assert advice["suggestion"] == GOOD and advice["source"] == "mock"
    assert advice["retrieved_card_ids"] == [] and len(mock.prompts) == 1
    for card_id, card in CARDS.items():  # спершу лише ідентифікатори, без текстів
        assert card_id in mock.prompts[0] and card["rule"] not in mock.prompts[0]


def test_agent_reads_one_card(advise):  # AC-05-08
    advice, mock = advise(lookup(), finish(), algorithm="agent")
    assert advice["suggestion"] == GOOD and advice["fallback_used"] is False
    assert advice["retrieved_card_ids"] == ["C-MEDICINE"] and len(mock.prompts) == 2
    first, second = mock.prompts
    assert second.startswith(first)
    assert "[C-MEDICINE] medicine: " + CARDS["C-MEDICINE"]["rule"] in second
    assert all(c["rule"] not in second for i, c in CARDS.items() if i != "C-MEDICINE")


@pytest.mark.parametrize("answers, code", [
    ([lookup(), lookup("C-FOOD")], "invalid_output"),
    ([lookup(), raw()], "invalid_output"),
    ([lookup(), finish(urgency="now")], "invalid_output"),
    ([lookup(), TimeoutError()], "timeout"),
    ([lookup(), ConnectionError()], "unavailable"),
    ([lookup("C-OTHER")], "invalid_output"),
    ([lookup("../.env")], "invalid_output"),
    (['{"action": "lookup_card"}'], "invalid_output"),
    (['{"action": "close_request", "card_id": "C-FOOD"}'], "invalid_output"),
    ([raw()], "invalid_output"),
    ([finish() + " " * 4096], "invalid_output")])
def test_agent_limits(advise, answers, code):  # AC-05-09
    advice, mock = advise(*answers, algorithm="agent")
    assert_rules(advice, code)
    assert len(mock.prompts) == len(answers) <= 2
    assert advice["retrieved_card_ids"] == (["C-MEDICINE"] if len(answers) == 2 else [])


def test_settings_from_env(monkeypatch, tmp_path):
    for name in ("TRIAGE_PROVIDER", "TRIAGE_ALGORITHM", "TRIAGE_MOCK_FILE"):
        monkeypatch.delenv(name, raising=False)
    assert (advisor_from_env().mode, advisor_from_env().algorithm) == ("disabled", "base")
    answers = tmp_path / "mock.jsonl"
    answers.write_text(json.dumps({"raw": finish()}) + '\n{"error": "timeout"}\n', encoding="utf-8")
    monkeypatch.setenv("TRIAGE_PROVIDER", "mock")
    monkeypatch.setenv("TRIAGE_ALGORITHM", "agent")
    monkeypatch.setenv("TRIAGE_MOCK_FILE", str(answers))
    advisor, request = advisor_from_env(), {"id": 1, **INSULIN}
    assert advisor.advise(request)[0]["source"] == "mock"
    assert advisor.advise(request)[0]["error_code"] == "timeout"
    for mode, algorithm in (("llm", "base"), ("other", "base"), ("disabled", "other")):
        monkeypatch.setenv("TRIAGE_PROVIDER", mode)
        monkeypatch.setenv("TRIAGE_ALGORITHM", algorithm)
        with pytest.raises(ValueError):
            advisor_from_env()
