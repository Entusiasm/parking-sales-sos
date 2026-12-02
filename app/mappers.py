"""Мапперы: чистые функции преобразования Entity <-> Model <-> DTO."""
from datetime import datetime

from . import dto, entities as e, models as m


def level_to_model(x: e.LevelEntity) -> m.Level:
    return m.Level(id=x.id, number=x.number, name=x.name)


def level_dto_to_entity(id_: str, d: dto.LevelDTO) -> e.LevelEntity:
    return e.LevelEntity(id=id_, number=d.number, name=d.name)


def spot_to_model(x: e.SpotEntity) -> m.Spot:
    return m.Spot(id=x.id, level_id=x.level_id, number=x.number, spot_type=x.spot_type, status=x.status)


def spot_dto_to_entity(id_: str, d: dto.SpotDTO, keep_status: e.SpotStatus | None = None) -> e.SpotEntity:
    # занятое место нельзя "освободить" через PUT - статус остаётся прежним
    return e.SpotEntity(id=id_, level_id=d.level_id, number=d.number, spot_type=d.spot_type,
                        status=keep_status or d.status)


def tariff_to_model(x: e.TariffEntity) -> m.Tariff:
    return m.Tariff(id=x.id, name=x.name, free_minutes=x.free_minutes, hourly_rate=x.hourly_rate,
                    daily_max=x.daily_max, is_active=x.is_active)


def tariff_dto_to_entity(id_: str, d: dto.TariffDTO) -> e.TariffEntity:
    return e.TariffEntity(id=id_, name=d.name, free_minutes=d.free_minutes, hourly_rate=d.hourly_rate,
                          daily_max=d.daily_max, is_active=d.is_active)


def session_to_model(x: e.SessionEntity) -> m.ParkingSession:
    return m.ParkingSession(id=x.id, spot_id=x.spot_id, tariff_id=x.tariff_id, plate_number=x.plate_number,
                            entry_time=x.entry_time, exit_time=x.exit_time, status=x.status)


def entry_dto_to_entity(id_: str, d: dto.EntryDTO, spot_id: str, tariff_id: str,
                        entry_time: datetime) -> e.SessionEntity:
    return e.SessionEntity(id=id_, spot_id=spot_id, tariff_id=tariff_id, plate_number=d.plate_number,
                           entry_time=entry_time, exit_time=None, status=e.SessionStatus.ACTIVE)


def payment_to_model(x: e.PaymentEntity) -> m.Payment:
    return m.Payment(id=x.id, session_id=x.session_id, amount=x.amount, method=x.method, paid_at=x.paid_at)
