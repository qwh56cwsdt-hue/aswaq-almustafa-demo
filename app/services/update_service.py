"""Auto-update: check version.json and download updates without losing data."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.request import urlopen

from app.config import APP_BUILD, APP_VERSION, BASE_DIR, UPDATE_CHECK_URL
from app.database import get_setting, set_setting


def get_current_version():
    return {
        "version": APP_VERSION,
        "build": APP_BUILD,
    }


def check_for_updates(url=None):
    url = url or get_setting("update_check_url", UPDATE_CHECK_URL)
    if not url:
        return {"available": False, "message": "رابط التحديث غير مُعدّ"}

    try:
        with urlopen(url, timeout=8) as resp:
            remote = json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        return {"available": False, "message": f"تعذّر الاتصال: {e}"}

    remote_version = remote.get("version", "0.0.0")
    current = APP_VERSION
    available = _version_gt(remote_version, current)

    return {
        "available": available,
        "current_version": current,
        "current_build": APP_BUILD,
        "remote_version": remote_version,
        "download_url": remote.get("download_url", ""),
        "installer_url": remote.get("installer_url", remote.get("download_url", "")),
        "notes": remote.get("notes", ""),
        "release_date": remote.get("release_date", ""),
        "message": remote.get("message", f"إصدار جديد {remote_version} متوفر") if available else "أنت على آخر إصدار",
    }


def _version_gt(v1, v2):
    def parse(v):
        return [int(x) for x in str(v).split(".")[:3]]
    try:
        return parse(v1) > parse(v2)
    except ValueError:
        return str(v1) > str(v2)


def download_update(download_url, progress_callback=None):
    """Download update file to updates/ folder."""
    updates_dir = BASE_DIR / "updates"
    updates_dir.mkdir(exist_ok=True)
    filename = download_url.split("/")[-1] or "AswaqAlMustafa_new.exe"
    dest = updates_dir / filename

    with urlopen(download_url, timeout=120) as resp:
        total = int(resp.headers.get("Content-Length", 0))
        downloaded = 0
        with open(dest, "wb") as f:
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                f.write(chunk)
                downloaded += len(chunk)
                if progress_callback and total:
                    progress_callback(downloaded, total)

    set_setting("pending_update_file", str(dest))
    set_setting("pending_update_version", check_for_updates().get("remote_version", ""))
    return str(dest)


def apply_update(update_file=None):
    """
    Apply update without deleting user data.
    Data lives in data/ folder — never touched.
    Replaces exe and restarts.
    Returns (ok, message, needs_exit). When needs_exit is True the caller
    must terminate this process so Windows can replace the locked .exe.
    """
    import threading
    import time

    update_file = Path(update_file or get_setting("pending_update_file", ""))
    if not update_file.exists():
        return False, "ملف التحديث غير موجود", False

    if getattr(sys, "frozen", False):
        current_exe = Path(sys.executable)
        backup_exe = current_exe.with_suffix(".exe.bak")
        updater_script = BASE_DIR / "updater_helper.bat"
        new_exe = current_exe.with_name("AswaqAlMustafa_new.exe")

        shutil.copy2(current_exe, backup_exe)
        shutil.copy2(update_file, new_exe)

        # Wait long enough for this process to fully exit and release the file lock.
        updater_script.write_text(
            f"""@echo off
chcp 65001 >nul
echo جاري التحديث...
timeout /t 4 /nobreak >nul
move /Y "{new_exe}" "{current_exe}"
if errorlevel 1 (
  echo فشل استبدال الملف — أغلق البرنامج يدوياً ثم انسخ التحديث بجانب مجلد data
  pause
  exit /b 1
)
echo تم التحديث! البيانات محفوظة في مجلد data\\
start "" "{current_exe}"
del "%~f0"
""",
            encoding="utf-8",
        )
        subprocess.Popen(["cmd", "/c", str(updater_script)], creationflags=0x08000000)

        def _force_exit():
            time.sleep(0.8)
            os._exit(0)

        threading.Thread(target=_force_exit, daemon=True).start()
        return True, "سيتم إغلاق البرنامج وتطبيق التحديث الآن...", True
    else:
        return False, "التطبيق يعمل من Python — حدّث الملفات ثم أعد التشغيل من START", False


def refresh_update_cache():
    """
    Run the (network) update check and cache the result in settings.
    Called periodically by a background thread - NOT on every page load -
    so pages never wait on the network to render.
    """
    from datetime import datetime

    result = check_for_updates()
    set_setting("update_available", "1" if result.get("available") else "0")
    set_setting("update_remote_version", result.get("remote_version", ""))
    set_setting("update_message", result.get("message", ""))
    set_setting("update_last_checked", datetime.now().isoformat())
    return result


def get_cached_update_status():
    """Fast, network-free read for the UI badge - safe to call on every page."""
    return {
        "available": get_setting("update_available", "0") == "1",
        "remote_version": get_setting("update_remote_version", ""),
        "message": get_setting("update_message", ""),
        "last_checked": get_setting("update_last_checked", ""),
    }


def get_update_info():
    return {
        **get_current_version(),
        "update_url": get_setting("update_check_url", UPDATE_CHECK_URL),
        "pending_file": get_setting("pending_update_file", ""),
        "pending_version": get_setting("pending_update_version", ""),
    }
