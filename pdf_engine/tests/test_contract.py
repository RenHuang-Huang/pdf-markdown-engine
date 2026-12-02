"""Values crossing the HTTP boundary must retain page order and reject bad input."""
import fitz
import pytest

from pdf_engine.server import EngineInputError, run_operation


def _sample():
    with fitz.open() as doc:
        for text in ("one", "two", "three"):
            doc.new_page().insert_text((72, 72), text)
        return doc.tobytes()


def test_subset_keeps_requested_order():
    data = run_operation("subset", _sample(), {"indices": [2, 0]})
    with fitz.open(stream=data, filetype="pdf") as doc:
        assert [page.get_text().strip() for page in doc] == ["three", "one"]


def test_subset_rejects_out_of_range_page():
    with pytest.raises(EngineInputError, match="Invalid subset pages"):
        run_operation("subset", _sample(), {"indices": [3]})


def test_markdown_requires_batches_of_at_most_ten_pages():
    with fitz.open() as doc:
        for number in range(11):
            doc.new_page().insert_text((72, 72), f"page {number + 1}")
        data = doc.tobytes()
    with pytest.raises(EngineInputError, match="1–10 pages"):
        run_operation("markdown", data, {"start": 1, "end": 11})
    first = run_operation("markdown", data, {"start": 1, "end": 10})["pages"]
    last = run_operation("markdown", data, {"start": 11, "end": 11})["pages"]
    assert [p["metadata"]["page_number"] for p in first + last] == list(range(1, 12))


def test_markdown_last_batch_of_200_page_document():
    with fitz.open() as doc:
        for number in range(200):
            doc.new_page().insert_text((72, 72), f"page {number + 1}")
        data = doc.tobytes()
    result = run_operation("markdown", data, {"start": 191, "end": 200})["pages"]
    assert [p["metadata"]["page_number"] for p in result] == list(range(191, 201))
