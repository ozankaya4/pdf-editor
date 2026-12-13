import json
import os
import re
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import threading
from urllib.parse import urlsplit

from flask import Flask, jsonify, redirect, request, send_file, send_from_directory
from werkzeug.exceptions import HTTPException

app = Flask(__name__, static_folder=None)
app.config.update(MAX_CONTENT_LENGTH=64 * 1024**2, MAX_FORM_MEMORY_SIZE=24 * 1024**2, MAX_FORM_PARTS=90)
jobs = threading.BoundedSemaphore(2)
ROOT = Path(__file__).resolve().parent


WORKER_SOCKET = os.getenv("PDF_WORKER_SOCKET")
if WORKER_SOCKET or os.getenv("PDF_DATABASE"):
    from accounts import accounts, current, enforce_quota, initialize
    initialize()
    app.register_blueprint(accounts)


@app.before_request
def protect():
    if request.method == "POST":
        origin = request.headers.get("Origin")
        if request.headers.get("Sec-Fetch-Site") == "cross-site" or (origin and urlsplit(origin).netloc != request.host):
            return jsonify(error="Bu istek için siteyi doğrudan açın."), 403
        if WORKER_SOCKET and request.path.startswith(("/api/process/", "/api/editor/")):
            request.max_content_length = (64 if current() else 12) * 1024**2


@app.get("/admin")
@app.get("/hesap")
def account_page():
    return send_from_directory(ROOT / "web", "account.html")


@app.after_request
def headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "no-store" if request.path.startswith("/api/") else "no-cache"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: blob:; font-src 'self' blob: data:; worker-src 'self'; media-src 'self' blob:; connect-src 'self'; "
        "frame-src 'self' blob:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
    )
    return response


@app.errorhandler(HTTPException)
def http_error(error):
    message = {400:"Geçersiz istek.", 401:"Giriş yapın.", 403:"Bu işlem için yetkiniz yok.",
               404:"Sayfa bulunamadı.", 413:"Dosyalar yükleme sınırını aşıyor."}.get(error.code, "İstek işlenemedi.")
    if error.description != type(error).description:
        message = error.description
    return jsonify(error=message), error.code


@app.get("/source")
def source():
    revision = os.getenv("PDF_REVISION", "main")
    return redirect("https://github.com/ozankaya4/pdf-editor/tree/" + revision)


@app.get("/healthz")
def health():
    return {"status": "ok", "revision": os.getenv("PDF_REVISION", "local")}


@app.get("/")
def index():
    return send_from_directory(ROOT / "web", "index.html")


@app.get("/<path:name>")
def assets(name):
    return send_from_directory(ROOT / "web", name)


@app.post("/api/process/<tool>")
def process(tool):
    return run(tool, False)


@app.post("/api/editor/<action>")
def editor(action):
    if action not in ("page", "save"):
        return jsonify(error="Bilinmeyen işlem."), 404
    return run("editor-" + action, True)


def run(tool, editing):
    if not jobs.acquire(timeout=3):
        return jsonify(error="Sunucu şu anda iki belge işliyor. Biraz sonra tekrar deneyin."), 429
    try:
        return process_upload(tool, editing)
    finally:
        jobs.release()


def process_upload(tool, editing):
    uploads = request.files.getlist("file" if editing else "files")
    if not uploads or len(uploads) > 75:
        return jsonify(error="1 ile 75 arasında dosya seçin."), 400
    if WORKER_SOCKET:
        from gateway import forward
        enforce_quota(uploads)
        try:
            return forward(WORKER_SOCKET)
        except (OSError, TimeoutError):
            return jsonify(error="Belge işleyicisine ulaşılamadı. Tekrar deneyin."), 503
    try:
        options = (dict(request.form) if editing else json.loads(request.form.get("options", "{}")))
        if not isinstance(options, dict):
            raise ValueError
        if editing:
            options["changes"] = json.loads(options.get("changes", "[]"))
    except (TypeError, ValueError):
        return jsonify(error="Geçersiz işlem ayarları."), 400
    with tempfile.TemporaryDirectory(prefix="pdf-") as job:
        directory = Path(job)
        inputs = []
        for i, upload in enumerate(uploads):
            suffix = Path(upload.filename or "").suffix.lower()
            name = f"input-{i}{suffix}" if len(suffix) <= 8 and suffix[1:].isalnum() else f"input-{i}"
            target = directory / name
            upload.save(target)
            inputs.append(name)
        (directory / "request.json").write_text(json.dumps([tool, inputs, options]))
        env = {**os.environ, "HOME": job, "TMPDIR": job, "XDG_CACHE_HOME": job, "XDG_CONFIG_HOME": job}
        proc = subprocess.Popen([sys.executable, str(ROOT / "worker.py"), job],
                                cwd=directory, env=env, start_new_session=True)
        try:
            proc.wait(timeout=300)
        except subprocess.TimeoutExpired:
            return jsonify(error="İşlem 5 dakikayı aştı. Daha az sayfayla tekrar deneyin."), 422
        finally:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
        result = directory / "response.json"
        if proc.returncode or not result.exists():
            return jsonify(error="Belge işleme sınırını aştı veya okunamadı."), 422
        payload = json.loads(result.read_bytes())
        if "error" in payload:
            return jsonify(payload), 422
        if tool == "editor-page":
            return jsonify(payload)
        output = directory / payload["name"]
        # Never use the client filename as a filesystem path.
        source = (uploads[0].filename or "").replace("\\", "/").split("/")[-1]
        stem = re.sub(r"[\x00-\x1f\x7f]", "", Path(source).stem).strip() or "belge"
        return send_file(output, as_attachment=True, download_name=stem + output.suffix,
                         conditional=False, etag=False)
