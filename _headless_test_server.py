"""
TEMP dev-only helper: runs the Flask app via waitress WITHOUT the pywebview
desktop window, so it can be exercised over plain HTTP during testing in a
sandboxed shell (no real display) without the desktop window's lifecycle
tearing the server down. Not part of the shipped app - delete after QA.
"""
from waitress import serve

from app import create_app
from app.config import SERVER_HOST, SERVER_PORT

app = create_app()
print(f"headless test server on http://127.0.0.1:{SERVER_PORT}", flush=True)
serve(app, host=SERVER_HOST, port=SERVER_PORT, threads=16, channel_timeout=120)
