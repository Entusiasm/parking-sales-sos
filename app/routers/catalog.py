"""Маршруты справочников (уровни, места, тарифы) и информации о свободных местах."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from .. import dto, mappers, models as m
from ..dao import LevelDao, SpotDao, TariffDao
from ..db import get_session
from ..entities import SpotStatus, SpotType
from ..service import ParkingService
from .crud import make_crud_router

levels = make_crud_router(
    prefix="/levels", tag="levels", name_ru="Уровень паркинга", dao_cls=LevelDao,
    dto_cls=dto.LevelDTO, model_cls=m.Level, to_model=mappers.level_to_model,
    to_entity=lambda id_, d, old=None: mappers.level_dto_to_entity(id_, d))

tariffs = make_crud_router(
    prefix="/tariffs", tag="tariffs", name_ru="Тариф", dao_cls=TariffDao,
    dto_cls=dto.TariffDTO, model_cls=m.Tariff, to_model=mappers.tariff_to_model,
    to_entity=lambda id_, d, old=None: mappers.tariff_dto_to_entity(id_, d))

spots = make_crud_router(
    prefix="/spots", tag="spots", name_ru="Парковочное место", dao_cls=SpotDao,
    dto_cls=dto.SpotDTO, model_cls=m.Spot, to_model=mappers.spot_to_model,
    to_entity=lambda id_, d, old=None: mappers.spot_dto_to_entity(
        id_, d, keep_status=SpotStatus.OCCUPIED if old and old.status == SpotStatus.OCCUPIED else None))

# Эти маршруты подключаются ДО /spots/{id}, иначе "availability" будет принят за id
info = APIRouter(prefix="/spots", tags=["spots"])


@info.get("/availability", response_model=m.Availability, operation_id="get_availability",
          summary="Количество свободных мест: всего, по уровням и по типам")
def availability(s: Session = Depends(get_session)):
    return ParkingService(s).availability()


@info.get("/search/free", response_model=list[m.Spot], operation_id="search_free_spots",
          summary="Поиск свободных мест по типу и уровню")
def search_free(spot_type: SpotType | None = None, level_id: str | None = None,
                limit: int = Query(25, ge=1, le=200), offset: int = Query(0, ge=0),
                s: Session = Depends(get_session)):
    return [mappers.spot_to_model(x) for x in SpotDao(s).find_free(spot_type, level_id, limit, offset)]
