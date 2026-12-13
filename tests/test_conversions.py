import io
from pathlib import Path
import re
import shutil
import tempfile
import unittest
import zipfile

from PIL import Image
import pymupdf as fitz

from conversions import convert


class ConversionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.pdf = self.root / "kaynak.pdf"
        self.photo = self.root / "foto.png"
        Image.new("RGBA", (120, 75), (12, 128, 96, 192)).save(self.photo)
        with fitz.open() as doc:
            page = doc.new_page(width=420, height=500)
            page.insert_text((22, 55), "Yillik Rapor", fontsize=24)
            page.insert_text((22, 89), "=1+2")
            for x in (22, 150, 278):
                page.draw_line((x, 120), (x, 184))
            for y in (120, 152, 184):
                page.draw_line((22, y), (278, y))
            for x, y, title in [(28, 142, "Urun"), (155, 142, "Adet"), (28, 174, "Kalem"), (155, 174, "42")]:
                page.insert_text((x, y), title)
            page.insert_image(fitz.Rect(40, 220, 160, 295), filename=str(self.photo))
            page = doc.new_page(width=420, height=500)
            page.insert_text((22, 55), "Second page")
            doc.save(self.pdf)

    def run_tool(self, tool, *files, options=None):
        root = self.root / f"job-{tool}"
        root.mkdir()
        return convert(tool, list(files or (self.pdf,)), options or {}, root)

    def test_office_exports_preserve_editable_content(self):
        from docx import Document
        from openpyxl import load_workbook
        from pptx import Presentation
        word = Document(self.run_tool("pdf-to-word"))
        self.assertIn("Yillik Rapor", [p.text for p in word.paragraphs])
        self.assertEqual(word.tables[0].cell(1, 1).text, "42")
        self.assertTrue(word.inline_shapes)
        slides = Presentation(self.run_tool("pdf-to-powerpoint")).slides
        self.assertEqual(len(slides), 2)
        self.assertTrue(any(s.has_text_frame and s.text == "Yillik Rapor" for s in slides[0].shapes))
        sheet = load_workbook(self.run_tool("pdf-to-excel")).worksheets[0]
        cells = [c for row in sheet for c in row]
        self.assertIn(42, [c.value for c in cells])
        self.assertEqual(next(c for c in cells if c.value == "=1+2").data_type, "s")

    def test_markdown_html_and_jpg_exports(self):
        md = self.run_tool("pdf-to-markdown").read_text()
        self.assertIn("# Yillik Rapor", md)
        self.assertIn("| Kalem | 42 |", md)
        self.assertIn("data:image/jpeg;base64,", md)
        web = self.run_tool("pdf-to-html").read_text()
        self.assertEqual(web.count("<section "), 2)
        self.assertIn("Yillik Rapor", web)
        with zipfile.ZipFile(self.run_tool("pdf-to-jpg")) as archive:
            self.assertEqual(len(archive.namelist()), 2)
            with Image.open(io.BytesIO(archive.read(archive.namelist()[0]))) as image:
                self.assertEqual(image.format, "JPEG")

    def test_multi_image_and_single_page_jpg(self):
        result = self.run_tool("jpg-to-pdf", self.photo, self.photo)
        with fitz.open(result) as doc:
            self.assertEqual(len(doc), 2)
            doc.select([0])
            single = self.root / "single.pdf"
            doc.save(single)
        self.assertEqual(self.run_tool("pdf-to-jpg", single).suffix, ".jpg")

    @unittest.skipUnless(shutil.which("libreoffice") or shutil.which("soffice"), "Office engine required")
    def test_office_imports(self):
        for label in ("word", "powerpoint", "excel"):
            source = self.run_tool("pdf-to-" + label)
            with fitz.open(self.run_tool(label + "-to-pdf", source)) as doc:
                self.assertIn("Yillik Rapor", " ".join(p.get_text() for p in doc))

    def test_markdown_round_trip(self):
        md = self.root / "yetkiler.md"
        md.write_text("# Yetkiler\n\n- Yönetici\n- Üye\n", encoding="utf-8")
        converted = self.run_tool("markdown-to-pdf", md)
        exported = self.run_tool("pdf-to-markdown", converted).read_text(encoding="utf-8")
        self.assertEqual(exported.strip(), "# Yetkiler\n\n- Yönetici\n- Üye")

    def test_markup_imports(self):
        html = self.root / "kaynak.html"
        html.write_text('<meta charset=utf-8><h1>Çağdaş belge</h1><img src="file:///etc/passwd">')
        md = self.root / "kaynak.md"
        md.write_text("# Çağdaş belge\n\n| Ad | Sayı |\n|----|-----|\n| Ada | 12 |")
        for label, source in [("html", html), ("markdown", md)]:
            with fitz.open(self.run_tool(label + "-to-pdf", source)) as doc:
                self.assertIn("Çağdaş belge", doc[0].get_text())

    @unittest.skipUnless(shutil.which("ocrmypdf"), "OCR/PDF-A engine required")
    def test_ocr_and_pdfa(self):
        source = self.root / "scan.pdf"
        with fitz.open() as scan, fitz.open(self.pdf) as original:
            page = scan.new_page(width=420, height=500)
            pix = original[0].get_pixmap(matrix=fitz.Matrix(2, 2))
            page.insert_image(page.rect, pixmap=pix)
            scan.save(source)
        with fitz.open(self.run_tool("ocr", source)) as doc:
            self.assertIn("Rapor", doc[0].get_text())
        with fitz.open(self.run_tool("pdfa")) as doc:
            xmp = doc.get_xml_metadata()
            self.assertRegex(xmp, r"pdfaid:part(?:=[\"']2[\"']|>2<)")
            self.assertRegex(xmp, re.compile(r"pdfaid:conformance(?:=[\"']B[\"']|>B<)", re.I))


if __name__ == "__main__":
    unittest.main()
