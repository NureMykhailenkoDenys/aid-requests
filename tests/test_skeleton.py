"""Каркас: маршрути 1–2, повторна ініціалізація бази."""
from app.main import create_app


def test_health(client):
    r = client.get("/health")
    assert (r.status_code, r.json()) == (200, {"status": "ok"})


def test_volunteers_seeded_once(client, db_path):
    create_app(db_path)  # повторна ініціалізація тієї ж бази
    assert client.get("/volunteers").json() == [
        {"id": 1, "name": "Волонтер А"}, {"id": 2, "name": "Волонтер Б"}, {"id": 3, "name": "Волонтер В"}]
