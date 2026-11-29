from __future__ import annotations

from fastapi.testclient import TestClient

from app.models import MediaCategory, MediaSource, Movie, Series
from app.services.m3u_media import ParseStats, ParsedMedia, ParsedMovie
from app.services.media_sync import _replace_media

from conftest import create_client


def test_edit_imported_movie_and_series(
    client: TestClient, auth_headers: dict[str, str], db_session
) -> None:
    source = MediaSource(
        name="Fonte importada",
        source_type="url",
        is_active=True,
        last_sync_status="success",
    )
    db_session.add(source)
    db_session.flush()
    movie_category = MediaCategory(
        source_id=source.id,
        kind="movie",
        name="Catálogo importado",
        normalized_name="catalogo importado",
    )
    series_category = MediaCategory(
        source_id=source.id,
        kind="series",
        name="Séries importadas",
        normalized_name="series importadas",
    )
    db_session.add_all([movie_category, series_category])
    db_session.flush()
    movie = Movie(
        source_id=source.id,
        category_id=movie_category.id,
        external_id="imported-movie",
        name="Filme importado",
        normalized_name="filme importado",
        stream_url="https://origin.example.com/movie/imported.mp4",
        container_extension="mp4",
    )
    series = Series(
        source_id=source.id,
        category_id=series_category.id,
        external_id="imported-series",
        name="Série importada",
        normalized_name="serie importada",
        episode_count=0,
        season_count=0,
    )
    db_session.add_all([movie, series])
    db_session.commit()

    updated_movie = client.patch(
        f"/api/media/movies/{movie.id}",
        headers=auth_headers,
        json={"name": "Filme editado", "cover": "https://img.example/edited.jpg", "year": 2024},
    )
    assert updated_movie.status_code == 200, updated_movie.text
    assert updated_movie.json()["name"] == "Filme editado"
    assert updated_movie.json()["is_manual"] is False

    updated_series = client.patch(
        f"/api/media/series/{series.id}",
        headers=auth_headers,
        json={"name": "Série editada", "plot": "Nova sinopse", "rating": 8.5},
    )
    assert updated_series.status_code == 200, updated_series.text
    assert updated_series.json()["name"] == "Série editada"
    assert updated_series.json()["is_manual"] is False

    created_episode = client.post(
        f"/api/media/series/{series.id}/episodes",
        headers=auth_headers,
        json={
            "season": 7,
            "episode": 3,
            "title": "Episódio importado",
            "stream_url": "https://origin.example.com/series/imported-7-3.mp4",
        },
    )
    assert created_episode.status_code == 201, created_episode.text
    episode_id = created_episode.json()["id"]
    detail = client.get(f"/api/media/series/{series.id}", headers=auth_headers).json()
    assert detail["episode_count"] == 1
    assert detail["seasons"][0]["season"] == 7

    changed_episode = client.patch(
        f"/api/media/series/{series.id}/episodes/{episode_id}",
        headers=auth_headers,
        json={"title": "Episódio importado editado", "episode": 4},
    )
    assert changed_episode.status_code == 200, changed_episode.text
    assert changed_episode.json()["title"] == "Episódio importado editado"

    deleted_episode = client.delete(
        f"/api/media/series/{series.id}/episodes/{episode_id}",
        headers=auth_headers,
    )
    assert deleted_episode.status_code == 200
    detail = client.get(f"/api/media/series/{series.id}", headers=auth_headers).json()
    assert detail["episode_count"] == 0

    other_source = MediaSource(name="Outra fonte", source_type="url", is_active=True)
    db_session.add(other_source)
    db_session.flush()
    other_category = MediaCategory(
        source_id=other_source.id,
        kind="movie",
        name="Outra categoria",
        normalized_name="outra categoria",
    )
    db_session.add(other_category)
    db_session.commit()
    rejected = client.patch(
        f"/api/media/movies/{movie.id}",
        headers=auth_headers,
        json={"category_id": other_category.id},
    )
    assert rejected.status_code == 400


def test_manual_item_survives_source_sync(
    client: TestClient, auth_headers: dict[str, str], db_session
) -> None:
    source = MediaSource(
        name="Fonte com manual",
        source_type="url",
        is_active=True,
        last_sync_status="success",
    )
    db_session.add(source)
    db_session.flush()
    category = MediaCategory(
        source_id=source.id,
        kind="movie",
        name="Ação compartilhada",
        normalized_name="acao compartilhada",
    )
    db_session.add(category)
    db_session.flush()
    imported = Movie(
        source_id=source.id,
        category_id=category.id,
        external_id="imported-to-be-replaced",
        name="Filme importado antigo",
        normalized_name="filme importado antigo",
        stream_url="https://origin.example.com/movie/old.mp4",
        container_extension="mp4",
        is_manual=False,
    )
    db_session.add(imported)
    db_session.commit()

    created = client.post(
        "/api/media/manual/movies",
        headers=auth_headers,
        json={
            "name": "Filme manual preservado",
            "category_id": category.id,
            "stream_url": "https://origin.example.com/movie/manual.mp4",
        },
    )
    assert created.status_code == 201, created.text
    manual_movie_id = created.json()["id"]
    assert created.json()["source_id"] == source.id
    assert created.json()["is_manual"] is True

    parsed = ParsedMedia(
        movies=[
            ParsedMovie(
                external_id="new-imported",
                name="Filme importado novo",
                normalized_name="filme importado novo",
                year=2026,
                category="Ação compartilhada",
                cover=None,
                stream_url="https://origin.example.com/movie/new.mp4",
                container_extension="mp4",
            )
        ],
        series=[],
        stats=ParseStats(entries=1, movies=1),
    )
    _replace_media(db_session, source, parsed)
    db_session.commit()

    preserved = db_session.get(Movie, manual_movie_id)
    assert preserved is not None
    assert preserved.is_manual is True
    assert preserved.name == "Filme manual preservado"
    imported_names = {
        movie.name
        for movie in db_session.query(Movie).filter(Movie.source_id == source.id, Movie.is_manual.is_(False))
    }
    assert imported_names == {"Filme importado novo"}


def test_manual_movie_series_and_episodes(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    movie_category = client.post(
        "/api/media/manual/categories",
        headers=auth_headers,
        json={"name": "Filmes Manuais", "kind": "movie", "sort_order": 1},
    )
    assert movie_category.status_code == 201, movie_category.text
    movie_category_id = movie_category.json()["id"]

    series_category = client.post(
        "/api/media/manual/categories",
        headers=auth_headers,
        json={"name": "Séries Manuais", "kind": "series", "sort_order": 2},
    )
    assert series_category.status_code == 201, series_category.text
    series_category_id = series_category.json()["id"]

    assert (
        client.get("/api/media/sources", headers=auth_headers).json()["total"] == 0
    )

    movie = client.post(
        "/api/media/manual/movies",
        headers=auth_headers,
        json={
            "name": "Filme Manual",
            "category_id": movie_category_id,
            "stream_url": "https://origin.example.com/movie/manual.mp4",
            "year": 2026,
            "cover": "https://img.example/manual.jpg",
        },
    )
    assert movie.status_code == 201, movie.text
    assert movie.json()["is_manual"] is True
    movie_id = movie.json()["id"]

    series = client.post(
        "/api/media/manual/series",
        headers=auth_headers,
        json={
            "name": "Série Manual",
            "category_id": series_category_id,
            "plot": "Uma série criada no painel.",
            "year": 2026,
        },
    )
    assert series.status_code == 201, series.text
    series_id = series.json()["id"]
    assert series.json()["is_manual"] is True

    for season, episode in ((1, 1), (1, 2), (2, 1)):
        response = client.post(
            f"/api/media/manual/series/{series_id}/episodes",
            headers=auth_headers,
            json={
                "season": season,
                "episode": episode,
                "title": f"Episódio {season}x{episode}",
                "stream_url": f"https://origin.example.com/series/{season}-{episode}.mp4",
            },
        )
        assert response.status_code == 201, response.text

    duplicate = client.post(
        f"/api/media/manual/series/{series_id}/episodes",
        headers=auth_headers,
        json={
            "season": 1,
            "episode": 1,
            "title": "Duplicado",
            "stream_url": "https://origin.example.com/series/dup.mp4",
        },
    )
    assert duplicate.status_code == 409

    detail = client.get(f"/api/media/series/{series_id}", headers=auth_headers)
    assert detail.status_code == 200, detail.text
    assert detail.json()["episode_count"] == 3
    assert detail.json()["season_count"] == 2
    assert len(detail.json()["seasons"]) == 2

    overview = client.get("/api/media/overview", headers=auth_headers).json()
    assert overview["movies"] == 1
    assert overview["series"] == 1
    assert overview["episodes"] == 3
    assert overview["sources"] == 0

    create_client(client, auth_headers, username="manual.vod", password="Senha123")
    auth = client.get(
        "/player_api.php",
        params={"username": "manual.vod", "password": "Senha123", "action": "get_vod_streams"},
    )
    assert auth.status_code == 200
    assert any(item["name"] == "Filme Manual" for item in auth.json())

    series_payload = client.get(
        "/player_api.php",
        params={"username": "manual.vod", "password": "Senha123", "action": "get_series"},
    ).json()
    assert any(item["name"] == "Série Manual" for item in series_payload)

    info = client.get(
        "/player_api.php",
        params={
            "username": "manual.vod",
            "password": "Senha123",
            "action": "get_series_info",
            "series_id": series_id,
        },
    ).json()
    assert "1" in info["episodes"]
    assert len(info["episodes"]["1"]) == 2

    blocked = client.delete(
        f"/api/media/manual/categories/{movie_category_id}", headers=auth_headers
    )
    assert blocked.status_code == 409

    assert (
        client.delete(f"/api/media/manual/movies/{movie_id}", headers=auth_headers).status_code
        == 200
    )
    assert (
        client.delete(f"/api/media/manual/series/{series_id}", headers=auth_headers).status_code
        == 200
    )
    assert (
        client.delete(
            f"/api/media/manual/categories/{movie_category_id}", headers=auth_headers
        ).status_code
        == 200
    )
