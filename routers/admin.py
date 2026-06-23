from template_utils import templates
from fastapi import APIRouter, Depends, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse

from sqlalchemy.orm import Session
from datetime import datetime
import models
from database import get_db
from auth import get_current_user, hash_password

router = APIRouter(prefix="/admin", tags=["admin"])

ROLES = [
    ("admin", "مدير النظام"),
    ("warehouse", "مستودع"),
    ("procurement", "مشتريات"),
    ("project", "مشاريع"),
    ("site", "موقع"),
    ("viewer", "مستعرض"),
]


def _admin_only(request, db):
    user = get_current_user(request, db)
    if not user or user.role != "admin":
        return None, RedirectResponse("/dashboard?error=هذه الصفحة للمدير فقط")
    return user, None


@router.get("/users", response_class=HTMLResponse)
async def list_users(request: Request, db: Session = Depends(get_db)):
    user, redir = _admin_only(request, db)
    if redir:
        return redir
    users = db.query(models.User).order_by(models.User.id).all()
    return templates.TemplateResponse("admin/users.html", {
        "request": request,
        "user": user,
        "users": users,
        "roles": ROLES,
        "page_title": "إدارة المستخدمين",
    })


@router.get("/users/new", response_class=HTMLResponse)
async def new_user(request: Request, db: Session = Depends(get_db)):
    user, redir = _admin_only(request, db)
    if redir:
        return redir
    return templates.TemplateResponse("admin/user_form.html", {
        "request": request,
        "user": user,
        "edit_user": None,
        "roles": ROLES,
        "page_title": "إضافة مستخدم جديد",
    })


@router.post("/users/new")
async def create_user(
    request: Request,
    username: str = Form(...),
    full_name: str = Form(""),
    role: str = Form("viewer"),
    password: str = Form(...),
    db: Session = Depends(get_db)
):
    user, redir = _admin_only(request, db)
    if redir:
        return redir
    exists = db.query(models.User).filter(models.User.username == username).first()
    if exists:
        return RedirectResponse(f"/admin/users/new?error=اسم المستخدم موجود مسبقاً", status_code=303)
    new = models.User(
        username=username,
        full_name=full_name,
        role=role,
        password_hash=hash_password(password),
        active=True,
        created_at=datetime.utcnow(),
    )
    db.add(new)
    db.commit()
    return RedirectResponse("/admin/users?success=تم إنشاء المستخدم بنجاح", status_code=303)


@router.get("/users/{user_id}/edit", response_class=HTMLResponse)
async def edit_user(user_id: int, request: Request, db: Session = Depends(get_db)):
    user, redir = _admin_only(request, db)
    if redir:
        return redir
    edit_user = db.query(models.User).filter(models.User.id == user_id).first()
    if not edit_user:
        return RedirectResponse("/admin/users?error=المستخدم غير موجود")
    return templates.TemplateResponse("admin/user_form.html", {
        "request": request,
        "user": user,
        "edit_user": edit_user,
        "roles": ROLES,
        "page_title": f"تعديل المستخدم: {edit_user.username}",
    })


@router.post("/users/{user_id}/edit")
async def update_user(
    user_id: int,
    request: Request,
    full_name: str = Form(""),
    role: str = Form("viewer"),
    active: str = Form("on"),
    db: Session = Depends(get_db)
):
    user, redir = _admin_only(request, db)
    if redir:
        return redir
    edit_user = db.query(models.User).filter(models.User.id == user_id).first()
    if not edit_user:
        return RedirectResponse("/admin/users?error=المستخدم غير موجود")
    edit_user.full_name = full_name
    edit_user.role = role
    edit_user.active = (active == "on")
    db.commit()
    return RedirectResponse("/admin/users?success=تم تحديث المستخدم بنجاح", status_code=303)


@router.post("/users/{user_id}/password")
async def change_password(
    user_id: int,
    request: Request,
    new_password: str = Form(...),
    db: Session = Depends(get_db)
):
    user, redir = _admin_only(request, db)
    if redir:
        return redir
    edit_user = db.query(models.User).filter(models.User.id == user_id).first()
    if not edit_user:
        return RedirectResponse("/admin/users?error=المستخدم غير موجود")
    if len(new_password) < 4:
        return RedirectResponse(f"/admin/users/{user_id}/edit?error=كلمة المرور قصيرة جداً", status_code=303)
    edit_user.password_hash = hash_password(new_password)
    db.commit()
    return RedirectResponse("/admin/users?success=تم تغيير كلمة المرور بنجاح", status_code=303)


@router.post("/users/{user_id}/toggle")
async def toggle_user(user_id: int, request: Request, db: Session = Depends(get_db)):
    user, redir = _admin_only(request, db)
    if redir:
        return redir
    if user.id == user_id:
        return RedirectResponse("/admin/users?error=لا يمكنك تعطيل حسابك الخاص")
    edit_user = db.query(models.User).filter(models.User.id == user_id).first()
    if edit_user:
        edit_user.active = not edit_user.active
        db.commit()
        state = "تفعيل" if edit_user.active else "تعطيل"
        return RedirectResponse(f"/admin/users?success=تم {state} المستخدم بنجاح", status_code=303)
    return RedirectResponse("/admin/users", status_code=303)


@router.post("/users/{user_id}/delete")
async def delete_user(user_id: int, request: Request, db: Session = Depends(get_db)):
    user, redir = _admin_only(request, db)
    if redir:
        return redir
    if user.id == user_id:
        return RedirectResponse("/admin/users?error=لا يمكنك حذف حسابك الخاص")
    edit_user = db.query(models.User).filter(models.User.id == user_id).first()
    if edit_user:
        db.delete(edit_user)
        db.commit()
        return RedirectResponse("/admin/users?success=تم حذف المستخدم بنجاح", status_code=303)
    return RedirectResponse("/admin/users", status_code=303)
