import base64
from collections import defaultdict
import io
import math
import re

from PIL import Image
import pymupdf as pdf

from pdf_tools import font_path, number, open_pdf, save


def geometry(rect):
    return dict(x=rect.x0, y=rect.y0, w=rect.width, h=rect.height)


def inventory(page):
    objects = {}
    def add(key, kind, box, source, **style):
        rect = pdf.Rect(box)
        if rect.is_infinite or rect.is_empty or not rect.intersects(page.rect):
            return
        item = dict(id=key, type=kind, **geometry(rect), **style)
        objects[key] = (item, source, rect)

    for block in page.get_text("dict")["blocks"]:
        if block["type"] == 1:
            add(f"i{block['number']}", "image", block["bbox"], block)
        elif block["type"] == 0:
            for n, line in enumerate(block["lines"]):
                for j, span in enumerate(line["spans"]):
                    if span["text"].strip():
                        add(f"t{block['number']}-{n}-{j}", "text", span["bbox"],
                            {**span, "dir": line["dir"]}, text=span["text"], size=span["size"],
                            color=f"#{span['color'] & 0xffffff:06x}",
                            baseline=span["origin"][1]-span["bbox"][1],
                            originX=span["origin"][0]-span["bbox"][0],
                            angle=math.degrees(math.atan2(line["dir"][1], line["dir"][0])),
                            bold=bool(span["flags"] & 16), italic=bool(span["flags"] & 2),
                            family="monospace" if span["flags"] & 8 else
                                   "serif" if span["flags"] & 4 else "Arial, sans-serif")
    for i, draw in enumerate(page.get_drawings()):
        rect = pdf.Rect(draw["rect"])
        pad = max(.7, (draw.get("width") or 0) * .5)
        if rect.width < 1 or rect.height < 1:
            rect += (-pad, -pad, pad, pad)
        add(f"d{i}", "drawing", rect, draw)
    for widget in page.widgets() or []:
        if widget.field_type == pdf.PDF_WIDGET_TYPE_TEXT:
            add(f"f{widget.xref}", "field", widget.rect, widget, name=widget.field_name,
                text=widget.field_value or "")
    return objects


def decoded_image(data):
    if not isinstance(data, str) or not re.match(r"^data:image/(png|jpeg|jpg|webp);base64,", data):
        raise ValueError("PNG, JPEG veya WebP görseli seçin.")
    raw = base64.b64decode(data.split(",", 1)[1], validate=True)
    with Image.open(io.BytesIO(raw)) as im:
        if im.width * im.height > 32_000_000:
            raise ValueError("Görsel çözünürlüğü çok yüksek.")
        output = io.BytesIO()
        im.convert("RGBA" if "A" in im.getbands() or "transparency" in im.info else "RGB").save(output, "PNG")
        return output.getvalue()


def destination(item, page):
    x = number(item["x"], -page.rect.width, page.rect.width)
    y = number(item["y"], -page.rect.height, page.rect.height)
    w = number(item["w"], .05, 2 * page.rect.width)
    h = number(item["h"], .05, 2 * page.rect.height)
    rect = pdf.Rect(x, y, x+w, y+h)
    if not rect.intersects(page.rect):
        raise ValueError("Nesne sayfanın dışında kalıyor.")
    return rect


def transform(a, b):
    return pdf.Matrix(1, 0, 0, 1, -a.x0, -a.y0) * pdf.Matrix(b.width/a.width, b.height/a.height) * pdf.Matrix(1, 0, 0, 1, b.x0, b.y0)


def insert_text(page, dest, item, original):
    text = str(item.get("text", ""))[:16000]
    if not text:
        return
    size = number(item.get("size", 14), 1, 1000)
    color = str(item.get("color", "#222222"))
    if not re.fullmatch(r"#[a-fA-F0-9]{6}", color):
        raise ValueError("Geçersiz metin rengi.")
    rgb = tuple(int(color[n:n+2], 16)/255 for n in (1,3,5))
    source = original[1] if original else {}
    flags = source.get("flags", 0)
    path = font_path(flags & 16, flags & 2, flags & 4, flags & 8)
    font_name = "Edit" + str(flags) if path else "helv"
    # Keep the original embedded face when its encoding covers the replacement text.
    if source:
        for xref, ext, _, base, *_ in page.get_fonts(full=True):
            if xref and ext in ("ttf", "otf", "cff") and base.split("+")[-1] == source["font"].split("+")[-1]:
                try:
                    binary = page.parent.extract_font(xref)[3]
                    candidate = pdf.Font(fontbuffer=binary)
                    if all(candidate.has_glyph(ord(ch)) for ch in text if ch.isprintable()):
                        font_name = f"Orig{xref}"
                        page.insert_font(fontname=font_name, fontbuffer=binary)
                        path = None
                        break
                except (ValueError, RuntimeError):
                    continue
    direction = source.get("dir", (1,0))
    angle = math.degrees(math.atan2(-direction[1], direction[0]))
    # The browser measures new text at its current point size. A longer replacement
    # grows its selection rectangle without also stretching the text on export.
    natural_w = number(item.get("naturalW", original[2].width if original else dest.width), .01, 100000000)
    natural_h = number(item.get("naturalH", original[2].height if original else dest.height), .01, 100000000)
    sx, sy = dest.width/natural_w, dest.height/natural_h
    if original:
        offset = pdf.Point(source["origin"]) - original[2].tl
        if "naturalH" in item:
            offset.y *= size / source["size"]
    else:
        offset = pdf.Point(0, min(size, natural_h*.85))
    anchor = dest.tl + pdf.Point(offset.x*sx, offset.y*sy)
    matrix = pdf.Matrix(angle) * pdf.Matrix(sx, sy)
    lines = text.splitlines() or [text]
    for i, line in enumerate(lines):
        point = anchor + pdf.Point(-direction[1]*sx, direction[0]*sy) * (1.2*size*i)
        page.insert_text(point, line, fontsize=size, fontname=font_name, fontfile=path, color=rgb,
                         morph=(point, matrix))


def insert_drawing(page, original, dest):
    item, src, rect = original
    matrix = transform(rect, dest)
    shape = page.new_shape()
    for cmd in src["items"]:
        op, *args = cmd
        if op == "l":
            shape.draw_line(args[0]*matrix, args[1]*matrix)
        elif op == "re":
            shape.draw_rect(args[0]*matrix)
        elif op == "qu":
            shape.draw_quad(args[0]*matrix)
        elif op == "c":
            shape.draw_bezier(*(p*matrix for p in args))
    shape.finish(color=src.get("color"), fill=src.get("fill"), width=src.get("width") or 0,
                 dashes=src.get("dashes"), lineCap=max(src.get("lineCap") or (0,)),
                 lineJoin=int(src.get("lineJoin") or 0), closePath=bool(src.get("closePath")),
                 even_odd=bool(src.get("even_odd")), fill_opacity=src.get("fill_opacity") if src.get("fill_opacity") is not None else 1,
                 stroke_opacity=src.get("stroke_opacity") if src.get("stroke_opacity") is not None else 1)
    shape.commit()


def insert_image(page, original, item, rect):
    if item.get("data"):
        page.insert_image(rect, stream=decoded_image(item["data"]), keep_proportion=False)
        return
    if not original:
        raise ValueError("Görsel verisi eksik.")
    src = original[1]
    kwargs = {"stream": src["image"]}
    if src.get("mask"):
        kwargs["mask"] = src["mask"]
    page.insert_image(rect, keep_proportion=False, **kwargs)
    # Preserve the source image's local orientation, including mirrored images.
    image_to_page = pdf.Matrix(src["transform"]) * transform(original[2], rect)
    flip = pdf.Matrix(1, 0, 0, -1, 0, 1)
    mapping = flip * image_to_page * ~page.transformation_matrix
    xref = page.get_contents()[-1]
    stream = page.parent.xref_stream(xref)
    values = " ".join(f"{value:.8f}" for value in mapping).encode()
    pattern = rb"[-+.\d]+(?:\s+[-+.\d]+){5}\s+cm"
    page.parent.update_stream(xref, re.sub(pattern, values+b" cm", stream, count=1))


def remove_originals(page, removals, inventory_):
    if any(ann.type[0] == pdf.PDF_ANNOT_REDACT for ann in page.annots() or []):
        raise ValueError("Bu sayfada bekleyen karartma işaretleri var. Önce karartmaları sonuçlandırın.")
    for kind in ("text", "image", "drawing"):
        targets = [obj for obj in removals if obj[0]["type"] == kind]
        if not targets:
            continue
        target_ids = {obj[0]["id"] for obj in targets}
        others = [obj[2] for key, obj in inventory_.items() if obj[0]["type"] == kind and key not in target_ids]
        regions = []
        for item, source, rect in targets:
            if kind == "text":
                # A narrow center band avoids removing characters on adjacent lines.
                if abs(source["dir"][0]) > .98:
                    middle = (rect.y0 + rect.y1)/2
                    region = pdf.Rect(rect.x0+.01, middle-.15, rect.x1-.01, middle+.15)
                else:
                    region = rect
                if any(region.intersects(other) for other in others):
                    raise ValueError("Üst üste gelen metinler bağımsız seçilemedi.")
            elif kind == "drawing":
                # Only paths fully covered by the redaction are removed.
                pad = max(1, (source.get("width") or 0)*5)
                region = rect + (-pad, -pad, pad, pad)
                if any(region.contains(other) for other in others):
                    raise ValueError("İç içe çizimler bağımsız seçilemedi.")
            else:
                region = None
                for dx in (.5, .05, .95, .25, .75):
                    for dy in (.5, .05, .95, .25, .75):
                        x,y = rect.x0+rect.width*dx, rect.y0+rect.height*dy
                        probe = pdf.Rect(x-.01, y-.01, x+.01, y+.01)
                        if not any(probe.intersects(other) for other in others):
                            region = probe
                            break
                    if region:
                        break
                if not region:
                    raise ValueError("Tamamen örtüşen görseller bağımsız seçilemedi.")
            regions.append(region)
        for region in regions:
            page.add_redact_annot(region, fill=False, cross_out=False)
        page.apply_redactions(images=1 if kind=="image" else 0, graphics=1 if kind=="drawing" else 0,
                              text=0 if kind=="text" else 1)


def apply_edits(page, objects, changes, folder):
    edits = []
    removals = []
    for change in changes:
        original = objects.get(change.get("id"))
        action = change.get("action")
        if action not in ("add","update","delete") or (action != "add" and not original):
            raise ValueError("Düzenlenecek nesne bulunamadı. Belgeyi tekrar açın.")
        item = {**(original[0] if original else {}), **change}
        if original and item["type"] != original[0]["type"]:
            raise ValueError("Geçersiz nesne türü.")
        if original and item["type"] != "field":
            removals.append(original)
        edits.append((item, original))
    if removals:
        remove_originals(page, removals, objects)
    for item, original in edits:
        kind = item["type"]
        if item["action"] == "delete":
            if kind == "field":
                page.delete_widget(original[1])
            continue
        dest = destination(item, page)
        if kind == "image":
            insert_image(page, original, item, dest)
        elif kind == "drawing" and original:
            insert_drawing(page, original, dest)
        elif kind == "text":
            insert_text(page, dest, item, original)
        elif kind == "field":
            widget = original[1] if original else pdf.Widget()
            widget.rect = dest
            widget.field_name = str(item.get("name") or "Alan")[:140]
            widget.field_value = str(item.get("text") or "")[:12000]
            if original:
                widget.update()
            else:
                widget.field_type = pdf.PDF_WIDGET_TYPE_TEXT
                widget.text_fontsize = 0
                widget.border_color = (.42,.44,.47)
                widget.border_width = .6
                page.add_widget(widget)
        else:
            raise ValueError("Desteklenmeyen nesne türü.")


def page_inventory(doc, index, objects):
    """Batch edit handles for nearby pages, without rasterizing those pages."""
    group = {}
    count = 0
    start = max(0, index - 2)
    # Prioritize the requested page, then both directions around the viewport.
    order = [index, *range(index - 1, start - 1, -1), *range(index + 1, min(start + 16, len(doc)))]
    for n in order:
        if n == index:
            items = objects
        else:
            neighbor = doc[n]
            neighbor.remove_rotation()
            items = inventory(neighbor)
        group[n] = [entry[0] for entry in items.values()]
        count += len(items)
        if count >= 3500:
            break
    return group


def editor_result(tool, path, options, directory):
    with open_pdf(path, options.get("password","")) as doc:
        changes = options.get("changes", [])
        if not isinstance(changes, list) or len(changes) > 3000:
            raise ValueError("Düzenleme sayısı sınırı aşıyor.")
        grouped = defaultdict(list)
        for change in changes:
            index = int(number(change["page"], 0, len(doc)-1))
            grouped[index].append(change)
        if tool == "editor-page":
            index = int(number(options.get("page", 0), 0, len(doc)-1))
            page = doc[index]
            page.remove_rotation()
            objects = inventory(page)
            if options.get("batch") == "metadata":
                return {"group": page_inventory(doc, index, objects)}
            extra = {}
            if options.get("batch") == "open":
                extra["layout"] = [[p.rect.width, p.rect.height] for p in doc]
                extra["group"] = page_inventory(doc, index, objects)
                # The first page already has its object list in the normal response.
                del extra["group"][index]
            if grouped[index]:
                apply_edits(page, objects, grouped[index], directory)
                page = doc.reload_page(page)
            scale = min(2, 1650/max(page.rect.width,page.rect.height))
            pix = page.get_pixmap(matrix=pdf.Matrix(scale,scale), alpha=False)
            preview = "data:image/png;base64," + base64.b64encode(pix.tobytes("png")).decode()
            return dict(pages=len(doc), width=page.rect.width, height=page.rect.height, preview=preview,
                        objects=[item[0] for item in objects.values()], **extra)
        for index, changes_on_page in grouped.items():
            page = doc[index]
            page.remove_rotation()
            apply_edits(page, inventory(page), changes_on_page, directory)
        return save(doc, directory, "duzenlenmis.pdf", encryption=pdf.PDF_ENCRYPT_KEEP)
