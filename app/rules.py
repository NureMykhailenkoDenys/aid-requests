"""Порада за правилами: пошук карток категорій, терміновість, підсумок (README, розділ «Порада AI»).

Працює без мережі та без мовної моделі; ці самі правила дають резервну пораду після збою провайдера."""
import json
import re
from pathlib import Path

CARDS_PATH = Path(__file__).resolve().parent.parent / "data" / "category_cards.json"
DEFAULT_CARD = "C-EQUIPMENT"  # П-09: речі без ознак іншої категорії
ITEM_WEIGHT = 2  # збіг у позиції: 1 бал за текст і ще 2
SUMMARY_LIMIT = 160
UNITS = {"pcs": "шт", "pack": "уп", "kg": "кг", "l": "л", "set": "компл"}

HIGH = re.compile(
    r"загроз\w* (життю|здоров)|небезпе\w+ для (життя|здоров)"
    r"|закінчи(вся|лася|лося|лися)|(їжі|води|ліків|тепла|опалення) немає|немає (їжі|води|ліків|тепла|опалення|чого їсти)"
    r"|не вистачить до (завтра|вечора|ранку)|(лише|тільки) на сьогодні"
    r"|нічого (їсти|пити)|без (їжі|води|ліків|тепла|опалення)|мерзн|не гріє|ста(ло|вало|є) зле")
LOW = re.compile(
    r"планов|плануємо|наступн\w+ (сезон|місяц|рок)|поточних потреб немає|не терміново|не горить|бажано|хотілося б"
    r"|побажання|якщо буде|коли буде (нагода|можливість)|запас\w* (поки |ще )?(є|достатн|вистача\w+ на місяц)"
    r"|\bсправн")


def load_cards(path=CARDS_PATH):
    """Порядок карток у файлі визначає вибір за однакових балів."""
    return {c["id"]: c for c in json.loads(Path(path).read_text(encoding="utf-8"))}


def items_text(request):
    return ". ".join(i["name"] for i in request["items"]).lower()


def request_text(request):
    return f"{request['title']}. {request['description']}. ".lower() + items_text(request)


def score(text, keywords):
    """Кількість слів, що починаються з ключових; ключ із пробілом шукається як фраза."""
    words = re.findall(r"[\w'’]+", text)
    return sum(text.count(k) if " " in k else sum(w.startswith(k) for w in words) for k in keywords)


def select_cards(request, cards):
    """До двох карток із найбільшим балом. Збіг у позиції важить більше: вона називає саму потребу."""
    scores = {card_id: score(request_text(request), card["keywords"])
              + ITEM_WEIGHT * score(items_text(request), card["keywords"]) for card_id, card in cards.items()}
    found = sorted((c for c in scores if scores[c]), key=lambda c: -scores[c])  # сортування стабільне
    return found[:2] or [DEFAULT_CARD]


def urgency_of(request):
    text = request_text(request)
    if HIGH.search(text):
        return "high"
    return "low" if LOW.search(text) else "medium"


def summary_of(request):
    """Перелік потреб і початок опису, не довше 160 символів."""
    needs = ", ".join(f"{i['name']} ({i['quantity']} {UNITS[i['unit']]})" if "quantity" in i else i["name"]
                      for i in request["items"])
    text = " ".join(f"Потрібно: {needs}. {request['description']}".split())
    if len(text) > SUMMARY_LIMIT:
        text = text[:SUMMARY_LIMIT - 1].rsplit(" ", 1)[0] + "…"
    return text


def classify(request, cards):
    return {"category": cards[select_cards(request, cards)[0]]["category"],
            "urgency": urgency_of(request), "summary": summary_of(request)}
