"""Фабрика типовых CRUD-маршрутов, чтобы не дублировать код для уровней, мест и клиентов."""
import uuid
from typing import Callable

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from ..db import get_session
from ..dto import ErrorDTO

ERR = {404: {"model": ErrorDTO, "description": "Не найдено"},
       409: {"model": ErrorDTO, "description": "Конфликт данных"}}


def make_crud_router(*, prefix: str, tag: str, dao_cls, dto_cls, model_cls,
                     to_model: Callable, to_entity: Callable, name_ru: str) -> APIRouter:
    r = APIRouter(prefix=prefix, tags=[tag])

    def not_found():
        return HTTPException(status.HTTP_404_NOT_FOUND, f"{name_ru} не найден(о)")

    @r.post("", response_model=model_cls, status_code=201, operation_id=f"create_{tag}",
            summary=f"Создание: {name_ru}", responses=ERR)
    def create(body: dto_cls, s: Session = Depends(get_session)):
        return to_model(dao_cls(s).insert(to_entity(str(uuid.uuid4()), body)))

    @r.get("", response_model=list[model_cls], operation_id=f"get_all_{tag}",
           summary=f"Получение списка: {name_ru}")
    def get_all(limit: int = Query(25, ge=1, le=200, description="Кол-во записей"),
                offset: int = Query(0, ge=0, description="Сколько записей пропустить"),
                order_by: str = Query("id", description="Поле сортировки"),
                sort: str = Query("asc", pattern="^(asc|desc)$"),
                s: Session = Depends(get_session)):
        try:
            return [to_model(x) for x in dao_cls(s).find_all(limit, offset, order_by, sort)]
        except ValueError as ex:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, str(ex))

    @r.get("/{id}", response_model=model_cls, operation_id=f"get_{tag}_by_id",
           summary=f"Получение по id: {name_ru}", responses=ERR)
    def get_one(id: str, s: Session = Depends(get_session)):
        obj = dao_cls(s).find_by_id(id)
        if obj is None:
            raise not_found()
        return to_model(obj)

    @r.put("/{id}", response_model=model_cls, operation_id=f"update_{tag}",
           summary=f"Обновление по id: {name_ru}", responses=ERR)
    def update(id: str, body: dto_cls, s: Session = Depends(get_session)):
        dao = dao_cls(s)
        old = dao.find_by_id(id)
        if old is None:
            raise not_found()
        return to_model(dao.update(to_entity(id, body, old)))

    @r.delete("/{id}", response_model=model_cls, operation_id=f"delete_{tag}",
              summary=f"Удаление по id: {name_ru}", responses=ERR)
    def delete(id: str, s: Session = Depends(get_session)):
        dao = dao_cls(s)
        obj = dao.find_by_id(id)
        if obj is None:
            raise not_found()
        result = to_model(obj)
        dao.delete_by_id(id)
        return result

    return r
