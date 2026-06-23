from template_utils import templates
from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, RedirectResponse, StreamingResponse

from sqlalchemy.orm import Session
from datetime import date, datetime
import io
import models
from database import get_db
from auth import get_current_user

router = APIRouter(prefix="/reports", tags=["reports"])


def _check_user(request, db):
    user = get_current_user(request, db)
    if not user:
        return None, RedirectResponse("/login")
    return user, None


@router.get("", response_class=HTMLResponse)
async def reports_home(request: Request, db: Session = Depends(get_db)):
    user, redir = _check_user(request, db)
    if redir:
        return redir
    return templates.TemplateResponse("reports/index.html", {
        "request": request,
        "user": user,
        "page_title": "التقارير",
    })


@router.get("/by-project", response_class=HTMLResponse)
async def report_by_project(request: Request, project: str = None, db: Session = Depends(get_db)):
    user, redir = _check_user(request, db)
    if redir:
        return redir

    projects = db.query(models.LookupItem).filter(models.LookupItem.category == "projects").all()
    items = []
    summary = {}

    q = db.query(models.RequestItem)
    if project:
        q = q.filter(models.RequestItem.project == project)
    items = q.order_by(models.RequestItem.request_no, models.RequestItem.line_no).all()

    # aggregate by project
    for it in items:
        p = it.project or "غير محدد"
        if p not in summary:
            summary[p] = {"total": 0, "open": 0, "late": 0, "closed": 0}
        summary[p]["total"] += 1
        s = it.project_status or "مفتوح"
        if "مغلق" in s or "مكتمل" in s:
            summary[p]["closed"] += 1
        elif it.need_date and it.need_date.date() < date.today():
            summary[p]["late"] += 1
        else:
            summary[p]["open"] += 1

    return templates.TemplateResponse("reports/by_project.html", {
        "request": request,
        "user": user,
        "projects": [p.value for p in projects],
        "selected_project": project,
        "items": items,
        "summary": summary,
        "page_title": "تقرير حسب المشروع",
    })


@router.get("/by-status", response_class=HTMLResponse)
async def report_by_status(request: Request, status: str = None, db: Session = Depends(get_db)):
    user, redir = _check_user(request, db)
    if redir:
        return redir

    q = db.query(models.RequestItem)
    if status:
        q = q.filter(models.RequestItem.warehouse_status.contains(status))
    items = q.order_by(models.RequestItem.request_no, models.RequestItem.line_no).all()

    statuses = db.query(models.RequestItem.warehouse_status).distinct().all()
    statuses = sorted(set(s[0] for s in statuses if s[0]))

    return templates.TemplateResponse("reports/by_status.html", {
        "request": request,
        "user": user,
        "items": items,
        "statuses": statuses,
        "selected_status": status,
        "page_title": "تقرير حسب الحالة",
    })


@router.get("/overdue", response_class=HTMLResponse)
async def report_overdue(request: Request, db: Session = Depends(get_db)):
    user, redir = _check_user(request, db)
    if redir:
        return redir

    today = date.today()
    items = db.query(models.RequestItem).filter(
        models.RequestItem.need_date != None,
        models.RequestItem.project_status != "مغلق",
    ).order_by(models.RequestItem.need_date).all()

    overdue = [it for it in items if it.need_date and it.need_date.date() < today]

    return templates.TemplateResponse("reports/overdue.html", {
        "request": request,
        "user": user,
        "items": overdue,
        "today": today,
        "page_title": "تقرير المتأخرات",
    })


@router.get("/procurement", response_class=HTMLResponse)
async def report_procurement(request: Request, status: str = None, db: Session = Depends(get_db)):
    user, redir = _check_user(request, db)
    if redir:
        return redir

    q = db.query(models.RequestItem).filter(models.RequestItem.purchase_qty > 0)
    if status:
        q = q.filter(models.RequestItem.procurement_status == status)
    items = q.order_by(models.RequestItem.request_no, models.RequestItem.line_no).all()

    proc_statuses = ["تم التوريد", "قيد التوريد", "لم يبدأ"]

    return templates.TemplateResponse("reports/procurement.html", {
        "request": request,
        "user": user,
        "items": items,
        "proc_statuses": proc_statuses,
        "selected_status": status,
        "page_title": "تقرير المشتريات",
    })


@router.get("/warehouse-summary", response_class=HTMLResponse)
async def report_warehouse(request: Request, db: Session = Depends(get_db)):
    user, redir = _check_user(request, db)
    if redir:
        return redir

    items = db.query(models.RequestItem).all()
    total = len(items)
    ready = sum(1 for it in items if it.dispatchable_now and it.dispatchable_now > 0)
    need_purchase = sum(1 for it in items if it.purchase_qty and it.purchase_qty > 0)
    dispatched = sum(1 for it in items if "تم الصرف" in (it.warehouse_status or ""))
    closed = sum(1 for it in items if "مغلق" in (it.project_status or ""))
    grn_count = db.query(models.GRNRecord).count()
    miv_count = db.query(models.MIVRecord).count()
    src_count = db.query(models.SRCRecord).count()

    return templates.TemplateResponse("reports/warehouse_summary.html", {
        "request": request,
        "user": user,
        "total": total,
        "ready": ready,
        "need_purchase": need_purchase,
        "dispatched": dispatched,
        "closed": closed,
        "grn_count": grn_count,
        "miv_count": miv_count,
        "src_count": src_count,
        "page_title": "ملخص المستودع",
    })


@router.get("/export-excel")
async def export_excel(request: Request, report_type: str = "all", db: Session = Depends(get_db)):
    user, redir = _check_user(request, db)
    if redir:
        return redir

    try:
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment
    except ImportError:
        return RedirectResponse("/reports?error=مكتبة openpyxl غير متوفرة")

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "تقرير SmartFlow"
    ws.sheet_view.rightToLeft = True

    headers = ["رقم الطلب", "رقم البند", "المشروع", "الموقع", "الصنف", "الوحدة",
               "الكمية المطلوبة", "الأولوية", "تاريخ الاحتياج", "حالة المستودع",
               "الكمية المتاحة", "كمية الشراء", "حالة المشتريات", "حالة المشروع"]

    header_fill = PatternFill("solid", fgColor="1F3864")
    header_font = Font(bold=True, color="FFFFFF", size=11)

    for col, h in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=h)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")

    items = db.query(models.RequestItem).order_by(models.RequestItem.request_no, models.RequestItem.line_no).all()
    for row, it in enumerate(items, 2):
        ws.cell(row=row, column=1, value=it.request_no)
        ws.cell(row=row, column=2, value=it.line_id)
        ws.cell(row=row, column=3, value=it.project)
        ws.cell(row=row, column=4, value=it.site)
        ws.cell(row=row, column=5, value=it.item_desc)
        ws.cell(row=row, column=6, value=it.unit)
        ws.cell(row=row, column=7, value=it.required_qty)
        ws.cell(row=row, column=8, value=it.priority)
        ws.cell(row=row, column=9, value=it.need_date.strftime("%Y-%m-%d") if it.need_date else "")
        ws.cell(row=row, column=10, value=it.warehouse_status)
        ws.cell(row=row, column=11, value=it.available_qty)
        ws.cell(row=row, column=12, value=it.purchase_qty)
        ws.cell(row=row, column=13, value=it.procurement_status)
        ws.cell(row=row, column=14, value=it.project_status)

    for col in ws.columns:
        max_len = max((len(str(cell.value or "")) for cell in col), default=10)
        ws.column_dimensions[col[0].column_letter].width = min(max_len + 4, 40)

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)

    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename=smartflow_report_{datetime.now().strftime('%Y%m%d')}.xlsx"}
    )
