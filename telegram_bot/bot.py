"""
بوت تيليجرام مستقل لتقارير أسواق المصطفى.
لا يعدّل برنامج الكاشير — يقرأ قاعدة البيانات للقراءة فقط.
يدعم قائمة مصرّحين يمكن للمدير إدارتها من داخل تيليجرام.
"""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from datetime import datetime
from pathlib import Path

import requests

from pdf_export import (
    pdf_debts,
    pdf_low_stock,
    pdf_prices,
    pdf_sales_today,
    pdf_today_pack,
)

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config.json"
API = "https://api.telegram.org/bot{token}/{method}"


CFG = {}
OFFSET = 0
_last_daily_key = ""
_config_lock = threading.Lock()


def load_config():
    if not CONFIG_PATH.exists():
        example = BASE_DIR / "config.example.json"
        raise SystemExit(
            f"ملف الإعدادات غير موجود.\n"
            f"انسخ {example.name} إلى config.json وعدّل التوكن."
        )
    with open(CONFIG_PATH, encoding="utf-8") as f:
        raw = json.load(f)

    token = (raw.get("bot_token") or "").strip()
    if not token or token.startswith("PUT_"):
        raise SystemExit("ضع bot_token الحقيقي داخل config.json")

    # Normalize authorized users map: { "chat_id": {"name": "...", "phone": "..."} }
    users = {}
    raw_users = raw.get("allowed_users") or {}
    if isinstance(raw_users, dict):
        for k, v in raw_users.items():
            cid = str(int(k))
            if isinstance(v, dict):
                users[cid] = {
                    "name": v.get("name") or cid,
                    "phone": v.get("phone") or "",
                }
            else:
                users[cid] = {"name": str(v), "phone": ""}
    for x in raw.get("allowed_chat_ids") or []:
        cid = str(int(x))
        users.setdefault(cid, {"name": cid, "phone": ""})

    admins = {str(int(x)) for x in (raw.get("admin_chat_ids") or [])}
    if not admins and users:
        # First authorized user becomes admin if none set.
        admins.add(next(iter(users.keys())))

    db_path = Path(raw.get("db_path") or "../data/supermarket_data.db")
    if not db_path.is_absolute():
        db_path = (BASE_DIR / db_path).resolve()

    return {
        "bot_token": token,
        "allowed_users": users,
        "admin_chat_ids": admins,
        "db_path": db_path,
        "daily_hour": int(raw.get("daily_hour", 21)),
        "daily_minute": int(raw.get("daily_minute", 0)),
        "currency": raw.get("currency") or "د.ع",
        "bot_username": raw.get("bot_username") or "",
    }


def save_config():
    with _config_lock:
        payload = {
            "bot_token": CFG["bot_token"],
            "bot_username": CFG.get("bot_username") or "",
            "admin_chat_ids": sorted(int(x) for x in CFG["admin_chat_ids"]),
            "allowed_users": {
                k: {"name": v.get("name") or k, "phone": v.get("phone") or ""}
                for k, v in sorted(CFG["allowed_users"].items(), key=lambda i: int(i[0]))
            },
            "allowed_chat_ids": sorted(int(x) for x in CFG["allowed_users"].keys()),
            # Keep portable relative path so moving the folder next to data/ works.
            "db_path": "../data/supermarket_data.db",
            "daily_hour": CFG["daily_hour"],
            "daily_minute": CFG["daily_minute"],
            "currency": CFG["currency"],
        }
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)


def money(amount):
    try:
        return f"{float(amount or 0):,.0f} {CFG['currency']}"
    except (TypeError, ValueError):
        return f"0 {CFG['currency']}"


def tg(method, **params):
    url = API.format(token=CFG["bot_token"], method=method)
    resp = requests.post(url, data=params, timeout=60)
    resp.raise_for_status()
    data = resp.json()
    if not data.get("ok"):
        raise RuntimeError(data)
    return data.get("result")


def main_keyboard():
    # Plain Arabic labels (more reliable than /commands on reply keyboard).
    keyboard = {
        "keyboard": [
            [{"text": "ملخص"}, {"text": "مبيعات"}, {"text": "ديون"}],
            [{"text": "نواقص"}, {"text": "اسعار"}, {"text": "ملفات PDF"}],
            [{"text": "ملف اليوم"}, {"text": "ملف مبيعات"}, {"text": "ملف ديون"}],
            [{"text": "ملف اسعار"}, {"text": "ملف نواقص"}, {"text": "مصرحين"}],
            [{"text": "مساعدة"}],
        ],
        "resize_keyboard": True,
        "is_persistent": True,
    }
    return json.dumps(keyboard, ensure_ascii=False)


def clear_and_set_keyboard():
    """Force-replace any old Telegram keyboard cached on the client."""
    return json.dumps({"remove_keyboard": True, "selective": False})


def send(chat_id, text, with_menu=True, reset_keyboard=False):
    text = (text or "").strip()
    if len(text) > 4000:
        text = text[:3990] + "\n…"
    if reset_keyboard and with_menu and allowed(chat_id):
        # First drop old keyboard, then send fresh menu.
        tg(
            "sendMessage",
            chat_id=chat_id,
            text="جاري تحديث القائمة...",
            reply_markup=clear_and_set_keyboard(),
        )
    params = {"chat_id": chat_id, "text": text}
    if with_menu and allowed(chat_id):
        params["reply_markup"] = main_keyboard()
    return tg("sendMessage", **params)


def send_document(chat_id, pdf_bytes, filename, caption=""):
    url = API.format(token=CFG["bot_token"], method="sendDocument")
    files = {"document": (filename, pdf_bytes, "application/pdf")}
    data = {"chat_id": str(chat_id), "caption": caption[:1000]}
    if allowed(chat_id):
        data["reply_markup"] = main_keyboard()
    resp = requests.post(url, data=data, files=files, timeout=120)
    resp.raise_for_status()
    payload = resp.json()
    if not payload.get("ok"):
        raise RuntimeError(payload)
    return payload.get("result")


def send_pdf(chat_id, builder):
    """builder(conn) -> (pdf_bytes, filename)"""
    send(chat_id, "جاري تجهيز ملف PDF...")
    with open_db() as conn:
        pdf_bytes, filename = builder(conn, CFG["currency"])
    send_document(chat_id, pdf_bytes, filename, caption=f"📄 {filename}")


def allowed(chat_id):
    return str(int(chat_id)) in CFG["allowed_users"]


def is_admin(chat_id):
    return str(int(chat_id)) in CFG["admin_chat_ids"]


def open_db():
    db = CFG["db_path"]
    if not db.exists():
        raise FileNotFoundError(f"قاعدة البيانات غير موجودة: {db}")
    conn = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True, timeout=5)
    conn.row_factory = sqlite3.Row
    return conn


def _product_active_sql(conn):
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(products)")}
    sql = "is_active=1"
    if "deleted_at" in cols:
        sql += " AND IFNULL(deleted_at,'')=''"
    return sql


def report_summary():
    win = "datetime(created_at) >= datetime('now', 'localtime', '-1 day')"
    with open_db() as conn:
        sales = conn.execute(
            f"""SELECT COUNT(*) AS cnt,
                       COALESCE(SUM(total_amount),0) AS total,
                       COALESCE(SUM(cash_amount),0) AS cash,
                       COALESCE(SUM(installment_amount),0) AS debt
                FROM invoices
                WHERE status='completed' AND {win}"""
        ).fetchone()
        pays = conn.execute(
            """SELECT COALESCE(SUM(amount),0) AS v FROM installment_payments
               WHERE datetime(created_at) >= datetime('now', 'localtime', '-1 day')"""
        ).fetchone()["v"]
        debts = conn.execute(
            """SELECT COUNT(*) AS cnt, COALESCE(SUM(remaining),0) AS remaining
               FROM installment_accounts
               WHERE status='active' AND remaining>0"""
        ).fetchone()
        active = _product_active_sql(conn)
        low = conn.execute(
            f"SELECT COUNT(*) AS cnt FROM products WHERE {active} AND stock<=alert_level"
        ).fetchone()
        products = conn.execute(
            f"SELECT COUNT(*) AS cnt FROM products WHERE {active}"
        ).fetchone()

    return (
        f"📊 ملخص أسواق المصطفى\n"
        f"⏱ آخر 24 ساعة — {datetime.now():%Y-%m-%d %H:%M}\n\n"
        f"🧾 فواتير: {sales['cnt']}\n"
        f"💰 مبيعات: {money(sales['total'])}\n"
        f"   نقد: {money(sales['cash'])}\n"
        f"   دين: {money(sales['debt'])}\n"
        f"💵 تسديدات قبض: {money(pays)}\n\n"
        f"👤 ديون قائمة: {debts['cnt']} زبون\n"
        f"📉 متبقي الديون: {money(debts['remaining'])}\n\n"
        f"📦 منتجات نشطة: {products['cnt']}\n"
        f"⚠️ نواقص/تحت الحد: {low['cnt']}\n\n"
        f"للكشف الكامل PDF: /ملف_اليوم"
    )


def report_sales():
    today = datetime.now().strftime("%Y-%m-%d")
    with open_db() as conn:
        rows = conn.execute(
            """SELECT invoice_number, total_amount, payment_type, created_at,
                      COALESCE((SELECT name FROM customers c WHERE c.id=i.customer_id),'زبون نقدي') AS customer
               FROM invoices i
               WHERE status='completed' AND date(created_at)=date(?)
               ORDER BY created_at DESC LIMIT 25""",
            (today,),
        ).fetchall()
        totals = conn.execute(
            """SELECT COALESCE(SUM(total_amount),0) AS total, COUNT(*) AS cnt
               FROM invoices WHERE status='completed' AND date(created_at)=date(?)""",
            (today,),
        ).fetchone()

    if not rows:
        return f"لا توجد فواتير اليوم ({today})."

    lines = [f"🧾 مبيعات اليوم ({today}) — {totals['cnt']} فاتورة — {money(totals['total'])}", ""]
    for r in rows:
        pay = "دين" if r["payment_type"] == "installment" else ("مقسّم" if r["payment_type"] == "split" else "نقد")
        t = (r["created_at"] or "")[11:16]
        lines.append(f"• {t} | {r['invoice_number']} | {r['customer']} | {money(r['total_amount'])} | {pay}")
    return "\n".join(lines)


def report_debts():
    with open_db() as conn:
        rows = conn.execute(
            """SELECT c.name, c.phone,
                      COALESCE(SUM(ia.remaining),0) AS remaining,
                      COALESCE(SUM(ia.paid_amount),0) AS paid
               FROM installment_accounts ia
               JOIN customers c ON c.id = ia.customer_id
               WHERE ia.status='active' AND ia.remaining>0
               GROUP BY c.id
               ORDER BY remaining DESC
               LIMIT 30"""
        ).fetchall()
        total = conn.execute(
            """SELECT COALESCE(SUM(remaining),0) AS v FROM installment_accounts
               WHERE status='active' AND remaining>0"""
        ).fetchone()["v"]

    if not rows:
        return "لا توجد ديون قائمة حالياً."

    lines = [f"💳 الديون القائمة — الإجمالي: {money(total)}", ""]
    for r in rows:
        phone = r["phone"] or "-"
        lines.append(f"• {r['name']} ({phone}) | متبقي {money(r['remaining'])} | مدفوع {money(r['paid'])}")
    return "\n".join(lines)


def report_low_stock():
    with open_db() as conn:
        active = _product_active_sql(conn)
        rows = conn.execute(
            f"""SELECT name, barcode, stock, alert_level FROM products
                WHERE {active} AND stock<=alert_level
                ORDER BY stock ASC LIMIT 40"""
        ).fetchall()
    if not rows:
        return "✅ لا توجد نواقص حالياً."
    lines = ["⚠️ نواقص المخزون", ""]
    for r in rows:
        lines.append(f"• {r['name']} | كمية {r['stock']} | حد {r['alert_level']} | {r['barcode'] or '-'}")
    return "\n".join(lines)


def report_prices():
    with open_db() as conn:
        active = _product_active_sql(conn)
        rows = conn.execute(
            f"""SELECT name, barcode, sell_price, stock FROM products
                WHERE {active}
                ORDER BY name LIMIT 40"""
        ).fetchall()
        total = conn.execute(f"SELECT COUNT(*) AS c FROM products WHERE {active}").fetchone()["c"]
    if not rows:
        return "لا توجد منتجات."
    lines = [f"🏷 قائمة الأسعار (أول 40 من {total})", ""]
    for r in rows:
        lines.append(f"• {r['name']} | {money(r['sell_price'])} | كمية {r['stock']}")
    lines.append("\nللحصول على القائمة كاملة كملف: /ملف_اسعار")
    return "\n".join(lines)


def list_authorized():
    if not CFG["allowed_users"]:
        return "لا يوجد مصرّحون حالياً."
    lines = ["👥 قائمة المصرّحين:", ""]
    for cid, info in sorted(CFG["allowed_users"].items(), key=lambda i: int(i[0])):
        role = "مدير" if cid in CFG["admin_chat_ids"] else "مستخدم"
        phone = info.get("phone") or "-"
        name = info.get("name") or cid
        lines.append(f"• {name}\n  ID: {cid}\n  هاتف: {phone}\n  الصلاحية: {role}")
        lines.append("")
    lines.append("لإضافة مصرّح (للمدير):")
    lines.append("/اضافة 123456789 اسم_اختياري")
    lines.append("لحذف مصرّح:")
    lines.append("/حذف 123456789")
    return "\n".join(lines).strip()


def add_authorized(admin_id, parts):
    if not is_admin(admin_id):
        return "هذه العملية للمدير فقط."
    if len(parts) < 2:
        return "الاستخدام:\n/اضافة CHAT_ID الاسم\nمثال:\n/اضافة 663469384 أحمد"
    try:
        cid = str(int(parts[1]))
    except ValueError:
        return "CHAT_ID يجب أن يكون رقماً. اطلب من الشخص إرسال /id"
    name = " ".join(parts[2:]).strip() or cid
    CFG["allowed_users"][cid] = {
        "name": name,
        "phone": CFG["allowed_users"].get(cid, {}).get("phone", ""),
    }
    save_config()
    return f"تمت إضافة المصرّح:\n{name}\nID: {cid}\n\n" + list_authorized()


def remove_authorized(admin_id, parts):
    if not is_admin(admin_id):
        return "هذه العملية للمدير فقط."
    if len(parts) < 2:
        return "الاستخدام:\n/حذف CHAT_ID"
    try:
        cid = str(int(parts[1]))
    except ValueError:
        return "CHAT_ID غير صالح."
    if cid in CFG["admin_chat_ids"] and len(CFG["admin_chat_ids"]) == 1:
        return "لا يمكن حذف المدير الوحيد."
    if cid not in CFG["allowed_users"]:
        return "هذا الرقم غير موجود في قائمة المصرّحين."
    CFG["allowed_users"].pop(cid, None)
    CFG["admin_chat_ids"].discard(cid)
    save_config()
    return f"تم حذف المصرّح ID: {cid}\n\n" + list_authorized()


HELP = """استخدم الأزرار بالأسفل:

نصوص سريعة: ملخص | مبيعات | ديون | نواقص | اسعار
ملفات PDF: ملف اليوم | ملف مبيعات | ملف ديون | ملف اسعار | ملف نواقص

إدارة المصرّحين (مدير):
مصرحين
/اضافة CHAT_ID الاسم
/حذف CHAT_ID

/id — رقم محادثتك

ملاحظة: البوت يعرض بيانات قاعدة البيانات المتصل بها الآن فقط.
"""


PDF_MENU = """📄 قائمة ملفات PDF:

• ملف اليوم — كشف كامل لآخر 24 ساعة
• ملف مبيعات — فواتير آخر 24 ساعة
• ملف ديون — المديونين والمتبقي
• ملف اسعار — المنتجات وأسعار البيع
• ملف نواقص — المواد تحت الحد

اضغط الزر من القائمة بالأسفل.
"""


def _clean_text(text):
    text = (text or "").strip()
    for ch in (
        "\u200f",
        "\u200e",
        "\u202a",
        "\u202b",
        "\u202c",
        "\u2066",
        "\u2067",
        "\u2068",
        "\u2069",
    ):
        text = text.replace(ch, "")
    return text.strip()


def _normalize_cmd(raw):
    """Map button labels and slash commands to a stable action key."""
    raw = _clean_text(raw)
    if not raw:
        return "", []
    parts = raw.split()
    # Important: multi-word buttons like "ملف اليوم" must match the FULL text,
    # not only the first word.
    full = raw.split("@")[0].strip().lower()
    if full.startswith("/"):
        full = full[1:]
    full = full.replace("_", " ").replace("-", " ")
    full = " ".join(full.split())

    aliases = {
        "start": "start",
        "help": "help",
        "مساعدة": "help",
        "id": "id",
        "ملخص": "summary",
        "summary": "summary",
        "مبيعات": "sales",
        "sales": "sales",
        "ديون": "debts",
        "debts": "debts",
        "نواقص": "low",
        "low": "low",
        "اسعار": "prices",
        "أسعار": "prices",
        "prices": "prices",
        "ملفات": "pdf_menu",
        "ملفات pdf": "pdf_menu",
        "pdf": "pdf_menu",
        "ملف اليوم": "pdf_today",
        "ملف اليوم كامل": "pdf_today",
        "pdf today": "pdf_today",
        "pdf_today": "pdf_today",
        "ملف مبيعات": "pdf_sales",
        "pdf_sales": "pdf_sales",
        "ملف ديون": "pdf_debts",
        "pdf_debts": "pdf_debts",
        "ملف اسعار": "pdf_prices",
        "ملف أسعار": "pdf_prices",
        "pdf_prices": "pdf_prices",
        "ملف نواقص": "pdf_low",
        "pdf_low": "pdf_low",
        "مصرحين": "users",
        "المصرحين": "users",
        "users": "users",
        "اضافة": "add",
        "إضافة": "add",
        "add": "add",
        "حذف": "remove",
        "del": "remove",
        "remove": "remove",
    }
    action = aliases.get(full, "")
    # Fallback: first token only (for /اضافة 123 name)
    if not action and parts:
        head = parts[0].split("@")[0].strip().lower()
        if head.startswith("/"):
            head = head[1:]
        head = head.replace("_", " ").replace("-", " ").strip()
        action = aliases.get(head, "")
    return action, parts


def handle_command(chat_id, text):
    action, parts = _normalize_cmd(text)

    if action == "id" or _clean_text(text).lower() in ("/id", "id"):
        send(chat_id, f"Chat ID الخاص بك: {chat_id}\nأرسله للمدير ليضيفك من /اضافة", with_menu=False)
        return

    if not allowed(chat_id):
        send(
            chat_id,
            "غير مصرّح.\nأرسل /id ثم اطلب من المدير إضافتك عبر:\n/اضافة " + str(chat_id) + " اسمك",
            with_menu=False,
        )
        return

    try:
        if action in ("start", "help"):
            uname = CFG.get("bot_username") or "البوت"
            send(
                chat_id,
                f"مرحباً بك في بوت أسواق المصطفى (@{uname})\nتم تحديث القائمة.\n\n" + HELP,
                reset_keyboard=True,
            )
        elif action == "summary":
            send(chat_id, report_summary())
        elif action == "sales":
            send(chat_id, report_sales())
        elif action == "debts":
            send(chat_id, report_debts())
        elif action == "low":
            send(chat_id, report_low_stock())
        elif action == "prices":
            send(chat_id, report_prices())
        elif action == "pdf_menu":
            send(chat_id, PDF_MENU)
        elif action == "pdf_today":
            send_pdf(chat_id, pdf_today_pack)
        elif action == "pdf_sales":
            send_pdf(chat_id, pdf_sales_today)
        elif action == "pdf_debts":
            send_pdf(chat_id, pdf_debts)
        elif action == "pdf_prices":
            send_pdf(chat_id, pdf_prices)
        elif action == "pdf_low":
            send_pdf(chat_id, pdf_low_stock)
        elif action == "users":
            send(chat_id, list_authorized())
        elif action == "add":
            send(chat_id, add_authorized(chat_id, parts))
        elif action == "remove":
            send(chat_id, remove_authorized(chat_id, parts))
        else:
            send(
                chat_id,
                "ما فهمت الطلب. استخدم الأزرار الجديدة بالأسفل أو اكتب: مساعدة",
                reset_keyboard=True,
            )
    except FileNotFoundError as e:
        send(chat_id, f"⚠️ {e}\nحدّث db_path في config.json أو انسخ قاعدة البيانات لمسار القراءة.")
    except Exception as e:
        send(chat_id, f"حدث خطأ أثناء تنفيذ الطلب: {e}")


def poll_updates():
    global OFFSET
    try:
        updates = tg(
            "getUpdates",
            offset=OFFSET,
            timeout=25,
            allowed_updates=json.dumps(["message"]),
        )
    except requests.RequestException:
        time.sleep(3)
        return

    for upd in updates or []:
        OFFSET = upd["update_id"] + 1
        msg = upd.get("message") or {}
        chat = msg.get("chat") or {}
        chat_id = chat.get("id")
        text = msg.get("text") or ""
        if chat_id is None or not text.strip():
            continue
        handle_command(chat_id, text)


def daily_loop():
    global _last_daily_key
    while True:
        now = datetime.now()
        key = now.strftime("%Y-%m-%d")
        if (
            now.hour == CFG["daily_hour"]
            and now.minute == CFG["daily_minute"]
            and key != _last_daily_key
        ):
            try:
                text = "⏰ التقرير اليومي التلقائي\n\n" + report_summary()
                for chat_id in list(CFG["allowed_users"].keys()):
                    try:
                        send(int(chat_id), text)
                    except Exception:
                        pass
                _last_daily_key = key
            except Exception:
                pass
        time.sleep(20)


def main():
    global CFG, OFFSET
    CFG = load_config()
    # Ensure only this instance receives updates; drop backlog from old bots.
    try:
        tg("deleteWebhook", drop_pending_updates=True)
    except Exception:
        pass
    me = tg("getMe")
    username = me.get("username", "?")
    CFG["bot_username"] = username
    save_config()

    print("=" * 50, flush=True)
    print("  بوت أسواق المصطفى يعمل", flush=True)
    print(f"  ابحث في تيليجرام: @{username}", flush=True)
    print(f"  قاعدة البيانات: {CFG['db_path']}", flush=True)
    print(f"  المدراء: {sorted(CFG['admin_chat_ids'])}", flush=True)
    print(f"  المصرّح لهم: {sorted(CFG['allowed_users'].keys())}", flush=True)
    print(f"  التقرير اليومي: {CFG['daily_hour']:02d}:{CFG['daily_minute']:02d}", flush=True)
    print("=" * 50, flush=True)

    # Push fresh keyboard to admins so old buttons disappear.
    for admin_id in list(CFG["admin_chat_ids"]):
        try:
            send(
                int(admin_id),
                "تم إصلاح البوت وتحديث الأزرار.\nاضغط «ملف اليوم» أو «مساعدة».",
                reset_keyboard=True,
            )
        except Exception as e:
            print(f"warn push admin {admin_id}: {e}", flush=True)

    threading.Thread(target=daily_loop, daemon=True).start()
    while True:
        poll_updates()


if __name__ == "__main__":
    main()
