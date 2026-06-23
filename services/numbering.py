from sqlalchemy.orm import Session
import models


def next_doc_no(db: Session, doc_type: str, request_no: int) -> str:
    existing = db.query(models.DocumentRegister).filter(
        models.DocumentRegister.doc_type == doc_type,
        models.DocumentRegister.request_no == request_no
    ).count()
    seq = existing + 1
    return f"{doc_type}-{request_no}-{seq:03d}"
