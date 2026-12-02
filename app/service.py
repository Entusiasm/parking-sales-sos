"""Бизнес-логика парковки: въезд, расчёт стоимости, оплата, выезд."""
import math
import uuid
from collections.abc import Callable
from datetime import datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from . import dto, entities as e, mappers, models as m
from .dao import PaymentDao, SessionDao, SpotDao, TariffDao

GRACE_MINUTES = 15   # после оплаты на выезд даётся 15 минут без доначисления


def get_clock() -> Callable[[], datetime]:
    """Зависимость FastAPI: источник текущего времени (в тестах подменяется)."""
    return datetime.now


# ---------- чистые функции ----------

def duration_minutes(entry: datetime, at: datetime) -> int:
    return max(0, int((at - entry).total_seconds() // 60))


def chargeable_hours(minutes: int, free_minutes: int) -> int:
    """Начатые оплачиваемые часы после бесплатного периода."""
    return math.ceil(max(0, minutes - free_minutes) / 60)


def calc_price(minutes: int, free_minutes: int, hourly_rate: int, daily_max: int) -> int:
    """Стоимость стоянки. Бесплатный период действует один раз (в начале),
    далее каждый начатый час стоит hourly_rate, но не более daily_max за каждые 24 ч."""
    hours = chargeable_hours(minutes, free_minutes)
    full_days, rest = divmod(hours, 24)
    return full_days * daily_max + min(rest * hourly_rate, daily_max)


def pricing_moment(now: datetime, last_paid_at: datetime | None, grace_minutes: int = GRACE_MINUTES) -> datetime:
    """Если клиент оплатил недавно - стоимость фиксируется на момент оплаты."""
    if last_paid_at is not None and now <= last_paid_at + timedelta(minutes=grace_minutes):
        return last_paid_at
    return now


# ---------- сервис ----------

class ParkingService:
    def __init__(self, session: Session, now: Callable[[], datetime] = datetime.now):
        self.sessions, self.spots = SessionDao(session), SpotDao(session)
        self.tariffs, self.payments = TariffDao(session), PaymentDao(session)
        self.now = now

    def _need_session(self, id_: str) -> e.SessionEntity:
        s = self.sessions.find_by_id(id_)
        if s is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Парковочная сессия не найдена")
        return s

    def _need_active(self, id_: str) -> e.SessionEntity:
        s = self._need_session(id_)
        if s.status != e.SessionStatus.ACTIVE:
            raise HTTPException(status.HTTP_409_CONFLICT, "Сессия уже закрыта")
        return s

    def enter(self, d: dto.EntryDTO) -> m.ParkingSession:
        if self.sessions.find_active_by_plate(d.plate_number):
            raise HTTPException(status.HTTP_409_CONFLICT, "Автомобиль с таким номером уже на парковке")
        tariff = self.tariffs.find_active()
        if tariff is None:
            raise HTTPException(status.HTTP_409_CONFLICT, "Не настроен активный тариф")
        spot = self.spots.find_first_free(d.spot_type)
        if spot is None:
            raise HTTPException(status.HTTP_409_CONFLICT, f"Нет свободных мест типа '{d.spot_type.value}'")
        entity = mappers.entry_dto_to_entity(str(uuid.uuid4()), d, spot.id, tariff.id, self.now())
        spot.status = e.SpotStatus.OCCUPIED
        self.spots.update(spot)
        return mappers.session_to_model(self.sessions.insert(entity))

    def price_info(self, id_: str) -> m.PriceInfo:
        s = self._need_session(id_)
        t = self.tariffs.find_by_id(s.tariff_id)
        now = self.now()
        end = s.exit_time or pricing_moment(now, self.payments.last_paid_at(s.id))
        minutes = duration_minutes(s.entry_time, end)
        total = calc_price(minutes, t.free_minutes, t.hourly_rate, t.daily_max)
        paid = self.payments.sum_for_session(s.id)
        return m.PriceInfo(session_id=s.id, entry_time=s.entry_time, calculated_at=end,
                           duration_minutes=minutes, free_minutes=t.free_minutes,
                           chargeable_hours=chargeable_hours(minutes, t.free_minutes),
                           total=total, paid=paid, due=max(0, total - paid))

    def pay(self, id_: str, d: dto.PayDTO) -> m.Payment:
        self._need_active(id_)
        info = self.price_info(id_)
        if info.due <= 0:
            raise HTTPException(status.HTTP_409_CONFLICT, "Оплата не требуется - можно выезжать")
        pay = e.PaymentEntity(id=str(uuid.uuid4()), session_id=id_, amount=info.due,
                              method=d.method, paid_at=self.now())
        return mappers.payment_to_model(self.payments.insert(pay))

    def exit(self, id_: str) -> m.ParkingSession:
        s = self._need_active(id_)
        info = self.price_info(id_)
        if info.due > 0:
            raise HTTPException(status.HTTP_402_PAYMENT_REQUIRED, f"К оплате {info.due} руб.")
        s.exit_time, s.status = self.now(), e.SessionStatus.CLOSED
        self.sessions.update(s)
        spot = self.spots.find_by_id(s.spot_id)
        spot.status = e.SpotStatus.AVAILABLE
        self.spots.update(spot)
        return mappers.session_to_model(s)

    def edit_plate(self, id_: str, d: dto.SessionEditDTO) -> m.ParkingSession:
        s = self._need_session(id_)
        clash = self.sessions.find_active_by_plate(d.plate_number)
        if clash and clash.id != id_:
            raise HTTPException(status.HTTP_409_CONFLICT, "Автомобиль с таким номером уже на парковке")
        s.plate_number = d.plate_number
        return mappers.session_to_model(self.sessions.update(s))

    def delete(self, id_: str) -> m.ParkingSession:
        s = self._need_session(id_)
        if self.payments.sum_for_session(id_) > 0:
            raise HTTPException(status.HTTP_409_CONFLICT, "Нельзя удалить сессию с платежами")
        result = mappers.session_to_model(s)
        if s.status == e.SessionStatus.ACTIVE:
            spot = self.spots.find_by_id(s.spot_id)
            spot.status = e.SpotStatus.AVAILABLE
            self.spots.update(spot)
        self.sessions.delete_by_id(id_)
        return result

    def availability(self) -> m.Availability:
        rows = self.spots.count_by_level_and_status()
        by_level: dict[str, dict] = {}
        for lvl_id, number, st, n in rows:
            d = by_level.setdefault(lvl_id, {"number": number, "available": 0, "occupied": 0, "out_of_service": 0})
            d[st.value] += n
        levels = [m.LevelAvailability(
            level_id=k, level_number=v["number"], total=v["available"] + v["occupied"] + v["out_of_service"],
            free=v["available"], occupied=v["occupied"], out_of_service=v["out_of_service"])
            for k, v in sorted(by_level.items(), key=lambda kv: -kv[1]["number"])]
        return m.Availability(
            total=sum(x.total for x in levels), free=sum(x.free for x in levels),
            occupied=sum(x.occupied for x in levels), out_of_service=sum(x.out_of_service for x in levels),
            by_level=levels, free_by_type=self.spots.count_free_by_type())
