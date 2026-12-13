import io
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from flask import Flask, request
from werkzeug.security import generate_password_hash
from accounts import accounts, clean, db, enforce_quota, initialize


class AccessTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        env = patch.dict(os.environ, PDF_DATABASE=str(Path(temp.name)/"access.db"), PDF_WORKER_SOCKET="socket")
        env.start()
        self.addCleanup(env.stop)
        initialize()
        self.app = Flask(__name__)
        self.app.register_blueprint(accounts)
        @self.app.post("/upload")
        def upload():
            enforce_quota(request.files.getlist("files"))
            return {"ok":True}
        self.client = self.app.test_client()
        self.password = "temporary-test-password"
        with db() as con:
            con.execute("INSERT INTO users(name,hash,role) VALUES('owner',?,'admin')", (generate_password_hash(self.password),))

    def upload(self, client, address, content):
        return client.post("/upload", data={"files":(io.BytesIO(content), "input.pdf")}, headers={"X-Real-IP": address}).status_code

    def test_guest_identity_expiration_and_retries(self):
        self.client.get("/api/account")
        self.assertEqual(self.upload(self.client, "192.0.2.1", b"one"), 200)
        self.assertEqual(self.upload(self.client, "192.0.2.1", b"one"), 200)
        self.assertEqual(self.upload(self.client, "192.0.2.2", b"two"), 429)
        fresh = self.app.test_client()
        self.assertEqual(self.upload(fresh, "192.0.2.1", b"two"), 429)
        with db() as con:
            clean(con, int(time.time())+3601)
            self.assertEqual(con.execute("SELECT count(*) FROM quota").fetchone()[0], 0)
        self.assertEqual(self.upload(fresh,"192.0.2.1", b"two"), 200)

    def test_only_admin_can_create_and_revoke(self):
        url = "/api/admin/users"
        data = {"name":"member","password":self.password}
        self.assertEqual(self.client.post(url,json=data).status_code,403)
        self.assertEqual(self.client.post("/api/account/redeem",json=data).status_code,404)
        login = "/api/account/login"
        self.client.post(login,json={"name":"owner","password":self.password})
        self.assertEqual(self.client.post(url,json=data).status_code,201)
        member = self.app.test_client()
        member.post(login,json=data)
        self.assertEqual(member.get("/api/account").json["limits"]["documents_per_hour"],None)
        self.assertEqual(member.get(url).status_code,403)
        for content in (b"one", b"two"):
            self.assertEqual(self.upload(member,"192.0.2.1",content),200)
        users = self.client.get(url).json["users"]
        ident = next(u["id"] for u in users if u["name"]=="member")
        self.assertEqual(self.client.post("/api/admin/revoke",json={"id":ident}).status_code,200)
        self.assertIsNone(member.get("/api/account").json["user"])
