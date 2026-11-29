from __future__ import annotations

from fastapi.testclient import TestClient

from conftest import create_category, create_channel, create_client


def test_health_is_public(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_admin_requires_jwt(client: TestClient) -> None:
    response = client.get("/api/channels")
    assert response.status_code == 401


def test_login_and_me(client: TestClient) -> None:
    bad = client.post("/api/auth/login", json={"username": "admin", "password": "wrong"})
    assert bad.status_code == 401

    good = client.post("/api/auth/login", json={"username": "admin", "password": "admin123"})
    assert good.status_code == 200
    token = good.json()["access_token"]
    assert good.json()["admin"]["username"] == "admin"

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["username"] == "admin"


def test_category_and_channel_crud(client: TestClient, auth_headers: dict[str, str]) -> None:
    category = create_category(client, auth_headers, "Globo")
    assert category["channel_count"] == 0

    duplicate = client.post("/api/categories", headers=auth_headers, json={"name": "Globo"})
    assert duplicate.status_code == 409

    channel = create_channel(client, auth_headers, category["id"], "Globo SP")
    assert channel["category"]["name"] == "Globo"

    listing = client.get("/api/channels?search=Globo", headers=auth_headers)
    assert listing.status_code == 200
    assert listing.json()["total"] == 1

    patched = client.patch(
        f"/api/channels/{channel['id']}", headers=auth_headers, json={"is_active": False}
    )
    assert patched.status_code == 200
    assert patched.json()["is_active"] is False

    blocked = client.delete(f"/api/categories/{category['id']}", headers=auth_headers)
    assert blocked.status_code == 409

    assert (
        client.delete(f"/api/channels/{channel['id']}", headers=auth_headers).status_code == 200
    )
    assert (
        client.delete(f"/api/categories/{category['id']}", headers=auth_headers).status_code == 200
    )


def test_client_crud_and_links(client: TestClient, auth_headers: dict[str, str]) -> None:
    created = create_client(client, auth_headers)
    assert created["status"] == "active"
    assert created["password"] == "Senha123"
    assert created["allowed_categories_count"] == 0

    listing = client.get("/api/clients", headers=auth_headers)
    assert listing.status_code == 200
    assert listing.json()["total"] == 1

    links = client.get(f"/api/clients/{created['id']}/links", headers=auth_headers)
    assert links.status_code == 200
    body = links.json()
    assert body["server_url"] == "http://testserver"
    assert "get.php?username=cliente1" in body["m3u_url"]
    assert "player_api.php?username=cliente1" in body["player_api_url"]

    renewed = client.post(
        f"/api/clients/{created['id']}/renew", headers=auth_headers, json={"months": 1}
    )
    assert renewed.status_code == 200
    assert renewed.json()["expires_at"] > created["expires_at"]

    deleted = client.delete(f"/api/clients/{created['id']}", headers=auth_headers)
    assert deleted.status_code == 200
    assert client.get("/api/clients", headers=auth_headers).json()["total"] == 0

    generated = client.post(
        "/api/clients",
        headers=auth_headers,
        json={"username": "auto.credentials", "expires_at": "2032-12-31T23:59:59Z"},
    )
    assert generated.status_code == 201
    password = generated.json()["password"]
    assert 8 <= len(password) <= 64
    assert not any(char in password for char in "/\\?# ")
    assert (
        client.delete(f"/api/clients/{generated.json()['id']}", headers=auth_headers).status_code
        == 200
    )


def test_trial_client_limit_and_flags(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    response = client.post(
        "/api/clients/trial",
        headers=auth_headers,
        json={"duration_minutes": 360, "bouquet_ids": []},
    )
    assert response.status_code == 201, response.text
    trial = response.json()
    assert trial["is_trial"] is True
    assert trial["username"].startswith("trial_")
    assert trial["max_connections"] == 1
    assert trial["status"] == "active"

    too_long = client.post(
        "/api/clients/trial",
        headers=auth_headers,
        json={"duration_minutes": 361},
    )
    assert too_long.status_code == 422

    auth = client.get(
        "/player_api.php",
        params={"username": trial["username"], "password": trial["password"]},
    ).json()
    assert auth["user_info"]["is_trial"] == "1"

    renewed = client.post(
        f"/api/clients/{trial['id']}/renew", headers=auth_headers, json={"months": 1}
    )
    assert renewed.status_code == 409

    extended = client.patch(
        f"/api/clients/{trial['id']}",
        headers=auth_headers,
        json={"expires_at": "2099-01-01T00:00:00Z"},
    )
    assert extended.status_code == 400


def test_reseller_quota_trials_and_ownership(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    created = client.post(
        "/api/resellers",
        headers=auth_headers,
        json={
            "username": "revenda.teste",
            "password": "Revenda123",
            "full_name": "Revenda Teste",
            "login_credits": 2,
        },
    )
    assert created.status_code == 201, created.text
    reseller = created.json()
    assert reseller["login_credits"] == 2

    login = client.post(
        "/api/auth/login", json={"username": "revenda.teste", "password": "Revenda123"}
    )
    assert login.status_code == 200, login.text
    assert login.json()["admin"]["role"] == "reseller"
    reseller_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    forbidden = client.get("/api/channels", headers=reseller_headers)
    assert forbidden.status_code == 403

    overview = client.get("/api/reseller/overview", headers=reseller_headers)
    assert overview.status_code == 200
    assert overview.json()["login_credits"] == 2

    for index in range(2):
        response = client.post(
            "/api/reseller/clients",
            headers=reseller_headers,
            json={
                "username": f"rev.cliente{index}",
                "password": "Senha123",
                "expires_at": "2032-12-31T23:59:59Z",
                "max_connections": 1,
                "bouquet_ids": [],
            },
        )
        assert response.status_code == 201, response.text

    blocked = client.post(
        "/api/reseller/clients",
        headers=reseller_headers,
        json={
            "username": "rev.cliente3",
            "password": "Senha123",
            "expires_at": "2032-12-31T23:59:59Z",
            "max_connections": 1,
            "bouquet_ids": [],
        },
    )
    assert blocked.status_code == 403

    credited = client.post(
        f"/api/resellers/{reseller['id']}/credits",
        headers=auth_headers,
        json={"amount": 1},
    )
    assert credited.status_code == 200, credited.text
    assert credited.json()["login_credits"] == 1

    third = client.post(
        "/api/reseller/clients",
        headers=reseller_headers,
        json={
            "username": "rev.cliente3",
            "password": "Senha123",
            "expires_at": "2032-12-31T23:59:59Z",
            "max_connections": 1,
            "bouquet_ids": [],
        },
    )
    assert third.status_code == 201, third.text

    for index in range(3):
        response = client.post(
            "/api/reseller/clients/trial",
            headers=reseller_headers,
            json={"duration_minutes": 60, "bouquet_ids": []},
        )
        assert response.status_code == 201, response.text
        assert response.json()["is_trial"] is True

    overview = client.get("/api/reseller/overview", headers=reseller_headers).json()
    assert overview["client_count"] == 3
    assert overview["trial_count"] == 3
    assert overview["login_credits"] == 0

    owned = client.get("/api/reseller/clients", headers=reseller_headers).json()
    assert owned["total"] == 6

    reseller_list = client.get("/api/resellers", headers=auth_headers).json()
    assert reseller_list["total"] == 1
    assert reseller_list["items"][0]["trial_count"] == 3
    assert reseller_list["items"][0]["client_count"] == 3
    assert reseller_list["items"][0]["login_credits"] == 0

    admin_client = create_client(client, auth_headers, username="admin.owner", password="Senha123")
    hidden = client.get(
        f"/api/reseller/clients/{admin_client['id']}", headers=reseller_headers
    )
    assert hidden.status_code == 404

    blocked_delete = client.delete(
        f"/api/resellers/{reseller['id']}", headers=auth_headers
    )
    assert blocked_delete.status_code == 409


def test_clear_all_access_logs(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    created = create_client(client, auth_headers, username="log.cleanup", password="Senha123")
    auth = client.get(
        "/player_api.php",
        params={"username": created["username"], "password": "Senha123"},
    )
    assert auth.status_code == 200
    assert client.get("/api/logs", headers=auth_headers).json()["total"] > 0

    cleared = client.delete("/api/logs", headers=auth_headers)
    assert cleared.status_code == 200
    assert "removido" in cleared.json()["message"]
    assert client.get("/api/logs", headers=auth_headers).json()["total"] == 0


def test_bouquet_delete_blocked_when_in_use(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    category = create_category(client, auth_headers, "Esportes")
    bouquet = client.post(
        "/api/bouquets",
        headers=auth_headers,
        json={"name": "Plano Esportes", "category_ids": [category["id"]]},
    )
    assert bouquet.status_code == 201
    bouquet_id = bouquet.json()["id"]

    create_client(client, auth_headers, username="cliente.bouquet", bouquet_ids=[bouquet_id])

    blocked = client.delete(f"/api/bouquets/{bouquet_id}", headers=auth_headers)
    assert blocked.status_code == 409
    assert "cliente" in blocked.json()["detail"].lower()


def test_dashboard_stats(client: TestClient, auth_headers: dict[str, str]) -> None:
    category = create_category(client, auth_headers, "Filmes")
    create_channel(client, auth_headers, category["id"], "HBO")
    create_client(client, auth_headers, username="cliente.dash")

    response = client.get("/api/dashboard/stats", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["channels_total"] == 1
    assert data["channels_active"] == 1
    assert data["clients_total"] == 1
    assert data["clients_active"] == 1
    assert data["system"]["stream_mode"] == "redirect"
    assert data["category_breakdown"][0]["name"] == "Filmes"
