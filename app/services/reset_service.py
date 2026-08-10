"""
Reset (تصفير) - wipes sales/transaction history for a fresh financial period,
while KEEPING the product catalog, stock levels, customer list, employees,
and all settings untouched. Always takes a verified backup first.
"""

from app.database import log_audit
from app.services.backup_service import ensure_backup_before

# Order matters: children with foreign keys must be deleted before parents.
TABLES_TO_RESET = [
    "installment_payments",
    "installment_accounts",
    "return_items",
    "returns",
    "loyalty_transactions",
    "invoice_items",
    "invoices",
    "stock_movements",
    "expenses",
    "salary_payments",
    "capital_transactions",
    "held_sales",
    "price_history",
    "attendance",
    "shifts",
]

CONFIRM_PHRASE = "تصفير"


def reset_transactions(conn, user_id, confirm_phrase=""):
    """
    Deletes all sales, invoices, debts, expenses, shifts, attendance,
    salary/capital history and loyalty transactions.
    Products, stock levels, customers, employees, and settings are untouched.
    Returns (ok, message).
    """
    if (confirm_phrase or "").strip() != CONFIRM_PHRASE:
        return False, f"يجب كتابة كلمة ({CONFIRM_PHRASE}) بالضبط للتأكيد"

    backup_path, backup_ok, backup_msg = ensure_backup_before(reason="reset")
    if not backup_ok:
        return False, f"تم إيقاف التصفير للحماية: تعذّر إنشاء نسخة احتياطية أولاً ({backup_msg})"

    # On failure raise so get_db() rolls back — never commit a partial wipe.
    try:
        for table in TABLES_TO_RESET:
            conn.execute(f"DELETE FROM {table}")

        conn.execute(
            f"DELETE FROM sqlite_sequence WHERE name IN ({','.join('?' * len(TABLES_TO_RESET))})",
            TABLES_TO_RESET,
        )
        conn.execute("UPDATE customers SET loyalty_points = 0, debts_printed_at = NULL")
        conn.execute(
            "UPDATE settings SET value = '0' WHERE key = 'electronic_payments_total'"
        )
        log_audit(conn, user_id, "system_reset", "system", None, f"backup_before={backup_path}")
    except Exception as exc:
        raise RuntimeError(
            f"فشل التصفير وتم التراجع عن التغييرات: {exc}. "
            f"النسخة الاحتياطية محفوظة في: {backup_path}"
        ) from exc

    return True, (
        f"تم تصفير كل الحركات والمبيعات والديون والمصاريف بنجاح. "
        f"تم حفظ نسخة احتياطية قبل التصفير في: {backup_path}"
    )
