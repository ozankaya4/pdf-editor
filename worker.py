import json
from pathlib import Path
import sys
import traceback
import zipfile

import pymupdf as pdf

from pdf_tools import process_pdf
from editor import editor_result


def convert_tool(tool, files, options):
    extensions = {"docx": "word", "doc": "word", "pptx": "powerpoint", "ppt": "powerpoint",
                  "md": "markdown", "markdown": "markdown", "xlsx": "excel", "xls": "excel",
                  "jpg": "jpg", "jpeg": "jpg", "png": "jpg", "webp": "jpg", "html": "html", "htm": "html"}
    if tool == "scan":
        return "jpg-to-pdf"
    if tool == "convert":
        target = options.get("target")
        if target == "pdf":
            return extensions.get(files[0].suffix[1:], "") + "-to-pdf"
        return "pdf-to-" + extensions.get(target, "")
    return tool


def main(directory):
    tool, names, options = json.loads((directory / "request.json").read_bytes())
    files = [directory / name for name in names]
    try:
        for file in files:
            if file.stat().st_size == 0:
                raise ValueError("Dosya boş.")
            if zipfile.is_zipfile(file):
                with zipfile.ZipFile(file) as archive:
                    if sum(item.file_size for item in archive.infolist()) > 220 * 1024**2:
                        raise ValueError("Belgenin açılmış boyutu sınırı aşıyor.")
        tool = convert_tool(tool, files, options)
        if tool.startswith("editor-"):
            result = editor_result(tool, files[0], options, directory)
        elif "-to-" in tool or tool in {"pdfa", "ocr"}:
            from conversions import convert
            result = convert(tool, files, options, directory)
        else:
            result = process_pdf(tool, files, options, directory)
        payload = result if isinstance(result, dict) else {"name": result.name}
    except ValueError as error:
        payload = {"error": str(error)[:320] or "Belge veya işlem ayarları geçersiz."}
    except (pdf.FileDataError, RuntimeError, OSError, KeyError, TypeError, IndexError):
        traceback.print_exc(limit=3)
        payload = {"error": "Belge işlenemedi. Dosya biçimini, parolayı ve işlem ayarlarını kontrol edin."}
    (directory / "response.json").write_text(json.dumps(payload, allow_nan=False))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
