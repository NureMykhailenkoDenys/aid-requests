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
.venv\Scripts\python.exe -m ruff check app tests --select E4,E7,E9,F,I
```

Кожен тест працює з власною тимчасовою базою (`tmp_path`) і не торкається `data/app.db`.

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

## Навчальні обмеження

Сервіс працює лише локально на `127.0.0.1` із вигаданими даними. Автентифікації немає: три волонтери (Волонтер А, Волонтер Б, Волонтер В) є тестовим довідником. Персональні дані отримувачів допомоги в запити не вносяться.
