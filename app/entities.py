"""Сущности - прямое отображение таблиц БД (ORM SQLAlchemy)."""
import enum
import uuid
from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, Enum, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class SpotType(str, enum.Enum):
    STANDARD = "standard"     # обычное место
    LARGE = "large"           # увеличенное (внедорожник/минивэн)
    ELECTRIC = "electric"     # с зарядной станцией
    DISABLED = "disabled"     # для маломобильных групп


class SpotStatus(str, enum.Enum):
    AVAILABLE = "available"
    OCCUPIED = "occupied"
    OUT_OF_SERVICE = "out_of_service"   # закрыто на обслуживание


class SessionStatus(str, enum.Enum):
    ACTIVE = "active"         # машина на парковке
    CLOSED = "closed"         # машина выехала


class PaymentMethod(str, enum.Enum):
    CASH = "cash"
    CARD = "card"
    QR = "qr"


def _uuid() -> str:
    return str(uuid.uuid4())


class Base(DeclarativeBase):
    pass


class LevelEntity(Base):
    __tablename__ = "levels"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    number: Mapped[int] = mapped_column(Integer, unique=True)   # -1, -2, -3 ...
    name: Mapped[str] = mapped_column(String(100))


class SpotEntity(Base):
    __tablename__ = "spots"
    __table_args__ = (UniqueConstraint("level_id", "number", name="uq_spot_level_number"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    level_id: Mapped[str] = mapped_column(ForeignKey("levels.id", ondelete="RESTRICT"))
    number: Mapped[str] = mapped_column(String(10))              # например "B1-014"
    spot_type: Mapped[SpotType] = mapped_column(Enum(SpotType), default=SpotType.STANDARD)
    status: Mapped[SpotStatus] = mapped_column(Enum(SpotStatus), default=SpotStatus.AVAILABLE)


class TariffEntity(Base):
    __tablename__ = "tariffs"
    __table_args__ = (
        CheckConstraint("free_minutes >= 0 AND hourly_rate >= 0 AND daily_max >= 0", name="ck_tariff_nonneg"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    free_minutes: Mapped[int] = mapped_column(Integer, default=120)   # бесплатный период
    hourly_rate: Mapped[int] = mapped_column(Integer)                 # руб. за каждый начатый час
    daily_max: Mapped[int] = mapped_column(Integer)                   # максимум за 24 часа, руб.
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class SessionEntity(Base):
    """Парковочная сессия: от въезда до выезда."""
    __tablename__ = "parking_sessions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    spot_id: Mapped[str] = mapped_column(ForeignKey("spots.id", ondelete="RESTRICT"))
    tariff_id: Mapped[str] = mapped_column(ForeignKey("tariffs.id", ondelete="RESTRICT"))
    plate_number: Mapped[str] = mapped_column(String(12))
    entry_time: Mapped[datetime] = mapped_column(DateTime)
    exit_time: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[SessionStatus] = mapped_column(Enum(SessionStatus), default=SessionStatus.ACTIVE)


class PaymentEntity(Base):
    __tablename__ = "payments"
    __table_args__ = (CheckConstraint("amount > 0", name="ck_payment_positive"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    session_id: Mapped[str] = mapped_column(ForeignKey("parking_sessions.id", ondelete="RESTRICT"))
    amount: Mapped[int] = mapped_column(Integer)
    method: Mapped[PaymentMethod] = mapped_column(Enum(PaymentMethod))
    paid_at: Mapped[datetime] = mapped_column(DateTime)
