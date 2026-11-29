from typing import Any

from invoice_agent.extraction.fields import FieldReader
from invoice_agent.extraction.parsing import parse_currency, parse_date, parse_decimal, parse_discount, parse_text
from invoice_agent.extraction.schema import ExtractedInvoice, ExtractedLineItem, ExtractedParty
from invoice_agent.invoices.issues import Issue
from invoice_agent.invoices.models import Invoice


def normalise(extracted: ExtractedInvoice) -> Invoice | list[Issue]:
    fields = FieldReader()
    if not extracted.line_items:
        fields.issues.append(Issue.error("missing_field", "line_items", "no line items were found on the document"))

    candidate = {
        "invoice_number": fields.required("invoice_number", extracted.invoice_number, parse_text),
        "issue_date": fields.required("issue_date", extracted.issue_date, parse_date),
        "due_date": fields.optional("due_date", extracted.due_date, parse_date),
        "currency": fields.required("currency", extracted.currency, parse_currency),
        "purchase_order": fields.optional("purchase_order", extracted.purchase_order, parse_text),
        "supplier": _party(fields, "supplier", extracted.supplier),
        "customer": _party(fields, "customer", extracted.customer),
        "line_items": tuple(_line_item(fields, index, line) for index, line in enumerate(extracted.line_items)),
        "subtotal": fields.required("subtotal", extracted.subtotal, parse_decimal),
        "discount": fields.optional("discount", extracted.discount, parse_discount),
        "tax_rate": fields.optional("tax_rate", extracted.tax_rate, parse_decimal),
        "tax_total": fields.required("tax_total", extracted.tax_total, parse_decimal),
        "total": fields.required("total", extracted.total, parse_decimal),
    }
    if fields.issues:
        return fields.issues
    return Invoice.model_validate(candidate)


def _party(fields: FieldReader, path: str, party: ExtractedParty | None) -> dict[str, Any]:
    party = party or ExtractedParty()
    return {
        "name": fields.required(f"{path}.name", party.name, parse_text),
        "address": fields.optional(f"{path}.address", party.address, parse_text),
        "tax_id": fields.optional(f"{path}.tax_id", party.tax_id, parse_text),
        "email": fields.optional(f"{path}.email", party.email, parse_text),
    }


def _line_item(fields: FieldReader, index: int, line: ExtractedLineItem) -> dict[str, Any]:
    path = f"line_items[{index}]"
    return {
        "description": fields.required(f"{path}.description", line.description, parse_text),
        "quantity": fields.required(f"{path}.quantity", line.quantity, parse_decimal),
        "unit_price": fields.required(f"{path}.unit_price", line.unit_price, parse_decimal),
        "amount": fields.required(f"{path}.amount", line.amount, parse_decimal),
        "tax_rate": fields.optional(f"{path}.tax_rate", line.tax_rate, parse_decimal),
    }
