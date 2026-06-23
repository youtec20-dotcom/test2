from template_utils import templates
from fastapi import APIRouter, Depends, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse

from sqlalchemy.orm import Session
import models
from database import get_db
from auth import get_current_user

router = APIRouter(prefix="/settings", tags=["settings"])

CATEGORY_LABELS = {
    "projects": "المشاريع",
    "sites": "المواقع",
    "cost_codes": "أكواد التكلفة",
    "request_types": "أنواع الطلبات",
    "units": "وحدات القياس",
    "priorities": "الأولويات",
    "suppliers": "الموردون",
    "procurement_officers": "مسؤولو المشتريات",
    "warehouse_officers": "مسؤولو المستودع",
    "site_receivers": "مستلمو الموقع",
    "employees": "الموظفون",
}


def _admin_or_redirect(request, db):
    user = get_current_user(request, db)
    if not user or user.role != "admin":
        return None, RedirectResponse("/dashboard?error=هذه الصفحة للمدير فقط")
    return user, None


@router.get("/lookups", response_class=HTMLResponse)
async def list_lookups(request: Request, category: str = None, db: Session = Depends(get_db)):
    user, redir = _admin_or_redirect(request, db)
    if redir:
        return redir

    selected_cat = category or "projects"
    items = db.query(models.LookupItem).filter(
        models.LookupItem.category == selected_cat
    ).order_by(models.LookupItem.sort_order, models.LookupItem.value).all()

    return templates.TemplateResponse("settings/lookups.html", {
        "request": request,
        "user": user,
        "categories": CATEGORY_LABELS,
        "selected_cat": selected_cat,
        "items": items,
        "page_title": f"إعدادات القوائم - {CATEGORY_LABELS.get(selected_cat, selected_cat)}",
    })


@router.post("/lookups/add")
async def add_lookup(
    request: Request,
    category: str = Form(...),
    value: str = Form(...),
    db: Session = Depends(get_db)
):
    user, redir = _admin_or_redirect(request, db)
    if redir:
        return redir
    value = value.strip()
    if value:
        existing = db.query(models.LookupItem).filter(
            models.LookupItem.category == category,
            models.LookupItem.value == value
        ).first()
        if existing:
            return RedirectResponse(f"/settings/lookups?category={category}&error=القيمة موجودة مسبقاً", status_code=303)
        db.add(models.LookupItem(category=category, value=value))
        db.commit()
    return RedirectResponse(f"/settings/lookups?category={category}&success=تمت الإضافة بنجاح", status_code=303)


@router.post("/lookups/{item_id}/edit")
async def edit_lookup(
    item_id: int,
    request: Request,
    value: str = Form(...),
    db: Session = Depends(get_db)
):
    user, redir = _admin_or_redirect(request, db)
    if redir:
        return redir
    item = db.query(models.LookupItem).filter(models.LookupItem.id == item_id).first()
    if item:
        item.value = value.strip()
        db.commit()
        return RedirectResponse(f"/settings/lookups?category={item.category}&success=تم التعديل بنجاح", status_code=303)
    return RedirectResponse("/settings/lookups", status_code=303)


@router.post("/lookups/{item_id}/delete")
async def delete_lookup(item_id: int, request: Request, db: Session = Depends(get_db)):
    user, redir = _admin_or_redirect(request, db)
    if redir:
        return redir
    item = db.query(models.LookupItem).filter(models.LookupItem.id == item_id).first()
    if item:
        cat = item.category
        db.delete(item)
        db.commit()
        return RedirectResponse(f"/settings/lookups?category={cat}&success=تم الحذف بنجاح", status_code=303)
    return RedirectResponse("/settings/lookups", status_code=303)
