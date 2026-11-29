import uuid


class DocumentError(Exception):
    pass


class NotAPdf(DocumentError):
    def __init__(self, filename: str) -> None:
        super().__init__(f"{filename} is not a PDF file")


class FileTooLarge(DocumentError):
    def __init__(self, size_bytes: int, limit_bytes: int) -> None:
        super().__init__(f"the file is {size_bytes} bytes, the limit is {limit_bytes} bytes")


class DocumentNotFound(DocumentError):
    def __init__(self, document_id: uuid.UUID) -> None:
        super().__init__(f"document {document_id} does not exist")


class UploadLimitReached(DocumentError):
    pass


class DemoLimitReached(DocumentError):
    def __init__(self) -> None:
        super().__init__("the demo has processed its share of documents for today, please come back tomorrow")


class DocumentNotEditable(DocumentError):
    def __init__(self, document_id: uuid.UUID) -> None:
        super().__init__(f"document {document_id} has no extracted invoice to change yet")


class DocumentNotApprovable(DocumentError):
    def __init__(self, document_id: uuid.UUID) -> None:
        super().__init__(f"document {document_id} still has problems to fix before it can be approved")
