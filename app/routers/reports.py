from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from ..db import get_session
from ..report import build_report

router = APIRouter(prefix="/reports", tags=["reports"])
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


@router.get("/revenue", operation_id="get_revenue_report", summary="Отчёт о работе парковки за период (DOCX)",
            responses={200: {"content": {DOCX: {"schema": {"type": "string", "format": "binary"}}},
                             "description": "Файл отчёта"}})
def revenue_report(date_from: date = Query(default_factory=lambda: date.today() - timedelta(days=30)),
                   date_to: date = Query(default_factory=date.today),
                   s: Session = Depends(get_session)):
    if date_from > date_to:
        raise HTTPException(400, "date_from не может быть позже date_to")
    return Response(build_report(s, date_from, date_to), media_type=DOCX,
                    headers={"Content-Disposition": 'attachment; filename="parking_report.docx"'})
