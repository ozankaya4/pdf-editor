"""Access control. Only the gateway has the database mounted."""
from contextlib import contextmanager
import hashlib
import hmac
import ipaddress
import os
from pathlib import Path
import re
import secrets
import sqlite3
import time

from flask import Blueprint, abort, g, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash

accounts = Blueprint("accounts", __name__)
SESSION = "forma_session"
BROWSER = "forma_browser"
MB = 1024**2

SCHEMA = """
CREATE TABLE IF NOT EXISTS config (key TEXT PRIMARY KEY, value BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS users (
 id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, hash TEXT NOT NULL,
 role TEXT NOT NULL CHECK(role IN ('admin','member')));
CREATE TABLE IF NOT EXISTS sessions (token TEXT PRIMARY KEY, uid INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, expires INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS quota (identity TEXT PRIMARY KEY, document TEXT NOT NULL, expires INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS failures (identity TEXT PRIMARY KEY, count INTEGER NOT NULL, expires INTEGER NOT NULL);
"""


@contextmanager
def db():
    path = Path(os.getenv("PDF_DATABASE", "/var/lib/forma/access.db"))
    con = sqlite3.connect(path, timeout=8)
    con.row_factory = sqlite3.Row
    try:
        con.execute("PRAGMA foreign_keys=ON")
        con.execute("PRAGMA secure_delete=ON")
        yield con
        con.commit()
    except BaseException:
        con.rollback()
        raise
    finally:
        con.close()


def initialize():
    with db() as con:
        con.executescript(SCHEMA)
        con.execute("INSERT OR IGNORE INTO config VALUES('key',?)", (secrets.token_bytes(32),))


def clean(con, now):
    for table in ("sessions", "quota", "failures"):
        con.execute(f"DELETE FROM {table} WHERE expires<=?", (now,))


def digest(key, purpose, data):
    return hmac.new(key, purpose.encode() + b"\x00" + data, hashlib.sha256).hexdigest()


def secret(con):
    return con.execute("SELECT value FROM config WHERE key='key'").fetchone()[0]


def session_id():
    return hashlib.sha256(request.cookies.get(SESSION, "").encode()).hexdigest()


def current():
    if not hasattr(g, "forma_user"):
        with db() as con:
            row = con.execute("""SELECT u.id,u.name,u.role FROM users u JOIN sessions s ON u.id=s.uid
                                 WHERE s.token=? AND s.expires>?""", (session_id(), int(time.time()))).fetchone()
            g.forma_user = dict(row) if row else None
    return g.forma_user


def admin():
    if not current() or current()["role"] != "admin":
        abort(403)


def ip_identity(key):
    # Production nginx overwrites this header. The gateway has no external listener.
    addr = request.headers.get("X-Real-IP") if os.getenv("PDF_WORKER_SOCKET") else request.remote_addr
    try:
        ip = ipaddress.ip_address(addr or "127.0.0.1")
        subnet = str(ipaddress.ip_network((ip, 64 if ip.version == 6 else 32), strict=False))
    except ValueError:
        subnet = "unknown"
    return digest(key, "ip", subnet.encode())


def browser_id(key):
    raw = request.cookies.get(BROWSER, "")
    value, _, mac = raw.partition(".")
    if not re.fullmatch("[0-9a-f]{48}", value) or not hmac.compare_digest(digest(key, "sign", value.encode()), mac):
        value = secrets.token_hex(24)
        g.forma_browser = value + "." + digest(key, "sign", value.encode())
    return digest(key, "browser", value.encode())


def set_cookie(response, name, value, age):
    response.set_cookie(name, value, max_age=age, secure=bool(os.getenv("PDF_WORKER_SOCKET")),
                        httponly=True, samesite="Lax", path="/")


@accounts.after_app_request
def cookie(response):
    if hasattr(g, "forma_browser"):
        set_cookie(response, BROWSER, g.forma_browser, 86400)
    return response


def enforce_quota(files):
    if current():
        return
    with db() as con:
        key = secret(con)
        digests = set()
        for file in files:
            fingerprint = hmac.new(key, b"document\x00", hashlib.sha256)
            while block := file.stream.read(262144):
                fingerprint.update(block)
            file.stream.seek(0)
            digests.add(fingerprint.hexdigest())
        if len(digests) != 1:
            abort(429, "Ziyaretçi olarak saatte bir farklı belge yükleyebilirsiniz. Çok belgeli işlemler için yetkili hesapla giriş yapın.")
        fingerprint = digests.pop()
        ip, browser = ip_identity(key), browser_id(key)
        now = int(time.time())
        con.execute("BEGIN IMMEDIATE")
        clean(con, now)
        rows = con.execute("SELECT document,expires FROM quota WHERE identity IN (?,?)", (ip,browser)).fetchall()
        if any(row["document"] != fingerprint for row in rows):
            wait = max(row["expires"]-now for row in rows if row["document"] != fingerprint)
            abort(429, f"Ziyaretçi kotası doldu. Yeni bir belge için {(wait+59)//60} dakika sonra tekrar deneyin.")
        expires = min((row["expires"] for row in rows), default=now+3600)
        for ident in (ip,browser):
            con.execute("INSERT OR IGNORE INTO quota VALUES(?,?,?)", (ident, fingerprint, expires))


def checked_input():
    if not request.is_json or (request.content_length or 0) > 4096:
        abort(400, "Geçersiz istek.")
    data = request.get_json()
    if not isinstance(data, dict):
        abort(400, "Geçersiz istek.")
    return data


def credentials(data):
    name = str(data.get("name", "")).strip()
    password = str(data.get("password", ""))
    if not re.fullmatch(r"[\w.\-]{3,40}", name) or not 12 <= len(password) <= 128:
        abort(400, "Kullanıcı adı 3–40, parola 12–128 karakter olmalı.")
    return name, password


@accounts.get("/api/account")
def account():
    user = current()
    if not user:
        with db() as con:
            browser_id(secret(con))
    return {"user": user, "limits": {"mb": 64 if user else 12, "documents_per_hour": None if user else 1}}


def issue_session(con, uid):
    token = secrets.token_urlsafe(36)
    con.execute("INSERT INTO sessions VALUES(?,?,?)", (hashlib.sha256(token.encode()).hexdigest(), uid, int(time.time())+86400))
    response = jsonify(ok=True)
    set_cookie(response, SESSION, token, 86400)
    return response


@accounts.post("/api/account/login")
def login():
    data = checked_input()
    with db() as con:
        con.execute("BEGIN IMMEDIATE")
        now = int(time.time())
        clean(con, now)
        ip = ip_identity(secret(con))
        count = con.execute("SELECT count FROM failures WHERE identity=?", (ip,)).fetchone()
        if count and count[0] >= 10:
            abort(429, "Çok sayıda giriş denemesi yapıldı. 10 dakika sonra tekrar deneyin.")
        row = con.execute("SELECT * FROM users WHERE name=?", (str(data.get("name","")).strip(),)).fetchone()
        if not row or not check_password_hash(row["hash"], str(data.get("password", ""))):
            con.execute("""INSERT INTO failures VALUES(?,1,?) ON CONFLICT(identity) DO UPDATE SET count=count+1""",
                        (ip, now+600))
            return jsonify(error="Kullanıcı adı veya parola hatalı."), 401
        con.execute("DELETE FROM failures WHERE identity=?", (ip,))
        con.execute("DELETE FROM sessions WHERE token=?", (session_id(),))
        return issue_session(con, row["id"])


@accounts.post("/api/account/logout")
def logout():
    checked_input()
    with db() as con:
        con.execute("DELETE FROM sessions WHERE token=?", (session_id(),))
    response = jsonify(ok=True)
    response.delete_cookie(SESSION, path="/")
    return response


@accounts.post("/api/account/password")
def password():
    user = current()
    if not user:
        abort(401)
    data = checked_input()
    _, new = credentials({"name":user["name"], "password":data.get("password","")})
    with db() as con:
        con.execute("BEGIN IMMEDIATE")
        row = con.execute("SELECT hash FROM users WHERE id=?", (user["id"],)).fetchone()
        if not row or not check_password_hash(row[0], str(data.get("old_password",""))):
            abort(403, "Mevcut parola hatalı.")
        con.execute("UPDATE users SET hash=? WHERE id=?", (generate_password_hash(new), user["id"]))
        con.execute("DELETE FROM sessions WHERE uid=?", (user["id"],))
        return issue_session(con, user["id"])


@accounts.route("/api/admin/users", methods=["GET","POST"])
def users():
    admin()
    with db() as con:
        if request.method == "GET":
            return {"users":[dict(row) for row in con.execute("SELECT id,name,role FROM users ORDER BY name")]}
        name, password = credentials(checked_input())
        try:
            con.execute("INSERT INTO users(name,hash,role) VALUES(?,?,'member')", (name, generate_password_hash(password)))
        except sqlite3.IntegrityError:
            abort(409, "Bu kullanıcı adı zaten kullanılıyor.")
        return {"ok":True}, 201


@accounts.post("/api/admin/revoke")
def revoke():
    admin()
    data = checked_input()
    with db() as con:
        result = con.execute("DELETE FROM users WHERE id=? AND role='member'", (int(data["id"]),))
        if not result.rowcount:
            abort(400, "Silinebilecek üye bulunamadı.")
    return {"ok":True}


if __name__ == "__main__":
    import sys
    initialize()
    if sys.argv[1:] == ["owner"]:
        # Provisioned only from the server console using a hash on stdin.
        password_hash = sys.stdin.readline().strip()
        if not password_hash.startswith("scrypt:"):
            sys.exit("A scrypt password hash is required.")
        with db() as con:
            con.execute("INSERT INTO users(name,hash,role) VALUES('ozankaya',?,'admin')", (password_hash,))
