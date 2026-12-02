"""Бизнес-модели: иммутабельные (frozen) объекты, используются во внутренней логике и в ответах API."""
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from .entities import PaymentMethod, SessionStatus, SpotStatus, SpotType


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True)


class Level(_Frozen):
    id: str
    number: int = Field(description="Номер уровня: -1, -2, -3 ...")
    name: str


class Spot(_Frozen):
    id: str
    level_id: str
    number: str
    spot_type: SpotType
    status: SpotStatus


class Tariff(_Frozen):
    id: str
    name: str
    free_minutes: int = Field(description="Бесплатный период, мин")
    hourly_rate: int = Field(description="Цена за каждый начатый час после бесплатного периода, руб.")
    daily_max: int = Field(description="Максимальная плата за 24 часа, руб.")
    is_active: bool


class ParkingSession(_Frozen):
    id: str
    spot_id: str
    tariff_id: str
    plate_number: str
    entry_time: datetime
    exit_time: datetime | None
    status: SessionStatus


class Payment(_Frozen):
    id: str
    session_id: str
    amount: int
    method: PaymentMethod
    paid_at: datetime


class PriceInfo(_Frozen):
    session_id: str
    entry_time: datetime
    calculated_at: datetime
    duration_minutes: int
    free_minutes: int
    chargeable_hours: int = Field(description="Начатых оплачиваемых часов")
    total: int = Field(description="Полная стоимость стоянки, руб.")
    paid: int = Field(description="Уже оплачено, руб.")
    due: int = Field(description="К оплате, руб.")


class LevelAvailability(_Frozen):
    level_id: str
    level_number: int
    total: int
    free: int
    occupied: int
    out_of_service: int


class Availability(_Frozen):
    total: int
    free: int
    occupied: int
    out_of_service: int
    by_level: list[LevelAvailability]
    free_by_type: dict[str, int]
