from enum import StrEnum


class DocumentKind(StrEnum):
    INVOICE = "invoice"
    CREDIT_NOTE = "credit_note"
    OTHER = "other"


class DocumentStatus(StrEnum):
    QUEUED = "queued"
    PROCESSING = "processing"
    VALID = "valid"
    NEEDS_REVIEW = "needs_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    FAILED = "failed"


class DocumentOrigin(StrEnum):
    UPLOAD = "upload"
    EMAIL = "email"
    SAMPLE = "sample"


COUNTED_ORIGINS = (DocumentOrigin.UPLOAD, DocumentOrigin.EMAIL)
