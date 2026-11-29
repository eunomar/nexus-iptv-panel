from __future__ import annotations

from sqlalchemy.orm import Session

from .models import (
    AccessLog,
    Bouquet,
    Category,
    Channel,
    Client,
    Episode,
    MediaCategory,
    MediaSource,
    Movie,
    Series,
)
from .security import decrypt_client_password
from .services.xtream import accessible_categories, client_status
from .utils import as_utc


def category_dict(category: Category, channel_count: int = 0) -> dict:
    return {
        "id": category.id,
        "name": category.name,
        "description": category.description,
        "sort_order": category.sort_order,
        "is_active": category.is_active,
        "channel_count": channel_count,
        "created_at": as_utc(category.created_at),
    }


def channel_dict(channel: Channel) -> dict:
    category = channel.category
    return {
        "id": channel.id,
        "name": channel.name,
        "stream_url": channel.stream_url,
        "category_id": channel.category_id,
        "category": {"id": category.id, "name": category.name} if category else None,
        "logo": channel.logo,
        "epg_id": channel.epg_id,
        "is_active": channel.is_active,
        "sort_order": channel.sort_order,
        "created_at": as_utc(channel.created_at),
        "updated_at": as_utc(channel.updated_at),
    }


def bouquet_dict(bouquet: Bouquet, client_count: int = 0) -> dict:
    categories = sorted(bouquet.categories, key=lambda item: (item.sort_order, item.name.lower()))
    return {
        "id": bouquet.id,
        "name": bouquet.name,
        "description": bouquet.description,
        "is_active": bouquet.is_active,
        "sort_order": bouquet.sort_order,
        "categories": [{"id": category.id, "name": category.name} for category in categories],
        "category_count": len(categories),
        "client_count": client_count,
        "created_at": as_utc(bouquet.created_at),
    }


def client_dict(db: Session, client: Client, active_connections: int = 0) -> dict:
    status = client_status(client)
    return {
        "id": client.id,
        "username": client.username,
        "password": decrypt_client_password(client.password_encrypted),
        "full_name": client.full_name,
        "email": client.email,
        "notes": client.notes,
        "max_connections": client.max_connections,
        "expires_at": as_utc(client.expires_at),
        "is_trial": client.is_trial,
        "is_active": client.is_active,
        "last_seen_at": as_utc(client.last_seen_at),
        "created_at": as_utc(client.created_at),
        "updated_at": as_utc(client.updated_at),
        "status": status,
        "is_expired": status == "expired",
        "reseller_id": client.reseller_id,
        "reseller_name": (
            (client.reseller.full_name or client.reseller.username)
            if client.reseller is not None
            else None
        ),
        "bouquets": [
            {"id": bouquet.id, "name": bouquet.name}
            for bouquet in sorted(client.bouquets, key=lambda item: (item.sort_order, item.name.lower()))
        ],
        "allowed_categories_count": len(accessible_categories(db, client)),
        "active_connections": active_connections,
    }


def log_dict(entry: AccessLog) -> dict:
    return {
        "id": entry.id,
        "client_id": entry.client_id,
        "username": entry.username_snapshot,
        "event": entry.event,
        "success": entry.success,
        "ip_address": entry.ip_address,
        "user_agent": entry.user_agent,
        "channel_id": entry.channel_id,
        "channel_name": entry.channel_name,
        "detail": entry.detail,
        "created_at": as_utc(entry.created_at),
    }


def client_summary_dict(client: Client) -> dict:
    return {
        "id": client.id,
        "username": client.username,
        "full_name": client.full_name,
        "expires_at": as_utc(client.expires_at),
        "status": client_status(client),
    }


def media_source_dict(source: MediaSource) -> dict:
    return {
        "id": source.id,
        "name": source.name,
        "source_type": source.source_type,
        "url": source.url,
        "is_active": source.is_active,
        "last_sync_status": source.last_sync_status,
        "last_sync_error": source.last_sync_error,
        "last_sync_started_at": as_utc(source.last_sync_started_at),
        "last_sync_finished_at": as_utc(source.last_sync_finished_at),
        "sync_duration_seconds": source.sync_duration_seconds,
        "auto_sync_enabled": source.auto_sync_enabled,
        "sync_interval_minutes": source.sync_interval_minutes,
        "next_sync_at": as_utc(source.next_sync_at),
        "movie_count": source.movie_count,
        "series_count": source.series_count,
        "episode_count": source.episode_count,
        "created_at": as_utc(source.created_at),
    }


def media_category_dict(category: MediaCategory, count: int = 0) -> dict:
    return {
        "id": category.id,
        "name": category.name,
        "kind": category.kind,
        "source_id": category.source_id,
        "source_name": category.source.name if category.source else "",
        "is_manual": bool(category.source and category.source.source_type == "manual"),
        "sort_order": category.sort_order,
        "is_active": category.is_active,
        "count": count,
    }


def movie_dict(movie: Movie) -> dict:
    return {
        "id": movie.id,
        "name": movie.name,
        "year": movie.year,
        "cover": movie.cover,
        "category_id": movie.category_id,
        "category_name": movie.category.name if movie.category else "Sem categoria",
        "source_id": movie.source_id,
        "source_name": movie.source.name if movie.source else "",
        "container_extension": movie.container_extension,
        "stream_url": movie.stream_url,
        "is_manual": bool(movie.is_manual),
        "created_at": as_utc(movie.created_at),
    }


def series_dict(series: Series) -> dict:
    return {
        "id": series.id,
        "name": series.name,
        "cover": series.cover,
        "plot": series.plot,
        "year": series.year,
        "rating": series.rating,
        "category_id": series.category_id,
        "category_name": series.category.name if series.category else "Sem categoria",
        "source_id": series.source_id,
        "source_name": series.source.name if series.source else "",
        "season_count": series.season_count,
        "episode_count": series.episode_count,
        "is_manual": bool(series.is_manual),
        "created_at": as_utc(series.created_at),
    }


def episode_dict(episode: Episode) -> dict:
    return {
        "id": episode.id,
        "season": episode.season,
        "episode": episode.episode,
        "title": episode.title,
        "stream_url": episode.stream_url,
        "container_extension": episode.container_extension,
        "is_active": episode.is_active,
        "created_at": as_utc(episode.created_at),
    }
