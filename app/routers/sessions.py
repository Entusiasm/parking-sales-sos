from collections.abc import Callable
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from .. import dto, mappers, models as m
from ..dao import PaymentDao, SessionDao
from ..db import get_session
from ..service import ParkingService, get_clock
from .crud import ERR

router = APIRouter(prefix="/sessions", tags=["sessions"])
ERR_PAY = {**ERR, 402: {"model": dto.ErrorDTO, "description": "Требуется оплата"}}


def _svc(s: Session = Depends(get_session), now: Callable[[], datetime] = Depends(get_clock)) -> ParkingService:
    return ParkingService(s, now)


@router.post("", response_model=m.ParkingSession, status_code=201, operation_id="enter_parking",
             summary="Въезд: создание сессии и автоматический выбор свободного места", responses=ERR)
def enter(body: dto.EntryDTO, svc: ParkingService = Depends(_svc)):
    return svc.enter(body)


@router.get("", response_model=list[m.ParkingSession], operation_id="get_all_sessions", summary="Список сессий")
def get_all(limit: int = Query(25, ge=1, le=200), offset: int = Query(0, ge=0),
            order_by: str = "entry_time", sort: str = Query("desc", pattern="^(asc|desc)$"),
            s: Session = Depends(get_session)):
    try:
        return [mappers.session_to_model(x) for x in SessionDao(s).find_all(limit, offset, order_by, sort)]
    except ValueError as ex:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(ex))


@router.get("/{id}", response_model=m.ParkingSession, operation_id="get_session_by_id",
            summary="Сессия по id", responses=ERR)
def get_one(id: str, s: Session = Depends(get_session)):
    obj = SessionDao(s).find_by_id(id)
    if obj is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Парковочная сессия не найдена")
    return mappers.session_to_model(obj)


@router.put("/{id}", response_model=m.ParkingSession, operation_id="update_session",
            summary="Исправление госномера", responses=ERR)
def update(id: str, body: dto.SessionEditDTO, svc: ParkingService = Depends(_svc)):
    return svc.edit_plate(id, body)


@router.get("/{id}/price", response_model=m.PriceInfo, operation_id="get_session_price",
            summary="Расчёт стоимости стоянки на текущий момент", responses=ERR)
def price(id: str, svc: ParkingService = Depends(_svc)):
    return svc.price_info(id)


@router.post("/{id}/pay", response_model=m.Payment, status_code=201, operation_id="pay_session",
             summary="Оплата задолженности по сессии", responses=ERR)
def pay(id: str, body: dto.PayDTO, svc: ParkingService = Depends(_svc)):
    return svc.pay(id, body)


@router.post("/{id}/exit", response_model=m.ParkingSession, operation_id="exit_parking",
             summary="Выезд: закрытие сессии и освобождение места", responses=ERR_PAY)
def exit_(id: str, svc: ParkingService = Depends(_svc)):
    return svc.exit(id)


@router.delete("/{id}", response_model=m.ParkingSession, operation_id="delete_session",
               summary="Удаление сессии (только без платежей)", responses=ERR)
def delete(id: str, svc: ParkingService = Depends(_svc)):
    return svc.delete(id)


payments = APIRouter(prefix="/payments", tags=["payments"])


@payments.get("", response_model=list[m.Payment], operation_id="get_all_payments", summary="Список платежей")
def pay_all(limit: int = Query(25, ge=1, le=200), offset: int = Query(0, ge=0),
            order_by: str = "paid_at", sort: str = Query("desc", pattern="^(asc|desc)$"),
            s: Session = Depends(get_session)):
    try:
        return [mappers.payment_to_model(x) for x in PaymentDao(s).find_all(limit, offset, order_by, sort)]
    except ValueError as ex:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(ex))


@payments.get("/{id}", response_model=m.Payment, operation_id="get_payment_by_id",
              summary="Платёж по id", responses=ERR)
def pay_one(id: str, s: Session = Depends(get_session)):
    obj = PaymentDao(s).find_by_id(id)
    if obj is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Платёж не найден")
    return mappers.payment_to_model(obj)
