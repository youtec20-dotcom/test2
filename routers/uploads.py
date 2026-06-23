from template_utils import templates
from fastapi import APIRouter, Depends, Request, Form, UploadFile, File
from fastapi.responses import HTMLResponse, RedirectResponse, FileResponse

from sqlalchemy.orm import Session
import os, uuid, shutil
from datetime import datetime
import models
from database import get_db
from auth import get_current_user

router = APIRouter(prefix="/uploads", tags=["uploads"])

UPLOAD_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "uploads")
ALLOWED_EXT = {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".jpg", ".jpeg", ".png", ".zip"}
MAX_SIZE = 20 * 1024 * 1024  # 20MB


@router.get("", response_class=HTMLResponse)
async def list_uploads(
    request: Request,
    request_no: int = None,
    db: Session = Depends(get_db)
):
    user = get_current_user(request, db)
    if not user:
        return RedirectResponse("/login")

    q = db.query(models.Attachment)
    if request_no:
        q = q.filter(models.Attachment.request_no == request_no)
    attachments = q.order_by(models.Attachment.created_at.desc()).all()

    return templates.TemplateResponse("uploads/list.html", {
        "request": request,
        "user": user,
        "attachments": attachments,
        "filter_request_no": request_no,
        "page_title": "المرفقات",
    })


@router.post("/upload")
async def upload_file(
    request: Request,
    request_no: int = Form(None),
    line_id: str = Form(""),
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    user = get_current_user(request, db)
    if not user:
        return RedirectResponse("/login")

    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in ALLOWED_EXT:
        return RedirectResponse(f"/uploads?error=نوع الملف غير مسموح ({ext})", status_code=303)

    content = await file.read()
    if len(content) > MAX_SIZE:
        return RedirectResponse("/uploads?error=حجم الملف يتجاوز 20MB", status_code=303)

    unique_name = f"{uuid.uuid4().hex}{ext}"
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    dest = os.path.join(UPLOAD_DIR, unique_name)
    with open(dest, "wb") as f:
        f.write(content)

    att = models.Attachment(
        request_no=request_no,
        line_id=line_id or None,
        filename=unique_name,
        original_name=file.filename,
        file_size=len(content),
        mime_type=file.content_type or "",
        uploaded_by=user.full_name or user.username,
        created_at=datetime.utcnow(),
    )
    db.add(att)
    db.commit()

    redirect = f"/uploads?request_no={request_no}&success=تم رفع الملف بنجاح" if request_no else "/uploads?success=تم رفع الملف بنجاح"
    return RedirectResponse(redirect, status_code=303)


@router.get("/{att_id}/download")
async def download_file(att_id: int, request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if not user:
        return RedirectResponse("/login")
    att = db.query(models.Attachment).filter(models.Attachment.id == att_id).first()
    if not att:
        return RedirectResponse("/uploads?error=الملف غير موجود")
    path = os.path.join(UPLOAD_DIR, att.filename)
    if not os.path.exists(path):
        return RedirectResponse("/uploads?error=الملف غير موجود على الخادم")
    return FileResponse(path, filename=att.original_name)


@router.post("/{att_id}/delete")
async def delete_file(att_id: int, request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if not user:
        return RedirectResponse("/login")
    att = db.query(models.Attachment).filter(models.Attachment.id == att_id).first()
    if att:
        path = os.path.join(UPLOAD_DIR, att.filename)
        if os.path.exists(path):
            os.remove(path)
        req_no = att.request_no
        db.delete(att)
        db.commit()
        redir = f"/uploads?request_no={req_no}&success=تم حذف الملف بنجاح" if req_no else "/uploads?success=تم حذف الملف بنجاح"
        return RedirectResponse(redir, status_code=303)
    return RedirectResponse("/uploads", status_code=303)
