"""Database initialization and helpers for SQLite."""

import sqlite3
from contextlib import contextmanager
from datetime import datetime

from werkzeug.security import generate_password_hash

from app.config import DB_PATH, DEFAULT_ALERT_LEVEL, DEFAULT_STORE_NAME


def get_connection():
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA busy_timeout = 8000")
    # FULL = every commit reaches disk before returning - slower by ms, but
    # sales/products never vanish if power cuts or the app is closed mid-write.
    conn.execute("PRAGMA synchronous = FULL")
    return conn


@contextmanager
def get_db():
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def checkpoint_wal():
    """Flush WAL into the main DB file so a hard quit never leaves pending pages."""
    try:
        conn = get_connection()
        try:
            conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            conn.commit()
        finally:
            conn.close()
    except Exception:
        pass


def init_db():
    with get_db() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'cashier',
                full_name TEXT,
                phone TEXT,
                is_active INTEGER DEFAULT 1,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT,
                category TEXT DEFAULT 'general',
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS categories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                parent_id INTEGER REFERENCES categories(id),
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS suppliers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                phone TEXT,
                address TEXT,
                notes TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                barcode TEXT UNIQUE,
                name TEXT NOT NULL,
                category_id INTEGER REFERENCES categories(id),
                purchase_price REAL DEFAULT 0,
                sell_price REAL DEFAULT 0,
                stock REAL DEFAULT 0,
                alert_level REAL DEFAULT 5,
                is_weight INTEGER DEFAULT 0,
                expiry_date TEXT,
                unit TEXT DEFAULT 'قطعة',
                is_active INTEGER DEFAULT 1,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS customers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                phone TEXT,
                credit_limit REAL DEFAULT 0,
                loyalty_points INTEGER DEFAULT 0,
                notes TEXT,
                is_active INTEGER DEFAULT 1,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS shifts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id),
                opening_balance REAL DEFAULT 0,
                closing_balance REAL,
                expected_cash REAL,
                actual_cash REAL,
                difference REAL,
                total_sales REAL DEFAULT 0,
                total_cash REAL DEFAULT 0,
                total_installments REAL DEFAULT 0,
                invoice_count INTEGER DEFAULT 0,
                opened_at TEXT DEFAULT CURRENT_TIMESTAMP,
                closed_at TEXT,
                status TEXT DEFAULT 'open'
            );

            CREATE TABLE IF NOT EXISTS invoices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                invoice_number TEXT UNIQUE,
                user_id INTEGER NOT NULL REFERENCES users(id),
                customer_id INTEGER REFERENCES customers(id),
                shift_id INTEGER REFERENCES shifts(id),
                total_amount REAL DEFAULT 0,
                discount REAL DEFAULT 0,
                payment_type TEXT DEFAULT 'cash',
                cash_amount REAL DEFAULT 0,
                installment_amount REAL DEFAULT 0,
                loyalty_points_used INTEGER DEFAULT 0,
                loyalty_points_earned INTEGER DEFAULT 0,
                status TEXT DEFAULT 'completed',
                notes TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS invoice_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                invoice_id INTEGER NOT NULL REFERENCES invoices(id) ON DELETE CASCADE,
                product_id INTEGER NOT NULL REFERENCES products(id),
                quantity REAL NOT NULL,
                price REAL NOT NULL,
                purchase_price REAL DEFAULT 0,
                discount REAL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS installment_accounts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_id INTEGER NOT NULL REFERENCES customers(id),
                invoice_id INTEGER REFERENCES invoices(id),
                total_amount REAL NOT NULL,
                paid_amount REAL DEFAULT 0,
                remaining REAL NOT NULL,
                due_date TEXT,
                status TEXT DEFAULT 'active',
                notes TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS installment_payments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                account_id INTEGER NOT NULL REFERENCES installment_accounts(id),
                customer_id INTEGER NOT NULL REFERENCES customers(id),
                amount REAL NOT NULL,
                user_id INTEGER REFERENCES users(id),
                notes TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS purchases (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                supplier_id INTEGER REFERENCES suppliers(id),
                user_id INTEGER REFERENCES users(id),
                total_amount REAL DEFAULT 0,
                notes TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS purchase_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                purchase_id INTEGER NOT NULL REFERENCES purchases(id) ON DELETE CASCADE,
                product_id INTEGER NOT NULL REFERENCES products(id),
                quantity REAL NOT NULL,
                price REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS held_sales (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER REFERENCES users(id),
                customer_id INTEGER REFERENCES customers(id),
                cart_data TEXT NOT NULL,
                label TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS returns (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                invoice_id INTEGER REFERENCES invoices(id),
                user_id INTEGER REFERENCES users(id),
                total_refund REAL DEFAULT 0,
                reason TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS return_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                return_id INTEGER NOT NULL REFERENCES returns(id) ON DELETE CASCADE,
                product_id INTEGER NOT NULL REFERENCES products(id),
                quantity REAL NOT NULL,
                price REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                category TEXT NOT NULL,
                amount REAL NOT NULL,
                description TEXT,
                user_id INTEGER REFERENCES users(id),
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS attendance (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id),
                check_in TEXT,
                check_out TEXT,
                work_date TEXT NOT NULL,
                notes TEXT
            );

            CREATE TABLE IF NOT EXISTS stock_movements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER NOT NULL REFERENCES products(id),
                movement_type TEXT NOT NULL,
                quantity REAL NOT NULL,
                reference_type TEXT,
                reference_id INTEGER,
                user_id INTEGER REFERENCES users(id),
                notes TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS price_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER NOT NULL REFERENCES products(id),
                old_purchase REAL,
                new_purchase REAL,
                old_sell REAL,
                new_sell REAL,
                user_id INTEGER REFERENCES users(id),
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS promotions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                promo_type TEXT NOT NULL,
                value REAL DEFAULT 0,
                product_id INTEGER REFERENCES products(id),
                category_id INTEGER REFERENCES categories(id),
                min_qty REAL DEFAULT 0,
                start_date TEXT,
                end_date TEXT,
                is_active INTEGER DEFAULT 1,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS wastage (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER NOT NULL REFERENCES products(id),
                quantity REAL NOT NULL,
                reason TEXT,
                user_id INTEGER REFERENCES users(id),
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS quick_keys (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER NOT NULL REFERENCES products(id),
                position INTEGER NOT NULL,
                label TEXT,
                UNIQUE(position)
            );

            CREATE TABLE IF NOT EXISTS loyalty_transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_id INTEGER NOT NULL REFERENCES customers(id),
                points INTEGER NOT NULL,
                transaction_type TEXT NOT NULL,
                invoice_id INTEGER REFERENCES invoices(id),
                notes TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER REFERENCES users(id),
                action TEXT NOT NULL,
                entity_type TEXT,
                entity_id INTEGER,
                details TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS sync_queue (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                table_name TEXT NOT NULL,
                record_id INTEGER NOT NULL,
                operation TEXT NOT NULL,
                data TEXT,
                synced_at TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS salary_payments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id),
                amount REAL NOT NULL,
                period_month TEXT,
                notes TEXT,
                paid_by INTEGER REFERENCES users(id),
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS capital_transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                transaction_type TEXT NOT NULL,
                amount REAL NOT NULL,
                notes TEXT,
                user_id INTEGER REFERENCES users(id),
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS errors_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                level TEXT DEFAULT 'error',
                message TEXT NOT NULL,
                traceback TEXT,
                resolved INTEGER DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE INDEX IF NOT EXISTS idx_products_barcode ON products(barcode);
            CREATE INDEX IF NOT EXISTS idx_products_name ON products(name);
            CREATE INDEX IF NOT EXISTS idx_invoices_created ON invoices(created_at);
            CREATE INDEX IF NOT EXISTS idx_customers_phone ON customers(phone);
            CREATE INDEX IF NOT EXISTS idx_customers_name ON customers(name);
            CREATE INDEX IF NOT EXISTS idx_installment_customer ON installment_accounts(customer_id);
            CREATE INDEX IF NOT EXISTS idx_sync_pending ON sync_queue(synced_at);
            """
        )

        _migrate(conn)
        _seed_defaults(conn)


def _migrate(conn):
    """Additive, non-destructive migrations for existing databases."""
    cols = [r["name"] for r in conn.execute("PRAGMA table_info(users)").fetchall()]
    if "monthly_salary" not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN monthly_salary REAL DEFAULT 0")
    if "pin_hash" not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN pin_hash TEXT")
    # Ensure every user has a PIN (default 1234) — only when missing.
    missing_pins = conn.execute(
        "SELECT COUNT(*) AS c FROM users WHERE pin_hash IS NULL OR TRIM(pin_hash) = ''"
    ).fetchone()["c"]
    if missing_pins:
        conn.execute(
            "UPDATE users SET pin_hash = ? WHERE pin_hash IS NULL OR TRIM(pin_hash) = ''",
            (generate_password_hash("1234"),),
        )

    product_cols = [r["name"] for r in conn.execute("PRAGMA table_info(products)").fetchall()]
    if "deleted_at" not in product_cols:
        conn.execute("ALTER TABLE products ADD COLUMN deleted_at TEXT")
    if "wholesale_price" not in product_cols:
        conn.execute("ALTER TABLE products ADD COLUMN wholesale_price REAL DEFAULT 0")
    if "pack_qty" not in product_cols:
        conn.execute("ALTER TABLE products ADD COLUMN pack_qty REAL DEFAULT 1")

    inv_cols = [r["name"] for r in conn.execute("PRAGMA table_info(invoices)").fetchall()]
    if "printed_at" not in inv_cols:
        conn.execute("ALTER TABLE invoices ADD COLUMN printed_at TEXT")
    if "surcharge" not in inv_cols:
        conn.execute("ALTER TABLE invoices ADD COLUMN surcharge REAL DEFAULT 0")

    cust_cols = [r["name"] for r in conn.execute("PRAGMA table_info(customers)").fetchall()]
    if "debts_printed_at" not in cust_cols:
        conn.execute("ALTER TABLE customers ADD COLUMN debts_printed_at TEXT")


def _seed_defaults(conn):
    admin = conn.execute(
        "SELECT id FROM users WHERE username = ?", ("admin",)
    ).fetchone()
    default_pin = generate_password_hash("1234")
    if not admin:
        conn.execute(
            """INSERT INTO users (username, password_hash, role, full_name, pin_hash)
               VALUES (?, ?, ?, ?, ?)""",
            ("admin", generate_password_hash("admin123"), "admin", "مدير النظام", default_pin),
        )

    # Shared shop password for general login; staff then pick their name.
    shop = conn.execute("SELECT id FROM users WHERE username = ?", ("shop",)).fetchone()
    if not shop:
        conn.execute(
            """INSERT INTO users (username, password_hash, role, full_name, pin_hash)
               VALUES (?, ?, ?, ?, ?)""",
            ("shop", generate_password_hash("shop123"), "admin", "دخول المحل", default_pin),
        )

    staff_names = [
        ("abdullah", "عبدالله"),
        ("hussein", "حسين"),
        ("mohammed", "محمد"),
        ("mustafa", "مصطفى"),
        ("yousef", "يوسف"),
        ("worker", "عامل"),
    ]
    for username, full_name in staff_names:
        exists = conn.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()
        if not exists:
            conn.execute(
                """INSERT INTO users (username, password_hash, role, full_name, pin_hash)
                   VALUES (?, ?, ?, ?, ?)""",
                (username, generate_password_hash("1234"), "cashier", full_name, default_pin),
            )

    defaults = {
        "store_name": DEFAULT_STORE_NAME,
        "currency": "د.ع",
        "default_alert_level": str(DEFAULT_ALERT_LEVEL),
        "receipt_footer": "شكراً لتسوقكم من أسواق المصطفى",
        "receipt_width_mm": "80",
        "receipt_header": "",
        "store_phone": "",
        "receipt_show_cashier": "1",
        "budget_monthly_sales_target": "0",
        "budget_monthly_expense_limit": "0",
        "loyalty_points_rate": "1000",
        "theme": "light",
        "low_margin_percent": "5",
        "dead_stock_days": "90",
        "sync_enabled": "0",
        "sync_server_url": "",
        "auto_backup_on_close": "1",
        "language": "ar",
        "opening_balance_equity": "0",
        "update_check_url": "",
        "electronic_payments_total": "0",
        "last_auto_backup": "",
        "update_available": "0",
        "update_remote_version": "",
        "update_message": "",
        "update_last_checked": "",
    }
    for key, value in defaults.items():
        conn.execute(
            "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (key, value)
        )


def log_audit(conn, user_id, action, entity_type=None, entity_id=None, details=None):
    conn.execute(
        """INSERT INTO audit_log (user_id, action, entity_type, entity_id, details)
           VALUES (?, ?, ?, ?, ?)""",
        (user_id, action, entity_type, entity_id, details),
    )


def log_error(message, traceback_text=None, level="error"):
    with get_db() as conn:
        conn.execute(
            "INSERT INTO errors_log (level, message, traceback) VALUES (?, ?, ?)",
            (level, message, traceback_text),
        )


def queue_sync(conn, table_name, record_id, operation, data=None):
    conn.execute(
        """INSERT INTO sync_queue (table_name, record_id, operation, data)
           VALUES (?, ?, ?, ?)""",
        (table_name, record_id, operation, data),
    )


def get_setting(key, default=None):
    with get_db() as conn:
        row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else default


def set_setting(key, value, category="general"):
    with get_db() as conn:
        conn.execute(
            """INSERT INTO settings (key, value, category, updated_at)
               VALUES (?, ?, ?, ?)
               ON CONFLICT(key) DO UPDATE SET value=excluded.value,
               category=excluded.category, updated_at=excluded.updated_at""",
            (key, str(value), category, datetime.now().isoformat()),
        )


def format_currency(amount):
    currency = get_setting("currency", "د.ع")
    try:
        return f"{float(amount):,.0f} {currency}"
    except (TypeError, ValueError):
        return f"0 {currency}"
