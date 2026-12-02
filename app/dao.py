"""Слой DAO: единственное место, где выполняются обращения к БД."""
from datetime import datetime
from typing import Generic, Optional, TypeVar

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import entities as e

T = TypeVar("T", bound=e.Base)


class BaseDao(Generic[T]):
    entity: type[T]

    def __init__(self, session: Session):
        self.s = session

    def find_all(self, limit: int = 25, offset: int = 0, order_by: str = "id", sort: str = "asc") -> list[T]:
        col = None if order_by.startswith("_") else getattr(self.entity, order_by, None)
        if col is None:
            raise ValueError(f"нельзя сортировать по '{order_by}'")
        col = col.desc() if sort.lower() == "desc" else col.asc()
        return list(self.s.scalars(select(self.entity).order_by(col).limit(limit).offset(offset)))

    def find_by_id(self, id_: str) -> Optional[T]:
        return self.s.get(self.entity, id_)

    def insert(self, obj: T) -> T:
        self.s.add(obj)
        self.s.flush()
        return obj

    def update(self, obj: T) -> T:
        merged = self.s.merge(obj)
        self.s.flush()
        return merged

    def delete_by_id(self, id_: str) -> None:
        obj = self.s.get(self.entity, id_)
        if obj is not None:
            self.s.delete(obj)
            self.s.flush()


class LevelDao(BaseDao[e.LevelEntity]):
    entity = e.LevelEntity


class SpotDao(BaseDao[e.SpotEntity]):
    entity = e.SpotEntity

    def find_free(self, spot_type=None, level_id=None, limit=25, offset=0) -> list[e.SpotEntity]:
        q = select(e.SpotEntity).where(e.SpotEntity.status == e.SpotStatus.AVAILABLE)
        if spot_type:
            q = q.where(e.SpotEntity.spot_type == spot_type)
        if level_id:
            q = q.where(e.SpotEntity.level_id == level_id)
        return list(self.s.scalars(q.order_by(e.SpotEntity.number).limit(limit).offset(offset)))

    def find_first_free(self, spot_type: e.SpotType) -> Optional[e.SpotEntity]:
        """Ближайшее к въезду свободное место (уровень -1 первым). Блокировка строки защищает от гонки."""
        q = (select(e.SpotEntity).join(e.LevelEntity, e.SpotEntity.level_id == e.LevelEntity.id)
             .where(e.SpotEntity.status == e.SpotStatus.AVAILABLE, e.SpotEntity.spot_type == spot_type)
             .order_by(e.LevelEntity.number.desc(), e.SpotEntity.number).limit(1)
             .with_for_update(skip_locked=True))
        return self.s.scalars(q).first()

    def count_by_level_and_status(self) -> list[tuple[str, int, e.SpotStatus, int]]:
        q = (select(e.LevelEntity.id, e.LevelEntity.number, e.SpotEntity.status, func.count(e.SpotEntity.id))
             .join(e.SpotEntity, e.SpotEntity.level_id == e.LevelEntity.id)
             .group_by(e.LevelEntity.id, e.LevelEntity.number, e.SpotEntity.status)
             .order_by(e.LevelEntity.number.desc()))
        return [tuple(r) for r in self.s.execute(q).all()]

    def count_free_by_type(self) -> dict[str, int]:
        q = (select(e.SpotEntity.spot_type, func.count()).where(e.SpotEntity.status == e.SpotStatus.AVAILABLE)
             .group_by(e.SpotEntity.spot_type))
        return {t.value: n for t, n in self.s.execute(q).all()}


class TariffDao(BaseDao[e.TariffEntity]):
    entity = e.TariffEntity

    def find_active(self) -> Optional[e.TariffEntity]:
        return self.s.scalars(select(e.TariffEntity).where(e.TariffEntity.is_active.is_(True))
                              .order_by(e.TariffEntity.name).limit(1)).first()


class SessionDao(BaseDao[e.SessionEntity]):
    entity = e.SessionEntity

    def find_active_by_plate(self, plate: str) -> Optional[e.SessionEntity]:
        return self.s.scalars(select(e.SessionEntity).where(
            e.SessionEntity.plate_number == plate, e.SessionEntity.status == e.SessionStatus.ACTIVE)).first()

    def find_closed_between(self, start: datetime, end: datetime) -> list[e.SessionEntity]:
        return list(self.s.scalars(select(e.SessionEntity).where(
            e.SessionEntity.status == e.SessionStatus.CLOSED,
            e.SessionEntity.exit_time >= start, e.SessionEntity.exit_time < end)))

    def count_active(self) -> int:
        return self.s.scalar(select(func.count()).where(e.SessionEntity.status == e.SessionStatus.ACTIVE)) or 0


class PaymentDao(BaseDao[e.PaymentEntity]):
    entity = e.PaymentEntity

    def sum_for_session(self, session_id: str) -> int:
        return int(self.s.scalar(select(func.coalesce(func.sum(e.PaymentEntity.amount), 0))
                                 .where(e.PaymentEntity.session_id == session_id)) or 0)

    def last_paid_at(self, session_id: str) -> Optional[datetime]:
        return self.s.scalar(select(func.max(e.PaymentEntity.paid_at))
                             .where(e.PaymentEntity.session_id == session_id))

    def revenue_by_day(self, start: datetime, end: datetime) -> list[tuple[str, int, int]]:
        """(день, число платежей, сумма)."""
        day = func.date(e.PaymentEntity.paid_at)
        q = (select(day, func.count(), func.sum(e.PaymentEntity.amount))
             .where(e.PaymentEntity.paid_at >= start, e.PaymentEntity.paid_at < end)
             .group_by(day).order_by(day))
        return [(str(d), int(n), int(s)) for d, n, s in self.s.execute(q).all()]

    def revenue_by_method(self, start: datetime, end: datetime) -> list[tuple[str, int, int]]:
        q = (select(e.PaymentEntity.method, func.count(), func.sum(e.PaymentEntity.amount))
             .where(e.PaymentEntity.paid_at >= start, e.PaymentEntity.paid_at < end)
             .group_by(e.PaymentEntity.method))
        return [(m.value, int(n), int(s)) for m, n, s in self.s.execute(q).all()]

    def revenue_by_level(self, start: datetime, end: datetime) -> list[tuple[int, int, int]]:
        q = (select(e.LevelEntity.number, func.count(e.PaymentEntity.id), func.sum(e.PaymentEntity.amount))
             .join(e.SessionEntity, e.PaymentEntity.session_id == e.SessionEntity.id)
             .join(e.SpotEntity, e.SessionEntity.spot_id == e.SpotEntity.id)
             .join(e.LevelEntity, e.SpotEntity.level_id == e.LevelEntity.id)
             .where(e.PaymentEntity.paid_at >= start, e.PaymentEntity.paid_at < end)
             .group_by(e.LevelEntity.number).order_by(e.LevelEntity.number.desc()))
        return [(int(n), int(c), int(s)) for n, c, s in self.s.execute(q).all()]
