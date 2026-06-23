"""Shared Jinja2 templates instance with custom filters."""
from fastapi.templating import Jinja2Templates
from datetime import date

templates = Jinja2Templates(directory="templates")


def priority_badge(priority: str) -> str:
    colors = {
        "حرج للغاية": "danger",
        "عاجل": "warning text-dark",
        "طبيعي": "info text-dark",
        "منخفض": "secondary",
    }
    color = colors.get(priority or "", "secondary")
    return f'<span class="badge bg-{color}">{priority or ""}</span>'


def status_badge(status: str) -> str:
    if not status:
        return ""
    if "جاهز للصرف" in status:
        color = "success"
    elif "مطلوب شراء" in status or "غير متوفر" in status or "مرفوض" in status:
        color = "danger"
    elif "بانتظار" in status:
        color = "warning text-dark"
    elif "جزئي" in status:
        color = "warning text-dark"
    elif "تنبيه" in status:
        color = "danger"
    elif "مغلق" in status or "تم الصرف" in status:
        color = "secondary"
    else:
        color = "info text-dark"
    return f'<span class="badge bg-{color}" style="font-size:11px">{status}</span>'


templates.env.globals["priority_badge"] = priority_badge
templates.env.globals["status_badge"] = status_badge
templates.env.globals["today"] = date.today()
