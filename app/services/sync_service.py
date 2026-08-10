"""Hybrid sync service - queues changes locally, syncs when online."""

import json
from datetime import datetime

import requests

from app.config import SYNC_API_KEY, SYNC_ENABLED, SYNC_SERVER_URL
from app.database import get_db, get_setting, set_setting


def is_sync_enabled():
    return get_setting("sync_enabled", "0") == "1" or SYNC_ENABLED


def get_pending_count():
    with get_db() as conn:
        return conn.execute(
            "SELECT COUNT(*) as c FROM sync_queue WHERE synced_at IS NULL"
        ).fetchone()["c"]


def sync_pending():
    if not is_sync_enabled():
        return {"success": False, "message": "المزامنة معطّلة"}

    server_url = get_setting("sync_server_url", SYNC_SERVER_URL)
    if not server_url:
        return {"success": False, "message": "رابط السيرفر غير مُعدّ"}

    synced = 0
    errors = []

    with get_db() as conn:
        pending = conn.execute(
            "SELECT * FROM sync_queue WHERE synced_at IS NULL ORDER BY id LIMIT 100"
        ).fetchall()

        for row in pending:
            try:
                payload = {
                    "table": row["table_name"],
                    "record_id": row["record_id"],
                    "operation": row["operation"],
                    "data": json.loads(row["data"]) if row["data"] else None,
                }
                headers = {"Authorization": f"Bearer {SYNC_API_KEY}"} if SYNC_API_KEY else {}
                resp = requests.post(
                    f"{server_url.rstrip('/')}/api/sync",
                    json=payload,
                    headers=headers,
                    timeout=10,
                )
                if resp.status_code == 200:
                    conn.execute(
                        "UPDATE sync_queue SET synced_at = ? WHERE id = ?",
                        (datetime.now().isoformat(), row["id"]),
                    )
                    synced += 1
                else:
                    errors.append(f"#{row['id']}: HTTP {resp.status_code}")
            except requests.RequestException as e:
                errors.append(str(e))
                break

    set_setting("last_sync_at", datetime.now().isoformat())
    set_setting("last_sync_count", str(synced))

    if errors:
        return {"success": False, "synced": synced, "errors": errors}
    return {"success": True, "synced": synced, "message": f"تمت مزامنة {synced} سجل"}
