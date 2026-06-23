from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, Text, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime
from database import Base


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, nullable=False)
    full_name = Column(String(100))
    role = Column(String(20), default="viewer")  # admin/warehouse/procurement/project/site/viewer
    password_hash = Column(String(200))
    active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class RequestItem(Base):
    __tablename__ = "request_items"
    id = Column(Integer, primary_key=True, index=True)

    # Project fields
    request_no = Column(Integer, index=True)
    line_no = Column(Integer)
    line_id = Column(String(30), unique=True, index=True)
    request_date = Column(DateTime)
    project = Column(String(100))
    site = Column(String(100))
    cost_code = Column(String(100))
    request_type = Column(String(50))
    need_date = Column(DateTime)
    priority = Column(String(30))
    item_desc = Column(String(200))
    unit = Column(String(30))
    required_qty = Column(Float, default=0)
    spec_notes = Column(Text)
    site_receipt = Column(Boolean, default=False)
    project_status = Column(String(30), default="مفتوح")
    requester_name = Column(String(100))

    # Warehouse fields
    available_qty = Column(Float)
    shortage_before_alt = Column(Float)
    alternative_available = Column(String(10))
    alt_name = Column(String(100))
    alt_desc = Column(Text)
    alt_qty = Column(Float)
    alt_approval = Column(String(30))
    covered_by_alt = Column(Float, default=0)
    purchase_qty = Column(Float)
    dispatchable_now = Column(Float)
    stock_prepared = Column(Boolean, default=False)
    ready_to_dispatch = Column(String(10))
    warehouse_status = Column(String(80), default="بانتظار فحص المستودع")
    next_warehouse_action = Column(Text)
    dispatch_date = Column(DateTime)
    warehouse_issuer = Column(String(100))
    site_receiver_name = Column(String(100))
    voucher_ref = Column(String(50))
    warehouse_notes = Column(Text)
    last_warehouse_action_date = Column(DateTime)

    # Procurement fields
    procurement_officer = Column(String(100))
    supplier = Column(String(100))
    quote_status = Column(String(50))
    expected_delivery = Column(DateTime)
    po_no = Column(String(50))
    invoice_no = Column(String(50))
    procurement_status = Column(String(50))
    arrived_to_warehouse = Column(Boolean, default=False)
    procurement_notes = Column(Text)

    # Final
    final_status = Column(String(80))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class GRNRecord(Base):
    __tablename__ = "grn_records"
    id = Column(Integer, primary_key=True, index=True)
    grn_no = Column(String(50), index=True)
    request_no = Column(Integer, index=True)
    line_id = Column(String(30))
    project = Column(String(100))
    site = Column(String(100))
    item_desc = Column(String(200))
    unit = Column(String(30))
    purchase_qty = Column(Float, default=0)
    po_no = Column(String(50))
    supplier = Column(String(100))
    invoice_no = Column(String(50))
    receipt_date = Column(DateTime)
    received_qty = Column(Float, default=0)
    accepted_qty = Column(Float, default=0)
    rejected_qty = Column(Float, default=0)
    receipt_confirmed = Column(Boolean, default=False)
    notes = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    created_by = Column(String(100))


class MIVRecord(Base):
    __tablename__ = "miv_records"
    id = Column(Integer, primary_key=True, index=True)
    voucher_no = Column(String(50), index=True)
    request_no = Column(Integer, index=True)
    line_id = Column(String(30))
    project = Column(String(100))
    site = Column(String(100))
    item_desc = Column(String(200))
    unit = Column(String(30))
    required_qty = Column(Float, default=0)
    qty_source = Column(String(50))
    grn_no = Column(String(50))
    issue_date = Column(DateTime)
    warehouse_officer = Column(String(100))
    site_receiver = Column(String(100))
    driver_name = Column(String(100))
    vehicle_no = Column(String(50))
    issued_qty = Column(Float, default=0)
    dispatch_confirmed = Column(Boolean, default=False)
    notes = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    created_by = Column(String(100))


class SRCRecord(Base):
    __tablename__ = "src_records"
    id = Column(Integer, primary_key=True, index=True)
    src_no = Column(String(50), index=True)
    request_no = Column(Integer, index=True)
    line_id = Column(String(30))
    project = Column(String(100))
    site = Column(String(100))
    item_desc = Column(String(200))
    unit = Column(String(30))
    voucher_no = Column(String(50))
    confirmation_date = Column(DateTime)
    site_manager = Column(String(100))
    issued_qty = Column(Float, default=0)
    site_received_qty = Column(Float, default=0)
    material_status = Column(String(50))
    site_confirmed = Column(Boolean, default=False)
    notes = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    created_by = Column(String(100))


class DocumentRegister(Base):
    __tablename__ = "document_register"
    id = Column(Integer, primary_key=True, index=True)
    doc_no = Column(String(50), unique=True)
    doc_type = Column(String(10))  # PSL/IPR/GRN/MIV/SRC
    request_no = Column(Integer, index=True)
    linked_doc_no = Column(String(50))
    issue_date = Column(DateTime, default=datetime.utcnow)
    issue_status = Column(String(20), default="Preview")  # Preview/Final/Draft/Blocked
    issued_by = Column(String(100))
    word_filename = Column(String(200))
    pdf_filename = Column(String(200))
    revision_no = Column(Integer, default=0)
    cancelled = Column(Boolean, default=False)
    notes = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)


class LookupItem(Base):
    __tablename__ = "lookup_items"
    id = Column(Integer, primary_key=True, index=True)
    category = Column(String(50), index=True)
    value = Column(String(200))
    sort_order = Column(Integer, default=0)


class Attachment(Base):
    __tablename__ = "attachments"
    id = Column(Integer, primary_key=True, index=True)
    request_no = Column(Integer, index=True, nullable=True)
    line_id = Column(String(30), nullable=True)
    filename = Column(String(255))
    original_name = Column(String(255))
    file_size = Column(Integer, default=0)
    mime_type = Column(String(100))
    uploaded_by = Column(String(100))
    created_at = Column(DateTime, default=datetime.utcnow)
