from __future__ import annotations

import os
from pathlib import Path

TEST_DIR = Path(__file__).resolve().parent / ".testdata"
TEST_DIR.mkdir(parents=True, exist_ok=True)

os.environ["DATABASE_URL"] = f"sqlite:///{(TEST_DIR / 'test.db').as_posix()}"
os.environ["SECRET_KEY"] = "test-secret-key-please-do-not-use-in-production"
os.environ["ADMIN_USERNAME"] = "admin"
os.environ["ADMIN_PASSWORD"] = "admin123"
os.environ["PUBLIC_BASE_URL"] = "http://testserver"
os.environ["STREAM_MODE"] = "redirect"
os.environ["ENVIRONMENT"] = "test"
os.environ["MEDIA_STORAGE_DIR"] = str(TEST_DIR / "media")
os.environ["MEDIA_SCHEDULER_ENABLED"] = "false"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture()
def client():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def auth_headers(client: TestClient) -> dict[str, str]:
    response = client.post(
        "/api/auth/login", json={"username": "admin", "password": "admin123"}
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture()
def db_session():
    with SessionLocal() as session:
        yield session


def create_category(client: TestClient, headers: dict[str, str], name: str) -> dict:
    response = client.post(
        "/api/categories",
        headers=headers,
        json={"name": name, "description": f"Categoria {name}", "sort_order": 1},
    )
    assert response.status_code == 201, response.text
    return response.json()


def create_channel(
    client: TestClient,
    headers: dict[str, str],
    category_id: int,
    name: str,
    **overrides,
) -> dict:
    payload = {
        "name": name,
        "category_id": category_id,
        "stream_url": f"https://origin.example.com/live/{name.lower().replace(' ', '-')}.m3u8",
        "logo": "https://origin.example.com/logo.png",
        "epg_id": name.lower().replace(" ", "."),
        **overrides,
    }
    response = client.post("/api/channels", headers=headers, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def create_client(
    client: TestClient,
    headers: dict[str, str],
    username: str = "cliente1",
    password: str = "Senha123",
    **overrides,
) -> dict:
    payload = {
        "username": username,
        "password": password,
        "full_name": "Cliente de Teste",
        "expires_at": "2032-12-31T23:59:59Z",
        "max_connections": 2,
        "bouquet_ids": [],
        **overrides,
    }
    response = client.post("/api/clients", headers=headers, json=payload)
    assert response.status_code == 201, response.text
    return response.json()
