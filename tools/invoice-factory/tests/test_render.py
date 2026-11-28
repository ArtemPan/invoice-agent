import io

from PIL import Image
from pypdf import PdfReader

from invoice_factory.render import FIXED_TIMESTAMP, without_timestamps


def image_pdf() -> bytes:
    output = io.BytesIO()
    Image.new("L", (40, 40), 255).save(output, format="PDF")
    return output.getvalue()


def test_pins_pdf_metadata_so_output_is_reproducible() -> None:
    first, second = without_timestamps(image_pdf()), without_timestamps(image_pdf())

    metadata = PdfReader(io.BytesIO(first)).metadata

    assert first == second
    assert metadata is not None
    assert metadata["/CreationDate"] == FIXED_TIMESTAMP
