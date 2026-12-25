"""Правила обліку запитів (docs/requirements.md)."""
from datetime import datetime, timezone

from app import database

# дозволені переходи (розділ 5.1); повтор поточного статусу переходом не є
TRANSITIONS = {
    "NEW": ("APPROVED", "REJECTED"),
    "APPROVED": ("PACKED", "REJECTED"),
    "PACKED": ("DELIVERED",),
}
COMPLETED = ("DELIVERED", "REJECTED")


class NotFound(Exception):
    """Запиту не існує -> 404."""


class Forbidden(Exception):
    """Статус змінює не відповідальний -> 403."""


class Conflict(Exception):
    """Операція суперечить стану запиту -> 409."""


def matches_status(request, value):
    """value=None - не фільтрувати; інакше точне порівняння. Вхід не змінюється."""
    if value is None:
        return True
    return request["status"] == value


def matches_urgency(request, value):
    """value=None - не фільтрувати; інакше точне порівняння. Вхід не змінюється."""
    return value is None or request["urgency"] == value


def is_urgent(request):
    """Терміновий запит (BR-10): висока терміновість і робота ще триває."""
    return request["urgency"] == "high" and request["status"] not in COMPLETED


def utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class RequestService:
    def __init__(self, db):
        self.db = db

    def list_volunteers(self):
        with self.db.transaction() as conn:
            return database.select_volunteers(conn)

    def create_request(self, data):
        with self.db.transaction(write=True) as conn:
            request_id = database.insert_request(
                conn, data.title, data.description, data.author_id,
                [i.model_dump() for i in data.items], utc_now())
            return database.select_request(conn, request_id)

    def list_requests(self, status=None, urgency=None, urgent_only=False):
        with self.db.transaction() as conn:
            requests = database.select_requests(conn)
        # фільтри діють разом (AND); даних мало, тому відбір виконується в Python
        return [r for r in requests
                if matches_status(r, status) and matches_urgency(r, urgency)
                and (not urgent_only or is_urgent(r))]

    def get_request(self, request_id):
        with self.db.transaction() as conn:
            return self._existing(conn, request_id)

    def get_open_request(self, request_id):
        """Запит для поради: завершеному вона вже не потрібна (AC-05-06)."""
        request = self.get_request(request_id)
        if request["status"] in COMPLETED:
            raise Conflict("Completed request cannot be changed")
        return request

    def update_request(self, request_id, data):
        with self.db.transaction(write=True) as conn:
            request = self._existing(conn, request_id)
            if request["status"] in COMPLETED:
                raise Conflict("Completed request cannot be changed")
            updated = {**request, **data.model_dump(exclude_unset=True)}
            database.update_request(conn, updated)
            return updated

    def change_status(self, request_id, data):
        with self.db.transaction(write=True) as conn:
            request = self._existing(conn, request_id)
            if request["responsible_id"] != data.volunteer_id:
                raise Forbidden("Only the responsible volunteer can change status")
            current = request["status"]
            if data.status == current:
                return request
            if data.status not in TRANSITIONS.get(current, ()):
                raise Conflict(f"Transition {current} -> {data.status} is not allowed")
            updated = {**request, "status": data.status}
            database.update_request(conn, updated)
            return updated

    def add_comment(self, request_id, data):
        with self.db.transaction(write=True) as conn:
            self._existing(conn, request_id)  # завершений запит теж можна коментувати (розділ 5.2)
            return database.insert_comment(conn, request_id, data.author_id, data.text, utc_now())

    def list_comments(self, request_id):
        with self.db.transaction() as conn:
            self._existing(conn, request_id)
            return database.select_comments(conn, request_id)

    @staticmethod
    def _existing(conn, request_id):
        request = database.select_request(conn, request_id)
        if request is None:
            raise NotFound("Request not found")
        return request
