import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Annotated
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer, computed_field

from app.models import UserRole

LOCAL_TZ = ZoneInfo("Europe/Madrid")


def convert_to_local_tz(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(LOCAL_TZ).isoformat()


LocalDateTime = Annotated[datetime, PlainSerializer(convert_to_local_tz)]


# ==========================================
# USER & AUTH SCHEMAS
# ==========================================
class UserCreate(BaseModel):
    username: str
    password: str
    role: UserRole = UserRole.IT_OPS  # Default or explicit role


class UserUpdate(BaseModel):
    username: str | None = None
    password: str | None = None
    role: UserRole | None = None


class UserOut(BaseModel):
    id: uuid.UUID
    username: str
    role: UserRole
    created_at: LocalDateTime
    updated_at: LocalDateTime

    model_config = ConfigDict(from_attributes=True)


class Token(BaseModel):
    access_token: str
    token_type: str


# ==========================================
# ORGANIZATION SCHEMAS (Required)
# ==========================================
class OrganizationCreate(BaseModel):
    name: str


class OrganizationUpdate(BaseModel):
    name: str | None = None


class OrganizationOut(BaseModel):
    id: uuid.UUID
    name: str
    created_at: LocalDateTime
    updated_at: LocalDateTime

    model_config = ConfigDict(from_attributes=True)


# ==========================================
# SITE SCHEMAS
# ==========================================
class SiteCreate(BaseModel):
    organization_id: uuid.UUID
    name: str
    latitude: float | None = None
    longitude: float | None = None


class SiteUpdate(BaseModel):
    name: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    organization_id: uuid.UUID | None = None


class SiteOut(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    latitude: float | None = None
    longitude: float | None = None
    created_at: LocalDateTime
    updated_at: LocalDateTime

    model_config = ConfigDict(from_attributes=True)


# ==========================================
# EDGE COMPUTER / DEVICE SCHEMAS
# ==========================================
class DeviceStatus(str, Enum):
    ONLINE = "online"
    OFFLINE = "offline"
    MAINTENANCE = "maintenance"


class DeviceCreate(BaseModel):
    hostname: str
    ip_address: str
    status: DeviceStatus = DeviceStatus.OFFLINE
    site_id: uuid.UUID | None = None  # Optional: allow assigning a site directly on creation


class DeviceUpdate(BaseModel):
    hostname: str | None = None
    site_id: uuid.UUID | None = None
    ip_address: str | None = None
    status: DeviceStatus | None = None


class DeviceOut(BaseModel):
    id: uuid.UUID
    hostname: str
    ip_address: str
    status: DeviceStatus
    site_id: uuid.UUID | None = None
    created_at: LocalDateTime
    updated_at: LocalDateTime

    model_config = ConfigDict(from_attributes=True)


# ==========================================
# WEATHER
# ==========================================
class OpenMeteoCurrentWeather(BaseModel):
    time: datetime = Field(description="Timestamp of the weather observation in UTC")
    interval: int = Field(description="Data update frequency in seconds")
    temperature: float = Field(description="Temperature in Celsius")
    windspeed: float = Field(description="Wind speed in km/h")
    winddirection: int = Field(description="Wind direction in degrees")
    is_day: int = Field(description="Binary indicator for daylight: 1 for day, 0 for night")
    weathercode: int = Field(exclude=True)

    @computed_field
    @property
    def condition(self) -> str:
        wmo_codes = {
            0: "Clear sky",
            1: "Mainly clear",
            2: "Partly cloudy",
            3: "Overcast",
            45: "Fog",
            48: "Depositing rime fog",
            51: "Light drizzle",
            53: "Moderate drizzle",
            55: "Dense drizzle",
            61: "Slight rain",
            63: "Moderate rain",
            65: "Heavy rain",
            71: "Slight snow",
            73: "Moderate snow",
            75: "Heavy snow",
            80: "Slight rain showers",
            81: "Moderate rain showers",
            82: "Violent rain showers",
            95: "Thunderstorm",
        }
        return wmo_codes.get(self.weathercode, f"Unknown code ({self.weathercode})")
