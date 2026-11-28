from enum import StrEnum
from typing import Self

from pydantic import BaseModel, ConfigDict


class Severity(StrEnum):
    ERROR = "error"
    WARNING = "warning"


class Issue(BaseModel):
    model_config = ConfigDict(frozen=True)

    code: str
    severity: Severity
    field: str
    message: str

    @classmethod
    def error(cls, code: str, field: str, message: str) -> Self:
        return cls(code=code, severity=Severity.ERROR, field=field, message=message)

    @classmethod
    def warning(cls, code: str, field: str, message: str) -> Self:
        return cls(code=code, severity=Severity.WARNING, field=field, message=message)
