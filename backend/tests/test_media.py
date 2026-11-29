from __future__ import annotations

import time
from datetime import timedelta
from pathlib import Path

from fastapi.testclient import TestClient

from app.models import MediaSource
from app.services.m3u_media import parse_m3u_media
from app.services.media_scheduler import claim_due_media_sources
from app.utils import utcnow

from conftest import TEST_DIR, create_client

M3U = """#EXTM3U
#EXTINF:-1 tvg-name="Filme Alpha (2024)" tvg-logo="http://image.tmdb.org/t/p/w500/alpha.jpg" group-title="Filmes | Ação",Filme Alpha (2024)
http://origin.test/movie/demo/pass/101.mp4
#EXTINF:-1 tvg-name="Série Beta S01E01" tvg-logo="https://images.test/beta.jpg" group-title="Series | Netflix",Série Beta S01E01
http://origin.test/series/demo/pass/201.mp4
#EXTINF:-1 tvg-name="Série Beta S01E02" tvg-logo="https://images.test/beta.jpg" group-title="Series | Netflix",Série Beta S01E02
http://origin.test/series/demo/pass/202.mp4
#EXTINF:-1 tvg-name="Série Beta S02E01" tvg-logo="https://images.test/beta.jpg" group-title="Series | Netflix",Série Beta S02E01
http://origin.test/series/demo/pass/203.mp4
#EXTINF:-1 tvg-name="One Piece S21E1000" group-title="Series | Kids/Animes",One Piece [L] S21E1000
http://origin.test/series/demo/pass/204.mp4
#EXTINF:-1 tvg-name="Filme Alpha duplicado" group-title="Filmes | Ação",Filme Alpha (2024)
http://origin.test/movie/demo/pass/101.mp4
"""


def _upload_and_wait(client: TestClient, auth_headers: dict[str, str]) -> int:
    response = client.post(
        "/api/media/sources/upload",
        headers=auth_headers,
        data={"name": "Playlist de teste"},
        files={"file": ("teste.m3u", M3U.encode("utf-8"), "audio/x-mpegurl")},
    )
    assert response.status_code == 201, response.text
    source_id = response.json()["id"]

    sync = client.post(f"/api/media/sources/{source_id}/sync", headers=auth_headers)
    assert sync.status_code == 202, sync.text

    for _ in range(50):
        sources = client.get("/api/media/sources", headers=auth_headers).json()["items"]
        source = next(item for item in sources if item["id"] == source_id)
        if source["last_sync_status"] != "syncing":
            assert source["last_sync_status"] == "success", source.get("last_sync_error")
            return source_id
        time.sleep(0.05)
    raise AssertionError("sync did not finish")


def test_parser_reads_windows_1252_playlist() -> None:
    content = (
        '#EXTM3U\n'
        '#EXTINF:-1 tvg-name="Filme Ação (2024)" group-title="Filmes - Ação",Filme Ação (2024)\n'
        'http://origin.test/movie/demo/pass/901.mp4\n'
        '#EXTINF:-1 tvg-name="Série Ação S01E01" group-title="Séries - Drama",Série Ação S01E01\n'
        'http://origin.test/series/demo/pass/902.mp4\n'
    ).encode("cp1252")
    path = TEST_DIR / "cp1252-test.m3u"
    path.write_bytes(content)
    try:
        parsed = parse_m3u_media(path)
        assert parsed.movies[0].name == "Filme Ação (2024)"
        assert parsed.series[0].name == "Série Ação"
    finally:
        path.unlink(missing_ok=True)


def test_url_source_schedule_and_claim(
    client: TestClient, auth_headers: dict[str, str], db_session
) -> None:
    response = client.post(
        "/api/media/sources",
        headers=auth_headers,
        json={
            "name": "Fonte agendada",
            "url": "http://origin.test/playlist.m3u",
            "auto_sync_enabled": True,
            "sync_interval_minutes": 60,
        },
    )
    assert response.status_code == 201, response.text
    source = response.json()
    assert source["auto_sync_enabled"] is True
    assert source["sync_interval_minutes"] == 60
    assert source["next_sync_at"] is not None

    patched = client.patch(
        f"/api/media/sources/{source['id']}",
        headers=auth_headers,
        json={"sync_interval_minutes": 120},
    )
    assert patched.status_code == 200
    assert patched.json()["sync_interval_minutes"] == 120

    db = db_session
    row = db.get(MediaSource, source["id"])
    row.next_sync_at = utcnow() - timedelta(minutes=1)
    db.commit()

    claimed = claim_due_media_sources()
    assert source["id"] in claimed
    db.expire_all()
    row = db.get(MediaSource, source["id"])
    assert row.last_sync_status == "syncing"
    assert row.next_sync_at is not None

    disabled = client.patch(
        f"/api/media/sources/{source['id']}",
        headers=auth_headers,
        json={"auto_sync_enabled": False},
    )
    assert disabled.status_code == 200
    assert disabled.json()["auto_sync_enabled"] is False
    assert disabled.json()["next_sync_at"] is None


def test_upload_sync_and_admin_catalog(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    source_id = _upload_and_wait(client, auth_headers)

    overview = client.get("/api/media/overview", headers=auth_headers).json()
    assert overview["movies"] == 1
    assert overview["series"] == 2
    assert overview["episodes"] == 4
    assert overview["sources"] == 1

    movies = client.get("/api/media/movies?search=Alpha", headers=auth_headers).json()
    assert movies["total"] == 1
    movie = movies["items"][0]
    assert movie["year"] == 2024
    assert movie["cover"].startswith("https://image.tmdb.org/")
    assert movie["category_name"] == "Filmes | Ação"

    series = client.get("/api/media/series?search=Beta", headers=auth_headers).json()
    assert series["total"] == 1
    detail = client.get(
        f"/api/media/series/{series['items'][0]['id']}", headers=auth_headers
    ).json()
    assert len(detail["seasons"]) == 2
    assert detail["seasons"][0]["episode_count"] == 2

    categories = client.get("/api/media/categories?kind=movie", headers=auth_headers).json()
    assert categories[0]["name"] == "Filmes | Ação"
    assert categories[0]["count"] == 1

    delete = client.delete(f"/api/media/sources/{source_id}", headers=auth_headers)
    assert delete.status_code == 200
    assert client.get("/api/media/overview", headers=auth_headers).json()["movies"] == 0


def test_xtream_vod_and_series(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    source_id = _upload_and_wait(client, auth_headers)
    create_client(client, auth_headers, username="vod.user", password="Senha123")

    auth = client.get(
        "/player_api.php", params={"username": "vod.user", "password": "Senha123"}
    ).json()
    assert auth["user_info"]["auth"] == 1

    categories = client.get(
        "/player_api.php",
        params={
            "username": "vod.user",
            "password": "Senha123",
            "action": "get_vod_categories",
        },
    ).json()
    assert len(categories) == 1

    movies = client.get(
        "/player_api.php",
        params={
            "username": "vod.user",
            "password": "Senha123",
            "action": "get_vod_streams",
        },
    ).json()
    assert len(movies) == 1
    assert movies[0]["name"] == "Filme Alpha (2024)"
    movie = movies[0]

    info = client.get(
        "/player_api.php",
        params={
            "username": "vod.user",
            "password": "Senha123",
            "action": "get_vod_info",
            "vod_id": str(movie["stream_id"]),
        },
    ).json()
    assert info["movie_data"]["stream_id"] == movie["stream_id"]

    series_categories = client.get(
        "/player_api.php",
        params={
            "username": "vod.user",
            "password": "Senha123",
            "action": "get_series_categories",
        },
    ).json()
    assert len(series_categories) == 2

    series_response = client.get(
        "/player_api.php",
        params={
            "username": "vod.user",
            "password": "Senha123",
            "action": "get_series",
        },
    )
    assert "charset=utf-8" in series_response.headers["content-type"]
    assert "\\u00e9" in series_response.text
    series = series_response.json()
    beta = next(item for item in series if item["name"] == "Série Beta")
    detail = client.get(
        "/player_api.php",
        params={
            "username": "vod.user",
            "password": "Senha123",
            "action": "get_series_info",
            "series_id": str(beta["series_id"]),
        },
    ).json()
    assert set(detail["episodes"].keys()) == {"1", "2"}
    episode_id = detail["episodes"]["1"][0]["id"]

    movie_stream = client.get(
        f"/movie/vod.user/Senha123/{movie['stream_id']}.mp4", follow_redirects=False
    )
    assert movie_stream.status_code == 302
    assert movie_stream.headers["location"] == "http://origin.test/movie/demo/pass/101.mp4"

    episode_stream = client.get(
        f"/series/vod.user/Senha123/{episode_id}.mp4", follow_redirects=False
    )
    assert episode_stream.status_code == 302
    assert episode_stream.headers["location"].startswith("http://origin.test/series/")

    logs = client.get("/api/logs?event=vod", headers=auth_headers).json()
    assert logs["total"] == 1
    assert logs["items"][0]["channel_name"] == "Filme Alpha (2024)"

    assert client.delete(f"/api/media/sources/{source_id}", headers=auth_headers).status_code == 200
