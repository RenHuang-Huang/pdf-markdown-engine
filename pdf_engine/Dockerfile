FROM python:3.14.10-slim
COPY --from=ghcr.io/astral-sh/uv:0.13.0 /uv /usr/local/bin/uv
WORKDIR /app
COPY pdf_engine/requirements.lock /app/requirements.lock
RUN uv pip sync --system --require-hashes /app/requirements.lock
COPY pdf_engine/server.py pdf_engine/table_markdown.py pdf_engine/preflight.py /app/
COPY pdf_engine/COPYING.AGPLv3 pdf_engine/NOTICE /app/
COPY pdf_engine/source_bundle.py pdf_engine/source-manifest.json /app/
COPY pdf_engine/source-bundle/ /app/source-bundle/
RUN python /app/preflight.py && python /app/source_bundle.py
RUN useradd --uid 10001 --create-home pdfengine
USER 10001:10001
ENV PYTHONDONTWRITEBYTECODE=1 PDF_ENGINE_PORT=8090
EXPOSE 8090
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8090/health', timeout=2)"
CMD ["python", "/app/server.py"]
