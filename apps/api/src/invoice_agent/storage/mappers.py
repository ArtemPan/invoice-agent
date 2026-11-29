from invoice_agent.accounts.users import User
from invoice_agent.invoices.issues import Issue
from invoice_agent.invoices.models import Currency, Invoice, LineItem, Party
from invoice_agent.invoices.records import DocumentRecord, DocumentSummary, InvoiceHeadline, InvoiceSummary
from invoice_agent.storage.tables import DocumentRow, InvoiceRow, IssueRow, LineItemRow, UserRow


def user_from_row(row: UserRow) -> User:
    return User(id=row.id, kind=row.kind, email=row.email, created_at=row.created_at, expires_at=row.expires_at)


def invoice_to_row(invoice: Invoice) -> InvoiceRow:
    return InvoiceRow(
        invoice_number=invoice.invoice_number,
        issue_date=invoice.issue_date,
        due_date=invoice.due_date,
        currency=invoice.currency.value,
        purchase_order=invoice.purchase_order,
        supplier_name=invoice.supplier.name,
        supplier_address=invoice.supplier.address,
        supplier_tax_id=invoice.supplier.tax_id,
        supplier_email=invoice.supplier.email,
        customer_name=invoice.customer.name,
        customer_address=invoice.customer.address,
        customer_tax_id=invoice.customer.tax_id,
        customer_email=invoice.customer.email,
        subtotal=invoice.subtotal,
        discount=invoice.discount,
        tax_rate=invoice.tax_rate,
        tax_total=invoice.tax_total,
        total=invoice.total,
        line_items=[line_item_to_row(line, position) for position, line in enumerate(invoice.line_items)],
    )


def line_item_to_row(line: LineItem, position: int) -> LineItemRow:
    return LineItemRow(
        position=position,
        description=line.description,
        quantity=line.quantity,
        unit_price=line.unit_price,
        amount=line.amount,
        tax_rate=line.tax_rate,
    )


def issue_to_row(issue: Issue, position: int) -> IssueRow:
    return IssueRow(
        position=position, code=issue.code, severity=issue.severity, field=issue.field, message=issue.message
    )


def invoice_from_row(row: InvoiceRow) -> Invoice:
    return Invoice(
        invoice_number=row.invoice_number,
        issue_date=row.issue_date,
        due_date=row.due_date,
        currency=Currency(row.currency),
        purchase_order=row.purchase_order,
        supplier=Party(
            name=row.supplier_name,
            address=row.supplier_address,
            tax_id=row.supplier_tax_id,
            email=row.supplier_email,
        ),
        customer=Party(
            name=row.customer_name,
            address=row.customer_address,
            tax_id=row.customer_tax_id,
            email=row.customer_email,
        ),
        line_items=tuple(
            LineItem(
                description=line.description,
                quantity=line.quantity,
                unit_price=line.unit_price,
                amount=line.amount,
                tax_rate=line.tax_rate,
            )
            for line in row.line_items
        ),
        subtotal=row.subtotal,
        discount=row.discount,
        tax_rate=row.tax_rate,
        tax_total=row.tax_total,
        total=row.total,
    )


def issue_from_row(row: IssueRow) -> Issue:
    return Issue(code=row.code, severity=row.severity, field=row.field, message=row.message)


def document_from_row(row: DocumentRow) -> DocumentRecord:
    return DocumentRecord(
        id=row.id,
        owner_id=row.owner_id,
        filename=row.filename,
        sha256=row.sha256,
        size_bytes=row.size_bytes,
        storage_key=row.storage_key,
        status=row.status,
        origin=row.origin,
        attempts=row.attempts,
        created_at=row.created_at,
        processed_at=row.processed_at,
        corrected_at=row.corrected_at,
        approved_at=row.approved_at,
        error=row.error,
        model_version=row.model_version,
        input_tokens=row.input_tokens,
        output_tokens=row.output_tokens,
        raw_output=row.raw_output,
        issues=tuple(issue_from_row(issue) for issue in row.issues),
        invoice=invoice_from_row(row.invoice) if row.invoice is not None else None,
    )


def summary_from_rows(document: DocumentRow, invoice: InvoiceRow) -> InvoiceSummary:
    return InvoiceSummary(
        document_id=document.id,
        status=document.status,
        invoice_number=invoice.invoice_number,
        supplier_name=invoice.supplier_name,
        issue_date=invoice.issue_date,
        currency=Currency(invoice.currency),
        total=invoice.total,
        created_at=document.created_at,
    )


def summary_from_document(row: DocumentRow, invoice: InvoiceRow | None, issue_count: int) -> DocumentSummary:
    headline = (
        InvoiceHeadline(
            invoice_number=invoice.invoice_number,
            supplier_name=invoice.supplier_name,
            currency=Currency(invoice.currency),
            total=invoice.total,
        )
        if invoice is not None
        else None
    )
    return DocumentSummary(
        id=row.id,
        filename=row.filename,
        status=row.status,
        origin=row.origin,
        created_at=row.created_at,
        processed_at=row.processed_at,
        issue_count=issue_count,
        invoice=headline,
    )
