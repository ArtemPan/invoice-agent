from collections.abc import Callable

from invoice_agent.extraction.parsing import ParseError
from invoice_agent.invoices.issues import Issue


class FieldReader:
    def __init__(self) -> None:
        self.issues: list[Issue] = []

    def required[T](self, field: str, raw: str | None, parse: Callable[[str], T]) -> T | None:
        if raw is None or not raw.strip():
            self.issues.append(Issue.error("missing_field", field, f"{field} was not found on the document"))
            return None
        return self.optional(field, raw, parse)

    def optional[T](self, field: str, raw: str | None, parse: Callable[[str], T]) -> T | None:
        if raw is None or not raw.strip():
            return None
        try:
            return parse(raw)
        except ParseError as error:
            self.issues.append(Issue.error("unreadable_field", field, str(error)))
            return None
