from template_utils import templates
from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from sqlalchemy.orm import Session
from sqlalchemy import func
from datetime import date
import models
from database import get_db
from auth import get_current_user

router = APIRouter()



@router.get("/", response_class=HTMLResponse)
async def root(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if not user:
        return RedirectResponse("/login")
    return RedirectResponse("/dashboard")


@router.get("/dashboard", response_class=HTMLResponse)
async def dashboard(request: Request, project: str = None, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if not user:
        return RedirectResponse("/login")

    q = db.query(models.RequestItem)
    if project:
        q = q.filter(models.RequestItem.project == project)

    all_items = q.all()
    today = date.today()

    stats = {
        "total": len(all_items),
        "waiting_warehouse": sum(1 for x in all_items if x.warehouse_status == "بانتظار فحص المستودع"),
        "reviewing": sum(1 for x in all_items if "مراجعة" in (x.warehouse_status or "")),
        "needs_purchase": sum(1 for x in all_items if x.purchase_qty and x.purchase_qty > 0 and not x.arrived_to_warehouse),
        "in_procurement": sum(1 for x in all_items if x.procurement_status and x.procurement_status not in ["تم التوريد", "ملغي", ""]),
        "ready_dispatch": sum(1 for x in all_items if "جاهز للصرف" in (x.warehouse_status or "")),
        "overdue": sum(1 for x in all_items if x.need_date and x.need_date.date() < today and x.project_status not in ["مغلق"]),
        "closed": sum(1 for x in all_items if x.project_status == "مغلق"),
    }

    overdue_items = [x for x in all_items if x.need_date and x.need_date.date() < today and x.project_status != "مغلق"][:10]
    recent_items = sorted(all_items, key=lambda x: x.updated_at or x.created_at, reverse=True)[:10]

    projects = db.query(models.LookupItem).filter(models.LookupItem.category == "projects").all()

    return templates.TemplateResponse("dashboard.html", {
        "request": request,
        "user": user,
        "stats": stats,
        "overdue_items": overdue_items,
        "recent_items": recent_items,
        "projects": [p.value for p in projects],
        "selected_project": project,
        "page_title": "لوحة التحكم",
    })
