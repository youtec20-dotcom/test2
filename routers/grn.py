from template_utils import templates
from fastapi import APIRouter, Depends, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse, FileResponse

from sqlalchemy.orm import Session
from datetime import datetime
import os
import models
from database import get_db
from auth import get_current_user
from services import doc_generator

router = APIRouter(prefix="/grn", tags=["grn"])

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "output")


@router.get("", response_class=HTMLResponse)
async def list_grn(request: Request, request_no: int = None, project: str = None, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if not user:
        return RedirectResponse("/login")
    q = db.query(models.GRNRecord)
    if request_no:
        q = q.filter(models.GRNRecord.request_no == request_no)
    if project:
        q = q.filter(models.GRNRecord.project == project)
    records = q.order_by(models.GRNRecord.created_at.desc()).all()
    projects = db.query(models.LookupItem).filter(models.LookupItem.category == "projects").all()
    return templates.TemplateResponse("grn/list.html", {
        "request": request,
        "user": user,
        "records": records,
        "projects": [p.value for p in projects],
        "filters": {"request_no": request_no, "project": project},
        "page_title": "محاضر استلام المستودع (GRN)",
    })


@router.get("/new", response_class=HTMLResponse)
async def new_grn(request: Request, request_no: int = None, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if not user:
        return RedirectResponse("/login")

    purchase_items = []
    if request_no:
        purchase_items = db.query(models.RequestItem).filter(
            models.RequestItem.request_no == request_no,
            models.RequestItem.purchase_qty > 0
        ).order_by(models.RequestItem.line_no).all()

    # Auto-generate GRN number
    existing = db.query(models.GRNRecord).filter(models.GRNRecord.request_no == request_no).count() if request_no else 0
    suggested_grn = f"GRN-{request_no}-{existing+1:03d}" if request_no else ""

    suppliers = db.query(models.LookupItem).filter(models.LookupItem.category == "suppliers").all()
    return templates.TemplateResponse("grn/form.html", {
        "request": request,
        "user": user,
        "purchase_items": purchase_items,
        "request_no": request_no,
        "suggested_grn": suggested_grn,
        "suppliers": [s.value for s in suppliers],
        "page_title": "محضر استلام جديد (GRN)",
    })


@router.post("/new")
async def create_grn(
    request: Request,
    request_no: int = Form(...),
    grn_no: str = Form(...),
    receipt_date: str = Form(...),
    db: Session = Depends(get_db)
):
    user = get_current_user(request, db)
    if not user:
        return RedirectResponse("/login")

    form_data = await request.form()
    line_ids = form_data.getlist("line_id")
    received_qtys = form_data.getlist("received_qty")
    accepted_qtys = form_data.getlist("accepted_qty")
    rejected_qtys = form_data.getlist("rejected_qty")
    notes_list = form_data.getlist("item_notes")

    r_date = datetime.strptime(receipt_date, "%Y-%m-%d") if receipt_date else datetime.now()

    for i, lid in enumerate(line_ids):
        if not lid:
            continue
        req_item = db.query(models.RequestItem).filter(models.RequestItem.line_id == lid).first()
        if not req_item:
            continue
        rec_qty = float(received_qtys[i]) if i < len(received_qtys) and received_qtys[i] else 0
        acc_qty = float(accepted_qtys[i]) if i < len(accepted_qtys) and accepted_qtys[i] else rec_qty
        rej_qty = float(rejected_qtys[i]) if i < len(rejected_qtys) and rejected_qtys[i] else 0
        note = notes_list[i] if i < len(notes_list) else ""

        grn_rec = models.GRNRecord(
            grn_no=grn_no,
            request_no=request_no,
            line_id=lid,
            project=req_item.project,
            site=req_item.site,
            item_desc=req_item.item_desc,
            unit=req_item.unit,
            purchase_qty=req_item.purchase_qty or 0,
            po_no=req_item.po_no or "",
            supplier=req_item.supplier or "",
            invoice_no=req_item.invoice_no or "",
            receipt_date=r_date,
            received_qty=rec_qty,
            accepted_qty=acc_qty,
            rejected_qty=rej_qty,
            receipt_confirmed=True,
            notes=note,
            created_by=user.full_name or user.username,
        )
        db.add(grn_rec)

        req_item.arrived_to_warehouse = True
        req_item.procurement_status = "تم التوريد"
        req_item.updated_at = datetime.utcnow()

    db.commit()
    return RedirectResponse(f"/grn?request_no={request_no}", status_code=303)


@router.post("/{grn_no}/generate")
async def generate_grn_doc(grn_no: str, request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if not user:
        return RedirectResponse("/login")
    first = db.query(models.GRNRecord).filter(models.GRNRecord.grn_no == grn_no).first()
    if not first:
        return RedirectResponse("/grn")
    result = doc_generator.generate_grn(db, grn_no, first.request_no, user.full_name or user.username)
    return RedirectResponse(f"/documents?request_no={first.request_no}", status_code=303)
