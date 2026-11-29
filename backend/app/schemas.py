from __future__ import annotations

import re
from datetime import datetime, timezone

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .utils import is_http_url

USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,32}$")
FORBIDDEN_PASSWORD_CHARS = set("/\\?#")


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------- auth / admin
class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class AdminOut(BaseModel):
    id: int
    username: str
    full_name: str | None = None
    role: str = "admin"
    login_credits: int = 0
    last_login_at: datetime | None = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    admin: AdminOut


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


# ------------------------------------------------------------------ resellers
class ResellerCreate(BaseModel):
    username: str = Field(min_length=3, max_length=32, pattern=r"^[A-Za-z0-9_.-]+$")
    password: str = Field(min_length=8, max_length=128)
    full_name: str | None = Field(default=None, max_length=160)
    login_credits: int = Field(default=0, ge=0, le=100000)
    is_active: bool = True


class ResellerUpdate(BaseModel):
    username: str | None = Field(default=None, min_length=3, max_length=32, pattern=r"^[A-Za-z0-9_.-]+$")
    password: str | None = Field(default=None, min_length=8, max_length=128)
    full_name: str | None = Field(default=None, max_length=160)
    is_active: bool | None = None


class ResellerCreditRequest(BaseModel):
    amount: int = Field(gt=0, le=100000)


class ResellerOut(BaseModel):
    id: int
    username: str
    full_name: str | None
    login_credits: int
    is_active: bool
    created_at: datetime
    last_login_at: datetime | None
    client_count: int
    trial_count: int
    active_count: int


class ResellerPage(BaseModel):
    items: list[ResellerOut]
    total: int


class ResellerOverview(BaseModel):
    username: str
    full_name: str | None
    login_credits: int
    client_count: int
    trial_count: int
    active_count: int


# ------------------------------------------------------------------- categories
class CategoryBase(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=255)
    sort_order: int = Field(default=0, ge=0, le=9999)
    is_active: bool = True

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("O nome da categoria é obrigatório")
        return value

    @field_validator("description")
    @classmethod
    def clean_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class CategoryCreate(CategoryBase):
    pass


class CategoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=255)
    sort_order: int | None = Field(default=None, ge=0, le=9999)
    is_active: bool | None = None

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("O nome da categoria é obrigatório")
        return value

    @field_validator("description")
    @classmethod
    def clean_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class CategoryMini(BaseModel):
    id: int
    name: str


class CategoryOut(BaseModel):
    id: int
    name: str
    description: str | None
    sort_order: int
    is_active: bool
    channel_count: int = 0
    created_at: datetime


class CategoryPage(BaseModel):
    items: list[CategoryOut]
    total: int


# --------------------------------------------------------------------- bouquets
class BouquetBase(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=255)
    is_active: bool = True
    sort_order: int = Field(default=0, ge=0, le=9999)
    category_ids: list[int] = Field(default_factory=list)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("O nome do bouquet é obrigatório")
        return value

    @field_validator("description")
    @classmethod
    def clean_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None

    @field_validator("category_ids")
    @classmethod
    def unique_categories(cls, value: list[int]) -> list[int]:
        return list(dict.fromkeys(value))


class BouquetCreate(BouquetBase):
    pass


class BouquetUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=255)
    is_active: bool | None = None
    sort_order: int | None = Field(default=None, ge=0, le=9999)
    category_ids: list[int] | None = None

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("O nome do bouquet é obrigatório")
        return value

    @field_validator("description")
    @classmethod
    def clean_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None

    @field_validator("category_ids")
    @classmethod
    def unique_categories(cls, value: list[int] | None) -> list[int] | None:
        return list(dict.fromkeys(value)) if value is not None else None


class BouquetMini(BaseModel):
    id: int
    name: str


class BouquetOut(BaseModel):
    id: int
    name: str
    description: str | None
    is_active: bool
    sort_order: int
    categories: list[CategoryMini]
    category_count: int
    client_count: int = 0
    created_at: datetime


class BouquetPage(BaseModel):
    items: list[BouquetOut]
    total: int


# ---------------------------------------------------------------------- channels
class ChannelBase(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    stream_url: str = Field(min_length=8, max_length=2048)
    category_id: int = Field(gt=0)
    logo: str | None = Field(default=None, max_length=1024)
    epg_id: str | None = Field(default=None, max_length=160)
    is_active: bool = True
    sort_order: int = Field(default=0, ge=0, le=9999)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("O nome do canal é obrigatório")
        return value

    @field_validator("stream_url")
    @classmethod
    def validate_stream_url(cls, value: str) -> str:
        value = value.strip()
        if not is_http_url(value):
            raise ValueError("A URL do stream deve começar com http:// ou https://")
        return value

    @field_validator("logo")
    @classmethod
    def validate_logo(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            return None
        if not is_http_url(value):
            raise ValueError("O logo deve ser uma URL http(s) válida")
        return value

    @field_validator("epg_id")
    @classmethod
    def clean_epg_id(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class ChannelCreate(ChannelBase):
    pass


class ChannelUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    stream_url: str | None = Field(default=None, min_length=8, max_length=2048)
    category_id: int | None = Field(default=None, gt=0)
    logo: str | None = Field(default=None, max_length=1024)
    epg_id: str | None = Field(default=None, max_length=160)
    is_active: bool | None = None
    sort_order: int | None = Field(default=None, ge=0, le=9999)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("O nome do canal é obrigatório")
        return value

    @field_validator("epg_id")
    @classmethod
    def clean_epg_id(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None

    @field_validator("stream_url")
    @classmethod
    def validate_stream_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not is_http_url(value):
            raise ValueError("A URL do stream deve começar com http:// ou https://")
        return value

    @field_validator("logo")
    @classmethod
    def validate_logo(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            return None
        if not is_http_url(value):
            raise ValueError("O logo deve ser uma URL http(s) válida")
        return value


class ChannelOut(BaseModel):
    id: int
    name: str
    stream_url: str
    category_id: int
    category: CategoryMini | None = None
    logo: str | None
    epg_id: str | None
    is_active: bool
    sort_order: int
    created_at: datetime
    updated_at: datetime


class ChannelPage(BaseModel):
    items: list[ChannelOut]
    total: int
    page: int
    page_size: int


# ----------------------------------------------------------------------- clients
def _clean_username(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    if not USERNAME_RE.fullmatch(value):
        raise ValueError("Usuário deve ter 3-32 caracteres: letras, números, ponto, hífen ou _")
    return value


def _clean_password(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    if len(value) < 4:
        raise ValueError("A senha deve ter pelo menos 4 caracteres")
    if any(char.isspace() for char in value) or any(char in FORBIDDEN_PASSWORD_CHARS for char in value):
        raise ValueError("A senha não pode conter espaços, /, \\, ? ou #")
    return value


def _normalize_expiry(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


class ClientBase(BaseModel):
    full_name: str | None = Field(default=None, max_length=160)
    email: str | None = Field(default=None, max_length=160)
    notes: str | None = Field(default=None, max_length=2000)
    max_connections: int = Field(default=1, ge=1, le=100)
    expires_at: datetime | None = None
    is_active: bool = True
    bouquet_ids: list[int] = Field(default_factory=list)

    @field_validator("expires_at")
    @classmethod
    def normalize_expiry(cls, value: datetime | None) -> datetime | None:
        return _normalize_expiry(value)

    @field_validator("bouquet_ids")
    @classmethod
    def unique_bouquets(cls, value: list[int]) -> list[int]:
        return list(dict.fromkeys(value))


class ClientCreate(ClientBase):
    username: str | None = Field(default=None, max_length=32)
    password: str | None = Field(default=None, max_length=64)

    @field_validator("username")
    @classmethod
    def username_valid(cls, value: str | None) -> str | None:
        return _clean_username(value)

    @field_validator("password")
    @classmethod
    def password_valid(cls, value: str | None) -> str | None:
        return _clean_password(value)


class ClientUpdate(BaseModel):
    username: str | None = Field(default=None, max_length=32)
    password: str | None = Field(default=None, max_length=64)
    full_name: str | None = Field(default=None, max_length=160)
    email: str | None = Field(default=None, max_length=160)
    notes: str | None = Field(default=None, max_length=2000)
    max_connections: int | None = Field(default=None, ge=1, le=100)
    expires_at: datetime | None = None
    is_active: bool | None = None
    bouquet_ids: list[int] | None = None

    @field_validator("username")
    @classmethod
    def username_valid(cls, value: str | None) -> str | None:
        return _clean_username(value)

    @field_validator("password")
    @classmethod
    def password_valid(cls, value: str | None) -> str | None:
        return _clean_password(value)

    @field_validator("expires_at")
    @classmethod
    def normalize_expiry(cls, value: datetime | None) -> datetime | None:
        return _normalize_expiry(value)


class ClientOut(BaseModel):
    id: int
    username: str
    password: str
    full_name: str | None
    email: str | None
    notes: str | None
    max_connections: int
    expires_at: datetime
    is_trial: bool
    is_active: bool
    last_seen_at: datetime | None
    created_at: datetime
    updated_at: datetime
    status: str
    is_expired: bool
    reseller_id: int | None = None
    reseller_name: str | None = None
    bouquets: list[BouquetMini]
    allowed_categories_count: int
    active_connections: int = 0


class ClientSummary(BaseModel):
    id: int
    username: str
    full_name: str | None
    expires_at: datetime
    status: str


class ClientPage(BaseModel):
    items: list[ClientOut]
    total: int
    page: int
    page_size: int


class ClientLinks(BaseModel):
    server_url: str
    username: str
    password: str
    m3u_url: str
    player_api_url: str
    xmltv_url: str
    stream_mode: str


class ClientRenewRequest(BaseModel):
    months: int = Field(default=1, ge=1, le=36)


class ClientTrialCreate(BaseModel):
    duration_minutes: int = Field(default=120, ge=5, le=360)
    bouquet_ids: list[int] = Field(default_factory=list)
    full_name: str | None = Field(default=None, max_length=160)

    @field_validator("bouquet_ids")
    @classmethod
    def unique_bouquets(cls, value: list[int]) -> list[int]:
        return list(dict.fromkeys(value))


# --------------------------------------------------------------------------- logs
class AccessLogOut(BaseModel):
    id: int
    client_id: int | None
    username: str | None
    event: str
    success: bool
    ip_address: str | None
    user_agent: str | None
    channel_id: int | None
    channel_name: str | None
    detail: str | None
    created_at: datetime


class AccessLogPage(BaseModel):
    items: list[AccessLogOut]
    total: int
    page: int
    page_size: int


# ---------------------------------------------------------------------- dashboard
class CategoryCount(BaseModel):
    name: str
    count: int


class DashboardStats(BaseModel):
    channels_total: int
    channels_active: int
    categories_total: int
    bouquets_total: int
    clients_total: int
    clients_active: int
    clients_expired: int
    clients_disabled: int
    connections_now: int
    streams_24h: int
    logins_24h: int
    category_breakdown: list[CategoryCount]
    recent_logs: list[AccessLogOut]
    expiring_clients: list[ClientSummary]
    system: "SystemInfo"


class SystemInfo(BaseModel):
    app_name: str
    version: str
    environment: str
    stream_mode: str
    public_base_url: str
    timezone: str
    strict_connection_limit: bool
    database: str


DashboardStats.model_rebuild()


class MessageResponse(BaseModel):
    message: str


class ChannelImportResult(BaseModel):
    categories_created: int = 0
    categories_updated: int = 0
    channels_created: int = 0
    channels_updated: int = 0
    channels_skipped: int = 0
    vod_skipped: int = 0


class ChannelBulkDeleteResult(BaseModel):
    message: str
    channels_deleted: int
    categories_deleted: int


class M3UUrlImport(BaseModel):
    url: str = Field(min_length=8, max_length=2048)

    @field_validator("url")
    @classmethod
    def valid_url(cls, value: str) -> str:
        value = value.strip()
        if not is_http_url(value):
            raise ValueError("Informe uma URL HTTP(S) válida")
        return value


class HealthResponse(BaseModel):
    status: str
    version: str


# ------------------------------------------------------------------- media / VOD
class MediaSourceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    url: str = Field(min_length=8, max_length=2048)
    is_active: bool = True
    auto_sync_enabled: bool = False
    sync_interval_minutes: int = Field(default=360, ge=5, le=10080)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Informe um nome para a fonte")
        return value

    @field_validator("url")
    @classmethod
    def validate_url(cls, value: str) -> str:
        value = value.strip()
        if not is_http_url(value):
            raise ValueError("A URL da playlist deve começar com http:// ou https://")
        return value


class MediaSourceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=160)
    url: str | None = Field(default=None, min_length=8, max_length=2048)
    is_active: bool | None = None
    auto_sync_enabled: bool | None = None
    sync_interval_minutes: int | None = Field(default=None, ge=5, le=10080)

    @field_validator("url")
    @classmethod
    def validate_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not is_http_url(value):
            raise ValueError("A URL da playlist deve começar com http:// ou https://")
        return value


class MediaSourceOut(BaseModel):
    id: int
    name: str
    source_type: str
    url: str | None
    is_active: bool
    last_sync_status: str
    last_sync_error: str | None
    last_sync_started_at: datetime | None
    last_sync_finished_at: datetime | None
    sync_duration_seconds: int | None
    auto_sync_enabled: bool
    sync_interval_minutes: int
    next_sync_at: datetime | None
    movie_count: int
    series_count: int
    episode_count: int
    created_at: datetime


class MediaSourcePage(BaseModel):
    items: list[MediaSourceOut]
    total: int


class MediaCategoryOut(BaseModel):
    id: int
    name: str
    kind: str
    source_id: int
    source_name: str = ""
    is_manual: bool = False
    sort_order: int
    count: int
    is_active: bool = True


class ManualCategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    kind: str = Field(pattern="^(movie|series)$")
    sort_order: int = Field(default=0, ge=0, le=9999)
    is_active: bool = True

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("O nome da categoria é obrigatório")
        return value


class ManualCategoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    sort_order: int | None = Field(default=None, ge=0, le=9999)
    is_active: bool | None = None

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("O nome da categoria é obrigatório")
        return value


class MovieOut(BaseModel):
    id: int
    name: str
    year: int | None
    cover: str | None
    category_id: int
    category_name: str
    source_id: int
    source_name: str
    container_extension: str
    stream_url: str
    is_manual: bool = False
    created_at: datetime


class ManualMovieCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    category_id: int
    stream_url: str = Field(min_length=8, max_length=2048)
    cover: str | None = Field(default=None, max_length=2048)
    year: int | None = Field(default=None, ge=1880, le=2100)
    is_active: bool = True

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("O nome do filme é obrigatório")
        return value

    @field_validator("stream_url")
    @classmethod
    def valid_stream_url(cls, value: str) -> str:
        value = value.strip()
        if not is_http_url(value):
            raise ValueError("A URL do filme deve começar com http:// ou https://")
        return value


class ManualMovieUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    category_id: int | None = None
    stream_url: str | None = Field(default=None, min_length=8, max_length=2048)
    cover: str | None = Field(default=None, max_length=2048)
    year: int | None = Field(default=None, ge=1880, le=2100)
    is_active: bool | None = None

    @field_validator("stream_url")
    @classmethod
    def valid_stream_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not is_http_url(value):
            raise ValueError("A URL do filme deve começar com http:// ou https://")
        return value


class MoviePage(BaseModel):
    items: list[MovieOut]
    total: int
    page: int
    page_size: int


class SeriesOut(BaseModel):
    id: int
    name: str
    cover: str | None
    plot: str | None = None
    year: int | None = None
    rating: float | None = None
    category_id: int
    category_name: str
    source_id: int
    source_name: str
    season_count: int
    episode_count: int
    is_manual: bool = False
    created_at: datetime


class ManualSeriesCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    category_id: int
    cover: str | None = Field(default=None, max_length=2048)
    plot: str | None = Field(default=None, max_length=4000)
    year: int | None = Field(default=None, ge=1880, le=2100)
    rating: float | None = Field(default=None, ge=0, le=10)
    is_active: bool = True

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("O nome da série é obrigatório")
        return value


class ManualSeriesUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    category_id: int | None = None
    cover: str | None = Field(default=None, max_length=2048)
    plot: str | None = Field(default=None, max_length=4000)
    year: int | None = Field(default=None, ge=1880, le=2100)
    rating: float | None = Field(default=None, ge=0, le=10)
    is_active: bool | None = None


class SeriesPage(BaseModel):
    items: list[SeriesOut]
    total: int
    page: int
    page_size: int


class EpisodeOut(BaseModel):
    id: int
    season: int
    episode: int
    title: str
    stream_url: str
    container_extension: str
    is_active: bool
    created_at: datetime


class ManualEpisodeCreate(BaseModel):
    season: int = Field(default=1, ge=1, le=100)
    episode: int = Field(ge=1, le=10000)
    title: str = Field(min_length=1, max_length=255)
    stream_url: str = Field(min_length=8, max_length=2048)
    is_active: bool = True

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("O título do episódio é obrigatório")
        return value

    @field_validator("stream_url")
    @classmethod
    def valid_stream_url(cls, value: str) -> str:
        value = value.strip()
        if not is_http_url(value):
            raise ValueError("A URL do episódio deve começar com http:// ou https://")
        return value


class ManualEpisodeUpdate(BaseModel):
    season: int | None = Field(default=None, ge=1, le=100)
    episode: int | None = Field(default=None, ge=1, le=10000)
    title: str | None = Field(default=None, min_length=1, max_length=255)
    stream_url: str | None = Field(default=None, min_length=8, max_length=2048)
    is_active: bool | None = None

    @field_validator("stream_url")
    @classmethod
    def valid_stream_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not is_http_url(value):
            raise ValueError("A URL do episódio deve começar com http:// ou https://")
        return value


class SeasonOut(BaseModel):
    season: int
    name: str
    episode_count: int
    episodes: list[EpisodeOut]


class SeriesDetail(SeriesOut):
    seasons: list[SeasonOut]


class MediaOverview(BaseModel):
    movies: int
    series: int
    episodes: int
    sources: int
    syncing_sources: int
    movie_categories: int
    series_categories: int
