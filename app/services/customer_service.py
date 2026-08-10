"""Customer lookup/creation helpers - used for fast debt (دين) sales."""

from app.database import log_audit


def find_or_create_customer(conn, name, phone=None, user_id=None):
    """
    Find a customer by exact (case-insensitive) name match.
    If not found, create a new one automatically.
    Returns (customer_row, created_bool).
    """
    name = (name or "").strip()
    phone = (phone or "").strip() or None

    existing = conn.execute(
        "SELECT * FROM customers WHERE is_active = 1 AND lower(trim(name)) = lower(?)",
        (name,),
    ).fetchone()
    if existing:
        if phone and not existing["phone"]:
            conn.execute("UPDATE customers SET phone = ? WHERE id = ?", (phone, existing["id"]))
            existing = conn.execute("SELECT * FROM customers WHERE id = ?", (existing["id"],)).fetchone()
        return existing, False

    cur = conn.execute(
        "INSERT INTO customers (name, phone, credit_limit) VALUES (?, ?, 0)",
        (name, phone),
    )
    new_id = cur.lastrowid
    log_audit(conn, user_id, "auto_create_customer", "customer", new_id, name)
    customer = conn.execute("SELECT * FROM customers WHERE id = ?", (new_id,)).fetchone()
    return customer, True
