"""Правила обліку запитів (docs/requirements.md)."""
from datetime import datetime, timezone

from app import database


class NotFound(Exception):
    """Запиту не існує -> 404."""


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

    def list_requests(self):
        with self.db.transaction() as conn:
            return database.select_requests(conn)

    def get_request(self, request_id):
        with self.db.transaction() as conn:
            return self._existing(conn, request_id)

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
