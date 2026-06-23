from template_utils import templates
from fastapi import APIRouter, Depends, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse, FileResponse

from sqlalchemy.orm import Session
from datetime import datetime
import models
from database import get_db
from auth import get_current_user
from services import doc_generator

router = APIRouter(prefix="/warehouse", tags=["warehouse"])



@router.get("", response_class=HTMLResponse)
async def list_warehouse(
    request: Request,
    status: str = None,
    project: str = None,
    request_no: int = None,
    db: Session = Depends(get_db)
):
    user = get_current_user(request, db)
    if not user:
        return RedirectResponse("/login")

    q = db.query(models.RequestItem)
    if status:
        q = q.filter(models.RequestItem.warehouse_status == status)
    if project:
        q = q.filter(models.RequestItem.project == project)
    if request_no:
        q = q.filter(models.RequestItem.request_no == request_no)

    items = q.order_by(models.RequestItem.request_no, models.RequestItem.line_no).all()
    projects = db.query(models.LookupItem).filter(models.LookupItem.category == "projects").all()
    warehouse_officers = db.query(models.LookupItem).filter(models.LookupItem.category == "warehouse_officers").all()

    statuses = [
        "بانتظار فحص المستودع", "جاهز للصرف", "صرف جزئي + مطلوب شراء",
        "غير متوفر - مطلوب شراء", "جاهز للصرف ببديل معتمد",
        "بانتظار اعتماد البديل", "بديل مرفوض - مطلوب شراء"
    ]

    return templates.TemplateResponse("warehouse/list.html", {
        "request": request,
        "user": user,
        "items": items,
        "projects": [p.value for p in projects],
        "warehouse_officers": [w.value for w in warehouse_officers],
        "statuses": statuses,
        "filters": {"status": status, "project": project, "request_no": request_no},
        "page_title": "مراجعة المستودع",
    })


@router.get("/{item_id}/review", response_class=HTMLResponse)
async def review_item(item_id: int, request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if not user:
        return RedirectResponse("/login")
    item = db.query(models.RequestItem).filter(models.RequestItem.id == item_id).first()
    if not item:
        return RedirectResponse("/warehouse")
    warehouse_officers = db.query(models.LookupItem).filter(models.LookupItem.category == "warehouse_officers").all()
    site_receivers = db.query(models.LookupItem).filter(models.LookupItem.category == "site_receivers").all()
    return templates.TemplateResponse("warehouse/form.html", {
        "request": request,
        "user": user,
        "item": item,
        "warehouse_officers": [w.value for w in warehouse_officers],
        "site_receivers": [s.value for s in site_receivers],
        "page_title": f"مراجعة المستودع - {item.line_id}",
    })


@router.post("/{item_id}/review")
async def save_review(
    item_id: int,
    request: Request,
    available_qty: float = Form(0),
    alternative_available: str = Form("لا"),
    alt_name: str = Form(""),
    alt_desc: str = Form(""),
    alt_qty: float = Form(0),
    alt_approval: str = Form("لا يوجد بديل"),
    warehouse_issuer: str = Form(""),
    site_receiver_name: str = Form(""),
    warehouse_notes: str = Form(""),
    db: Session = Depends(get_db)
):
    user = get_current_user(request, db)
    if not user:
        return RedirectResponse("/login")
    item = db.query(models.RequestItem).filter(models.RequestItem.id == item_id).first()
    if not item:
        return RedirectResponse("/warehouse")

    item.available_qty = available_qty
    item.alternative_available = alternative_available
    item.alt_name = alt_name
    item.alt_desc = alt_desc
    item.alt_qty = alt_qty
    item.alt_approval = alt_approval
    item.warehouse_issuer = warehouse_issuer
    item.site_receiver_name = site_receiver_name
    item.warehouse_notes = warehouse_notes
    item.last_warehouse_action_date = datetime.utcnow()

    # Calculate purchase_qty and warehouse_status
    req = item.required_qty or 0
    avail = available_qty
    shortage = max(0, req - avail)
    item.shortage_before_alt = shortage

    covered = 0
    if alt_approval == "مقبول" and alt_qty:
        covered = min(shortage, alt_qty)
    item.covered_by_alt = covered

    remaining = shortage - covered
    item.purchase_qty = remaining if remaining > 0 else 0
    item.dispatchable_now = min(avail, req) + covered

    # Set status
    if avail >= req:
        item.warehouse_status = "جاهز للصرف"
        item.next_warehouse_action = "اصرف للموقع وحدّث تاريخ الصرف"
    elif alt_approval == "مقبول" and covered >= shortage:
        item.warehouse_status = "جاهز للصرف ببديل معتمد"
        item.next_warehouse_action = "اصرف للموقع وحدّث تاريخ الصرف"
    elif alt_approval == "بانتظار الاعتماد":
        item.warehouse_status = "بانتظار اعتماد البديل"
        item.next_warehouse_action = "أرسل البديل لاعتماد المشروع"
    elif alt_approval == "مرفوض":
        item.warehouse_status = "بديل مرفوض - مطلوب شراء"
        item.next_warehouse_action = "ارسل كمية الشراء للمشتريات"
    elif item.purchase_qty > 0 and avail > 0:
        item.warehouse_status = "صرف جزئي + مطلوب شراء"
        item.next_warehouse_action = "ارسل كمية الشراء للمشتريات"
    elif item.purchase_qty > 0:
        item.warehouse_status = "غير متوفر - مطلوب شراء"
        item.next_warehouse_action = "ارسل كمية الشراء للمشتريات"
    else:
        item.warehouse_status = "جاهز للصرف"
        item.next_warehouse_action = "اصرف للموقع"

    item.ready_to_dispatch = "نعم" if item.dispatchable_now >= req else "جزئي" if item.dispatchable_now > 0 else "لا"
    item.updated_at = datetime.utcnow()
    db.commit()
    return RedirectResponse(f"/warehouse?request_no={item.request_no}", status_code=303)


@router.post("/generate-psl")
async def gen_psl(request: Request, request_no: int = Form(...), db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if not user:
        return RedirectResponse("/login")
    result = doc_generator.generate_psl(db, request_no, user.full_name or user.username)
    if "error" in result:
        return RedirectResponse(f"/warehouse?request_no={request_no}&error={result['error']}", status_code=303)
    return RedirectResponse(f"/documents?request_no={request_no}", status_code=303)


@router.post("/generate-ipr")
async def gen_ipr(request: Request, request_no: int = Form(...), db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if not user:
        return RedirectResponse("/login")
    result = doc_generator.generate_ipr(db, request_no, user.full_name or user.username)
    if "error" in result:
        return RedirectResponse(f"/warehouse?request_no={request_no}&error={result['error']}", status_code=303)
    return RedirectResponse(f"/documents?request_no={request_no}", status_code=303)
