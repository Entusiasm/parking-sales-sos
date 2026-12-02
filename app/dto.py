"""DTO - данные, которые вправе передавать клиент (без id, времени и серверных полей)."""
import re

from pydantic import BaseModel, Field, field_validator

from .entities import PaymentMethod, SpotStatus, SpotType


class LevelDTO(BaseModel):
    number: int = Field(le=-1, ge=-10, description="Номер подземного уровня (отрицательное число)")
    name: str = Field(min_length=1, max_length=100)


class SpotDTO(BaseModel):
    level_id: str
    number: str = Field(min_length=1, max_length=10, examples=["B1-014"])
    spot_type: SpotType = SpotType.STANDARD
    status: SpotStatus = SpotStatus.AVAILABLE

    @field_validator("status")
    @classmethod
    def _status(cls, v: SpotStatus) -> SpotStatus:
        if v == SpotStatus.OCCUPIED:
            raise ValueError("статус 'occupied' выставляется только сервисом при въезде")
        return v


class TariffDTO(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    free_minutes: int = Field(default=120, ge=0, le=1440)
    hourly_rate: int = Field(ge=0, le=100000, examples=[100])
    daily_max: int = Field(ge=0, le=1000000, examples=[800])
    is_active: bool = True


def _norm_plate(v: str) -> str:
    v = re.sub(r"\s+", "", v).upper()
    if not re.fullmatch(r"[A-ZА-Я0-9]{4,12}", v):
        raise ValueError("госномер: 4-12 букв/цифр")
    return v


class EntryDTO(BaseModel):
    """Въезд: клиент указывает госномер и желаемый тип места."""
    plate_number: str = Field(examples=["А123ВС152"])
    spot_type: SpotType = SpotType.STANDARD

    @field_validator("plate_number")
    @classmethod
    def _plate(cls, v: str) -> str:
        return _norm_plate(v)


class SessionEditDTO(BaseModel):
    """Исправление госномера (ошибка оператора)."""
    plate_number: str

    @field_validator("plate_number")
    @classmethod
    def _plate(cls, v: str) -> str:
        return _norm_plate(v)


class PayDTO(BaseModel):
    method: PaymentMethod


class ErrorDTO(BaseModel):
    detail: str
