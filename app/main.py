"""Сервис автоматизированной системы платной подземной парковки торгового центра."""
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError

from .db import engine
from .entities import Base
from .routers import catalog, reports, sessions

DESCRIPTION = ("REST-сервис платной подземной парковки торгового центра: въезд и автоматический выбор места, "
               "почасовой тариф с бесплатным периодом и суточным максимумом, оплата, выезд, "
               "учёт свободных мест и отчёты.")


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(engine)   # создаём таблицы при старте
    yield


app = FastAPI(lifespan=lifespan, title="Mall Underground Parking API", description=DESCRIPTION, version="1.0.0",
              servers=[{"url": "http://localhost:8000", "description": "Локальный сервер"}])


@app.exception_handler(IntegrityError)
async def _integrity(_: Request, exc: IntegrityError):
    return JSONResponse(status_code=409, content={"detail": "Нарушение ограничений БД (дубликат или связанные данные)"})


# маршруты /spots/availability и /spots/search/free - раньше /spots/{id}
for r in (catalog.levels, catalog.info, catalog.spots, catalog.tariffs,
          sessions.router, sessions.payments, reports.router):
    app.include_router(r)
