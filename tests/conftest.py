import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def db_path(tmp_path):
    """Окремий файл бази для кожного тесту; data/app.db тести не використовують."""
    return tmp_path / "test.db"


@pytest.fixture
def client(db_path):
    with TestClient(create_app(db_path)) as c:
        yield c


@pytest.fixture
def make(client):
    """Створює запит через API; поля можна замінити."""
    def _make(**fields):
        body = {"title": "Теплі ковдри", "author_id": 1,
                "items": [{"name": "Ковдра", "quantity": 20, "unit": "pcs"}], **fields}
        r = client.post("/requests", json=body)
        assert r.status_code == 201, r.text
        return r.json()
    return _make
