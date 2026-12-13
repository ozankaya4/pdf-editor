FROM python:3.12-slim-bookworm AS reader
ADD --checksum=sha256:7461aefcd27c4ef0dd76f9ca5760f09466eb6b3f934432670c12132e7b3d6faa https://registry.npmjs.org/pdfjs-dist/-/pdfjs-dist-6.5.438.tgz /tmp/pdfjs.tgz
RUN mkdir /reader && tar xzf /tmp/pdfjs.tgz -C /reader --strip-components=1 \
    package/LICENSE package/build/pdf.min.mjs package/build/pdf.worker.min.mjs \
    package/build/pdf.renderer.min.mjs package/cmaps package/standard_fonts package/wasm package/iccs

FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 LANG=C.UTF-8 OMP_THREAD_LIMIT=1 OPENBLAS_NUM_THREADS=1 HOME=/tmp
RUN apt-get update && apt-get install -y --no-install-recommends libreoffice-writer libreoffice-impress libreoffice-calc ocrmypdf tesseract-ocr-tur tesseract-ocr-eng ghostscript qpdf fonts-liberation2 fonts-dejavu-core fonts-dejavu-extra fonts-noto-core libpango-1.0-0 libpangoft2-1.0-0 ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY --from=reader /reader web/pdfjs
COPY . .
USER 65534:65534
CMD ["gunicorn","--workers","1","--worker-class","gthread","--threads","6","--timeout","330","--graceful-timeout","310","--umask","007","--bind","unix:/run/pdf/app.sock","app:app"]
