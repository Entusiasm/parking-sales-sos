"""Демо-данные: python seed.py  (3 уровня по 12 мест + тариф: 2 часа бесплатно, 100 ₽/час, максимум 800 ₽/сутки)"""
from app.db import SessionLocal, engine
from app.entities import Base, LevelEntity, SpotEntity, SpotType, TariffEntity

Base.metadata.create_all(engine)
with SessionLocal() as s:
    if s.query(LevelEntity).count():
        raise SystemExit("БД уже заполнена")
    levels = [LevelEntity(number=n, name=f"Подземный уровень {n}") for n in (-1, -2, -3)]
    s.add_all(levels)
    s.flush()
    layout = [SpotType.DISABLED] * 2 + [SpotType.ELECTRIC] * 2 + [SpotType.LARGE] * 2 + [SpotType.STANDARD] * 6
    for lv in levels:
        for i, t in enumerate(layout, 1):
            s.add(SpotEntity(level_id=lv.id, number=f"B{abs(lv.number)}-{i:03d}", spot_type=t))
    s.add(TariffEntity(name="Основной", free_minutes=120, hourly_rate=100, daily_max=800))
    s.commit()
print("Готово")
