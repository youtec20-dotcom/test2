import os
import copy
from datetime import datetime
from docx import Document
from docx.shared import Pt
from sqlalchemy.orm import Session
import models
from services.numbering import next_doc_no

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE_DIR = os.path.join(BASE_DIR, "doc_templates")
OUTPUT_DIR = os.path.join(BASE_DIR, "output")


def _fmt_date(val) -> str:
    if val is None:
        return ""
    if isinstance(val, datetime):
        return val.strftime("%Y-%m-%d")
    return str(val)


def _fmt_num(val) -> str:
    if val is None:
        return ""
    if isinstance(val, float):
        if val == int(val):
            return str(int(val))
        return str(val)
    return str(val)


def _replace_text_in_paragraph(paragraph, replacements: dict):
    """Replace placeholders in a paragraph, preserving runs."""
    full_text = "".join(r.text for r in paragraph.runs)
    for key, val in replacements.items():
        full_text = full_text.replace(key, val)
    if paragraph.runs:
        paragraph.runs[0].text = full_text
        for run in paragraph.runs[1:]:
            run.text = ""


def _replace_in_cell(cell, replacements: dict):
    for paragraph in cell.paragraphs:
        full_text = "".join(r.text for r in paragraph.runs)
        changed = False
        for key, val in replacements.items():
            if key in full_text:
                full_text = full_text.replace(key, val)
                changed = True
        if changed and paragraph.runs:
            paragraph.runs[0].text = full_text
            for run in paragraph.runs[1:]:
                run.text = ""


def _replace_in_doc(doc: Document, replacements: dict):
    for para in doc.paragraphs:
        _replace_text_in_paragraph(para, replacements)
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                _replace_in_cell(cell, replacements)


def _copy_row(table, source_row_idx: int):
    """Duplicate a table row and append it."""
    from docx.oxml.ns import qn
    import copy as _copy
    source_row = table.rows[source_row_idx]
    new_tr = _copy.deepcopy(source_row._tr)
    table._tbl.append(new_tr)
    return table.rows[-1]


def _fill_line_items_in_table(table, template_row_idx: int, items: list[dict], col_keys: list[str]):
    """Duplicate template row for each item and fill data."""
    from docx.oxml.ns import qn
    import copy as _copy

    template_row = table.rows[template_row_idx]

    # Duplicate rows for each item
    new_rows = []
    for item in items:
        new_tr = _copy.deepcopy(template_row._tr)
        table._tbl.append(new_tr)
        new_rows.append(table.rows[-1])

    # Remove template row
    tbl = table._tbl
    tbl.remove(template_row._tr)

    # Fill data into new rows
    for row, item in zip(new_rows, items):
        for cell_idx, key in enumerate(col_keys):
            if cell_idx < len(row.cells):
                val = str(item.get(key, ""))
                cell = row.cells[cell_idx]
                for para in cell.paragraphs:
                    if para.runs:
                        para.runs[0].text = val
                        for r in para.runs[1:]:
                            r.text = ""
                    else:
                        para.add_run(val)


def _find_template_row(table):
    """Find the row containing {{LineNo}} placeholder."""
    for i, row in enumerate(table.rows):
        for cell in row.cells:
            if "{{LineNo}}" in cell.text:
                return i
    return None


def generate_psl(db: Session, request_no: int, issued_by: str = "النظام") -> dict:
    items = db.query(models.RequestItem).filter(
        models.RequestItem.request_no == request_no
    ).order_by(models.RequestItem.line_no).all()

    if not items:
        return {"error": "لا توجد بنود لهذا الطلب"}

    first = items[0]
    doc_no = next_doc_no(db, "PSL", request_no)
    review_date = _fmt_date(datetime.now())

    header_replacements = {
        "{{RequestNo}}": str(request_no),
        "{{ProjectName}}": first.project or "",
        "{{SiteName}}": first.site or "",
        "{{RequestDate}}": _fmt_date(first.request_date),
        "{{NeedDate}}": _fmt_date(first.need_date),
        "{{RequesterName}}": first.requester_name or "",
        "{{WarehouseReviewDate}}": review_date,
        "{{WarehouseOfficer}}": first.warehouse_issuer or "عاطف حسن عثمان",
        "{{ExportedLineCount}}": str(len(items)),
    }

    doc = Document(os.path.join(TEMPLATE_DIR, "PSL_Template.docx"))
    _replace_in_doc(doc, header_replacements)

    col_keys = ["line_no","line_id","item_desc","spec_notes","unit","required_qty",
                "available_qty","shortage_before_alt","alternative_available",
                "alt_approval","purchase_qty","warehouse_status","warehouse_notes"]

    item_dicts = []
    for it in items:
        item_dicts.append({
            "line_no": str(it.line_no or ""),
            "line_id": it.line_id or "",
            "item_desc": it.item_desc or "",
            "spec_notes": it.spec_notes or "",
            "unit": it.unit or "",
            "required_qty": _fmt_num(it.required_qty),
            "available_qty": _fmt_num(it.available_qty),
            "shortage_before_alt": _fmt_num(it.shortage_before_alt),
            "alternative_available": it.alternative_available or "",
            "alt_approval": it.alt_approval or "",
            "purchase_qty": _fmt_num(it.purchase_qty),
            "warehouse_status": it.warehouse_status or "",
            "warehouse_notes": it.warehouse_notes or "",
        })

    for table in doc.tables:
        trow_idx = _find_template_row(table)
        if trow_idx is not None:
            _fill_line_items_in_table(table, trow_idx, item_dicts, col_keys)
            break

    return _save_and_register(db, doc, doc_no, "PSL", request_no, issued_by)


def generate_ipr(db: Session, request_no: int, issued_by: str = "النظام") -> dict:
    items = db.query(models.RequestItem).filter(
        models.RequestItem.request_no == request_no,
        models.RequestItem.purchase_qty > 0
    ).order_by(models.RequestItem.line_no).all()

    if not items:
        return {"error": "لا توجد بنود تحتاج شراء لهذا الطلب"}

    first = items[0]
    doc_no = next_doc_no(db, "IPR", request_no)

    header_replacements = {
        "{{RequestNo}}": str(request_no),
        "{{ProjectName}}": first.project or "",
        "{{SiteName}}": first.site or "",
        "{{RequestDate}}": _fmt_date(first.request_date),
        "{{NeedDate}}": _fmt_date(first.need_date),
        "{{RequesterName}}": first.requester_name or "",
        "{{WarehouseReviewDate}}": _fmt_date(datetime.now()),
        "{{WarehouseOfficer}}": first.warehouse_issuer or "عاطف حسن عثمان",
        "{{ExportedLineCount}}": str(len(items)),
        "{{PurchaseReason}}": "بنود غير متوفرة بالمستودع",
    }

    doc = Document(os.path.join(TEMPLATE_DIR, "IPR_Template.docx"))
    _replace_in_doc(doc, header_replacements)

    col_keys = ["line_no","line_id","item_desc","unit","purchase_qty","warehouse_notes"]
    item_dicts = []
    for it in items:
        item_dicts.append({
            "line_no": str(it.line_no or ""),
            "line_id": it.line_id or "",
            "item_desc": it.item_desc or "",
            "unit": it.unit or "",
            "purchase_qty": _fmt_num(it.purchase_qty),
            "warehouse_notes": it.warehouse_notes or "",
        })

    for table in doc.tables:
        trow_idx = _find_template_row(table)
        if trow_idx is not None:
            _fill_line_items_in_table(table, trow_idx, item_dicts, col_keys)
            break

    return _save_and_register(db, doc, doc_no, "IPR", request_no, issued_by)


def generate_grn(db: Session, grn_no: str, request_no: int, issued_by: str = "النظام") -> dict:
    records = db.query(models.GRNRecord).filter(
        models.GRNRecord.grn_no == grn_no
    ).all()

    if not records:
        return {"error": "لا توجد سجلات GRN بهذا الرقم"}

    first = records[0]
    req_items = {it.line_id: it for it in db.query(models.RequestItem).filter(
        models.RequestItem.request_no == request_no).all()}

    doc_no = next_doc_no(db, "GRN", request_no)

    header_replacements = {
        "{{RequestNo}}": str(request_no),
        "{{ProjectName}}": first.project or "",
        "{{SiteName}}": first.site or "",
        "{{RequestDate}}": "",
        "{{NeedDate}}": "",
        "{{RequesterName}}": "",
        "{{GRNNo}}": grn_no,
        "{{PONo}}": first.po_no or "",
        "{{ReceivedDate}}": _fmt_date(first.receipt_date),
        "{{InvoiceNo}}": first.invoice_no or "",
        "{{ExportedLineCount}}": str(len(records)),
    }

    if first.line_id in req_items:
        ri = req_items[first.line_id]
        header_replacements["{{RequestDate}}"] = _fmt_date(ri.request_date)
        header_replacements["{{NeedDate}}"] = _fmt_date(ri.need_date)
        header_replacements["{{RequesterName}}"] = ri.requester_name or ""

    doc = Document(os.path.join(TEMPLATE_DIR, "GRN_Template.docx"))
    _replace_in_doc(doc, header_replacements)

    col_keys = ["line_no","line_id","item_desc","unit","purchase_qty",
                "received_qty","accepted_qty","rejected_qty","supplier","notes"]
    item_dicts = []
    for i, rec in enumerate(records, 1):
        item_dicts.append({
            "line_no": str(i),
            "line_id": rec.line_id or "",
            "item_desc": rec.item_desc or "",
            "unit": rec.unit or "",
            "purchase_qty": _fmt_num(rec.purchase_qty),
            "received_qty": _fmt_num(rec.received_qty),
            "accepted_qty": _fmt_num(rec.accepted_qty),
            "rejected_qty": _fmt_num(rec.rejected_qty),
            "supplier": rec.supplier or "",
            "notes": rec.notes or "",
        })

    for table in doc.tables:
        trow_idx = _find_template_row(table)
        if trow_idx is not None:
            _fill_line_items_in_table(table, trow_idx, item_dicts, col_keys)
            break

    return _save_and_register(db, doc, doc_no, "GRN", request_no, issued_by, linked=grn_no)


def generate_miv(db: Session, voucher_no: str, request_no: int, issued_by: str = "النظام") -> dict:
    records = db.query(models.MIVRecord).filter(
        models.MIVRecord.voucher_no == voucher_no
    ).all()

    if not records:
        return {"error": "لا توجد سجلات MIV بهذا الرقم"}

    first = records[0]
    doc_no = next_doc_no(db, "MIV", request_no)

    header_replacements = {
        "{{RequestNo}}": str(request_no),
        "{{ProjectName}}": first.project or "",
        "{{SiteName}}": first.site or "",
        "{{RequestDate}}": "",
        "{{NeedDate}}": "",
        "{{RequesterName}}": "",
        "{{IssueVoucherNo}}": voucher_no,
        "{{IssueDate}}": _fmt_date(first.issue_date),
        "{{WarehouseIssuer}}": first.warehouse_officer or "",
        "{{SiteReceiver}}": first.site_receiver or "",
        "{{ExportedLineCount}}": str(len(records)),
    }

    doc = Document(os.path.join(TEMPLATE_DIR, "MIV_Template.docx"))
    _replace_in_doc(doc, header_replacements)

    col_keys = ["line_no","line_id","item_desc","unit","required_qty",
                "issued_qty","qty_source","grn_no","notes"]
    item_dicts = []
    for i, rec in enumerate(records, 1):
        item_dicts.append({
            "line_no": str(i),
            "line_id": rec.line_id or "",
            "item_desc": rec.item_desc or "",
            "unit": rec.unit or "",
            "required_qty": _fmt_num(rec.required_qty),
            "issued_qty": _fmt_num(rec.issued_qty),
            "qty_source": rec.qty_source or "",
            "grn_no": rec.grn_no or "",
            "notes": rec.notes or "",
        })

    for table in doc.tables:
        trow_idx = _find_template_row(table)
        if trow_idx is not None:
            _fill_line_items_in_table(table, trow_idx, item_dicts, col_keys)
            break

    return _save_and_register(db, doc, doc_no, "MIV", request_no, issued_by, linked=voucher_no)


def generate_src(db: Session, src_no: str, request_no: int, issued_by: str = "النظام") -> dict:
    records = db.query(models.SRCRecord).filter(
        models.SRCRecord.src_no == src_no
    ).all()

    if not records:
        return {"error": "لا توجد سجلات SRC بهذا الرقم"}

    first = records[0]
    doc_no = next_doc_no(db, "SRC", request_no)

    header_replacements = {
        "{{RequestNo}}": str(request_no),
        "{{ProjectName}}": first.project or "",
        "{{SiteName}}": first.site or "",
        "{{RequestDate}}": "",
        "{{NeedDate}}": "",
        "{{RequesterName}}": "",
        "{{SiteConfirmationNo}}": src_no,
        "{{IssueVoucherNo}}": first.voucher_no or "",
        "{{SiteReceiptDate}}": _fmt_date(first.confirmation_date),
        "{{SiteFinalReceiver}}": first.site_manager or "",
        "{{ExportedLineCount}}": str(len(records)),
    }

    doc = Document(os.path.join(TEMPLATE_DIR, "SRC_Template.docx"))
    _replace_in_doc(doc, header_replacements)

    col_keys = ["line_no","line_id","item_desc","unit","issued_qty",
                "site_received_qty","material_status","notes"]
    item_dicts = []
    for i, rec in enumerate(records, 1):
        item_dicts.append({
            "line_no": str(i),
            "line_id": rec.line_id or "",
            "item_desc": rec.item_desc or "",
            "unit": rec.unit or "",
            "issued_qty": _fmt_num(rec.issued_qty),
            "site_received_qty": _fmt_num(rec.site_received_qty),
            "material_status": rec.material_status or "",
            "notes": rec.notes or "",
        })

    for table in doc.tables:
        trow_idx = _find_template_row(table)
        if trow_idx is not None:
            _fill_line_items_in_table(table, trow_idx, item_dicts, col_keys)
            break

    return _save_and_register(db, doc, doc_no, "SRC", request_no, issued_by, linked=first.voucher_no)


def _save_and_register(db: Session, doc: Document, doc_no: str, doc_type: str,
                        request_no: int, issued_by: str, linked: str = None) -> dict:
    out_dir = os.path.join(OUTPUT_DIR, str(request_no))
    os.makedirs(out_dir, exist_ok=True)

    word_filename = f"{doc_no}.docx"
    word_path = os.path.join(out_dir, word_filename)
    doc.save(word_path)

    # Register in DB
    reg = models.DocumentRegister(
        doc_no=doc_no,
        doc_type=doc_type,
        request_no=request_no,
        linked_doc_no=linked,
        issue_date=datetime.utcnow(),
        issue_status="Final",
        issued_by=issued_by,
        word_filename=word_filename,
        pdf_filename=None,
        revision_no=0,
    )
    db.add(reg)
    db.commit()
    db.refresh(reg)

    return {
        "doc_no": doc_no,
        "word_filename": word_filename,
        "word_path": word_path,
        "doc_id": reg.id,
    }
