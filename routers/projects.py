from template_utils import templates
from fastapi import APIRouter, Depends, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse

from sqlalchemy.orm import Session
from datetime import datetime, date
import models
from database import get_db
from auth import get_current_user, require_role

router = APIRouter(prefix="/projects", tags=["projects"])


def _get_lookups(db: Session):
    cats = ["projects", "sites", "cost_codes", "request_types", "units", "priorities"]
    result = {}
    for cat in cats:
        items = db.query(models.LookupItem).filter(models.LookupItem.category == cat).order_by(models.LookupItem.sort_order, models.LookupItem.value).all()
        result[cat] = [i.value for i in items]
    return result


@router.get("", response_class=HTMLResponse)
async def list_projects(
    request: Request,
    project: str = None,
    status: str = None,
    priority: str = None,
    request_no: int = None,
    page: int = 1,
    db: Session = Depends(get_db)
):
    user = get_current_user(request, db)
    if not user:
        return RedirectResponse("/login")

    q = db.query(models.RequestItem)
    if project:
        q = q.filter(models.RequestItem.project == project)
    if status:
        q = q.filter(models.RequestItem.project_status == status)
    if priority:
        q = q.filter(models.RequestItem.priority == priority)
    if request_no:
        q = q.filter(models.RequestItem.request_no == request_no)

    total = q.count()
    per_page = 20
    items = q.order_by(models.RequestItem.request_no, models.RequestItem.line_no).offset((page - 1) * per_page).limit(per_page).all()

    lookups = _get_lookups(db)
    flash = request.query_params.get("success")
    error = request.query_params.get("error")

    return templates.TemplateResponse("projects/list.html", {
        "request": request,
        "user": user,
        "items": items,
        "total": total,
        "page": page,
        "per_page": per_page,
        "filters": {"project": project, "status": status, "priority": priority, "request_no": request_no},
        "lookups": lookups,
        "flash": flash,
        "error": error,
        "page_title": "طلبات المشاريع",
    })


@router.get("/new", response_class=HTMLResponse)
async def new_project(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if not user:
        return RedirectResponse("/login")
    if user.role not in ("admin", "project"):
        return RedirectResponse("/projects?error=غير مصرح لك بإنشاء طلبات")
    lookups = _get_lookups(db)
    employees = db.query(models.LookupItem).filter(models.LookupItem.category == "employees").all()
    return templates.TemplateResponse("projects/form.html", {
        "request": request,
        "user": user,
        "item": None,
        "lookups": lookups,
        "employees": [e.value for e in employees],
        "page_title": "طلب جديد",
        "errors": [],
    })


@router.post("/new")
async def create_project(
    request: Request,
    request_no: int = Form(...),
    project: str = Form(...),
    site: str = Form(...),
    cost_code: str = Form(...),
    request_type: str = Form(...),
    need_date: str = Form(...),
    priority: str = Form(...),
    requester_name: str = Form(""),
    request_date: str = Form(""),
    db: Session = Depends(get_db)
):
    user = get_current_user(request, db)
    if not user:
        return RedirectResponse("/login")
    if user.role not in ("admin", "project"):
        return RedirectResponse("/projects?error=غير مصرح لك")

    form_data = await request.form()
    item_descs = form_data.getlist("item_desc")
    units = form_data.getlist("unit")
    required_qtys = form_data.getlist("required_qty")
    spec_notes_list = form_data.getlist("spec_notes")

    req_date = datetime.strptime(request_date, "%Y-%m-%d") if request_date else datetime.now()
    nd = datetime.strptime(need_date, "%Y-%m-%d") if need_date else None

    last_item = db.query(models.RequestItem).filter(
        models.RequestItem.request_no == request_no
    ).order_by(models.RequestItem.line_no.desc()).first()
    next_line = (last_item.line_no + 1) if last_item else 1

    added = 0
    for i, desc in enumerate(item_descs):
        if not desc.strip():
            continue
        line_id = f"{request_no}-{next_line:02d}"
        item = models.RequestItem(
            request_no=request_no,
            line_no=next_line,
            line_id=line_id,
            request_date=req_date,
            project=project,
            site=site,
            cost_code=cost_code,
            request_type=request_type,
            need_date=nd,
            priority=priority,
            item_desc=desc.strip(),
            unit=units[i] if i < len(units) else "",
            required_qty=float(required_qtys[i]) if i < len(required_qtys) and required_qtys[i] else 0,
            spec_notes=spec_notes_list[i] if i < len(spec_notes_list) else "",
            requester_name=requester_name,
            warehouse_status="بانتظار فحص المستودع",
            project_status="مفتوح",
        )
        db.add(item)
        next_line += 1
        added += 1

    db.commit()
    return RedirectResponse(f"/projects?request_no={request_no}&success=تم إضافة {added} بند بنجاح", status_code=303)


@router.get("/{item_id}/edit", response_class=HTMLResponse)
async def edit_project(item_id: int, request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if not user:
        return RedirectResponse("/login")
    if user.role not in ("admin", "project"):
        return RedirectResponse("/projects?error=غير مصرح لك")
    item = db.query(models.RequestItem).filter(models.RequestItem.id == item_id).first()
    if not item:
        return RedirectResponse("/projects")
    lookups = _get_lookups(db)
    employees = db.query(models.LookupItem).filter(models.LookupItem.category == "employees").all()
    return templates.TemplateResponse("projects/form.html", {
        "request": request,
        "user": user,
        "item": item,
        "lookups": lookups,
        "employees": [e.value for e in employees],
        "page_title": f"تعديل بند {item.line_id}",
        "errors": [],
    })


@router.post("/{item_id}/edit")
async def update_project(
    item_id: int,
    request: Request,
    project: str = Form(...),
    site: str = Form(...),
    cost_code: str = Form(...),
    request_type: str = Form(...),
    need_date: str = Form(...),
    priority: str = Form(...),
    item_desc: str = Form(...),
    unit: str = Form(...),
    required_qty: float = Form(...),
    spec_notes: str = Form(""),
    requester_name: str = Form(""),
    db: Session = Depends(get_db)
):
    user = get_current_user(request, db)
    if not user:
        return RedirectResponse("/login")
    if user.role not in ("admin", "project"):
        return RedirectResponse("/projects?error=غير مصرح لك")
    item = db.query(models.RequestItem).filter(models.RequestItem.id == item_id).first()
    if not item:
        return RedirectResponse("/projects")

    item.project = project
    item.site = site
    item.cost_code = cost_code
    item.request_type = request_type
    item.need_date = datetime.strptime(need_date, "%Y-%m-%d") if need_date else None
    item.priority = priority
    item.item_desc = item_desc
    item.unit = unit
    item.required_qty = required_qty
    item.spec_notes = spec_notes
    item.requester_name = requester_name
    item.updated_at = datetime.utcnow()
    db.commit()
    return RedirectResponse(f"/projects?request_no={item.request_no}&success=تم تحديث البند بنجاح", status_code=303)


@router.post("/{item_id}/delete")
async def delete_project(item_id: int, request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if not user or user.role not in ("admin", "project"):
        return RedirectResponse("/projects?error=غير مصرح لك")
    item = db.query(models.RequestItem).filter(models.RequestItem.id == item_id).first()
    if item:
        req_no = item.request_no
        db.delete(item)
        db.commit()
        return RedirectResponse(f"/projects?request_no={req_no}&success=تم حذف البند بنجاح", status_code=303)
    return RedirectResponse("/projects", status_code=303)
