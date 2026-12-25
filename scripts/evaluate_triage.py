"""Оцінювання поради на контрольних запитах.

    python scripts/evaluate_triage.py                               правила, 20 контрольних запитів
    python scripts/evaluate_triage.py --data data/triage-new.jsonl --run-id rules-v2-new

Порадник отримує лише назву, опис і позиції; еталонні мітки бачить тільки цей скрипт.
Результат: reports/lr4/<run-id>.jsonl (рядок на запит) і reports/lr4/<run-id>-metrics.json."""
import argparse
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.triage import PROMPT_VERSION, Advisor  # noqa: E402


def load(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def as_request(example):
    return {"id": 0, "title": example["title"], "description": example["description"],
            "items": [{"name": n} for n in example["items"]]}


def row(run_id, example, advisor):
    advice, run = advisor.advise(as_request(example))
    s = advice["suggestion"]
    return {"run_id": run_id, "id": example["id"], "mode": advisor.mode, "algorithm": advisor.algorithm,
            "prompt_version": PROMPT_VERSION if run.provider_calls else "N/A", "source": advice["source"],
            "expected_category": example["expected_category"], "expected_urgency": example["expected_urgency"],
            "final_category": s["category"], "final_urgency": s["urgency"],
            "raw_valid": "N/A" if run.raw_valid is None else run.raw_valid,
            "fallback_used": advice["fallback_used"], "error_code": advice["error_code"],
            "provider_calls": run.provider_calls, "actions": run.actions,
            "selected_card_ids": run.selected_card_ids, "retrieved_card_ids": run.retrieved_card_ids,
            "latency_ms": advice["latency_ms"], "summary": s["summary"]}


def metrics(rows, cards):
    n = len(rows)
    category = [r["final_category"] == r["expected_category"] for r in rows]
    urgency = [r["final_urgency"] == r["expected_urgency"] for r in rows]
    hit = [r["expected_category"] in {cards[c]["category"] for c in r["selected_card_ids"]} for r in rows]
    calls = sum(r["provider_calls"] for r in rows)
    latency = [r["latency_ms"] for r in rows]
    return {"n": n, "category": f"{sum(category)}/{n}", "urgency": f"{sum(urgency)}/{n}",
            "both": f"{sum(c and u for c, u in zip(category, urgency))}/{n}", "hit_at_2": f"{sum(hit)}/{n}",
            "schema_valid": f"{sum(r['raw_valid'] is True for r in rows)}/{calls}" if calls else "N/A",
            "fallback": f"{sum(r['fallback_used'] for r in rows)}/{n}",
            "latency_ms": {"median": round(statistics.median(latency), 3), "max": max(latency), "count": n},
            "errors": [f"{r['id']}: {r['final_category']}/{r['final_urgency']}, "
                       f"еталон {r['expected_category']}/{r['expected_urgency']}, картки {r['selected_card_ids']}"
                       for r, c, u, h in zip(rows, category, urgency, hit) if not (c and u and h)]}


def save(name, text):
    out = ROOT / "reports" / "lr4" / name
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text + "\n", encoding="utf-8", newline="\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", default=ROOT / "data" / "triage-test.jsonl")
    parser.add_argument("--run-id", default="rules-v2")
    args = parser.parse_args()
    advisor = Advisor()
    rows = [row(args.run_id, example, advisor) for example in load(args.data)]
    result = json.dumps(metrics(rows, advisor.cards), ensure_ascii=False, indent=2)
    save(f"{args.run_id}.jsonl", "\n".join(json.dumps(r, ensure_ascii=False) for r in rows))
    save(f"{args.run_id}-metrics.json", result)
    print(result)


if __name__ == "__main__":
    main()
