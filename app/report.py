"""Генерация отчёта о работе парковки в формате DOCX (python-docx)."""
import io
from datetime import date, datetime, time, timedelta

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from sqlalchemy.orm import Session

from .dao import PaymentDao, SessionDao
from .service import ParkingService

METHOD_RU = {"cash": "наличные", "card": "банковская карта", "qr": "QR / СБП"}


def _rub(v: int) -> str:
    return f"{v:,}".replace(",", " ") + " ₽"


def _table(doc, headers, rows):
    t = doc.add_table(rows=1, cols=len(headers), style="Light Grid Accent 1")
    for c, h in zip(t.rows[0].cells, headers):
        c.text = h
    for r in rows:
        for c, v in zip(t.add_row().cells, r):
            c.text = str(v)


def average_minutes(sessions) -> int:
    """Чистая функция: средняя длительность завершённых стоянок, мин."""
    if not sessions:
        return 0
    return round(sum((s.exit_time - s.entry_time).total_seconds() / 60 for s in sessions) / len(sessions))


def build_report(s: Session, date_from: date, date_to: date) -> bytes:
    start, end = datetime.combine(date_from, time.min), datetime.combine(date_to + timedelta(days=1), time.min)
    pays, sess = PaymentDao(s), SessionDao(s)

    doc = Document()
    doc.add_heading("Отчёт о работе подземной парковки", 0).alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.add_paragraph(f"Период: {date_from:%d.%m.%Y} — {date_to:%d.%m.%Y}. Сформирован {datetime.now():%d.%m.%Y %H:%M}.")

    doc.add_heading("1. Текущая загрузка парковки", 1)
    av = ParkingService(s).availability()
    _table(doc, ("Уровень", "Всего мест", "Свободно", "Занято", "На обслуживании"),
           [(x.level_number, x.total, x.free, x.occupied, x.out_of_service) for x in av.by_level]
           + [("Итого", av.total, av.free, av.occupied, av.out_of_service)])
    load = (av.occupied / av.total * 100) if av.total else 0
    doc.add_paragraph(f"Загрузка: {load:.1f} %. Автомобилей на парковке сейчас: {sess.count_active()}.")

    by_day, by_method, by_level = pays.revenue_by_day(start, end), pays.revenue_by_method(start, end), pays.revenue_by_level(start, end)
    total = sum(x[2] for x in by_day)
    closed = sess.find_closed_between(start, end)

    doc.add_heading("2. Сводные показатели за период", 1)
    n_pay = sum(x[1] for x in by_day)
    _table(doc, ("Показатель", "Значение"), [
        ("Выручка", _rub(total)),
        ("Количество платежей", n_pay),
        ("Средний платёж", _rub(total // n_pay) if n_pay else "—"),
        ("Завершено стоянок", len(closed)),
        ("Средняя длительность стоянки", f"{average_minutes(closed) // 60} ч {average_minutes(closed) % 60} мин"),
    ])

    doc.add_heading("3. Выручка по дням", 1)
    _table(doc, ("Дата", "Платежей", "Сумма"), [(d, n, _rub(v)) for d, n, v in by_day] or [("—", 0, _rub(0))])

    doc.add_heading("4. Выручка по способам оплаты", 1)
    _table(doc, ("Способ", "Платежей", "Сумма"), [(METHOD_RU[mt], n, _rub(v)) for mt, n, v in by_method] or [("—", 0, _rub(0))])

    doc.add_heading("5. Выручка по уровням", 1)
    _table(doc, ("Уровень", "Платежей", "Сумма"), [(lv, n, _rub(v)) for lv, n, v in by_level] or [("—", 0, _rub(0))])

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
