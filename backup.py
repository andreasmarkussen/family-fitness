"""Tager en sikker kopi af databasen til data/backup/ og beholder de seneste 30."""
import os
import sqlite3
from datetime import datetime
from pathlib import Path

from app import ROOT, load_env

load_env()
src = Path(os.environ.get("DB_PATH") or ROOT / "data" / "superstars.db")
dst_dir = src.parent / "backup"
dst_dir.mkdir(exist_ok=True)
dst = dst_dir / f"superstars-{datetime.now():%Y%m%d-%H%M}.db"
a, b = sqlite3.connect(src), sqlite3.connect(dst)
a.backup(b)
a.close(); b.close()
for old in sorted(dst_dir.glob("superstars-*.db"))[:-30]:
    old.unlink()
print("Gemt:", dst)
