from pathlib import Path
import math
import re
import zipfile

import pymupdf as pdf


def open_pdf(path, password=""):
    doc = pdf.open(path)
    if doc.needs_pass and not doc.authenticate(password):
        doc.close()
        raise ValueError("Belge parola istiyor. Doğru parolayı girin veya önce Şifre kaldır aracını kullanın.")
    if not doc.is_pdf or not 1 <= len(doc) <= 2000:
        doc.close()
        raise ValueError("1 ile 2000 sayfa arasında bir PDF seçin.")
    return doc


def number(value, minimum, maximum):
    value = float(value)
    if not math.isfinite(value) or not minimum <= value <= maximum:
        raise ValueError("Sayısal değer izin verilen aralığın dışında.")
    return value


def font_path(bold=False, italic=False, serif=False, mono=False):
    family = "Mono" if mono else "Serif" if serif else "Sans"
    style = "BoldItalic" if bold and italic else "Bold" if bold else "Italic" if italic else "Regular"
    for folder in ("/usr/share/fonts/truetype/liberation2", "/usr/share/fonts/truetype/liberation",
                   "/Library/Fonts"):
        for name in (f"Liberation{family}-{style}.ttf", "Arial Unicode.ttf"):
            path = Path(folder) / name
            if path.is_file():
                return str(path)
    return None


def save(doc, directory, name, **kwargs):
    if not len(doc):
        raise ValueError("Belgede sayfa bulunamadı.")
    target = directory / name
    doc.save(target, garbage=3, deflate=True, use_objstms=1, **kwargs)
    return target


def page_list(spec, total):
    result = []
    for part in spec.split(","):
        match = re.fullmatch(r"\s*(\d+)(?:\s*-\s*(\d+))?\s*", part)
        if not match:
            raise ValueError("Sayfa aralığını 1-3,5 biçiminde girin.")
        start = int(match[1])
        end = int(match[2] or start)
        if not 1 <= start <= end <= total or end - start + 1 + len(result) > 2000:
            raise ValueError("Sayfa aralığı belgenin sınırlarını aşıyor.")
        result.extend(range(start - 1, end))
    return result


def mark(page, text, watermark, options):
    page.remove_rotation()
    rect = page.rect
    path = font_path()
    font = pdf.Font(fontfile=path) if path else pdf.Font("helv")
    size = min(70, rect.width * .76 / max(font.text_length(text, fontsize=1), 1)) if watermark else 10
    length = font.text_length(text, fontsize=size)
    pos = options.get("position", "bottom-center")
    x = (rect.width - length) / 2 if watermark or pos == "bottom-center" else rect.width - length - 20
    y = rect.height / 2 if watermark else 20 if pos == "top-right" else rect.height - 18
    point = pdf.Point(max(1, x), max(1, y))
    page.insert_text(point, text, fontname="PdfFont" if path else "helv", fontfile=path,
                     fontsize=size, color=(.21, .23, .27), overlay=True,
                     fill_opacity=number(options.get("opacity", .25), .01, 1) if watermark else 1,
                     morph=(rect.tl + (rect.br - rect.tl) * .5, pdf.Matrix(30)) if watermark else None)


def detect_forms(doc):
    import cv2
    import numpy as np
    cv2.setNumThreads(1)
    count = 0
    for page in doc:
        page.remove_rotation()
        existing = [widget.rect for widget in (page.widgets() or [])]
        count += len(existing)
        rect = page.rect
        scale = min(1.6, 1600 / max(rect.width, rect.height))
        pix = page.get_pixmap(matrix=pdf.Matrix(scale, scale), colorspace=pdf.csGRAY, annots=False)
        gray = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)
        binary = cv2.threshold(gray, 180, 255, cv2.THRESH_BINARY_INV)[1]
        candidates = []
        contours = cv2.findContours(binary, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)[0]
        for c in contours:
            x, y, w, h = (v / scale for v in cv2.boundingRect(c))
            if not (8 <= h <= 48 and 8 <= w <= rect.width * .92):
                continue
            if abs(cv2.contourArea(c)) < w * h * scale**2 * .85:
                continue
            if w >= h * 2 or (w <= 24 and .82 <= w / h <= 1.2):
                candidates.append((pdf.Rect(x+1, y+1, x+w-1, y+h-1), w < h * 2))
        lines = cv2.morphologyEx(binary, cv2.MORPH_OPEN, np.ones((1, max(12, int(30*scale))), np.uint8))
        for c in cv2.findContours(lines, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]:
            x, y, w, h = (v / scale for v in cv2.boundingRect(c))
            if h <= 3 and 32 <= w <= rect.width * .9 and y >= 16:
                candidates.append((pdf.Rect(x, y - 15, x+w, y), False))
        # Dotted placeholders can consist of separate glyphs that never join on a bitmap.
        for word in page.get_text("words"):
            if re.fullmatch(r"[._…]{3,}", word[4]):
                candidates.append((pdf.Rect(word[:4]), False))
        words = [pdf.Rect(word[:4]) for word in page.get_text("words") if re.search(r"\w", word[4])]
        for region, check in candidates:
            if region.is_empty or any((region & other).get_area() > .35 * min(region.get_area(), other.get_area())
                                      for other in existing + words):
                continue
            widget = pdf.Widget()
            widget.field_name = f"alan_{page.number+1}_{len(existing)+1}"
            widget.field_type = pdf.PDF_WIDGET_TYPE_CHECKBOX if check else pdf.PDF_WIDGET_TYPE_TEXT
            widget.rect = region
            widget.text_fontsize = 0
            page.add_widget(widget)
            existing.append(region)
            count += 1
            if len(existing) >= 300:
                break
    if not count:
        raise ValueError("Otomatik form alanı bulunamadı. PDF düzenle aracında alanları elle ekleyebilirsiniz.")


def process_pdf(tool, files, options, directory):
    if tool == "merge":
        if len(files) < 2:
            raise ValueError("Birleştirmek için en az iki PDF seçin.")
        with pdf.open() as merged:
            for file in files:
                with open_pdf(file) as doc:
                    if len(merged) + len(doc) > 2000:
                        raise ValueError("En fazla 2000 sayfa birleştirilebilir.")
                    merged.insert_pdf(doc)
            return save(merged, directory, "birlestirilmis.pdf")
    if len(files) != 1:
        raise ValueError("Bu araç için bir PDF seçin.")
    with open_pdf(files[0], options.get("password", "") if tool == "unlock" else "") as doc:
        if tool == "split":
            if options.get("mode") == "each":
                target = directory / "sayfalar.zip"
                with zipfile.ZipFile(target, "w") as archive:
                    for i in range(len(doc)):
                        with pdf.open() as section:
                            section.insert_pdf(doc, from_page=i, to_page=i)
                            archive.writestr(f"sayfa-{i+1:04}.pdf", section.tobytes(deflate=True))
                return target
            doc.select(page_list(options.get("ranges", ""), len(doc)))
        elif tool == "compress":
            dpi, quality = {"screen": (90, 48), "ebook": (150, 68), "printer": (240, 85)}[options.get("level", "ebook")]
            doc.rewrite_images(dpi_threshold=round(dpi*1.2), dpi_target=dpi, quality=quality, bitonal=False)
            target = save(doc, directory, "sikistirilmis.pdf")
            if target.stat().st_size > files[0].stat().st_size:
                import shutil
                shutil.copyfile(files[0], target)
            return target
        elif tool == "encrypt":
            password = options.get("password", "")
            if not 1 <= len(password.encode()) <= 40:
                raise ValueError("Parola 1–40 bayt uzunluğunda olmalı.")
            return save(doc, directory, "sifreli.pdf", encryption=pdf.PDF_ENCRYPT_AES_256,
                        user_pw=password, owner_pw=password)
        elif tool == "rotate":
            degrees = int(options.get("degrees", 90))
            if degrees not in (90, 180, 270):
                raise ValueError("Geçersiz döndürme açısı.")
            for page in doc:
                page.set_rotation((page.rotation + degrees) % 360)
        elif tool in {"watermark", "numbers"}:
            for i, page in enumerate(doc):
                content = (str(options.get("text", "")).strip() if tool == "watermark" else
                           str(i + int(number(options.get("start", 1), 0, 999999))))
                if not content or len(content) > 180:
                    raise ValueError("Filigran için 1–180 karakter girin.")
                mark(page, content, tool == "watermark", options)
        elif tool == "crop":
            left, top, right, bottom = [number(options.get(k, 0), 0, 10000) for k in ("left", "top", "right", "bottom")]
            for page in doc:
                trim = page.rect + (left, top, -right, -bottom)
                if trim.width < 5 or trim.height < 5:
                    raise ValueError("Kırpma payı sayfadan büyük.")
                bounds = trim * page.derotation_matrix
                origin = page.cropbox.tl
                page.set_cropbox(bounds + (origin.x, origin.y, origin.x, origin.y))
        elif tool == "forms":
            detect_forms(doc)
        elif tool not in {"repair", "unlock"}:
            raise ValueError("Bilinmeyen PDF aracı.")
        names = {"split":"ayrilmis", "unlock":"sifresiz", "repair":"onarilmis", "crop":"kirpilmis",
                 "numbers":"numarali", "watermark":"filigranli", "forms":"form", "rotate":"dondurulmus"}
        return save(doc, directory, names[tool] + ".pdf")
