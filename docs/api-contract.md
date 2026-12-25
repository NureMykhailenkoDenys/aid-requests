# API-контракт сервісу обліку запитів

Поля й межі – [requirements.md, розділ 4](requirements.md#4-контракт-даних); матриця переходів – розділ 5; правила PATCH – розділ 6; каталог помилок і порядок перевірок 422 → 404 → 403 → 409 – розділ 7. Тут ці правила лише прив'язано до маршрутів.

Базова адреса: `http://127.0.0.1:8000`. Формат – JSON, UTF-8. Інтерактивна документація – `/docs`.

## Об'єкти відповіді

```json
// Request
{"id": 1, "title": "Теплі ковдри", "description": "",
 "items": [{"id": 1, "name": "Ковдра", "quantity": 20, "unit": "pcs"}],
 "status": "NEW", "category": null, "urgency": null,
 "responsible_id": null, "author_id": 1, "created_at": "2026-12-24T09:30:00Z"}

// Comment
{"id": 1, "request_id": 1, "author_id": 3, "text": "Решта завтра", "created_at": "2026-12-24T09:35:00Z"}

// Volunteer
{"id": 1, "name": "Волонтер А"}

// Помилка 403 / 404 / 409
{"detail": "Request not found"}
```

Помилка 422 має стандартний формат FastAPI: `{"detail": [{"loc": [...], "msg": "...", "type": "..."}]}`.

## Маршрути

| № | Метод і шлях | Вхід | Успіх | Помилки |
|---|---|---|---|---|
| 1 | `GET /health` | – | 200 `{"status": "ok"}` | – |
| 2 | `GET /volunteers` | – | 200, три волонтери | – |
| 3 | `POST /requests` | `title`, `author_id`, `items` (обов'язкові), `description` | 201 `Request` | 422 |
| 4 | `GET /requests` | параметри `status`, `urgency`, `view` (необов'язкові, разом – AND) | 200 `[Request]` | 422 |
| 5 | `GET /requests/{id}` | – | 200 `Request` | 404; 422 |
| 6 | `PATCH /requests/{id}` | непорожня підмножина `category`, `urgency`, `responsible_id` | 200 `Request` | 422; 404; 409 – запит завершено |
| 7 | `PATCH /requests/{id}/status` | `status`, `volunteer_id` | 200 `Request` | 422; 404; 403 – не відповідальний; 409 – заборонений перехід |
| 8 | `POST /requests/{id}/comments` | `author_id`, `text` | 201 `Comment` | 422; 404 |
| 9 | `GET /requests/{id}/comments` | – | 200 `[Comment]` | 404; 422 |
| 10 | `POST /requests/{id}/triage` | – | 200 `Advice` | 422; 404; 409 – запит завершено |

## Приклади

### 1–2. GET /health, GET /volunteers

```http
GET /health
200 OK
{"status": "ok"}

GET /volunteers
200 OK
[{"id": 1, "name": "Волонтер А"}, {"id": 2, "name": "Волонтер Б"}, {"id": 3, "name": "Волонтер В"}]
```

### 3. POST /requests

```http
POST /requests
{"title": "  Теплі ковдри  ", "author_id": 1,
 "items": [{"name": "Ковдра", "quantity": 20, "unit": "pcs"}]}

201 Created
{"id": 1, "title": "Теплі ковдри", "description": "",
 "items": [{"id": 1, "name": "Ковдра", "quantity": 20, "unit": "pcs"}],
 "status": "NEW", "category": null, "urgency": null,
 "responsible_id": null, "author_id": 1, "created_at": "2026-12-24T09:30:00Z"}
```

Помилка: перелік позицій порожній.

```http
POST /requests
{"title": "Теплі ковдри", "author_id": 1, "items": []}

422 Unprocessable Content
{"detail": [{"loc": ["body", "items"], "msg": "List should have at least 1 item after validation, not 0", "type": "too_short"}]}
```

### 4–5. GET /requests, GET /requests/{id}

```http
GET /requests?view=urgent
200 OK
[{"id": 4, "title": "Інсулін для громади", ..., "status": "APPROVED", "urgency": "high", ...}]

GET /requests/999
404 Not Found
{"detail": "Request not found"}
```

### 6. PATCH /requests/1

```http
PATCH /requests/1
{"category": "clothes", "urgency": "medium", "responsible_id": 2}

200 OK
{"id": 1, "title": "Теплі ковдри", ..., "category": "clothes", "urgency": "medium", "responsible_id": 2, ...}
```

### 7. PATCH /requests/1/status

```http
PATCH /requests/1/status
{"status": "APPROVED", "volunteer_id": 2}

200 OK
{"id": 1, ..., "status": "APPROVED", ...}
```

Помилки: статус змінює не відповідальний; перехід заборонено.

```http
PATCH /requests/1/status
{"status": "PACKED", "volunteer_id": 1}

403 Forbidden
{"detail": "Only the responsible volunteer can change status"}

PATCH /requests/1/status
{"status": "NEW", "volunteer_id": 2}

409 Conflict
{"detail": "Transition APPROVED -> NEW is not allowed"}
```

### 8–9. POST і GET /requests/{id}/comments

```http
POST /requests/1/comments
{"author_id": 3, "text": "Решта завтра"}

201 Created
{"id": 1, "request_id": 1, "author_id": 3, "text": "Решта завтра", "created_at": "2026-12-24T09:35:00Z"}

GET /requests/1/comments
200 OK
[{"id": 1, "request_id": 1, "author_id": 3, "text": "Решта завтра", "created_at": "2026-12-24T09:35:00Z"}]
```

Помилка: запиту не існує.

```http
POST /requests/999/comments
{"author_id": 1, "text": "Добрий день"}

404 Not Found
{"detail": "Request not found"}
```

### 10. POST /requests/{id}/triage

Поля відповіді – [requirements.md, розділ 4.8](requirements.md#48-порада-ф). Збій провайдера не є помилкою маршруту: повертається 200 із порадою за правилами.

```http
POST /requests/2/triage

200 OK
{"request_id": 2,
 "suggestion": {"category": "medicine", "urgency": "high", "summary": "Потрібно: Інсулін (10 уп). У двох пацієнтів закінчився інсулін."},
 "source": "rule_based", "fallback_used": true, "error_code": "disabled",
 "needs_review": true, "retrieved_card_ids": [], "latency_ms": 0.21}
```

Прийняти пораду – надіслати `PATCH /requests/2` з `{"category": "medicine", "urgency": "high"}`.

Помилка: запит завершено.

```http
POST /requests/5/triage

409 Conflict
{"detail": "Completed request cannot be changed"}
```
