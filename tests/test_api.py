import os, tempfile
os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/test.db"

from datetime import datetime, timedelta
from fastapi.testclient import TestClient
from app.main import app
from app.service import calc_price, get_clock, pricing_moment

T0 = datetime(2026, 11, 30, 10, 0)


def test_calc_price_pure():
    f = lambda m: calc_price(m, 120, 100, 800)
    assert f(0) == 0 and f(120) == 0          # 2 часа бесплатно
    assert f(121) == 100                      # начатый час
    assert f(300) == 300                      # 5 часов: 3 оплачиваемых * 100
    assert f(12 * 60) == 800                  # суточный максимум
    assert f(30 * 60) == 800 + 400            # сутки + 4 часа
    assert f(300) == f(300)                   # чистая функция


def test_pricing_moment():
    p = datetime(2026, 1, 1, 12, 0)
    assert pricing_moment(p + timedelta(minutes=10), p) == p
    assert pricing_moment(p + timedelta(minutes=30), p) == p + timedelta(minutes=30)


def test_full_flow():
    clock = [T0]
    app.dependency_overrides[get_clock] = lambda: (lambda: clock[0])
    with TestClient(app) as c:
        lvl = c.post("/levels", json={"number": -1, "name": "P-1"}).json()
        assert c.post("/levels", json={"number": -1, "name": "dup"}).status_code == 409
        assert c.post("/levels", json={"number": 3, "name": "bad"}).status_code == 422
        for i in (1, 2):
            c.post("/spots", json={"level_id": lvl["id"], "number": f"B1-00{i}"})
        assert c.post("/spots", json={"level_id": lvl["id"], "number": "X", "status": "occupied"}).status_code == 422
        assert c.post("/sessions", json={"plate_number": "A123BC152"}).status_code == 409   # нет тарифа
        c.post("/tariffs", json={"name": "Основной", "hourly_rate": 100, "daily_max": 800})

        av = c.get("/spots/availability").json()
        assert av["total"] == 2 and av["free"] == 2 and av["free_by_type"]["standard"] == 2

        s = c.post("/sessions", json={"plate_number": "a123 bc152"})
        assert s.status_code == 201 and s.json()["plate_number"] == "A123BC152"
        sid = s.json()["id"]
        assert c.post("/sessions", json={"plate_number": "A123BC152"}).status_code == 409   # дубль
        assert c.get("/spots/availability").json()["free"] == 1
        assert len(c.get("/spots/search/free").json()) == 1

        clock[0] = T0 + timedelta(hours=1)
        assert c.get(f"/sessions/{sid}/price").json()["due"] == 0       # в бесплатном периоде
        assert c.post(f"/sessions/{sid}/pay", json={"method": "card"}).status_code == 409

        clock[0] = T0 + timedelta(hours=5)                              # 5 часов
        info = c.get(f"/sessions/{sid}/price").json()
        assert info["total"] == 300 and info["due"] == 300
        assert c.post(f"/sessions/{sid}/exit").status_code == 402       # без оплаты не выпустят

        pay = c.post(f"/sessions/{sid}/pay", json={"method": "card"})
        assert pay.status_code == 201 and pay.json()["amount"] == 300

        clock[0] = T0 + timedelta(hours=5, minutes=10)                  # в пределах 15 мин после оплаты
        assert c.get(f"/sessions/{sid}/price").json()["due"] == 0
        ex = c.post(f"/sessions/{sid}/exit")
        assert ex.status_code == 200 and ex.json()["status"] == "closed"
        assert c.get("/spots/availability").json()["free"] == 2
        assert c.post(f"/sessions/{sid}/exit").status_code == 409
        assert c.delete(f"/sessions/{sid}").status_code == 409          # есть платежи

        r = c.get("/reports/revenue", params={"date_from": "2026-11-01", "date_to": "2026-11-30"})
        assert r.status_code == 200 and r.content[:2] == b"PK"
        assert c.get("/sessions?order_by=__class__").status_code == 400
        assert len(c.get("/payments").json()) == 1
    app.dependency_overrides.clear()
