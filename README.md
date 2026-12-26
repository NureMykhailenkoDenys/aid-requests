# Облік запитів волонтерського складу

Навчальний локальний REST-сервіс обліку запитів на допомогу (дисципліна «Штучний інтелект у програмній інженерії», ХНУРЕ).

Команда: Михайленко Денис, Якубець Владислав (ПЗПІ-23-9).

Волонтери реєструють запити з переліком потрібних позицій, призначають відповідального й ведуть запит за статусами NEW → APPROVED → PACKED → DELIVERED або REJECTED.

## Запуск

Потрібен Python 3.12. Команди виконуються з кореня репозиторію (Windows PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.venv\Scripts\python.exe -m uvicorn app.main:create_app --factory --host 127.0.0.1
```

Інтерактивна документація – http://127.0.0.1:8000/docs. База `data/app.db` створюється автоматично й у git не потрапляє; інший файл задає змінна `WAREHOUSE_DB`.

## Перевірки

```powershell
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe -m ruff check app tests scripts --select E4,E7,E9,F,I
```

Кожен тест працює з власною тимчасовою базою (`tmp_path`) і не торкається `data/app.db`.

## Порада AI

`POST /requests/{id}/triage` пропонує категорію, терміновість і коротке пояснення. Запит при цьому не змінюється: волонтер приймає пораду звичайним `PATCH`.

| Змінна | Значення | Що робить |
|---|---|---|
| `TRIAGE_PROVIDER` | `disabled` (типово) | Порада за правилами, без мережі й моделі |
| | `mock` | Відповідає тестовий двійник із файлу `TRIAGE_MOCK_FILE` |
| `TRIAGE_ALGORITHM` | `base` (типово) | Застосунок сам добирає до двох карток категорій, один виклик провайдера |
| | `agent` | Провайдер обирає дію: `finish` або `lookup_card` (одна картка), не більше двох викликів |

Мовну модель можна підключити, передавши `Advisor("llm", provider=...)` об'єкт із методом `generate(prompt)`. Ключі в репозиторії не зберігаються.

**Правила** (`app/rules.py`, версія v2). Слова запиту порівнюються з початками ключових слів із `data/category_cards.json`; збіг у назві позиції дає 3 бали, у назві чи описі – 1. Категорію задає картка з найбільшим балом, за рівних балів – порядок у файлі, без збігів – `equipment`. Терміновість `high` ставиться за описаними наслідками (загроза життю, закінчилася їжа чи ліки, немає опалення), `low` – за ознаками планового поповнення або побажання, інакше `medium`. Пояснення – перелік позицій і початок опису, до 160 символів.

Оцінювання та сценарії без мережі:

```powershell
.venv\Scripts\python.exe scripts\evaluate_triage.py
.venv\Scripts\python.exe scripts\run_scenarios.py
```

Демонстрація агента на сервері. Чотири поради поспіль покажуть: готову відповідь, читання картки, пошкоджений JSON і тайм-аут.

```powershell
$env:TRIAGE_PROVIDER = "mock"; $env:TRIAGE_ALGORITHM = "agent"; $env:TRIAGE_MOCK_FILE = "data/mock-agent-demo.jsonl"
.venv\Scripts\python.exe -m uvicorn app.main:create_app --factory --host 127.0.0.1
```

## Приклад

```powershell
$body = @{ title = "Warm blankets"; author_id = 1; items = @(@{ name = "Blanket"; quantity = 20; unit = "pcs" }) } | ConvertTo-Json
Invoke-RestMethod http://127.0.0.1:8000/requests -Method Post -ContentType "application/json" -Body $body
Invoke-RestMethod http://127.0.0.1:8000/requests/1 -Method Patch -ContentType "application/json" -Body '{"urgency": "high", "responsible_id": 1}'
Invoke-RestMethod http://127.0.0.1:8000/requests/1/status -Method Patch -ContentType "application/json" -Body '{"status": "APPROVED", "volunteer_id": 1}'
Invoke-RestMethod "http://127.0.0.1:8000/requests?view=urgent"
```

## Skill для AI-агента

`.agents/skills/warehouse-slice/` описує, як агент реалізує один зріз сервісу. Копія для Claude Code лежить у `.claude/skills/`; зміни вносяться в обидві теки.

## Документація

| Документ | Зміст |
|---|---|
| [docs/requirements.md](docs/requirements.md) | Вимоги, контракт даних, матриця переходів, правила PATCH: єдине джерело правил |
| [docs/architecture.md](docs/architecture.md) | Компоненти, модель сутностей, архітектурні рішення |
| [docs/api-contract.md](docs/api-contract.md) | Маршрути, коди відповідей, приклади |
| [docs/traceability.csv](docs/traceability.csv) | FR → US/AC → API → тест |
| [docs/ai-log.md](docs/ai-log.md) | Журнал використання AI |
| [docs/lab-01.md](docs/lab-01.md) | Звіт ЛР1 |
| [docs/lab-02.md](docs/lab-02.md), [docs/experiment-lr2.csv](docs/experiment-lr2.csv) | Звіт ЛР2, протокол мікроексперименту |
| [docs/lab-03.md](docs/lab-03.md), [reports/lr3/](reports/lr3/) | Звіт ЛР3, мутації, покриття, Bandit |
| [docs/lab-04.md](docs/lab-04.md), [reports/lr4/](reports/lr4/) | Звіт ЛР4, результати оцінювання поради |

## Відео захисту

- ЛР1: https://youtu.be/nfateCjemhg
- ЛР2: https://youtu.be/kFP1x6Gw6nQ
- ЛР3: https://youtu.be/pdeHFIJCEdA
- ЛР4: https://youtu.be/-ftMeCYccSQ

## Навчальні обмеження

Сервіс працює лише локально на `127.0.0.1` із вигаданими даними. Автентифікації немає: три волонтери (Волонтер А, Волонтер Б, Волонтер В) є тестовим довідником. Персональні дані отримувачів допомоги в запити не вносяться.
