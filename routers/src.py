from template_utils import templates
from fastapi import APIRouter, Depends, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse

from sqlalchemy.orm import Session
from datetime import datetime
import models
from database import get_db
from auth import get_current_user
from services import doc_generator

router = APIRouter(prefix="/src", tags=["src"])



@router.get("", response_class=HTMLResponse)
async def list_src(request: Request, request_no: int = None, project: str = None, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if not user:
        return RedirectResponse("/login")
    q = db.query(models.SRCRecord)
    if request_no:
        q = q.filter(models.SRCRecord.request_no == request_no)
    if project:
        q = q.filter(models.SRCRecord.project == project)
    records = q.order_by(models.SRCRecord.created_at.desc()).all()
    projects = db.query(models.LookupItem).filter(models.LookupItem.category == "projects").all()
    return templates.TemplateResponse("src/list.html", {
        "request": request,
        "user": user,
        "records": records,
        "projects": [p.value for p in projects],
        "filters": {"request_no": request_no, "project": project},
        "page_title": "محاضر استلام الموقع (SRC)",
    })


@router.get("/new", response_class=HTMLResponse)
async def new_src(request: Request, voucher_no: str = None, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if not user:
        return RedirectResponse("/login")

    miv_records = []
    request_no = None
    if voucher_no:
        miv_records = db.query(models.MIVRecord).filter(
            models.MIVRecord.voucher_no == voucher_no
        ).all()
        if miv_records:
            request_no = miv_records[0].request_no

    existing = db.query(models.SRCRecord).filter(models.SRCRecord.request_no == request_no).count() if request_no else 0
    suggested_src = f"SRC-{request_no}-{existing+1:03d}" if request_no else ""

    site_receivers = db.query(models.LookupItem).filter(models.LookupItem.category == "site_receivers").all()
    material_statuses = ["سليمة", "تالفة", "ناقصة", "تحتاج مراجعة"]

    return templates.TemplateResponse("src/form.html", {
        "request": request,
        "user": user,
        "miv_records": miv_records,
        "voucher_no": voucher_no,
        "request_no": request_no,
        "suggested_src": suggested_src,
        "site_receivers": [s.value for s in site_receivers],
        "material_statuses": material_statuses,
        "page_title": "محضر استلام موقع جديد (SRC)",
    })


@router.post("/new")
async def create_src(
    request: Request,
    request_no: int = Form(...),
    src_no: str = Form(...),
    voucher_no: str = Form(""),
    confirmation_date: str = Form(...),
    site_manager: str = Form(""),
    db: Session = Depends(get_db)
):
    user = get_current_user(request, db)
    if not user:
        return RedirectResponse("/login")

    form_data = await request.form()
    line_ids = form_data.getlist("line_id")
    site_received_qtys = form_data.getlist("site_received_qty")
    material_statuses = form_data.getlist("material_status")
    issued_qtys_list = form_data.getlist("issued_qty")
    notes_list = form_data.getlist("item_notes")

    c_date = datetime.strptime(confirmation_date, "%Y-%m-%d") if confirmation_date else datetime.now()

    for i, lid in enumerate(line_ids):
        if not lid:
            continue
        req_item = db.query(models.RequestItem).filter(models.RequestItem.line_id == lid).first()

        site_rec_qty = float(site_received_qtys[i]) if i < len(site_received_qtys) and site_received_qtys[i] else 0
        mat_status = material_statuses[i] if i < len(material_statuses) else "سليمة"
        issued_qty = float(issued_qtys_list[i]) if i < len(issued_qtys_list) and issued_qtys_list[i] else 0
        note = notes_list[i] if i < len(notes_list) else ""

        src = models.SRCRecord(
            src_no=src_no,
            request_no=request_no,
            line_id=lid,
            project=req_item.project if req_item else "",
            site=req_item.site if req_item else "",
            item_desc=req_item.item_desc if req_item else lid,
            unit=req_item.unit if req_item else "",
            voucher_no=voucher_no,
            confirmation_date=c_date,
            site_manager=site_manager,
            issued_qty=issued_qty,
            site_received_qty=site_rec_qty,
            material_status=mat_status,
            site_confirmed=True,
            notes=note,
            created_by=user.full_name or user.username,
        )
        db.add(src)

        if req_item:
            req_item.project_status = "مغلق"
            req_item.final_status = "مغلق"
            req_item.updated_at = datetime.utcnow()

    db.commit()
    return RedirectResponse(f"/src?request_no={request_no}", status_code=303)


@router.post("/{src_no}/generate")
async def generate_src_doc(src_no: str, request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if not user:
        return RedirectResponse("/login")
    first = db.query(models.SRCRecord).filter(models.SRCRecord.src_no == src_no).first()
    if not first:
        return RedirectResponse("/src")
    result = doc_generator.generate_src(db, src_no, first.request_no, user.full_name or user.username)
    return RedirectResponse(f"/documents?request_no={first.request_no}", status_code=303)
