"""
Cloud / online demo entrypoint (no desktop window).

Used by Render / Railway / any host that runs:
  DEMO_MODE=1 python wsgi.py
"""

import os

from waitress import serve

from app import create_app
from app.config import APP_BUILD, APP_VERSION, DEMO_MODE, SERVER_PORT

app = create_app()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", SERVER_PORT))
    print("=" * 50)
    print("  أسواق المصطفى — نسخة أونلاين")
    print(f"  الإصدار: {APP_VERSION} (build {APP_BUILD})")
    print(f"  DEMO_MODE: {DEMO_MODE}")
    print(f"  المنفذ: {port}")
    print("=" * 50)
    serve(app, host="0.0.0.0", port=port, threads=8, channel_timeout=120)
