from __future__ import annotations

import csv
import io

from fastapi.testclient import TestClient

from conftest import create_category, create_channel


def test_channel_csv_export_and_roundtrip(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    category = create_category(client, auth_headers, "Esportes")
    channel = create_channel(client, auth_headers, category["id"], "Canal Um")

    exported = client.get("/api/channels/export", headers=auth_headers)
    assert exported.status_code == 200
    assert "text/csv" in exported.headers["content-type"]
    text = exported.content.decode("utf-8-sig")
    assert "categoria,categoria_ativa,ordem_categoria,nome,url" in text
    assert "Esportes" in text
    assert channel["stream_url"] in text

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "categoria",
            "categoria_ativa",
            "ordem_categoria",
            "nome",
            "url",
            "logo",
            "epg_id",
            "ativo",
            "ordem_canal",
        ]
    )
    writer.writerow(
        [
            "Filmes, Ação",
            "sim",
            "4",
            "Canal Dois",
            "https://origin.example.com/live/dois.m3u8",
            "",
            "canal.dois",
            "sim",
            "2",
        ]
    )
    imported = client.post(
        "/api/channels/import/csv",
        headers=auth_headers,
        files={"file": ("canais.csv", output.getvalue().encode("utf-8"), "text/csv")},
    )
    assert imported.status_code == 200, imported.text
    result = imported.json()
    assert result["channels_created"] == 1
    assert result["categories_created"] == 1

    categories = client.get("/api/categories", headers=auth_headers).json()["items"]
    imported_category = next(item for item in categories if item["name"] == "Filmes, Ação")
    assert imported_category["name"] == "Filmes, Ação"
    channels = client.get("/api/channels", headers=auth_headers).json()
    assert channels["total"] == 2
    imported_channel = next(item for item in channels["items"] if item["name"] == "Canal Dois")
    assert imported_channel["category"]["name"] == "Filmes, Ação"

    repeated = client.post(
        "/api/channels/import/csv",
        headers=auth_headers,
        files={"file": ("canais.csv", output.getvalue().encode("utf-8"), "text/csv")},
    )
    assert repeated.status_code == 200
    assert repeated.json()["channels_updated"] == 1
    assert client.get("/api/channels", headers=auth_headers).json()["total"] == 2


def test_delete_all_channels_and_categories(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    category = create_category(client, auth_headers, "Temporária")
    create_channel(client, auth_headers, category["id"], "Canal Temporário")
    bouquet = client.post(
        "/api/bouquets",
        headers=auth_headers,
        json={"name": "Bouquet Temporário", "category_ids": [category["id"]]},
    )
    assert bouquet.status_code == 201, bouquet.text

    response = client.delete("/api/channels/all", headers=auth_headers)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["channels_deleted"] == 1
    assert result["categories_deleted"] == 1
    assert client.get("/api/channels", headers=auth_headers).json()["total"] == 0
    assert client.get("/api/categories", headers=auth_headers).json()["total"] == 0
    bouquets = client.get("/api/bouquets", headers=auth_headers).json()["items"]
    assert bouquets[0]["categories"] == []


def test_channel_m3u_import_keeps_only_live_channels(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    playlist = """#EXTM3U
#EXTINF:-1 tvg-id="live.um" tvg-logo="https://img.example/um.png" group-title="Ao Vivo",Canal Ao Vivo Um
http://origin.example.com/live/um.ts
#EXTINF:-1 tvg-id="filme.um" group-title="Filmes",Filme Um
http://origin.example.com/movie/um.mp4
#EXTINF:-1 tvg-id="serie.um" group-title="Séries",Série Um
http://origin.example.com/series/um.mp4
#EXTINF:-1 group-title="Ao Vivo",Canal Ao Vivo Dois
http://origin.example.com/live/dois.m3u8
"""
    response = client.post(
        "/api/channels/import/m3u",
        headers=auth_headers,
        files={"file": ("lista.m3u", playlist.encode("utf-8"), "audio/x-mpegurl")},
    )
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["channels_created"] == 2
    assert result["vod_skipped"] == 2

    channels = client.get("/api/channels", headers=auth_headers).json()
    names = {item["name"] for item in channels["items"]}
    assert names == {"Canal Ao Vivo Um", "Canal Ao Vivo Dois"}
    categories = client.get("/api/categories", headers=auth_headers).json()["items"]
    assert [item["name"] for item in categories] == ["Ao Vivo"]
    um = next(item for item in channels["items"] if item["name"] == "Canal Ao Vivo Um")
    assert um["epg_id"] == "live.um"
    assert um["logo"] == "https://img.example/um.png"
