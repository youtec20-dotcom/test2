from template_utils import templates
from fastapi import APIRouter, Depends, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse

from sqlalchemy.orm import Session
from datetime import datetime
import models
from database import get_db
from auth import get_current_user
from services import doc_generator

router = APIRouter(prefix="/miv", tags=["miv"])



@router.get("", response_class=HTMLResponse)
async def list_miv(request: Request, request_no: int = None, project: str = None, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if not user:
        return RedirectResponse("/login")
    q = db.query(models.MIVRecord)
    if request_no:
        q = q.filter(models.MIVRecord.request_no == request_no)
    if project:
        q = q.filter(models.MIVRecord.project == project)
    records = q.order_by(models.MIVRecord.created_at.desc()).all()
    projects = db.query(models.LookupItem).filter(models.LookupItem.category == "projects").all()
    return templates.TemplateResponse("miv/list.html", {
        "request": request,
        "user": user,
        "records": records,
        "projects": [p.value for p in projects],
        "filters": {"request_no": request_no, "project": project},
        "page_title": "سندات صرف المواد (MIV)",
    })


@router.get("/new", response_class=HTMLResponse)
async def new_miv(request: Request, request_no: int = None, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if not user:
        return RedirectResponse("/login")

    ready_items = []
    if request_no:
        ready_items = db.query(models.RequestItem).filter(
            models.RequestItem.request_no == request_no,
            models.RequestItem.dispatchable_now > 0
        ).order_by(models.RequestItem.line_no).all()

    existing = db.query(models.MIVRecord).filter(models.MIVRecord.request_no == request_no).count() if request_no else 0
    suggested_voucher = f"MIV-{request_no}-{existing+1:03d}" if request_no else ""

    warehouse_officers = db.query(models.LookupItem).filter(models.LookupItem.category == "warehouse_officers").all()
    site_receivers = db.query(models.LookupItem).filter(models.LookupItem.category == "site_receivers").all()

    return templates.TemplateResponse("miv/form.html", {
        "request": request,
        "user": user,
        "ready_items": ready_items,
        "request_no": request_no,
        "suggested_voucher": suggested_voucher,
        "warehouse_officers": [w.value for w in warehouse_officers],
        "site_receivers": [s.value for s in site_receivers],
        "page_title": "سند صرف مواد جديد (MIV)",
    })


@router.post("/new")
async def create_miv(
    request: Request,
    request_no: int = Form(...),
    voucher_no: str = Form(...),
    issue_date: str = Form(...),
    warehouse_officer: str = Form(""),
    site_receiver: str = Form(""),
    driver_name: str = Form(""),
    vehicle_no: str = Form(""),
    db: Session = Depends(get_db)
):
    user = get_current_user(request, db)
    if not user:
        return RedirectResponse("/login")

    form_data = await request.form()
    line_ids = form_data.getlist("line_id")
    issued_qtys = form_data.getlist("issued_qty")
    qty_sources = form_data.getlist("qty_source")
    grn_nos = form_data.getlist("grn_no")
    notes_list = form_data.getlist("item_notes")

    i_date = datetime.strptime(issue_date, "%Y-%m-%d") if issue_date else datetime.now()

    for i, lid in enumerate(line_ids):
        if not lid:
            continue
        req_item = db.query(models.RequestItem).filter(models.RequestItem.line_id == lid).first()
        if not req_item:
            continue

        issued_qty = float(issued_qtys[i]) if i < len(issued_qtys) and issued_qtys[i] else 0
        qty_source = qty_sources[i] if i < len(qty_sources) else "مخزون"
        grn_no = grn_nos[i] if i < len(grn_nos) else ""
        note = notes_list[i] if i < len(notes_list) else ""

        miv = models.MIVRecord(
            voucher_no=voucher_no,
            request_no=request_no,
            line_id=lid,
            project=req_item.project,
            site=req_item.site,
            item_desc=req_item.item_desc,
            unit=req_item.unit,
            required_qty=req_item.required_qty or 0,
            qty_source=qty_source,
            grn_no=grn_no,
            issue_date=i_date,
            warehouse_officer=warehouse_officer,
            site_receiver=site_receiver,
            driver_name=driver_name,
            vehicle_no=vehicle_no,
            issued_qty=issued_qty,
            dispatch_confirmed=True,
            notes=note,
            created_by=user.full_name or user.username,
        )
        db.add(miv)

        req_item.dispatch_date = i_date
        req_item.warehouse_issuer = warehouse_officer
        req_item.site_receiver_name = site_receiver
        req_item.voucher_ref = voucher_no
        req_item.warehouse_status = "تم الصرف للموقع"
        req_item.updated_at = datetime.utcnow()

    db.commit()
    return RedirectResponse(f"/miv?request_no={request_no}", status_code=303)


@router.post("/{voucher_no}/generate")
async def generate_miv_doc(voucher_no: str, request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if not user:
        return RedirectResponse("/login")
    first = db.query(models.MIVRecord).filter(models.MIVRecord.voucher_no == voucher_no).first()
    if not first:
        return RedirectResponse("/miv")
    result = doc_generator.generate_miv(db, voucher_no, first.request_no, user.full_name or user.username)
    return RedirectResponse(f"/documents?request_no={first.request_no}", status_code=303)
