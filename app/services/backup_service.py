"""Backup, restore, and portability - the last line of defense against data loss."""

import shutil
import sqlite3
import threading
import uuid
import zipfile
from datetime import datetime
from pathlib import Path

from app.config import BACKUP_DIR, DB_PATH, BASE_DIR, DATA_DIR

MAX_AUTO_BACKUPS = 200  # auto-backups run every 15 min (run.py) -> ~2 rolling days of history
MAX_MANUAL_BACKUPS = 100  # manual/forced backups (and ones before risky actions) kept longer

# Several things can ask for a backup at almost the same moment (the periodic
# background thread, the on-exit handler, a manual click, a reset/update
# guard). Without this lock two backups could race on the same temp file and
# fail with a WinError 32 file-lock - serialize them instead, and the second
# caller just gets the same fresh backup the first one already made.
_backup_lock = threading.Lock()


def create_backup(include_settings=True, reason="manual"):
    """
    Create a verified backup. Uses SQLite's own backup API (safe even while
    the app is running/writing - avoids copying a half-written file) then
    zips it up. Runs an integrity check on the copy before keeping it.
    Returns (zip_path, ok, message).
    """
    with _backup_lock:
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        prefix = "auto" if reason == "auto" else "backup"
        zip_path = BACKUP_DIR / f"{prefix}_{timestamp}.zip"
        if zip_path.exists():
            # Same-second collision on the filename itself (not just the temp
            # file) - make it unique rather than overwrite/skip silently.
            zip_path = BACKUP_DIR / f"{prefix}_{timestamp}_{uuid.uuid4().hex[:6]}.zip"

        tmp_db = BACKUP_DIR / f".tmp_{timestamp}_{uuid.uuid4().hex[:8]}.db"
        try:
            if DB_PATH.exists():
                src = sqlite3.connect(DB_PATH)
                dst = sqlite3.connect(tmp_db)
                src.backup(dst)  # safe online backup, consistent snapshot
                dst.close()
                src.close()

                dst_check = sqlite3.connect(tmp_db)
                result = dst_check.execute("PRAGMA integrity_check").fetchone()[0]
                dst_check.close()
                if result != "ok":
                    tmp_db.unlink(missing_ok=True)
                    return None, False, f"فشل فحص سلامة النسخة: {result}"

            with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
                if tmp_db.exists():
                    zf.write(tmp_db, "supermarket_data.db")
                settings_dir = BASE_DIR / "data"

                if include_settings and settings_dir.exists():
                    for f in settings_dir.glob("*"):
                        if f.is_file() and f.name != "supermarket_data.db":
                            zf.write(f, f"data/{f.name}")
        finally:
            tmp_db.unlink(missing_ok=True)

        _rotate_backups(prefix, MAX_AUTO_BACKUPS if reason == "auto" else MAX_MANUAL_BACKUPS)
        return str(zip_path), True, "تم إنشاء نسخة احتياطية سليمة"


def _rotate_backups(prefix, keep):
    files = sorted(BACKUP_DIR.glob(f"{prefix}_*.zip"), key=lambda p: p.stat().st_mtime, reverse=True)
    for old in files[keep:]:
        try:
            old.unlink()
        except OSError:
            pass


def ensure_backup_before(reason="risky_operation"):
    """Force a fresh, verified backup before any destructive action. Returns (path, ok, msg)."""
    return create_backup(reason=reason)


def restore_backup(zip_path):
    zip_path = Path(zip_path)
    if not zip_path.exists():
        return False, "ملف النسخة الاحتياطية غير موجود"

    if DB_PATH.exists():
        shutil.copy(DB_PATH, DB_PATH.with_suffix(".db.bak"))

    temp = BASE_DIR / "data_restore_temp"
    shutil.rmtree(temp, ignore_errors=True)
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(temp)

    restored_db = temp / "supermarket_data.db"
    if not restored_db.exists():
        restored_db = temp / "data" / "supermarket_data.db"
    if not restored_db.exists():
        found = list(temp.rglob("supermarket_data.db"))
        restored_db = found[0] if found else None

    if not restored_db or not Path(restored_db).exists():
        shutil.rmtree(temp, ignore_errors=True)
        return False, "ملف النسخة لا يحتوي قاعدة بيانات صالحة"

    # Reject empty snapshots so we don't replace a good DB with nothing.
    if Path(restored_db).stat().st_size < 2048:
        shutil.rmtree(temp, ignore_errors=True)
        return False, "هذه النسخة فارغة أو تالفة (صغيرة جداً). اختر نسخة أكبر وأقدم."

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy(restored_db, DB_PATH)
    # Drop stale WAL so the restored DB is what the app opens next.
    for suffix in ("-wal", "-shm"):
        side = Path(str(DB_PATH) + suffix)
        if side.exists():
            try:
                side.unlink()
            except OSError:
                pass
    shutil.rmtree(temp, ignore_errors=True)
    return True, "تم استعادة النسخة الاحتياطية — أعد تشغيل البرنامج الآن"


def export_portable_package(output_path=None):
    """Full portable package for moving to another laptop."""
    if output_path is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = BACKUP_DIR / f"aswaq_portable_{timestamp}.zip"
    else:
        output_path = Path(output_path)

    with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as zf:
        if DB_PATH.exists():
            zf.write(DB_PATH, "data/supermarket_data.db")
        readme = (
            "أسواق المصطفى - حزمة نقل\n"
            "1. ثبّت AswaqAlMustafa.exe على الجهاز الجديد\n"
            "2. من الإعدادات > استعادة نسخة > اختر هذا الملف\n"
            "أو انسخ مجلد data/ بجانب البرنامج"
        )
        zf.writestr("README.txt", readme.encode("utf-8"))

    return str(output_path)


def check_database_integrity():
    import sqlite3
    conn = sqlite3.connect(DB_PATH)
    result = conn.execute("PRAGMA integrity_check").fetchone()[0]
    conn.close()
    return result == "ok", result
