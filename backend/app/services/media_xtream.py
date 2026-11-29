from __future__ import annotations

from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from ..models import Episode, MediaCategory, MediaSource, Movie, Series
from ..utils import to_unix

ADULT_MARKERS = ("adult", "xxx", "adulto")


def _is_adult(category_name: str) -> str:
    normalized = (category_name or "").casefold()
    return "1" if any(marker in normalized for marker in ADULT_MARKERS) else "0"


def _base_movie_query():
    return (
        select(Movie)
        .join(Movie.source)
        .join(Movie.category)
        .where(
            Movie.is_active.is_(True),
            MediaSource.is_active.is_(True),
            MediaCategory.is_active.is_(True),
        )
    )


def _base_series_query():
    return (
        select(Series)
        .join(Series.source)
        .join(Series.category)
        .where(
            Series.is_active.is_(True),
            MediaSource.is_active.is_(True),
            MediaCategory.is_active.is_(True),
        )
    )


def vod_categories(db: Session) -> list[dict]:
    rows = db.execute(
        select(MediaCategory)
        .join(Movie, Movie.category_id == MediaCategory.id)
        .join(MediaSource, Movie.source_id == MediaSource.id)
        .where(
            MediaCategory.kind == "movie",
            MediaCategory.is_active.is_(True),
            Movie.is_active.is_(True),
            MediaSource.is_active.is_(True),
        )
        .distinct()
        .order_by(MediaCategory.sort_order, MediaCategory.name)
    ).scalars()
    return [
        {"category_id": str(category.id), "category_name": category.name, "parent_id": 0}
        for category in rows
    ]


def vod_streams(db: Session, category_id: str | None = None) -> list[dict]:
    query = _base_movie_query().options(joinedload(Movie.category))
    if category_id and category_id != "0":
        try:
            query = query.where(Movie.category_id == int(category_id))
        except (TypeError, ValueError):
            return []
    movies = list(db.scalars(query.order_by(Movie.name)))
    payload: list[dict] = []
    for index, movie in enumerate(movies, start=1):
        category_name = movie.category.name if movie.category else ""
        payload.append(
            {
                "num": index,
                "name": movie.name,
                "stream_type": "movie",
                "stream_id": movie.id,
                "stream_icon": movie.cover or "",
                "rating": "0",
                "rating_5based": 0,
                "added": str(to_unix(movie.created_at) or ""),
                "is_adult": _is_adult(category_name),
                "category_id": str(movie.category_id),
                "container_extension": movie.container_extension,
                "custom_sid": "",
                "direct_source": "",
            }
        )
    return payload


def vod_info(db: Session, movie_id: str | None) -> dict:
    try:
        movie_pk = int(movie_id or "")
    except (TypeError, ValueError):
        return {}
    movie = db.scalar(
        _base_movie_query()
        .options(joinedload(Movie.category), joinedload(Movie.source))
        .where(Movie.id == movie_pk)
    )
    if movie is None:
        return {}
    category_name = movie.category.name if movie.category else ""
    return {
        "info": {
            "movie_image": movie.cover or "",
            "cover_big": movie.cover or "",
            "name": movie.name,
            "o_name": movie.name,
            "plot": "",
            "cast": "",
            "director": "",
            "genre": category_name,
            "releasedate": str(movie.year) if movie.year else "",
            "releaseDate": str(movie.year) if movie.year else "",
            "rating": "0",
            "rating_5based": 0,
            "duration": "0",
            "duration_secs": 0,
            "backdrop_path": [],
            "youtube_trailer": "",
            "tmdb_id": "",
            "is_adult": _is_adult(category_name),
        },
        "movie_data": {
            "stream_id": movie.id,
            "name": movie.name,
            "added": str(to_unix(movie.created_at) or ""),
            "category_id": str(movie.category_id),
            "container_extension": movie.container_extension,
            "custom_sid": "",
            "direct_source": "",
        },
    }


def series_categories(db: Session) -> list[dict]:
    rows = db.execute(
        select(MediaCategory)
        .join(Series, Series.category_id == MediaCategory.id)
        .join(MediaSource, Series.source_id == MediaSource.id)
        .where(
            MediaCategory.kind == "series",
            MediaCategory.is_active.is_(True),
            Series.is_active.is_(True),
            MediaSource.is_active.is_(True),
        )
        .distinct()
        .order_by(MediaCategory.sort_order, MediaCategory.name)
    ).scalars()
    return [
        {"category_id": str(category.id), "category_name": category.name, "parent_id": 0}
        for category in rows
    ]


def series_list(db: Session, category_id: str | None = None) -> list[dict]:
    query = _base_series_query().options(joinedload(Series.category))
    if category_id and category_id != "0":
        try:
            query = query.where(Series.category_id == int(category_id))
        except (TypeError, ValueError):
            return []
    series_items = list(db.scalars(query.order_by(Series.name)))
    payload: list[dict] = []
    for index, series in enumerate(series_items, start=1):
        category_name = series.category.name if series.category else ""
        payload.append(
            {
                "num": index,
                "name": series.name,
                "series_id": series.id,
                "cover": series.cover or "",
                "plot": series.plot or "",
                "cast": "",
                "director": "",
                "genre": category_name,
                "releaseDate": str(series.year) if series.year else "",
                "last_modified": str(to_unix(series.updated_at) or ""),
                "rating": str(series.rating or "0"),
                "rating_5based": 0,
                "backdrop_path": [],
                "youtube_trailer": "",
                "episode_run_time": "0",
                "category_id": str(series.category_id),
                "is_adult": _is_adult(category_name),
            }
        )
    return payload


def series_info(db: Session, series_id: str | None) -> dict:
    try:
        series_pk = int(series_id or "")
    except (TypeError, ValueError):
        return {}
    series = db.scalar(
        _base_series_query()
        .options(
            joinedload(Series.category),
            joinedload(Series.source),
            selectinload(Series.episodes),
        )
        .where(Series.id == series_pk)
    )
    if series is None:
        return {}

    grouped: dict[int, list[Episode]] = defaultdict(list)
    for episode in series.episodes:
        if episode.is_active:
            grouped[episode.season].append(episode)

    episodes_payload: dict[str, list[dict]] = {}
    seasons_payload: list[dict] = []
    for season_number in sorted(grouped):
        episodes = sorted(grouped[season_number], key=lambda item: (item.episode, item.id))
        episodes_payload[str(season_number)] = [
            {
                "id": episode.id,
                "episode_num": episode.episode,
                "title": episode.title,
                "container_extension": episode.container_extension,
                "info": {
                    "movie_image": series.cover or "",
                    "plot": "",
                    "releasedate": "",
                    "duration_secs": 0,
                    "duration": "",
                    "rating": 0,
                    "season": episode.season,
                },
                "custom_sid": "",
                "added": str(to_unix(episode.created_at) or ""),
                "season": episode.season,
                "direct_source": "",
            }
            for episode in episodes
        ]
        seasons_payload.append(
            {
                "season_number": season_number,
                "name": f"Temporada {season_number}",
                "overview": "",
                "cover": series.cover or "",
                "cover_big": series.cover or "",
                "episode_count": len(episodes),
                "air_date": "",
            }
        )

    category_name = series.category.name if series.category else ""
    return {
        "seasons": seasons_payload,
        "info": {
            "name": series.name,
            "cover": series.cover or "",
            "cover_big": series.cover or "",
            "plot": series.plot or "",
            "cast": "",
            "director": "",
            "genre": category_name,
            "releaseDate": str(series.year) if series.year else "",
            "last_modified": str(to_unix(series.updated_at) or ""),
            "rating": str(series.rating or "0"),
            "rating_5based": 0,
            "backdrop_path": [],
            "youtube_trailer": "",
            "episode_run_time": "0",
            "category_id": str(series.category_id),
            "is_adult": _is_adult(category_name),
        },
        "episodes": episodes_payload,
    }
