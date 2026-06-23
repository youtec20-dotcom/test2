from template_utils import templates
from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, RedirectResponse, FileResponse

from sqlalchemy.orm import Session
import os
import models
from database import get_db
from auth import get_current_user

router = APIRouter(prefix="/documents", tags=["documents"])

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "output")


@router.get("", response_class=HTMLResponse)
async def list_documents(
    request: Request,
    request_no: int = None,
    doc_type: str = None,
    db: Session = Depends(get_db)
):
    user = get_current_user(request, db)
    if not user:
        return RedirectResponse("/login")

    q = db.query(models.DocumentRegister).filter(models.DocumentRegister.cancelled == False)
    if request_no:
        q = q.filter(models.DocumentRegister.request_no == request_no)
    if doc_type:
        q = q.filter(models.DocumentRegister.doc_type == doc_type)

    docs = q.order_by(models.DocumentRegister.created_at.desc()).all()
    doc_types = ["PSL", "IPR", "GRN", "MIV", "SRC"]

    return templates.TemplateResponse("documents/list.html", {
        "request": request,
        "user": user,
        "docs": docs,
        "doc_types": doc_types,
        "filters": {"request_no": request_no, "doc_type": doc_type},
        "page_title": "سجل الوثائق",
    })


@router.get("/{doc_id}/download")
async def download_document(doc_id: int, request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if not user:
        return RedirectResponse("/login")

    doc = db.query(models.DocumentRegister).filter(models.DocumentRegister.id == doc_id).first()
    if not doc or not doc.word_filename:
        return RedirectResponse("/documents")

    file_path = os.path.join(OUTPUT_DIR, str(doc.request_no), doc.word_filename)
    if not os.path.exists(file_path):
        return RedirectResponse("/documents")

    return FileResponse(
        file_path,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename=doc.word_filename,
    )


@router.get("/admin/users", response_class=HTMLResponse)
async def list_users(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if not user or user.role != "admin":
        return RedirectResponse("/dashboard")
    users = db.query(models.User).all()
    return templates.TemplateResponse("admin/users.html", {
        "request": request,
        "user": user,
        "users": users,
        "page_title": "إدارة المستخدمين",
    })
