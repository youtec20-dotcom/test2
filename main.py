from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse
from datetime import date, datetime
import os

from database import engine, SessionLocal
import models
from auth import hash_password
import template_utils  # noqa - loads shared templates with globals
from routers import dashboard, auth_router, projects, warehouse, procurement, grn, miv, src, documents

# Create DB tables
models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="SmartFlow - نظام إدارة المستودعات", docs_url=None, redoc_url=None)

# Static files
app.mount("/static", StaticFiles(directory="static"), name="static")

# Include routers
app.include_router(auth_router.router)
app.include_router(dashboard.router)
app.include_router(projects.router)
app.include_router(warehouse.router)
app.include_router(procurement.router)
app.include_router(grn.router)
app.include_router(miv.router)
app.include_router(src.router)
app.include_router(documents.router)


def seed_data():
    db = SessionLocal()
    try:
        # Users
        if db.query(models.User).count() == 0:
            users = [
                models.User(username="admin", full_name="مدير النظام", role="admin",
                            password_hash=hash_password("admin123")),
                models.User(username="warehouse", full_name="عاطف حسن عثمان", role="warehouse",
                            password_hash=hash_password("123456")),
                models.User(username="procurement", full_name="مسؤول مشتريات 1", role="procurement",
                            password_hash=hash_password("123456")),
                models.User(username="project", full_name="مسؤول مشاريع", role="project",
                            password_hash=hash_password("123456")),
                models.User(username="site", full_name="مهندس موقع", role="site",
                            password_hash=hash_password("123456")),
            ]
            db.add_all(users)
            db.commit()

        # Lookup items
        if db.query(models.LookupItem).count() == 0:
            lookups = [
                # projects
                ("projects", "تحسين بيشه"),
                ("projects", "مشروع جديد 1"),
                ("projects", "مشروع جديد 2"),
                ("projects", "مشروع جديد 3"),
                # sites
                ("sites", "موقع بيشه"),
                ("sites", "المستودع الرئيسي"),
                ("sites", "موقع 1"),
                ("sites", "موقع 2"),
                # cost_codes
                ("cost_codes", "دهانات وتشطيبات"),
                ("cost_codes", "أعمال مدنية"),
                ("cost_codes", "كهرباء"),
                ("cost_codes", "ميكانيكا"),
                ("cost_codes", "عدة وأدوات"),
                ("cost_codes", "معدات"),
                # request_types
                ("request_types", "خامات"),
                ("request_types", "معدات"),
                ("request_types", "توولز"),
                ("request_types", "مستهلكات"),
                ("request_types", "طلب شراء مباشر"),
                # units
                ("units", "قطعة"),
                ("units", "كرتونة"),
                ("units", "جالون"),
                ("units", "برميل"),
                ("units", "متر"),
                ("units", "طقم"),
                ("units", "رول"),
                ("units", "علبة"),
                ("units", "كجم"),
                # priorities
                ("priorities", "حرج للغاية"),
                ("priorities", "عاجل"),
                ("priorities", "طبيعي"),
                ("priorities", "منخفض"),
                # suppliers
                ("suppliers", "مورد 1"),
                ("suppliers", "مورد 2"),
                ("suppliers", "مورد 3"),
                ("suppliers", "مورد دهانات"),
                # procurement_officers
                ("procurement_officers", "مسؤول مشتريات 1"),
                ("procurement_officers", "مسؤول مشتريات 2"),
                ("procurement_officers", "مسؤول مشتريات 3"),
                # warehouse_officers
                ("warehouse_officers", "عاطف حسن عثمان"),
                ("warehouse_officers", "مسؤول مستودع 1"),
                ("warehouse_officers", "مسؤول مستودع 2"),
                ("warehouse_officers", "أمين مستودع"),
                # site_receivers
                ("site_receivers", "مستلم موقع 1"),
                ("site_receivers", "مستلم موقع 2"),
                ("site_receivers", "مهندس موقع"),
                ("site_receivers", "مندوب الموقع"),
                ("site_receivers", "مشرف الموقع"),
                # employees
                ("employees", "585135 - محمد سعداوي عبدالرازق"),
                ("employees", "585185 - حسام عبد العزيز"),
                ("employees", "585008 - ياسر محمد السيد"),
            ]
            db.add_all([models.LookupItem(category=cat, value=val) for cat, val in lookups])
            db.commit()

        # Sample request items from Excel (request 10644)
        if db.query(models.RequestItem).count() == 0:
            req_date = datetime(2026, 6, 18)
            items_data = [
                (1, "10644-01", "جالون ورنيش كبسي 3100", "جالون", 2, datetime(2026,6,18), "حرج للغاية", "طبقا لمتطلبات الموقع",
                 2, 0, "لا", None, None, 0, "لا يوجد بديل", 0, 0, 2, True, True, "جاهز للصرف", "اصرف للموقع",
                 None, None, "تم التوريد", True),
                (2, "10644-02", "كرتونه مزيل دهانات", "كرتونة", 1, datetime(2026,6,19), "حرج للغاية", "طبقا لمتطلبات الموقع",
                 0.5, 0.5, "لا", None, None, 0, "لا يوجد بديل", 0.5, 0.5, 0.5, True, None, "صرف جزئي + مطلوب شراء", "ارسل للمشتريات",
                 "مسؤول مشتريات 1", "مورد 3", "تم التوريد", True),
                (3, "10644-03", "كرتونه شكرتون", "كرتونة", 2, datetime(2026,6,20), "حرج للغاية", "طبقا لمتطلبات الموقع",
                 0, 2, "لا", None, None, 0, "لا يوجد بديل", 2, 0, 0, False, None, "غير متوفر - مطلوب شراء", "ارسل للمشتريات",
                 "مسؤول مشتريات 1", "مورد 1", "تم التوريد", True),
                (4, "10644-04", "برميل تنر حار", "برميل", 3, datetime(2026,6,22), "حرج للغاية", "طبقا لمتطلبات الموقع",
                 1, 2, "نعم", "بديل معتمد A", "بديل مطابق للمواصفة", 10, "مقبول", 0, 3, 3, True, True, "جاهز للصرف ببديل معتمد", "اصرف للموقع",
                 None, None, None, False),
                (5, "10644-05", "مسامير تثبيت", "علبة", 12, datetime(2026,6,23), "حرج للغاية", "مجلفن حسب متطلبات الموقع",
                 3, 9, "نعم", "بديل جزئي B", "بديل يغطي جزء من الاحتياج", 4, "مقبول", 5, 5, 7, True, None, "صرف جزئي + مطلوب شراء", "ارسل للمشتريات",
                 "مسؤول مشتريات 1", "مورد 3", "تم التوريد", True),
                (6, "10644-06", "رول شريط تحذيري", "رول", 6, datetime(2026,6,25), "عاجل", "لأعمال السلامة بالموقع",
                 0, 6, "نعم", "بديل مرفوض C", "غير مطابق للموقع", 6, "مرفوض", 6, 0, 0, False, None, "بديل مرفوض - مطلوب شراء", "ارسل للمشتريات",
                 "مسؤول مشتريات 1", "مورد 1", "تم التوريد", True),
                (7, "10644-07", "دريل كهربائي", "قطعة", 1, datetime(2026,6,26), "عاجل", "معدات تشغيل مؤقتة",
                 0, 1, "نعم", "بديل بانتظار الاعتماد", "مطلوب اعتماد فني", 1, "بانتظار الاعتماد", 0, 0, 0, False, None, "بانتظار اعتماد البديل", "أرسل البديل لاعتماد",
                 None, None, None, False),
                (8, "10644-08", "كابل كهرباء 4 مم", "متر", 100, datetime(2026,6,28), "طبيعي", "تمديد مؤقت",
                 130, 0, "لا", None, None, 0, "لا يوجد بديل", 0, 100, 100, True, True, "تنبيه: المتوفر أكبر من المطلوب", "راجع المدخلات",
                 None, None, None, False),
                (9, "10644-09", "خرطوم مياه 1 بوصة", "متر", 50, datetime(2026,6,17), "حرج للغاية", "أعمال تشغيل",
                 None, None, None, None, None, None, None, None, None, None, None, None, "بانتظار فحص المستودع", "أدخل المتوفر بالمستودع",
                 None, None, None, False),
                (10, "10644-10", "طقم مفاتيح", "طقم", 2, datetime(2026,6,21), "حرج للغاية", "أدوات صيانة",
                 1, 1, "لا", None, None, 0, "لا يوجد بديل", 1, 1, 1, False, None, "متوفر جزئياً - جهز المتاح واطلب الباقي", "ارسل للمشتريات",
                 "مسؤول مشتريات 1", "مورد 2", "تم التوريد", True),
            ]

            for (line_no, line_id, item_desc, unit, required_qty, need_date, priority, spec_notes,
                 available_qty, shortage_before_alt, alt_avail, alt_name, alt_desc, alt_qty, alt_approval,
                 purchase_qty, dispatchable, covered_by_alt, stock_prep, ready, w_status, next_action,
                 proc_officer, supplier, proc_status, arrived) in items_data:

                it = models.RequestItem(
                    request_no=10644,
                    line_no=line_no,
                    line_id=line_id,
                    request_date=req_date,
                    project="تحسين بيشه",
                    site="موقع بيشه",
                    cost_code="دهانات وتشطيبات",
                    request_type="خامات",
                    need_date=need_date,
                    priority=priority,
                    item_desc=item_desc,
                    unit=unit,
                    required_qty=required_qty,
                    spec_notes=spec_notes,
                    requester_name="585135 - محمد سعداوي عبدالرازق",
                    available_qty=available_qty,
                    shortage_before_alt=shortage_before_alt,
                    alternative_available=alt_avail,
                    alt_name=alt_name,
                    alt_desc=alt_desc,
                    alt_qty=alt_qty,
                    alt_approval=alt_approval,
                    purchase_qty=purchase_qty,
                    dispatchable_now=dispatchable,
                    covered_by_alt=covered_by_alt,
                    stock_prepared=stock_prep or False,
                    ready_to_dispatch=str(ready) if ready is not None else None,
                    warehouse_status=w_status,
                    next_warehouse_action=next_action,
                    warehouse_issuer="عاطف حسن عثمان",
                    site_receiver_name="مستلم موقع 1",
                    procurement_officer=proc_officer,
                    supplier=supplier,
                    procurement_status=proc_status,
                    arrived_to_warehouse=arrived,
                    dispatch_date=datetime(2026,6,20),
                    last_warehouse_action_date=datetime(2026,6,20),
                    project_status="متأخر" if need_date and need_date.date() < date.today() else "مفتوح",
                )
                db.add(it)

            db.commit()
    finally:
        db.close()


@app.on_event("startup")
async def startup():
    os.makedirs("output", exist_ok=True)
    os.makedirs("uploads", exist_ok=True)
    os.makedirs("logs", exist_ok=True)
    seed_data()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)
