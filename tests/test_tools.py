import base64
import io
import json
import unittest
import zipfile

from werkzeug.http import parse_options_header
from PIL import Image
import pymupdf as pdf
from pypdf import PdfReader

from app import app


class ToolsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = app.test_client()
        image = io.BytesIO()
        Image.new("RGB", (90, 42), "#9b5739").save(image, "PNG")
        cls.png = image.getvalue()
        with pdf.open() as doc:
            page = doc.new_page(width=360, height=480)
            page.insert_text((35, 55), "First page")
            page.insert_image((42, 79, 132, 121), stream=cls.png)
            page.draw_line((45, 205), (180, 205))
            page.draw_rect((45, 285, 59, 299))
            doc.new_page(width=360, height=480).insert_text((35, 55), "Second page")
            cls.sample = doc.tobytes()

    def post(self, tool, options=None, files=None, status=200):
        data = [(io.BytesIO(raw), name) for raw, name in (files or [(self.sample, "source.pdf")])]
        response = self.client.post("/api/process/" + tool, data={"files":data, "options":json.dumps(options or {})})
        self.assertEqual(response.status_code, status, response.data[:350])
        data = response.data
        response.close()
        return data

    def edit(self, action, changes=None, source=None, page=0):
        r = self.client.post("/api/editor/" + action, data={"file": (io.BytesIO(source or self.sample), "in.pdf"),
                              "page": str(page), "changes":json.dumps(changes or [])})
        self.assertEqual(r.status_code, 200, r.data[:350])
        result = r.json if action == "page" else r.data
        r.close()
        return result

    def test_download_names_match_the_generated_format(self):
        cases = [
            ("markdown-to-pdf", "yetkiler.md", b"# Yetkiler", "yetkiler.pdf", "application/pdf"),
            ("pdf-to-markdown", "İzinler.v2.PDF", self.sample, "İzinler.v2.md", "text/markdown"),
            ("pdf-to-jpg", "Rapor 2026.pdf", self.sample, "Rapor 2026.zip", "application/zip"),
            ("rotate", "taslak.pdf", self.sample, "taslak.pdf", "application/pdf"),
        ]
        for tool, name, raw, expected, mime in cases:
            with self.subTest(tool=tool), self.client.post("/api/process/" + tool, data={
                "files": (io.BytesIO(raw), name)
            }) as response:
                self.assertEqual(response.status_code, 200)
                disposition, params = parse_options_header(response.headers["Content-Disposition"])
                self.assertEqual(disposition, "attachment")
                self.assertEqual(params["filename"], expected)
                self.assertEqual(response.mimetype, mime)
                if mime == "application/pdf":
                    self.assertTrue(response.data.startswith(b"%PDF-"))
                    self.assertGreater(len(PdfReader(io.BytesIO(response.data)).pages), 0)

    def test_merge_split_rotate_crop(self):
        sources = [(self.sample, "a.pdf"), (self.sample, "b.pdf")]
        self.assertEqual(len(pdf.open(stream=self.post("merge", files=sources))), 4)
        first = pdf.open(stream=self.post("split", {"ranges":"2,1"}))[0].get_text()
        self.assertIn("Second", first)
        with zipfile.ZipFile(io.BytesIO(self.post("split", {"mode":"each"}))) as z:
            self.assertEqual(len(z.namelist()), 2)
        self.post("split", {"ranges":"4"}, status=422)
        self.assertEqual(pdf.open(stream=self.post("rotate", {"degrees":90}))[0].rotation, 90)
        page = pdf.open(stream=self.post("crop", dict(left=10, top=20, right=30, bottom=40)))[0]
        self.assertEqual((page.rect.width, page.rect.height), (320,420))

    def test_password_compress_and_repair(self):
        encrypted = self.post("encrypt", {"password":"gizli123"})
        self.assertTrue(pdf.open(stream=encrypted).needs_pass)
        files = [(encrypted, "locked.pdf")]
        self.post("unlock", {"password":"incorrect"}, files, status=422)
        clear = self.post("unlock", {"password":"gizli123"}, files)
        self.assertIn("First", pdf.open(stream=clear)[0].get_text())
        compressed = self.post("compress", {"level":"screen"})
        self.assertLessEqual(len(compressed), len(self.sample))
        damaged = self.sample[:self.sample.rfind(b"startxref")]
        self.assertEqual(len(pdf.open(stream=self.post("repair", files=[(damaged,"damaged.pdf")]))), 2)

    def test_marks_forms_and_scan(self):
        self.assertIn("Örnek", pdf.open(stream=self.post("watermark", {"text":"Örnek"}))[0].get_text())
        self.assertIn("21", pdf.open(stream=self.post("numbers", {"start":20}))[1].get_text())
        fields = PdfReader(io.BytesIO(self.post("forms"))).get_fields()
        self.assertIn("/Tx", [f["/FT"] for f in fields.values()])
        self.assertIn("/Btn", [f["/FT"] for f in fields.values()])
        self.assertEqual(len(pdf.open(stream=self.post("scan", files=[(self.png,"image.png")]*2))),2)

    def test_continuous_layout_and_edit_targets(self):
        with pdf.open() as document:
            for i in range(21):
                page = document.new_page(width=400, height=600)
                page.insert_text((25, 50), f"Page {i}")
                if i == 1:
                    page.set_rotation(90)
            source = document.tobytes()

        def batch(kind, index):
            with self.client.post("/api/editor/page", data={
                "file": (io.BytesIO(source), "multi.pdf"), "page": index, "batch": kind
            }) as response:
                self.assertEqual(response.status_code, 200)
                return response.json

        initial = batch("open", 0)
        self.assertEqual(len(initial["layout"]), 21)
        self.assertEqual(initial["layout"][1], [600, 400])
        self.assertEqual(initial["group"]["1"], self.edit("page", source=source, page=1)["objects"])
        self.assertLessEqual(len(initial["group"]), 15)
        remaining = batch("metadata", 19)
        self.assertNotIn("preview", remaining)
        obj = remaining["group"]["19"][0]
        self.assertEqual(obj["text"], "Page 19")
        output = self.edit("save", [{**obj, "page": 19, "action": "update", "text": "Edited"}], source)
        with pdf.open(stream=output) as result:
            self.assertIn("Edited", result[19].get_text())
            self.assertIn("Page 20", result[20].get_text())

    def test_edit_and_signature(self):
        details = self.edit("page")
        self.assertEqual(details["pages"], 2)
        self.assertTrue(details["preview"].startswith("data:image/png;base64,"))
        text = next(o for o in details["objects"] if o["type"] == "text")
        image = next(o for o in details["objects"] if o["type"] == "image")
        changes = [{**text, "action":"update", "page":0, "text":"İmza örneği", "x":60, "y":50},
                   {**image, "action":"update", "page":0, "x":140, "y":150, "w":125},
                   {"action":"add","type":"image","page":0,"x":32,"y":330,"w":90,"h":42,
                    "data":"data:image/png;base64,"+base64.b64encode(self.png).decode()},
                   {"action":"add","type":"field","page":1,"x":35,"y":190,"w":110,"h":20,
                    "name":"Ad","text":"Deniz"}]
        preview = self.edit("page", changes)
        self.assertNotEqual(details["preview"], preview["preview"])
        output = self.edit("save",changes)
        with pdf.open(stream=output) as doc:
            self.assertIn("İmza örneği",doc[0].get_text())
            self.assertNotIn("First page",doc[0].get_text())
            boxes = [item["bbox"] for item in doc[0].get_image_info()]
            self.assertIn((140,150,265,192), boxes)
            self.assertIn((32,330,122,372), boxes)
        self.assertEqual(PdfReader(io.BytesIO(output)).get_fields()["Ad"]["/V"], "Deniz")


if __name__ == "__main__":
    unittest.main()
