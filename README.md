# Mall Underground Parking API

Курсовая работа по дисциплине «Сервис-ориентированные системы»

**Тема:** разработка автоматизированной системы поддержки продажи мест на паркинге (подземный паркинг торгового центра).

REST-сервис платной подземной парковки: въезд с автоматическим выбором места, почасовой тариф, оплата, выезд, учёт свободных мест и отчёты.

## Возможности

- Справочники: уровни (`/levels`), парковочные места (`/spots`), тарифы (`/tariffs`) — полный CRUD.
- **Въезд** `POST /sessions` — по госномеру и типу места; сервис сам выбирает ближайшее свободное место и фиксирует время.
- **Расчёт стоимости** `GET /sessions/{id}/price`.
- **Оплата** `POST /sessions/{id}/pay` (наличные, карта, QR).
- **Выезд** `POST /sessions/{id}/exit` — без оплаты не выпускает (402), после выезда место освобождается.
- **Свободные места:** `GET /spots/availability` (всего, по уровням и типам), `GET /spots/search/free` (поиск по фильтрам).
- **Отчёт** `GET /reports/revenue?date_from=&date_to=` — DOCX: загрузка, выручка по дням, способам оплаты и уровням.
- Документация OpenAPI 3.0 (`openapi.yaml`, Swagger UI на `/docs`).

## Тариф (по умолчанию)

| Параметр | Значение |
|---|---|
| Бесплатный период | 2 часа |
| Дальше | 100 ₽ за каждый начатый час |
| Максимум за 24 часа | 800 ₽ |
| После оплаты на выезд | 15 минут без доначисления |

Пример: стоянка 5 часов → 2 часа бесплатно + 3 часа × 100 ₽ = **300 ₽**.
Значения тарифа меняются через `/tariffs` или в `seed.py`.

## Быстрый старт

Нужен Python 3.12+.

```bash
python -m venv .venv
.venv\Scripts\activate          # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python seed.py                  # демо-данные: 3 уровня по 12 мест + тариф
uvicorn app.main:app --reload
```

Swagger UI: <http://localhost:8000/docs>

### Пример сценария в Swagger UI

1. `POST /sessions` с телом `{"plate_number": "А123ВС152", "spot_type": "standard"}` — скопируйте `id` из ответа.
2. `GET /sessions/{id}/price` — стоимость на текущий момент (в первые 2 часа `due = 0`).
3. `POST /sessions/{id}/pay` — оплата долга, если он есть.
4. `POST /sessions/{id}/exit` — выезд, место освобождается.
5. `GET /spots/availability` — число свободных мест.

## Тесты

```bash
pytest
```

Тесты проверяют расчёт стоимости (чистая функция), окно после оплаты и полный сценарий: въезд → расчёт → оплата → выезд → отчёт. Время подменяется зависимостью `get_clock`, поэтому «5 часов» проверяются без ожидания.

## Архитектура

```
app/
  main.py            приложение FastAPI, подключение маршрутов
  db.py              подключение к БД, сессия на запрос
  entities.py        Entity — ORM-таблицы (SQLAlchemy)
  models.py          Model — иммутабельные (frozen) бизнес-модели и ответы API
  dto.py             DTO — данные запросов с валидацией
  mappers.py         Mapper — чистые функции Entity <-> Model <-> DTO
  dao.py             DAO — все обращения к БД
  service.py         Service — правила парковки и расчёт стоимости
  report.py          генерация DOCX-отчёта (python-docx)
  routers/           REST-ресурсы (levels, spots, tariffs, sessions, payments, reports)
tests/test_api.py    автотесты
seed.py              демо-данные
export_openapi.py    экспорт спецификации в openapi.yaml (OpenAPI 3.0.2)
docs/                пример сгенерированного отчёта
```

Модель данных: `levels 1:n spots`, `spots 1:n parking_sessions`, `tariffs 1:n parking_sessions`, `parking_sessions 1:n payments`.

## Стек

Python 3.12, FastAPI, SQLAlchemy 2, Pydantic 2, python-docx, SQLite (по умолчанию) или PostgreSQL.

### PostgreSQL

```bash
pip install "psycopg[binary]"
set DATABASE_URL=postgresql+psycopg://user:password@localhost/parking     # Linux/macOS: export ...
```

## Обновление спецификации OpenAPI

```bash
python export_openapi.py     # перезаписывает openapi.yaml
```
