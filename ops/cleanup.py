"""Remove abandoned document jobs and expired access metadata."""
import os
from pathlib import Path
import shutil
import time

now = int(time.time())
for folder in Path("/tmp").glob("pdf-*"):
    if folder.is_dir() and not folder.is_symlink() and folder.stat().st_mtime < now-3600:
        shutil.rmtree(folder)
if os.getenv("PDF_DATABASE"):
    from accounts import clean, db
    with db() as con:
        clean(con, now)
