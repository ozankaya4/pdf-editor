"""Document conversions for a single, isolated processing job."""
from __future__ import annotations

import base64
import html
import io
import math
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import zipfile

import pymupdf as fitz
from PIL import Image, ImageOps

MAX_PAGES = 500
MAX_RENDER_PIXELS = 12_000_000
MAX_RESULT_BYTES = 240 * 1024 * 1024
OFFICE_FORMATS = {
    "word-to-pdf": {".docx", ".doc", ".odt", ".rtf"},
    "powerpoint-to-pdf": {".pptx", ".ppt", ".odp"},
    "excel-to-pdf": {".xlsx", ".xls", ".ods"},
}

# XML 1.0 cannot represent these characters in Office output.
INVALID_XML = re.compile(r"[^\x09\x0A\x0D\x20-\uD7FF\uE000-\uFFFD\U00010000-\U0010FFFF]")


def clean(value):
    return INVALID_XML.sub("", str(value or ""))


def open_pdf(source: Path):
    document = fitz.open(source)
    if not document.is_pdf or document.needs_pass or not 0 < len(document) <= MAX_PAGES:
        document.close()
        raise ValueError("Şifresiz, en fazla 500 sayfalık bir PDF seçin.")
    return document


def pixmap(page, scale=1.75, clip=None):
    area = fitz.Rect(clip) if clip is not None else page.rect
    if area.is_empty or not area.is_valid:
        raise ValueError("Sayfa boyutları okunamadı.")
    scale = min(scale, math.sqrt(MAX_RENDER_PIXELS / area.get_area()), 10000 / max(area.width, area.height))
    return page.get_pixmap(matrix=fitz.Matrix(scale, scale), clip=clip, colorspace=fitz.csRGB, alpha=False)


def pdf_pages(document):
    for page in document:
        if page.rotation:
            page.remove_rotation()
        yield page


def check_size(size):
    if size > MAX_RESULT_BYTES:
        raise ValueError("Dönüştürülen içerik çok büyük. PDF’yi bölerek yeniden deneyin.")


def run_command(command, workdir, seconds=210):
    temp = workdir / "temp"
    temp.mkdir(exist_ok=True)
    env = dict(os.environ, HOME=str(workdir), TMPDIR=str(temp), OMP_THREAD_LIMIT="1", SAL_USE_VCLPLUGIN="svp")
    with subprocess.Popen(command, cwd=workdir, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL, start_new_session=True) as process:
        try:
            result = process.wait(timeout=seconds)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            raise ValueError("Dönüştürme süresi aşıldı. Dosyayı bölerek yeniden deneyin.") from None
    if result:
        raise ValueError("Dosya dönüştürülemedi. Belgenin açılabildiğini ve şifresiz olduğunu kontrol edin.")


def office_to_pdf(tool, source, result):
    if source.suffix.lower() not in OFFICE_FORMATS[tool]:
        raise ValueError("Seçilen dosyanın uzantısı dönüştürme aracıyla uyuşmuyor.")
    if zipfile.is_zipfile(source):
        with zipfile.ZipFile(source) as archive:
            members = archive.infolist()
            if len(members) > 15000 or sum(member.file_size for member in members) > 300 * 1024 * 1024:
                raise ValueError("Office dosyasının açılmış boyutu işlem sınırını aşıyor.")
    profile = result.parent / "office-profile"
    settings = profile / "user"
    settings.mkdir(parents=True)
    (settings / "registrymodifications.xcu").write_text(
        '<?xml version="1.0" encoding="UTF-8"?><oor:items xmlns:oor="http://openoffice.org/2001/registry">'
        '<item oor:path="/org.openoffice.Office.Common/Security/Scripting"><prop oor:name="MacroSecurityLevel" '
        'oor:op="fuse"><value>3</value></prop></item></oor:items>', encoding="utf-8")
    # Use a generated filename for the imported document and the converter's output.
    local = result.parent / ("kaynak" + source.suffix.lower())
    shutil.copyfile(source, local)
    executable = shutil.which("libreoffice") or shutil.which("soffice")
    if not executable:
        raise ValueError("Office dönüştürücüsü kullanılamıyor.")
    run_command([executable, "-env:UserInstallation=" + profile.as_uri(), "--headless", "--nologo",
                 "--nodefault", "--norestore", "--convert-to", "pdf", "--outdir", str(result.parent), str(local)],
                result.parent)
    output = local.with_suffix(".pdf")
    if not output.is_file():
        raise ValueError("Office belgesi açılamadı. Dosya bozuk veya şifrelenmiş olabilir.")
    output.replace(result)


def markup_to_pdf(source, result, markdown):
    from markdown_it import MarkdownIt
    from weasyprint import HTML, CSS, default_url_fetcher

    if source.stat().st_size > 24 * 1024 * 1024:
        raise ValueError("HTML ve Markdown dosyaları en fazla 24 MB olabilir.")
    content = source.read_bytes()
    if markdown:
        try:
            value = content.decode("utf-8-sig")
        except UnicodeDecodeError:
            value = content.decode("cp1254", errors="replace")
        content = MarkdownIt("commonmark", {"html": False}).enable("table").render(value).encode()

    def fetch_embedded(url):
        # The supplied document may embed an image. It may not read server files or fetch URLs.
        if not re.match(r"^data:image/(?:png|jpe?g|gif|webp);base64,", url, re.IGNORECASE):
            raise ValueError("Yalnızca gömülü resimler desteklenir.")
        if len(url) > 18 * 1024 * 1024:
            raise ValueError("Gömülü resim çok büyük.")
        return default_url_fetcher(url)

    styles = [CSS(string="""@page { size: A4; margin: 18mm }
        body { font-family: sans-serif; font-size: 11pt; line-height: 1.45; overflow-wrap: break-word }
        img { max-width: 100%; height: auto } pre { white-space: pre-wrap }
        table { border-collapse: collapse } th,td { border: 1px solid #aaa; padding: 4px }""")] if markdown else []
    HTML(file_obj=io.BytesIO(content), encoding="utf-8" if markdown else None,
         url_fetcher=fetch_embedded).write_pdf(str(result), stylesheets=styles)


def images_to_pdf(files, result):
    count = 0
    with fitz.open() as doc:
        for source in files:
            with Image.open(source) as image:
                if image.format not in {"JPEG", "PNG", "WEBP", "TIFF", "BMP"}:
                    raise ValueError("JPG, PNG, WebP, TIFF veya BMP görseli seçin.")
                frames = image.n_frames if image.format == "TIFF" else 1
                if count + frames > MAX_PAGES:
                    raise ValueError("En fazla 500 görsel sayfası yükleyebilirsiniz.")
                for frame in range(frames):
                    image.seek(frame)
                    if image.width * image.height > 50_000_000:
                        raise ValueError("Görsel çok büyük. Çözünürlüğü azaltarak yeniden deneyin.")
                    photo = ImageOps.exif_transpose(image)
                    if "A" in photo.getbands() or "transparency" in photo.info:
                        rgba = photo.convert("RGBA")
                        photo = Image.new("RGB", rgba.size, "white")
                        photo.paste(rgba, mask=rgba.getchannel("A"))
                    else:
                        photo = photo.convert("RGB")
                    page_scale = min(0.75, 1440 / max(photo.size))
                    page = doc.new_page(width=max(1, photo.width * page_scale), height=max(1, photo.height * page_scale))
                    encoded = io.BytesIO()
                    photo.save(encoded, format="JPEG", quality=92)
                    page.insert_image(page.rect, stream=encoded.getvalue())
                    count += 1
        doc.save(str(result), deflate=True)


def span_lines(page):
    blocks = page.get_text("dict", flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES, sort=True)["blocks"]
    return [line for block in blocks if block["type"] == 0 for line in block["lines"]]


def text_line(line):
    return clean("".join(span["text"] for span in line["spans"])).strip()


def join_bullets(lines):
    """Some PDF writers emit list markers separately after all the item text."""
    markers = [line for line in lines if text_line(line) in {"•", "▪", "◦"}]
    if not markers:
        return lines
    consumed = set()
    for marker in markers:
        right = marker["bbox"][2]
        top = marker["bbox"][1]
        match = next((line for line in lines if abs(line["bbox"][1] - top) < 1.5
                      and -.5 <= line["bbox"][0] - right <= 12 and line is not marker), None)
        if match:
            spans = marker["spans"]
            spans[-1]["text"] = spans[-1]["text"].rstrip() + " "
            match["spans"] = spans + match["spans"]
            match["bbox"] = tuple(fitz.Rect(marker["bbox"]) | fitz.Rect(match["bbox"]))
            consumed.add(id(marker))
    return [line for line in lines if id(line) not in consumed]


def page_parts(page):
    """Order tables, text and pictures in reading order; do not emit table text twice."""
    tables = page.find_tables().tables
    table_boxes = [fitz.Rect(table.bbox) for table in tables]
    parts = [(box, "table", table.extract()) for box, table in zip(table_boxes, tables)]
    for block in page.get_text("dict", flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES, sort=True)["blocks"]:
        if block["type"] != 0:
            continue
        lines = []
        for line in block["lines"]:
            r = fitz.Rect(line["bbox"])
            if not any((r.tl + r.br) * 0.5 in box for box in table_boxes) and text_line(line):
                lines.append(line)
        if lines:
            lines = join_bullets(lines)
            box = fitz.Rect(lines[0]["bbox"])
            for line in lines[1:]:
                box |= fitz.Rect(line["bbox"])
            parts.append((box, "text", lines))
    for info in page.get_image_info():
        box = fitz.Rect(info["bbox"]) & page.rect
        if not box.is_empty and all(math.isfinite(x) for x in box):
            parts.append((box, "image", None))
    return sorted(parts, key=lambda part: (round(part[0].y0), part[0].x0))


def pdf_to_word(document, result):
    from docx import Document
    from docx.enum.section import WD_SECTION_START
    from docx.shared import Pt, RGBColor

    output = Document()
    normal = output.styles["Normal"].paragraph_format
    normal.space_after = Pt(0)
    normal.line_spacing = 1.0
    media_bytes = 0
    for i, page in enumerate(pdf_pages(document)):
        parts = page_parts(page) or [(page.rect, "image", None)]
        section = output.add_section(WD_SECTION_START.NEW_PAGE) if i else output.sections[0]
        scale = min(1.0, 1584 / max(page.rect.width, page.rect.height))
        left = max(0, min(36, min(part[0].x0 for part in parts)))
        top = max(0, min(36, min(part[0].y0 for part in parts)))
        section.page_width = Pt(max(72, page.rect.width * scale))
        section.page_height = Pt(max(72, page.rect.height * scale))
        section.left_margin = Pt(left * scale)
        section.top_margin = Pt(top * scale)
        section.right_margin = section.bottom_margin = Pt(0)
        previous_bottom = top
        for box, kind, data in parts:
            gap = max(0, box.y0 - previous_bottom) * scale
            previous_bottom = max(previous_bottom, box.y1)
            if kind == "table":
                if gap >= 1:
                    spacer = output.add_paragraph()
                    spacer.paragraph_format.line_spacing = Pt(gap)
                columns = max(len(row) for row in data)
                table = output.add_table(rows=0, cols=columns)
                table.style = "Table Grid"
                table.autofit = False
                for column in table.columns:
                    column.width = Pt(max(1, box.width * scale / columns))
                for row in data:
                    table_row = table.add_row()
                    table_row.height = Pt(max(1, box.height * scale / len(data)))
                    for cell, value in zip(table_row.cells, row):
                        cell.width = Pt(max(1, box.width * scale / columns))
                        cell.text = clean(value)
                continue
            paragraph = output.add_paragraph()
            paragraph.paragraph_format.left_indent = Pt(max(0, box.x0 - left) * scale)
            paragraph.paragraph_format.space_before = Pt(gap)
            if kind == "image":
                photo = pixmap(page, clip=box).tobytes("jpeg", jpg_quality=88)
                media_bytes += len(photo)
                check_size(media_bytes)
                # Inline pictures reserve a baseline. Cap full-page scans so
                # Word keeps each scan with its own section break.
                width = min(box.width, max(1, page.rect.height - top - 18) * box.width / box.height)
                paragraph.add_run().add_picture(io.BytesIO(photo), width=Pt(max(1, width * scale)))
            else:
                for n, line in enumerate(data):
                    if n:
                        paragraph.add_run().add_break()
                    for span in line["spans"]:
                        run = paragraph.add_run(clean(span["text"]))
                        run.bold = bool(span["flags"] & 16)
                        run.italic = bool(span["flags"] & 2)
                        run.font.name = re.sub(r"^[A-Z]{6}\+", "", span["font"]).split(",")[0]
                        run.font.size = Pt(max(1, min(180, span["size"] * scale)))
                        run.font.color.rgb = RGBColor.from_string(f'{span["color"] & 0xffffff:06X}')
    output.save(result)


def pdf_to_slides(document, result):
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.enum.text import MSO_ANCHOR
    from pptx.util import Pt

    output = Presentation()
    first = document[0].rect
    # PowerPoint accepts slide sizes from 1 to 56 inches.
    ratio = max(1 / 56, min(56, first.width / first.height))
    sw = min(4032, max(72, 720 * ratio, 72 * ratio))
    sh = min(4032, max(72, sw / ratio))
    output.slide_width, output.slide_height = Pt(sw), Pt(sh)
    media_bytes = 0
    for page in pdf_pages(document):
        slide = output.slides.add_slide(output.slide_layouts[6])
        scale = min(sw / page.rect.width, sh / page.rect.height)
        w, h = page.rect.width * scale, page.rect.height * scale
        left, top = (sw - w) / 2, (sh - h) / 2
        lines = span_lines(page)
        # Remove the editable lines from a disposable page copy. Rotated text stays
        # with the background, as does the page's vector art and original imagery.
        editable = [line for line in lines if line["dir"][0] > .999 and abs(line["dir"][1]) < .001
                    and line["spans"] and all(span.get("alpha", 255) == 255 for span in line["spans"])]
        for line in editable:
            page.add_redact_annot(line["bbox"], fill=False, cross_out=False)
        if editable:
            page.apply_redactions(images=0, graphics=0)
        background = pixmap(page, 1.5).tobytes("png")
        media_bytes += len(background)
        check_size(media_bytes)
        slide.shapes.add_picture(io.BytesIO(background), Pt(left), Pt(top), Pt(w), Pt(h))
        for line in editable:
            box = fitz.Rect(line["bbox"])
            shape = slide.shapes.add_textbox(Pt(left + box.x0 * scale), Pt(top + box.y0 * scale),
                                             Pt(max(1, (box.width + 3) * scale)), Pt(max(1, box.height * scale)))
            frame = shape.text_frame
            frame.word_wrap = False
            frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
            frame.vertical_anchor = MSO_ANCHOR.TOP
            for span in line["spans"]:
                run = frame.paragraphs[0].add_run()
                run.text = clean(span["text"])
                font = run.font
                font.name = re.sub(r"^[A-Z]{6}\+", "", span["font"]).split(",")[0]
                font.size = Pt(max(1, min(4000, span["size"] * scale)))
                font.bold, font.italic = bool(span["flags"] & 16), bool(span["flags"] & 2)
                font.color.rgb = RGBColor.from_string(f'{span["color"] & 0xffffff:06X}')
    output.save(result)


def markdown_cell(value):
    return clean(value).replace("\\", "\\\\").replace("|", "\\|").replace("\n", "<br>")


def pdf_to_markdown(document, result):
    with result.open("w", encoding="utf-8") as stream:
        for index, page in enumerate(pdf_pages(document)):
            if index:
                stream.write("\n---\n\n")
            for box, kind, data in page_parts(page) or [(page.rect, "image", None)]:
                if kind == "image":
                    image = base64.b64encode(pixmap(page, clip=box).tobytes("jpeg", jpg_quality=88)).decode()
                    stream.write(f"![Görsel](data:image/jpeg;base64,{image})\n\n")
                elif kind == "table":
                    for i, row in enumerate(data):
                        stream.write("| " + " | ".join(markdown_cell(cell) for cell in row) + " |\n")
                        if i == 0:
                            stream.write("| " + " | ".join("---" for cell in row) + " |\n")
                    stream.write("\n")
                else:
                    for line in data:
                        value = re.sub(r"^[•▪◦]\s*", "- ", text_line(line))
                        sizes = [round(span["size"], 2) for span in line["spans"]]
                        prefix = "# " if min(sizes) >= 22 else "## " if min(sizes) >= 17 else ""
                        stream.write(prefix + value + "\n")
                    stream.write("\n")
                check_size(stream.tell())


def excel_rows(page):
    # Reassemble non-table text from the same baseline, preserving separated columns.
    text_rows, content = [], []
    for box, kind, data in page_parts(page):
        if kind == "table":
            content.append((box.y0, box.x0, data))
        elif kind == "text":
            for line in data:
                value = text_line(line)
                rect = fitz.Rect(line["bbox"])
                if value:
                    text_rows.append((round(rect.y0), rect.x0, value))
    row_y = None
    row = []
    for y, x, value in sorted(text_rows):
        if row_y is None or abs(row_y - y) > 3:
            row = []
            content.append((y, x, [row]))
            row_y = y
        row.extend(re.split(r"\t| {3,}", value))
    return [row for _, _, rows in sorted(content, key=lambda item: item[:2]) for row in rows]


def pdf_to_excel(document, result):
    from openpyxl import Workbook
    from openpyxl.drawing.image import Image as SheetImage
    from openpyxl.styles import Alignment
    from openpyxl.utils import get_column_letter

    book = Workbook()
    book.remove(book.active)
    image_bytes = 0
    for i, page in enumerate(pdf_pages(document), 1):
        sheet = book.create_sheet(f"Sayfa {i}")
        rows = excel_rows(page)
        if rows:
            widths = {}
            for row_id, row in enumerate(rows, 1):
                for col, value in enumerate(row, 1):
                    value = clean(value)[:32767]
                    cell = sheet.cell(row_id, col)
                    if re.fullmatch(r"-?(?:0|[1-9][0-9]{0,12})(?:\.[0-9]{1,8})?", value):
                        cell.value = float(value) if "." in value else int(value)
                    else:
                        cell.value = value
                        cell.data_type = "s"  # Text from a PDF never becomes an Excel formula.
                    cell.alignment = Alignment(wrap_text=True, vertical="top")
                    widths[col] = min(68, max(widths.get(col, 10), len(value) + 2))
            for col, width in widths.items():
                sheet.column_dimensions[get_column_letter(col)].width = width
        else:
            picture = pixmap(page, 1.5).tobytes("png")
            image_bytes += len(picture)
            check_size(image_bytes)
            sheet.add_image(SheetImage(io.BytesIO(picture)), "A1")
    book.save(result)


def pdf_to_html(document, result):
    with result.open("w", encoding="utf-8") as stream:
        stream.write("""<!doctype html><html lang="tr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>PDF belgesi</title>
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'">
<style>*{box-sizing:border-box}body{margin:0;background:#eee}section{position:relative;background:white;margin:12px auto;
overflow:hidden;max-width:100%}section img{display:block;width:100%;height:100%}span{position:absolute;color:transparent;
white-space:pre;overflow:hidden}::selection{background:#668bc880}@media print{body{background:white}
section{margin:0;break-after:page;max-width:none}section:last-child{break-after:auto}}</style></head><body>""")
        for number, page in enumerate(pdf_pages(document), 1):
            w, h = page.rect.width, page.rect.height
            image = base64.b64encode(pixmap(page).tobytes("jpeg", jpg_quality=91)).decode()
            stream.write(f'<style>@page p{number}{{size:{w:.2f}pt {h:.2f}pt;margin:0}}</style>'
                         f'<section aria-label="Sayfa {number}" style="width:{w:.2f}pt;aspect-ratio:{w}/{h};page:p{number}">'
                         f'<img alt="Sayfa {number}" src="data:image/jpeg;base64,{image}">')
            for line in span_lines(page):
                box = fitz.Rect(line["bbox"])
                stream.write(f'<span style="left:{box.x0/w:.4%};top:{box.y0/h:.4%};height:{box.height/h:.4%};'
                             f'font-size:{line["spans"][0]["size"]:.2f}pt">{html.escape(text_line(line))}</span>')
            stream.write("</section>")
            check_size(stream.tell())
        stream.write("</body></html>")


def pdf_to_jpg(document, outdir):
    if len(document) == 1:
        result = outdir / "sayfa.jpg"
        pixmap(document[0], 2).save(str(result), jpg_quality=91)
        return result
    result = outdir / "sayfalar.zip"
    with zipfile.ZipFile(result, "w", zipfile.ZIP_STORED) as output:
        for page in document:
            output.writestr(f"sayfa-{page.number + 1:03d}.jpg", pixmap(page, 2).tobytes("jpeg", jpg_quality=91))
            check_size(output.fp.tell())
    return result


def convert(tool: str, files: list[Path], options: dict, workdir: Path) -> Path:
    if not files or (len(files) != 1 and tool != "jpg-to-pdf"):
        raise ValueError("Bu araç için uygun sayıda dosya seçin.")
    source = Path(files[0]).resolve()
    outdir = Path(workdir).resolve() / "donusum"
    outdir.mkdir(exist_ok=True)
    result = outdir / "belge.pdf"
    if tool in OFFICE_FORMATS:
        office_to_pdf(tool, source, result)
    elif tool in {"markdown-to-pdf", "html-to-pdf"}:
        markup_to_pdf(source, result, markdown=tool == "markdown-to-pdf")
    elif tool == "jpg-to-pdf":
        images_to_pdf(files, result)
    else:
        with open_pdf(source) as document:
            if tool in {"ocr", "pdfa"}:
                language = options.get("language", "tur+eng")
                if language not in {"tur", "eng", "tur+eng"}:
                    raise ValueError("Desteklenen OCR dilleri Türkçe ve İngilizcedir.")
                result = outdir / ("arsiv.pdf" if tool == "pdfa" else "aranabilir.pdf")
                command = ["ocrmypdf", "--skip-text", "--jobs", "1", "--optimize", "0", "-l", language]
                if tool == "pdfa":
                    command.extend(["--output-type", "pdfa-2", "--tesseract-timeout", "0"])
                else:
                    command.extend(["--output-type", "pdf", "--deskew", "--rotate-pages"])
                run_command([*command, str(source), str(result)], outdir)
            elif tool == "pdf-to-jpg":
                result = pdf_to_jpg(document, outdir)
            else:
                exporters = {
                    "pdf-to-word": ("belge.docx", pdf_to_word),
                    "pdf-to-powerpoint": ("sunum.pptx", pdf_to_slides),
                    "pdf-to-excel": ("tablo.xlsx", pdf_to_excel),
                    "pdf-to-markdown": ("belge.md", pdf_to_markdown),
                    "pdf-to-html": ("belge.html", pdf_to_html),
                }
                if tool not in exporters:
                    raise ValueError("Dönüştürme aracı bulunamadı.")
                name, export = exporters[tool]
                result = outdir / name
                export(document, result)
    check_size(result.stat().st_size)
    if result.suffix == ".pdf":
        with open_pdf(result):
            pass
    destination = outdir.parent / result.name
    if destination in {Path(file).resolve() for file in files}:
        destination = outdir.parent / ("donusturulen-" + result.name)
    return result.replace(destination)
