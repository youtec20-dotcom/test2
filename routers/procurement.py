from template_utils import templates
from fastapi import APIRouter, Depends, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse

from sqlalchemy.orm import Session
from datetime import datetime
import models
from database import get_db
from auth import get_current_user

router = APIRouter(prefix="/procurement", tags=["procurement"])



@router.get("", response_class=HTMLResponse)
async def list_procurement(
    request: Request,
    project: str = None,
    status: str = None,
    request_no: int = None,
    db: Session = Depends(get_db)
):
    user = get_current_user(request, db)
    if not user:
        return RedirectResponse("/login")

    q = db.query(models.RequestItem).filter(models.RequestItem.purchase_qty > 0)
    if project:
        q = q.filter(models.RequestItem.project == project)
    if status:
        q = q.filter(models.RequestItem.procurement_status == status)
    if request_no:
        q = q.filter(models.RequestItem.request_no == request_no)

    items = q.order_by(models.RequestItem.request_no, models.RequestItem.line_no).all()
    projects = db.query(models.LookupItem).filter(models.LookupItem.category == "projects").all()
    suppliers = db.query(models.LookupItem).filter(models.LookupItem.category == "suppliers").all()
    officers = db.query(models.LookupItem).filter(models.LookupItem.category == "procurement_officers").all()

    proc_statuses = ["لم يبدأ", "طلب عروض", "تم استلام عروض", "تم اختيار مورد",
                     "تم إصدار أمر شراء", "بانتظار التوريد", "تم التوريد", "ملغي"]

    return templates.TemplateResponse("procurement/list.html", {
        "request": request,
        "user": user,
        "items": items,
        "projects": [p.value for p in projects],
        "suppliers": [s.value for s in suppliers],
        "officers": [o.value for o in officers],
        "proc_statuses": proc_statuses,
        "filters": {"project": project, "status": status, "request_no": request_no},
        "page_title": "المشتريات",
    })


@router.get("/{item_id}/edit", response_class=HTMLResponse)
async def edit_procurement(item_id: int, request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if not user:
        return RedirectResponse("/login")
    item = db.query(models.RequestItem).filter(models.RequestItem.id == item_id).first()
    if not item:
        return RedirectResponse("/procurement")
    suppliers = db.query(models.LookupItem).filter(models.LookupItem.category == "suppliers").all()
    officers = db.query(models.LookupItem).filter(models.LookupItem.category == "procurement_officers").all()
    proc_statuses = ["لم يبدأ", "طلب عروض", "تم استلام عروض", "تم اختيار مورد",
                     "تم إصدار أمر شراء", "بانتظار التوريد", "تم التوريد", "ملغي"]
    return templates.TemplateResponse("procurement/form.html", {
        "request": request,
        "user": user,
        "item": item,
        "suppliers": [s.value for s in suppliers],
        "officers": [o.value for o in officers],
        "proc_statuses": proc_statuses,
        "page_title": f"تحديث مشتريات - {item.line_id}",
    })


@router.post("/{item_id}/edit")
async def update_procurement(
    item_id: int,
    request: Request,
    procurement_officer: str = Form(""),
    supplier: str = Form(""),
    quote_status: str = Form(""),
    expected_delivery: str = Form(""),
    po_no: str = Form(""),
    invoice_no: str = Form(""),
    procurement_status: str = Form(""),
    arrived_to_warehouse: bool = Form(False),
    procurement_notes: str = Form(""),
    db: Session = Depends(get_db)
):
    user = get_current_user(request, db)
    if not user:
        return RedirectResponse("/login")
    item = db.query(models.RequestItem).filter(models.RequestItem.id == item_id).first()
    if not item:
        return RedirectResponse("/procurement")

    item.procurement_officer = procurement_officer
    item.supplier = supplier
    item.quote_status = quote_status
    item.expected_delivery = datetime.strptime(expected_delivery, "%Y-%m-%d") if expected_delivery else None
    item.po_no = po_no
    item.invoice_no = invoice_no
    item.procurement_status = procurement_status
    item.arrived_to_warehouse = arrived_to_warehouse
    item.procurement_notes = procurement_notes
    item.updated_at = datetime.utcnow()
    db.commit()
    return RedirectResponse(f"/procurement?request_no={item.request_no}", status_code=303)
