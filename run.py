"""
Run Aswaq Al-Mustafa POS as a standalone desktop application.

- Waitress (production-grade WSGI server) serves the app - handles many
  concurrent requests/cashiers reliably, unlike the Flask dev server.
- A native desktop window (pywebview) is the primary UI - not a browser tab.
  Other devices on the same network can still connect via a normal browser
  using the LAN address printed below (the server listens on 0.0.0.0).
- A background thread takes a verified automatic backup every 15 minutes and
  refreshes the (network-free) update-status cache used by every page.

Note on data safety: this interval only controls how often a *disaster-recovery
snapshot* is taken (protects against disk failure / accidental file deletion).
It has nothing to do with everyday data safety - every sale/edit is already
written straight to the real database file on disk the instant it happens
(SQLite commits per-transaction), whether or not the internet is connected and
even if the app is closed a second later. See backup_service.py for details.
"""

import atexit
import socket
import sys
import threading
import time
import webbrowser

from waitress import serve

from app import create_app
from app.config import APP_BUILD, APP_VERSION, BASE_DIR, SERVER_HOST, SERVER_PORT

AUTO_BACKUP_INTERVAL_SECONDS = 15 * 60  # every 15 minutes
UPDATE_CHECK_INTERVAL_SECONDS = 4 * 3600  # every 4 hours

# When packaged as a windowed .exe (console=False) there is no terminal to
# print to - redirect stdout/stderr to a log file so problems are still
# diagnosable instead of silently vanishing.
if getattr(sys, "frozen", False):
    log_dir = BASE_DIR / "data" / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = open(log_dir / "app.log", "a", encoding="utf-8", buffering=1)
    sys.stdout = log_file
    sys.stderr = log_file


def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def start_server(app):
    # threads=16 lets several cashiers/devices hit the server at once without queuing.
    serve(app, host=SERVER_HOST, port=SERVER_PORT, threads=16, channel_timeout=120)


def _do_auto_backup():
    from app.database import set_setting
    from app.services.backup_service import create_backup

    try:
        _path, ok, msg = create_backup(reason="auto")
        if ok:
            from datetime import datetime
            set_setting("last_auto_backup", datetime.now().isoformat())
            print(f"  [نسخ احتياطي تلقائي] {msg}")
        else:
            print(f"  [تحذير نسخ احتياطي] {msg}")
    except Exception as e:
        print(f"  [تحذير نسخ احتياطي] فشل: {e}")


def _do_update_check():
    try:
        from app.services.update_service import refresh_update_cache
        result = refresh_update_cache()
        if result.get("available"):
            print(f"  *** تحديث متوفر: v{result.get('remote_version')} — من الإعدادات > التحديثات ***")
    except Exception:
        pass


def background_maintenance():
    """Runs for the whole lifetime of the app: periodic backups + update checks."""
    time.sleep(10)  # let the server finish booting first
    _do_auto_backup()
    _do_update_check()

    last_backup = time.monotonic()
    last_update_check = time.monotonic()
    while True:
        time.sleep(60)
        now = time.monotonic()
        if now - last_backup >= AUTO_BACKUP_INTERVAL_SECONDS:
            _do_auto_backup()
            last_backup = now
        if now - last_update_check >= UPDATE_CHECK_INTERVAL_SECONDS:
            _do_update_check()
            last_update_check = now


def backup_on_exit():
    # Flush SQLite WAL into the main file first so nothing is left pending,
    # then take a verified snapshot. Closing the app never wipes sales data -
    # every sale already committed to disk; this only adds a second safety net.
    print("\nجاري تأمين البيانات قبل الإغلاق...")
    try:
        from app.database import checkpoint_wal
        checkpoint_wal()
        print("  [قاعدة البيانات] تم حفظ كل التغييرات على القرص")
    except Exception as e:
        print(f"  [تحذير قاعدة البيانات] {e}")
    print("جاري إنشاء نسخة احتياطية قبل الإغلاق...")
    _do_auto_backup()


if __name__ == "__main__":
    app = create_app()
    local_ip = get_local_ip()
    url = f"http://127.0.0.1:{SERVER_PORT}"

    print("=" * 50)
    print("  أسواق المصطفى - نظام الكاشير")
    print(f"  الإصدار: {APP_VERSION} (build {APP_BUILD})")
    print("=" * 50)
    print(f"  محلي:    {url}")
    print(f"  الشبكة:  http://{local_ip}:{SERVER_PORT}  (لأجهزة أخرى بنفس الشبكة)")
    print("  المستخدم: admin | كلمة المرور: admin123")
    print("=" * 50)

    atexit.register(backup_on_exit)

    threading.Thread(target=start_server, args=(app,), daemon=True).start()
    threading.Thread(target=background_maintenance, daemon=True).start()

    time.sleep(1.2)  # give the server a moment to bind before opening the window

    def _fallback_to_browser(reason):
        # The server keeps running either way (it's on its own daemon thread) -
        # this only decides how the UI is shown, so a window failure never
        # takes the whole POS system down with it.
        print(f"  تعذّر فتح نافذة التطبيق ({reason}) — سيتم الفتح بالمتصفح العادي بدلاً من ذلك.")
        webbrowser.open(url)
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            pass

    # Whether the native window *actually rendered on screen* at any point -
    # this used to be guessed from how long webview.start() took to return
    # (elapsed < 12s => "never really opened"), but that is fragile: a window
    # that silently fails to render can just as easily hang for a minute
    # before webview.start() gives up and returns, which would previously be
    # misread as "the user closed a real window" and quietly shut down the
    # entire server (killing POS access for every device on the network, with
    # zero error shown to anyone). pywebview's own "shown" event is a direct,
    # reliable signal instead of a time-based guess.
    window_shown = {"value": False}
    window_start_time = time.monotonic()
    try:
        import webview

        window = webview.create_window(
            "أسواق المصطفى - نظام الكاشير",
            url,
            width=1360,
            height=840,
            min_size=(1100, 700),
            text_select=True,
        )
        window.events.shown += lambda: window_shown.update(value=True)
        webview.start()
    except Exception as e:
        _fallback_to_browser(str(e))
        raise SystemExit(0)

    elapsed = time.monotonic() - window_start_time
    print(f"  [تشخيص] نافذة سطح المكتب انتهت بعد {elapsed:.1f} ثانية (ظهرت فعلياً: {window_shown['value']})")
    if not window_shown["value"]:
        _fallback_to_browser("النافذة لم تظهر فعلياً على الشاشة")
