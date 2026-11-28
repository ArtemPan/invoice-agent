import io
import random
from collections.abc import Generator
from contextlib import contextmanager
from decimal import Decimal
from typing import Any, Protocol

from jinja2 import Environment, PackageLoader, StrictUndefined, select_autoescape
from PIL import Image, ImageChops, ImageFilter
from playwright.sync_api import Browser, sync_playwright
from pypdf import PdfReader, PdfWriter

from invoice_agent.invoices.models import Invoice
from invoice_factory.formatting import STYLES, rate

FIXED_TIMESTAMP = "D:20261128000000Z"
SCAN_WIDTH_PX = 1000

templates = Environment(
    loader=PackageLoader("invoice_factory", "templates"),
    autoescape=select_autoescape(["j2"]),
    undefined=StrictUndefined,
    keep_trailing_newline=True,
)


def render_html(
    template: str,
    invoice: Invoice,
    *,
    style: str,
    tax_rate: Decimal,
    line_rates: bool,
    **extra: Any,
) -> str:
    formats = STYLES[style]

    def money(value: Decimal) -> str:
        return formats.money(value, invoice.currency)

    return templates.get_template(f"{template}.html.j2").render(
        inv=invoice,
        money=money,
        date=formats.date,
        qty=formats.quantity,
        rate=rate,
        tax_rate=tax_rate,
        tax_label="Sales tax" if style == "us_bill_to" else "VAT",
        line_rates=line_rates,
        **extra,
    )


class DocumentPrinter(Protocol):
    def pdf(self, html: str) -> bytes: ...

    def scan(self, html: str, rng: random.Random) -> bytes: ...


class Printer:
    def __init__(self, browser: Browser) -> None:
        self._browser = browser

    def pdf(self, html: str) -> bytes:
        page = self._browser.new_page()
        try:
            page.set_content(html)
            return without_timestamps(page.pdf(format="A4", print_background=True))
        finally:
            page.close()

    def scan(self, html: str, rng: random.Random) -> bytes:
        page = self._browser.new_page(viewport={"width": SCAN_WIDTH_PX, "height": 1400})
        try:
            page.set_content(html)
            screenshot = page.screenshot(full_page=True)
        finally:
            page.close()
        return scanned_pdf(Image.open(io.BytesIO(screenshot)), rng)


@contextmanager
def open_printer() -> Generator[Printer]:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            yield Printer(browser)
        finally:
            browser.close()


def without_timestamps(pdf: bytes) -> bytes:
    writer = PdfWriter(clone_from=PdfReader(io.BytesIO(pdf)))
    writer.metadata = {"/Producer": "invoice-factory", "/CreationDate": FIXED_TIMESTAMP, "/ModDate": FIXED_TIMESTAMP}
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


def scanned_pdf(image: Image.Image, rng: random.Random) -> bytes:
    grey = image.convert("L")
    tilted = grey.rotate(rng.uniform(-1.4, 1.4), resample=Image.Resampling.BICUBIC, expand=True, fillcolor=255)
    noise = Image.frombytes("L", tilted.size, rng.randbytes(tilted.width * tilted.height))
    specks = noise.point([140] * 6 + [255] * 250)
    softened = ImageChops.darker(tilted, specks).filter(ImageFilter.GaussianBlur(0.7))
    output = io.BytesIO()
    softened.save(output, format="PDF", resolution=110)
    return without_timestamps(output.getvalue())
