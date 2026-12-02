# Version and source mapping

| Component | Version | Source reference |
|---|---|---|
| PDF Engine | `0.1.0` | This repository; HTTP contract `/v1` |
| PyMuPDF | `1.27.2.3` | Exact source archive URL and SHA-256 in [`pdf_engine/source-manifest.json`](pdf_engine/source-manifest.json) |
| PyMuPDF4LLM | `1.27.2.3` | Exact source archive URL and SHA-256 in [`pdf_engine/source-manifest.json`](pdf_engine/source-manifest.json) |
| PyMuPDF Layout | absent | Excluded from the dependency lock and checked by preflight |

Publishers should associate each release with an immutable public commit and release URL. The upstream archive references and hashes must remain pinned to the installed versions.
