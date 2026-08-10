import os
import sys
from pathlib import Path


def get_base_dir():
    """Where persistent, user-owned files live (data/, backups/, updates/).

    Always next to the .exe so they survive updates. CRITICAL: do not run a
    fresh .exe from an empty folder (e.g. dist/) or it creates a NEW empty
    database and looks like all products vanished — the old data is still in
    the previous folder. Always keep AswaqAlMustafa.exe beside the real data/
    folder, and replace only the .exe when updating.
    """
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent


def get_resource_dir():
    """Where bundled read-only resources live (templates/, static/). When
    frozen with PyInstaller these are unpacked into a temp folder
    (sys._MEIPASS), NOT next to the .exe - using BASE_DIR here would make
    every page fail with TemplateNotFound on a real installed build."""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parent.parent


BASE_DIR = get_base_dir()
RESOURCE_DIR = get_resource_dir()
DATA_DIR = BASE_DIR / "data"
BACKUP_DIR = BASE_DIR / "backups"
DB_PATH = DATA_DIR / "supermarket_data.db"

DATA_DIR.mkdir(parents=True, exist_ok=True)
BACKUP_DIR.mkdir(parents=True, exist_ok=True)

SECRET_KEY = os.environ.get("SECRET_KEY", "aswaq-almustafa-secret-change-in-production")
DEFAULT_CURRENCY = "د.ع"
DEFAULT_STORE_NAME = "أسواق المصطفى"
DEFAULT_ALERT_LEVEL = 5
SERVER_HOST = "0.0.0.0"
SERVER_PORT = int(os.environ.get("PORT", os.environ.get("SERVER_PORT", "5000")))

# Online demo: sample data + banner. Set DEMO_MODE=1 on the host.
DEMO_MODE = os.environ.get("DEMO_MODE", "0").strip().lower() in ("1", "true", "yes", "on")
if DEMO_MODE:
    DEFAULT_STORE_NAME = os.environ.get("DEMO_STORE_NAME", "أسواق المصطفى — تجربة")

APP_VERSION = "1.2.0"
APP_BUILD = "20260810c"
UPDATE_CHECK_URL = os.environ.get(
    "UPDATE_CHECK_URL",
    "https://raw.githubusercontent.com/aswaq-almustafa/releases/main/version.json",
)

# Hybrid sync - configure when cloud server is ready
SYNC_ENABLED = False
SYNC_SERVER_URL = os.environ.get("SYNC_SERVER_URL", "")
SYNC_API_KEY = os.environ.get("SYNC_API_KEY", "")
