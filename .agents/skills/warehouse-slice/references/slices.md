# Зрізи сервісу обліку запитів

Правила не копіюються сюди: читай вказані розділи docs/. Рядки зрізу в docs/traceability.csv
(стовпець Slice) містять назви тестів.

## A. Створення й читання
- Код (app/): schemas.py, services.py, routes.py, database.py, main.py
- Тести (tests/): conftest.py, test_requests.py, test_gaps.py
- Читати: docs/requirements.md — §4.2, §4.3, §4.5, §7; docs/api-contract.md — маршрути 3, 4, 5
- Критерії: US-01 (AC-01-01…AC-01-07), US-02 (AC-02-01…AC-02-03)
- Сценарії: T01, T02, T03, T13

## B. Зміни й стани
- Код (app/): schemas.py, services.py, routes.py, database.py, main.py
- Тести (tests/): test_changes.py
- Читати: docs/requirements.md — §4.5, §4.7, §5, §6, §7; docs/api-contract.md — маршрути 6, 7
- Критерії: US-03 (AC-03-01…AC-03-04), US-04 (AC-04-01…AC-04-05), US-06 (AC-06-01…AC-06-06)
- Сценарії: T07, T08, T09, T10, T14

## C. Коментарі
- Код (app/): schemas.py, services.py, routes.py, database.py
- Тести (tests/): test_comments.py
- Читати: docs/requirements.md — §4.4, §5.2; docs/api-contract.md — маршрути 8, 9
- Критерії: US-07 (AC-07-01…AC-07-04); для AC-07-04 потрібна зміна статусу зі зрізу B
- Сценарії: T11, T12

## D. Фільтри
- Код (app/): services.py (matches_status, matches_urgency, list_requests), routes.py
- Тести (tests/): test_filters.py
- Читати: docs/requirements.md — §4.7, US-08; docs/api-contract.md — маршрут 4
- Критерії: US-08 (AC-08-01…AC-08-04)
- Сценарії: T04, T05, T06

## E. Порада AI (FR-08)
- Код (app/): triage.py, rules.py, providers.py, routes.py; дані: data/category_cards.json
- Тести (tests/): test_triage.py; провайдера замінює MockLLM, мережа не потрібна
- Читати: docs/requirements.md — §4.8, §5.2; docs/api-contract.md — маршрут 10
- Критерії: US-05 (AC-05-01…AC-05-09)
- Не змінювати: data/triage-*.jsonl, правила rules.py після оцінювання, запис запитів у services.py
