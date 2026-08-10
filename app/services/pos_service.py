"""POS business logic."""

import json
from datetime import datetime

from app.database import get_db, log_audit, queue_sync


def get_open_shift(conn, user_id):
    return conn.execute(
        "SELECT * FROM shifts WHERE user_id = ? AND status = 'open' ORDER BY id DESC LIMIT 1",
        (user_id,),
    ).fetchone()


def open_shift(conn, user_id, opening_balance):
    existing = get_open_shift(conn, user_id)
    if existing:
        return existing["id"]
    cur = conn.execute(
        """INSERT INTO shifts (user_id, opening_balance, status)
           VALUES (?, ?, 'open')""",
        (user_id, opening_balance),
    )
    shift_id = cur.lastrowid
    log_audit(conn, user_id, "open_shift", "shift", shift_id)
    return shift_id


def close_shift(conn, user_id, actual_cash):
    shift = get_open_shift(conn, user_id)
    if not shift:
        return None, "لا توجد وردية مفتوحة"

    stats = conn.execute(
        """SELECT COUNT(*) as cnt,
                  COALESCE(SUM(total_amount), 0) as total,
                  COALESCE(SUM(cash_amount), 0) as cash,
                  COALESCE(SUM(installment_amount), 0) as inst
           FROM invoices WHERE shift_id = ? AND status = 'completed'""",
        (shift["id"],),
    ).fetchone()

    expected = float(shift["opening_balance"]) + float(stats["cash"] or 0)
    difference = float(actual_cash) - expected

    conn.execute(
        """UPDATE shifts SET closing_balance = ?, expected_cash = ?, actual_cash = ?,
           difference = ?, total_sales = ?, total_cash = ?, total_installments = ?,
           invoice_count = ?, closed_at = ?, status = 'closed'
           WHERE id = ?""",
        (
            actual_cash,
            expected,
            actual_cash,
            difference,
            stats["total"],
            stats["cash"],
            stats["inst"],
            stats["cnt"],
            datetime.now().isoformat(),
            shift["id"],
        ),
    )
    log_audit(conn, user_id, "close_shift", "shift", shift["id"], f"diff={difference}")
    return shift["id"], None


def find_product(conn, query):
    query = query.strip()
    if not query:
        return None
    product = conn.execute(
        "SELECT * FROM products WHERE barcode = ? AND is_active = 1", (query,)
    ).fetchone()
    if product:
        return product
    return conn.execute(
        """SELECT * FROM products WHERE is_active = 1 AND name LIKE ?
           ORDER BY name LIMIT 1""",
        (f"%{query}%",),
    ).fetchone()


def search_products(conn, query, limit=20):
    q = f"%{query.strip()}%"
    return conn.execute(
        """SELECT * FROM products WHERE is_active = 1
           AND (name LIKE ? OR barcode LIKE ?)
           ORDER BY name LIMIT ?""",
        (q, q, limit),
    ).fetchall()


def _invoice_number_for_id(invoice_id):
    """
    Built from the row's own auto-increment id, which SQLite guarantees is
    unique even under heavy concurrent writes - avoids the race condition of
    COUNT(*)+1 (two simultaneous sales could read the same count and collide).
    """
    today = datetime.now().strftime("%Y%m%d")
    return f"INV-{today}-{invoice_id:06d}"


def _safe_float(value, default=0.0):
    if value is None or value == "":
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def complete_sale(conn, user_id, cart_items, payment_type, customer_id=None,
                  cash_amount=0, installment_amount=0, discount=0, notes="",
                  loyalty_points_used=0, surcharge=0):
    if not cart_items:
        return None, "السلة فارغة"

    cash_amount = _safe_float(cash_amount)
    installment_amount = _safe_float(installment_amount)
    discount = _safe_float(discount)
    surcharge = _safe_float(surcharge)

    clean_items = []
    for i in cart_items:
        qty = _safe_float(i.get("quantity"))
        price = _safe_float(i.get("price"))
        if not i.get("product_id") or qty <= 0 or price < 0:
            return None, f"بيانات غير صالحة للمادة: {i.get('name', '')}"
        pack_qty = max(1.0, _safe_float(i.get("pack_qty"), 1))
        sale_mode = (i.get("sale_mode") or "retail").strip() or "retail"
        stock_units = _safe_float(i.get("stock_units"))
        if stock_units <= 0:
            stock_units = qty * pack_qty if sale_mode == "wholesale" else qty
        clean_items.append({
            **i,
            "quantity": qty,
            "price": price,
            "pack_qty": pack_qty,
            "sale_mode": sale_mode,
            "stock_units": stock_units,
        })
    cart_items = clean_items

    shift = get_open_shift(conn, user_id)
    shift_id = shift["id"] if shift else None

    total = sum(i["quantity"] * i["price"] for i in cart_items) - discount + surcharge
    if total < 0:
        total = 0

    if payment_type == "cash" and cash_amount <= 0:
        cash_amount = total
    elif payment_type == "installment" and installment_amount <= 0:
        installment_amount = total
    elif payment_type == "split":
        if abs((cash_amount + installment_amount) - total) > 0.01:
            return None, "مجموع النقد والدين لا يساوي الإجمالي"

    if payment_type in ("installment", "split") and not customer_id:
        return None, "يجب اختيار أو كتابة اسم الزبون للدين"

    if customer_id:
        customer = conn.execute("SELECT * FROM customers WHERE id = ?", (customer_id,)).fetchone()
        if not customer:
            if payment_type in ("installment", "split"):
                return None, "الزبون غير موجود"
            customer_id = None

    if customer_id and payment_type in ("installment", "split"):
        if float(customer["credit_limit"] or 0) > 0:
            current_debt = conn.execute(
                """SELECT COALESCE(SUM(remaining), 0) as d FROM installment_accounts
                   WHERE customer_id = ? AND status = 'active'""",
                (customer_id,),
            ).fetchone()["d"]
            new_debt = float(current_debt or 0) + installment_amount
            if new_debt > float(customer["credit_limit"]):
                return None, f"تجاوز حد الائتمان المسموح ({customer['credit_limit']:,.0f})"

    for item in cart_items:
        product = conn.execute("SELECT * FROM products WHERE id = ?", (item["product_id"],)).fetchone()
        if not product:
            return None, f"منتج غير موجود: {item.get('name', '')}"
        if float(product["stock"] or 0) < item["stock_units"]:
            return None, f"كمية {product['name']} غير كافية (متوفر: {product['stock']})"

    cur = conn.execute(
        """INSERT INTO invoices (invoice_number, user_id, customer_id, shift_id,
           total_amount, discount, surcharge, payment_type, cash_amount, installment_amount,
           loyalty_points_used, notes, status)
           VALUES (NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'completed')""",
        (
            user_id, customer_id, shift_id, total, discount, surcharge,
            payment_type, cash_amount, installment_amount, loyalty_points_used, notes,
        ),
    )
    invoice_id = cur.lastrowid
    invoice_number = _invoice_number_for_id(invoice_id)
    conn.execute("UPDATE invoices SET invoice_number = ? WHERE id = ?", (invoice_number, invoice_id))

    for item in cart_items:
        product = conn.execute("SELECT * FROM products WHERE id = ?", (item["product_id"],)).fetchone()
        conn.execute(
            """INSERT INTO invoice_items (invoice_id, product_id, quantity, price, purchase_price, discount)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                invoice_id, item["product_id"], item["quantity"], item["price"],
                product["purchase_price"] or 0, _safe_float(item.get("discount")),
            ),
        )
        new_stock = float(product["stock"] or 0) - item["stock_units"]
        conn.execute("UPDATE products SET stock = ?, updated_at = ? WHERE id = ?",
                     (new_stock, datetime.now().isoformat(), product["id"]))
        conn.execute(
            """INSERT INTO stock_movements (product_id, movement_type, quantity,
               reference_type, reference_id, user_id)
               VALUES (?, 'sale', ?, 'invoice', ?, ?)""",
            (product["id"], -item["stock_units"], invoice_id, user_id),
        )

    if payment_type in ("installment", "split") and installment_amount > 0:
        conn.execute(
            """INSERT INTO installment_accounts (customer_id, invoice_id, total_amount,
               paid_amount, remaining, status)
               VALUES (?, ?, ?, 0, ?, 'active')""",
            (customer_id, invoice_id, installment_amount, installment_amount),
        )

    if customer_id:
        rate = 1000
        points_earned = int(total / rate)
        if points_earned > 0:
            conn.execute(
                "UPDATE customers SET loyalty_points = loyalty_points + ? WHERE id = ?",
                (points_earned, customer_id),
            )
            conn.execute(
                """INSERT INTO loyalty_transactions (customer_id, points, transaction_type, invoice_id)
                   VALUES (?, ?, 'earn', ?)""",
                (customer_id, points_earned, invoice_id),
            )
            conn.execute(
                "UPDATE invoices SET loyalty_points_earned = ? WHERE id = ?",
                (points_earned, invoice_id),
            )

    log_audit(conn, user_id, "sale", "invoice", invoice_id, invoice_number)
    queue_sync(conn, "invoices", invoice_id, "insert")
    return invoice_id, None


def hold_sale(conn, user_id, cart_data, customer_id=None, label=None):
    # customer_id can arrive stale from the browser (e.g. a customer deleted in
    # another tab) - a bad FK here must never crash "hold sale" at checkout.
    if customer_id:
        exists = conn.execute("SELECT 1 FROM customers WHERE id = ?", (customer_id,)).fetchone()
        if not exists:
            customer_id = None
    cur = conn.execute(
        """INSERT INTO held_sales (user_id, customer_id, cart_data, label)
           VALUES (?, ?, ?, ?)""",
        (user_id, customer_id, json.dumps(cart_data, ensure_ascii=False), label),
    )
    return cur.lastrowid


def get_held_sales(conn, user_id=None):
    if user_id:
        return conn.execute(
            "SELECT * FROM held_sales WHERE user_id = ? ORDER BY created_at DESC", (user_id,)
        ).fetchall()
    return conn.execute("SELECT * FROM held_sales ORDER BY created_at DESC").fetchall()


def process_return(conn, user_id, invoice_id, items, reason=""):
    invoice = conn.execute("SELECT * FROM invoices WHERE id = ?", (invoice_id,)).fetchone()
    if not invoice:
        return None, "الفاتورة غير موجودة"

    total_refund = sum(float(i["quantity"]) * float(i["price"]) for i in items)
    cur = conn.execute(
        "INSERT INTO returns (invoice_id, user_id, total_refund, reason) VALUES (?, ?, ?, ?)",
        (invoice_id, user_id, total_refund, reason),
    )
    return_id = cur.lastrowid

    for item in items:
        conn.execute(
            "INSERT INTO return_items (return_id, product_id, quantity, price) VALUES (?, ?, ?, ?)",
            (return_id, item["product_id"], item["quantity"], item["price"]),
        )
        product = conn.execute("SELECT * FROM products WHERE id = ?", (item["product_id"],)).fetchone()
        conn.execute(
            "UPDATE products SET stock = stock + ? WHERE id = ?",
            (float(item["quantity"]), item["product_id"]),
        )
        conn.execute(
            """INSERT INTO stock_movements (product_id, movement_type, quantity,
               reference_type, reference_id, user_id, notes)
               VALUES (?, 'return', ?, 'return', ?, ?, ?)""",
            (item["product_id"], float(item["quantity"]), return_id, user_id, reason),
        )

    log_audit(conn, user_id, "return", "return", return_id)
    return return_id, None
