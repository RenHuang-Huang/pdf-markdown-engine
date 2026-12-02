# HTTP API v1

The service accepts raw PDF bytes in `POST /v1/{operation}` with `Content-Type: application/pdf`. Options are a compact JSON object in `X-Pdf-Options`. `X-Pdf-Token` is required only when `PDF_ENGINE_TOKEN` is configured. Page numbers in requests and responses are **1-based**, except `subset.indices`, which are 0-based to match the selected page list. The PDF request limit is 100,000,000 bytes; JSON/PNG/PDF responses are capped at 32 MiB. No endpoint accepts an absolute file path.

| Endpoint | Options | Response |
|---|---|---|
| `GET /health` | — | `{"status":"ok"}` |
| `POST /v1/inspect` | none | `is_pdf`, `encrypted`, `page_count` |
| `POST /v1/markdown` | `start`, `end`, optional `use_ocr` | `pages[]` with `text` and `metadata.page_number`/`page`; **1–10 pages per request** |
| `POST /v1/pages` | `start`, `end`, optional `tables` | `pages[]` with text, sorted text, image/drawing flags, page rectangle and tables; **1–10 pages per request** |
| `POST /v1/render` | `page`, `dpi` (36–300) or `max_side` (≤1600), optional `scale_cap` | PNG bytes |
| `POST /v1/native_pieces` | `page` | Character text, normalized bbox and line ID |
| `POST /v1/table_markdown` | `page` | Structured table Markdown when detectable |
| `POST /v1/subset` | `indices` (1–10 zero-based page indexes) | PDF bytes containing those pages in the requested order |

`markdown` uses the no-Layout legacy parser. In this pinned version that parser has no built-in OCR path; it ignores the `use_ocr` option. Callers that need OCR must perform it separately. For consistent heading detection, each Markdown batch evaluates heading statistics against the full input document. The client should issue sequential batches and verify the returned page sequence.

Errors are JSON objects with `code` and `message`. Common codes: `invalid_pdf`, `encrypted`, `page_out_of_range`, `too_large`, `resource_exhausted`, `invalid_request`, `forbidden`, `internal`. The service sends no document body or filename to logs. Restrict network access at deployment time; token configuration is optional defense in depth.
