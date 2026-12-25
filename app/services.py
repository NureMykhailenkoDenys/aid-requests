"""Правила обліку запитів (docs/requirements.md)."""
from app import database


class RequestService:
    def __init__(self, db):
        self.db = db

    def list_volunteers(self):
        with self.db.transaction() as conn:
            return database.select_volunteers(conn)
