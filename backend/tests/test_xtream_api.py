from __future__ import annotations

import asyncio

import httpx
from fastapi.testclient import TestClient

from app.config import settings
from app.services.stream import ConnectionManager

from conftest import create_category, create_channel, create_client


def _auth(client: TestClient, username: str = "cliente1", password: str = "Senha123") -> dict:
    response = client.get(
        "/player_api.php", params={"username": username, "password": password}
    )
    assert response.status_code == 200
    return response.json()


def test_bouquet_restricts_categories_and_streams(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    globo = create_category(client, auth_headers, "Globo")
    esportes = create_category(client, auth_headers, "Esportes")
    globo_channel = create_channel(client, auth_headers, globo["id"], "Globo SP")
    esportes_channel = create_channel(client, auth_headers, esportes["id"], "ESPN")

    bouquet = client.post(
        "/api/bouquets",
        headers=auth_headers,
        json={"name": "Plano Globo", "category_ids": [globo["id"]]},
    )
    assert bouquet.status_code == 201
    bouquet_id = bouquet.json()["id"]

    create_client(client, auth_headers, bouquet_ids=[bouquet_id])

    auth = _auth(client)
    assert auth["user_info"]["auth"] == 1
    assert auth["user_info"]["status"] == "Active"
    assert auth["user_info"]["max_connections"] == "2"
    assert auth["server_info"]["url"] == "testserver"

    categories = client.get(
        "/player_api.php",
        params={"username": "cliente1", "password": "Senha123", "action": "get_live_categories"},
    ).json()
    assert [item["category_name"] for item in categories] == ["Globo"]

    streams = client.get(
        "/player_api.php",
        params={"username": "cliente1", "password": "Senha123", "action": "get_live_streams"},
    ).json()
    assert [item["name"] for item in streams] == ["Globo SP"]
    assert streams[0]["stream_id"] == globo_channel["id"]

    filtered = client.get(
        "/player_api.php",
        params={
            "username": "cliente1",
            "password": "Senha123",
            "action": "get_live_streams",
            "category_id": str(esportes["id"]),
        },
    ).json()
    assert filtered == []

    playlist = client.get(
        "/get.php",
        params={
            "username": "cliente1",
            "password": "Senha123",
            "type": "m3u_plus",
            "output": "ts",
        },
    )
    assert playlist.status_code == 200
    assert playlist.headers["content-type"].startswith("audio/x-mpegurl")
    assert "charset=utf-8" in playlist.headers["content-type"]
    assert playlist.headers["content-disposition"].startswith("attachment;")
    assert "filename=" in playlist.headers["content-disposition"]
    assert "Globo SP" in playlist.text
    assert "ESPN" not in playlist.text
    assert "group-title=\"Globo\"" in playlist.text

    allowed_stream = client.get(
        f"/live/cliente1/Senha123/{globo_channel['id']}.m3u8", follow_redirects=False
    )
    assert allowed_stream.status_code == 302
    assert allowed_stream.headers["location"] == globo_channel["stream_url"]

    blocked_stream = client.get(
        f"/live/cliente1/Senha123/{esportes_channel['id']}.m3u8", follow_redirects=False
    )
    assert blocked_stream.status_code == 404

    logs = client.get("/api/logs?event=stream", headers=auth_headers).json()
    assert logs["total"] >= 2

    epg = client.get(
        "/xmltv.php", params={"username": "cliente1", "password": "Senha123"}
    )
    assert epg.status_code == 200
    assert "<tv" in epg.text
    assert "Globo SP" in epg.text
    assert "ESPN" not in epg.text

    blocked_delete = client.delete(f"/api/bouquets/{bouquet_id}", headers=auth_headers)
    assert blocked_delete.status_code == 409


def test_no_bouquet_grants_full_access(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    globo = create_category(client, auth_headers, "Globo")
    esportes = create_category(client, auth_headers, "Esportes")
    create_channel(client, auth_headers, globo["id"], "Globo SP")
    create_channel(client, auth_headers, esportes["id"], "ESPN")
    create_client(client, auth_headers, username="acesso.total")

    categories = client.get(
        "/player_api.php",
        params={
            "username": "acesso.total",
            "password": "Senha123",
            "action": "get_live_categories",
        },
    ).json()
    assert len(categories) == 2

    streams = client.get(
        "/player_api.php",
        params={
            "username": "acesso.total",
            "password": "Senha123",
            "action": "get_live_streams",
        },
    ).json()
    assert len(streams) == 2


def test_empty_bouquet_denies_access(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    category = create_category(client, auth_headers, "Sem Acesso")
    channel = create_channel(client, auth_headers, category["id"], "Canal Fechado")
    bouquet = client.post(
        "/api/bouquets",
        headers=auth_headers,
        json={"name": "Bouquet Vazio", "category_ids": []},
    )
    assert bouquet.status_code == 201
    create_client(
        client,
        auth_headers,
        username="sem.acesso",
        bouquet_ids=[bouquet.json()["id"]],
    )

    categories = client.get(
        "/player_api.php",
        params={
            "username": "sem.acesso",
            "password": "Senha123",
            "action": "get_live_categories",
        },
    ).json()
    assert categories == []

    streams = client.get(
        "/player_api.php",
        params={
            "username": "sem.acesso",
            "password": "Senha123",
            "action": "get_live_streams",
        },
    ).json()
    assert streams == []

    denied = client.get(
        f"/live/sem.acesso/Senha123/{channel['id']}.ts", follow_redirects=False
    )
    assert denied.status_code == 404


def test_expired_and_disabled_accounts(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    category = create_category(client, auth_headers, "Filmes")
    channel = create_channel(client, auth_headers, category["id"], "HBO")

    create_client(
        client,
        auth_headers,
        username="expirado",
        expires_at="2020-01-01T00:00:00Z",
    )
    expired = _auth(client, "expirado")
    assert expired["user_info"]["auth"] == 0
    assert expired["user_info"]["status"] == "Expired"

    denied_playlist = client.get(
        "/get.php", params={"username": "expirado", "password": "Senha123"}
    )
    assert denied_playlist.status_code == 401

    denied_stream = client.get(
        f"/live/expirado/Senha123/{channel['id']}.ts", follow_redirects=False
    )
    assert denied_stream.status_code == 403

    create_client(client, auth_headers, username="desativado", is_active=False)
    disabled = _auth(client, "desativado")
    assert disabled["user_info"]["auth"] == 0
    assert disabled["user_info"]["status"] == "Disabled"


def test_invalid_credentials_and_epg_stub(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    invalid = client.get(
        "/player_api.php", params={"username": "naoexiste", "password": "errada"}
    )
    assert invalid.status_code == 200
    assert invalid.json()["user_info"]["auth"] == 0
    assert invalid.json()["user_info"]["password"] == ""

    category = create_category(client, auth_headers, "EPG")
    create_channel(client, auth_headers, category["id"], "Canal EPG")
    create_client(client, auth_headers, username="epg.user")

    for action in ("get_short_epg", "get_simple_data_table", "get_epg"):
        response = client.get(
            "/player_api.php",
            params={
                "username": "epg.user",
                "password": "Senha123",
                "action": action,
                "stream_id": "1",
            },
        )
        assert response.status_code == 200
        assert response.json() == {"epg_listings": []}

    for action in ("get_vod_streams", "get_series", "get_vod_categories"):
        response = client.get(
            "/player_api.php",
            params={
                "username": "epg.user",
                "password": "Senha123",
                "action": action,
            },
        )
        assert response.status_code == 200
        assert response.json() == []

    assert client.get("/get.php?username=x&password=y").status_code == 401


def test_proxy_mode_returns_upstream_bytes(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    category = create_category(client, auth_headers, "Proxy")
    channel = create_channel(client, auth_headers, category["id"], "Canal Proxy")
    create_client(client, auth_headers, username="proxy.user")

    class UpstreamBody(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield b"fake-video-bytes"

    def upstream(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == channel["stream_url"]
        return httpx.Response(
            200,
            stream=UpstreamBody(),
            headers={"Content-Type": "video/mp2t", "Content-Length": "16"},
        )

    original_mode = settings.stream_mode
    original_http = client.app.state.http_client
    proxy_http = httpx.AsyncClient(transport=httpx.MockTransport(upstream))
    settings.stream_mode = "proxy"
    client.app.state.http_client = proxy_http
    try:
        response = client.get(
            f"/live/proxy.user/Senha123/{channel['id']}.ts", follow_redirects=False
        )
        assert response.status_code == 200
        assert response.content == b"fake-video-bytes"
        assert response.headers["content-type"].startswith("video/mp2t")

        logs = client.get("/api/logs?event=stream", headers=auth_headers).json()
        assert "proxy" in logs["items"][0]["detail"]
    finally:
        settings.stream_mode = original_mode
        client.app.state.http_client = original_http
        client.portal.call(proxy_http.aclose)


def test_connection_manager_enforces_limit() -> None:
    async def scenario() -> None:
        manager = ConnectionManager()
        first = await manager.acquire(10, 1)
        assert first is not None
        assert manager.count(10) == 1
        assert await manager.acquire(10, 1) is None
        await manager.release(10, first)
        assert manager.count(10) == 0
        second = await manager.acquire(10, 2)
        assert second is not None
        await manager.release(10, second)

    asyncio.run(scenario())
