"""Standalone AGPL PDF process. No application imports or storage mounts."""
from __future__ import annotations

import io
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import BoundedSemaphore

import fitz
import pymupdf4llm

try:
    from pdf_engine.table_markdown import structured_table_page
except ModuleNotFoundError:  # Docker copies both modules into /app.
    from table_markdown import structured_table_page

MAX_PDF_BYTES = 100_000_000  # Same limit as the proposal upload contract.
MAX_JSON_BYTES = 32 * 1024 * 1024
_slots = BoundedSemaphore(2)


class EngineInputError(ValueError):
    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code, self.status = code, status


def _integer(options, key, *, default=None, low=1, high=200):
    value = options.get(key, default)
    if type(value) is not int or not low <= value <= high:
        raise EngineInputError("invalid_request", f"Invalid {key}")
    return value


def _page(doc, options):
    number = _integer(options, "page", high=doc.page_count)
    return doc[number - 1]


def _inspect(doc):
    return {"is_pdf": bool(doc.is_pdf), "encrypted": bool(doc.needs_pass),
            "page_count": doc.page_count}


def _markdown(doc, options):
    if doc.needs_pass:
        raise EngineInputError("encrypted", "Encrypted PDF", 422)
    # 4LLM attempts to enable separately licensed Layout on import. The package
    # is excluded from this image; this second guard also covers accidental installs.
    pymupdf4llm.use_layout(False)
    use_ocr = options.get("use_ocr", True)
    if type(use_ocr) is not bool:
        raise EngineInputError("invalid_request", "Invalid use_ocr")
    start = _integer(options, "start", default=1, high=doc.page_count)
    end = _integer(options, "end", default=min(start + 9, doc.page_count), high=doc.page_count)
    if end < start or end - start >= 10:
        raise EngineInputError("invalid_request", "Markdown batch must contain 1–10 pages")
    # Without Layout this version uses its legacy parser, which has no OCR
    # implementation and ignores the use_ocr keyword. Provider OCR remains in
    # the main system; omitting the keyword also avoids a warning per request.
    chunks = pymupdf4llm.to_markdown(
        doc, pages=list(range(start - 1, end)), hdr_info=pymupdf4llm.IdentifyHeaders(doc),
        page_chunks=True, show_progress=False)
    if len(chunks) != end - start + 1:
        raise EngineInputError("invalid_pdf", "Markdown page count mismatch", 422)
    return {"pages": [{"text": chunk.get("text", ""),
                       "metadata": {"page_number": start + i, "page": start + i}}
                      for i, chunk in enumerate(chunks)]}


def _pages(doc, options):
    if doc.needs_pass:
        raise EngineInputError("encrypted", "Encrypted PDF", 422)
    start = _integer(options, "start", default=1, high=doc.page_count)
    end = _integer(options, "end", default=min(start + 9, doc.page_count), high=doc.page_count)
    if end < start or end - start >= 10:
        raise EngineInputError("invalid_request", "Page batch must contain 1–10 pages")
    tables = options.get("tables", False)
    if type(tables) is not bool:
        raise EngineInputError("invalid_request", "Invalid tables")
    result = []
    for number in range(start, end + 1):
        page = doc[number - 1]
        found = []
        table_error = False
        if tables:
            try:
                for table in page.find_tables().tables:
                    found.append({"bbox": list(table.bbox), "cells": table.extract()})
            except Exception:
                table_error = True
        result.append({"page": number, "text": page.get_text(),
                       "sorted_text": page.get_text("text", sort=True),
                       "has_images": bool(page.get_image_info()),
                       "drawings_count": len(page.get_drawings()),
                       "rect": list(page.rect), "tables": found,
                       "table_error": table_error})
    return {"pages": result}


def _render(doc, options):
    if doc.needs_pass:
        raise EngineInputError("encrypted", "Encrypted PDF", 422)
    page = _page(doc, options)
    max_side = options.get("max_side")
    if max_side is not None:
        max_side = _integer(options, "max_side", low=1, high=1600)
        side = max(page.rect.width, page.rect.height)
        if not side:
            raise EngineInputError("invalid_pdf", "Invalid page dimensions", 422)
        scale = max_side / side
        cap = options.get("scale_cap")
        if cap is not None:
            if type(cap) not in (int, float) or not 0.1 <= cap <= 4:
                raise EngineInputError("invalid_request", "Invalid scale_cap")
            scale = min(scale, cap)
        pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
    else:
        dpi = _integer(options, "dpi", default=180, low=36, high=300)
        pix = page.get_pixmap(dpi=dpi, alpha=False)
    return pix.tobytes("png")


def _native_pieces(doc, options):
    if doc.needs_pass:
        raise EngineInputError("encrypted", "Encrypted PDF", 422)
    page = _page(doc, options)
    width, height = page.rect.width, page.rect.height
    if not width or not height:
        return {"pieces": []}
    pieces = []
    for b, block in enumerate(page.get_text("rawdict")["blocks"]):
        for l, line in enumerate(block.get("lines", [])):
            for span in line.get("spans", []):
                for char in span.get("chars", []):
                    rect = fitz.Rect(char["bbox"]) * page.rotation_matrix
                    box = [max(0, rect.x0 / width), max(0, rect.y0 / height),
                           min(1, rect.x1 / width), min(1, rect.y1 / height)]
                    if box[2] > box[0] and box[3] > box[1]:
                        pieces.append([char["c"], box, [b, l]])
                    if len(pieces) > 200000:
                        raise EngineInputError("resource_exhausted", "Page has too many characters", 422)
    return {"pieces": pieces}


def _subset(doc, options):
    if doc.needs_pass:
        raise EngineInputError("encrypted", "Encrypted PDF", 422)
    indices = options.get("indices")
    if (type(indices) is not list or not 1 <= len(indices) <= 10 or
            any(type(i) is not int or i < 0 or i >= doc.page_count for i in indices)):
        raise EngineInputError("page_out_of_range", "Invalid subset pages", 422)
    with fitz.open() as result:
        for index in indices:
            result.insert_pdf(doc, from_page=index, to_page=index)
        return result.tobytes(garbage=3, deflate=True)


def run_operation(operation, data, options):
    if not data.startswith(b"%PDF-"):
        raise EngineInputError("invalid_pdf", "Not a PDF", 422)
    try:
        doc = fitz.open(stream=data, filetype="pdf")
    except (fitz.FileDataError, fitz.EmptyFileError) as exc:
        raise EngineInputError("invalid_pdf", "Invalid PDF", 422) from exc
    with doc:
        if operation == "inspect": return _inspect(doc)
        if operation == "markdown": return _markdown(doc, options)
        if operation == "pages": return _pages(doc, options)
        if operation == "render": return _render(doc, options)
        if operation == "native_pieces": return _native_pieces(doc, options)
        if operation == "subset": return _subset(doc, options)
        if operation == "table_markdown":
            if doc.needs_pass:
                raise EngineInputError("encrypted", "Encrypted PDF", 422)
            return {"markdown": structured_table_page(_page(doc, options))}
    raise EngineInputError("invalid_request", "Unknown operation", 404)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # No filename, document text or raw path in logs.
        pass

    def _reply(self, status, body, content_type="application/json"):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            self._reply(200, b'{"status":"ok"}')
        else:
            self._reply(404, b'{"code":"not_found"}')

    def do_POST(self):
        operation = self.path.removeprefix("/v1/") if self.path.startswith("/v1/") else ""
        if operation not in {"inspect", "markdown", "pages", "render", "native_pieces", "table_markdown", "subset"}:
            self._reply(404, b'{"code":"not_found"}')
            return
        token = os.getenv("PDF_ENGINE_TOKEN", "")
        if token and self.headers.get("X-Pdf-Token") != token:
            self._reply(403, b'{"code":"forbidden"}')
            return
        try:
            length = int(self.headers.get("Content-Length", "-1"))
            if not 1 <= length <= MAX_PDF_BYTES:
                raise EngineInputError("too_large", "PDF exceeds engine limit", 413)
            raw_options = self.headers.get("X-Pdf-Options", "{}")
            if len(raw_options) > 2048:
                raise EngineInputError("invalid_request", "Options too large")
            options = json.loads(raw_options)
            if type(options) is not dict:
                raise EngineInputError("invalid_request", "Invalid options")
            if not _slots.acquire(blocking=False):
                raise EngineInputError("resource_exhausted", "PDF engine busy", 503)
            try:
                result = run_operation(operation, self.rfile.read(length), options)
            finally:
                _slots.release()
            body = result if operation in {"render", "subset"} else json.dumps(result, ensure_ascii=False, separators=(",", ":")).encode()
            if len(body) > MAX_JSON_BYTES:
                raise EngineInputError("resource_exhausted", "Response too large", 413)
            self._reply(200, body, "image/png" if operation == "render" else
                        "application/pdf" if operation == "subset" else "application/json")
        except EngineInputError as exc:
            self._reply(exc.status, json.dumps({"code": exc.code, "message": str(exc)}).encode())
        except (ValueError, json.JSONDecodeError):
            self._reply(400, b'{"code":"invalid_request","message":"Invalid request"}')
        except Exception:
            self._reply(500, b'{"code":"internal","message":"PDF engine failed"}')


if __name__ == "__main__":
    ThreadingHTTPServer(("", int(os.getenv("PDF_ENGINE_PORT", "8090"))), Handler).serve_forever()
