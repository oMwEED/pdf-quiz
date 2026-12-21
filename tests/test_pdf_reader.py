import pytest
import pymupdf
from src.pdf_reader import read_pages
from src.content_selector import chunks, select_chunk


def pdf_bytes(*pages):
    with pymupdf.open() as pdf:
        for text in pages:
            pdf.new_page().insert_text((50, 60), text)
        return pdf.tobytes()


def test_page_range_and_long_text():
    pages = read_pages(pdf_bytes("First lesson content", "", "Third lesson content"))
    parts = chunks(pages, 2, 3, 5)
    assert all(p.page == 3 and len(p.text) <= 5 for p in parts)
    assert select_chunk(parts, 4, 5) == parts[-1]
    with pytest.raises(ValueError):
        chunks(pages, 2, 2)
    with pytest.raises(ValueError):
        chunks(pages, 3, 2)


@pytest.mark.parametrize("data", [b"", b"broken", pdf_bytes("")])
def test_unreadable(data):
    with pytest.raises(ValueError):
        read_pages(data)
