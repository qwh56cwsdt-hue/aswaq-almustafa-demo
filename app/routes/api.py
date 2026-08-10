from flask import Blueprint, g, jsonify, request

from app.database import get_db
from app.routes.auth import login_required
from app.services.customer_service import find_or_create_customer
from app.services.pos_service import (
    close_shift,
    complete_sale,
    find_product,
    get_held_sales,
    hold_sale,
    open_shift,
    process_return,
    search_products,
)

bp = Blueprint("api", __name__, url_prefix="/api")


def _num(data, key, default=0):
    """Safely read a numeric value from a JSON payload (handles null/empty)."""
    value = data.get(key, default)
    if value is None or value == "":
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


@bp.route("/product/scan", methods=["POST"])
@login_required
def scan_product():
    data = request.get_json() or {}
    query = data.get("barcode") or data.get("query", "")
    with get_db() as conn:
        product = find_product(conn, query)
        if not product:
            return jsonify({"success": False, "error": "المنتج غير موجود", "not_found": True}), 404
        if float(product["stock"] or 0) <= 0:
            return jsonify({"success": False, "error": f"{product['name']} نفد من المخزون"}), 400
        return jsonify({
            "success": True,
            "product": {
                "id": product["id"],
                "barcode": product["barcode"],
                "name": product["name"],
                "price": product["sell_price"] or 0,
                "stock": product["stock"] or 0,
                "is_weight": product["is_weight"],
                "unit": product["unit"],
                "wholesale_price": product["wholesale_price"] if "wholesale_price" in product.keys() else 0,
                "pack_qty": product["pack_qty"] if "pack_qty" in product.keys() else 1,
            },
        })


@bp.route("/product/lookup", methods=["POST"])
@login_required
def lookup_product():
    """Like scan, but ignores stock level - used for restocking."""
    data = request.get_json() or {}
    query = data.get("barcode") or data.get("query", "")
    with get_db() as conn:
        product = find_product(conn, query)
        if not product:
            return jsonify({"success": False, "error": "لا يوجد منتج بهذا الباركود", "not_found": True}), 404
        return jsonify({
            "success": True,
            "product": {
                "id": product["id"],
                "barcode": product["barcode"],
                "name": product["name"],
                "purchase_price": product["purchase_price"] or 0,
                "sell_price": product["sell_price"] or 0,
                "stock": product["stock"] or 0,
                "is_weight": product["is_weight"],
                "unit": product["unit"],
            },
        })


@bp.route("/products/search")
@login_required
def products_search():
    q = request.args.get("q", "")
    with get_db() as conn:
        products = search_products(conn, q)
    return jsonify({
        "success": True,
        "products": [
            {"id": p["id"], "name": p["name"], "barcode": p["barcode"],
             "price": p["sell_price"], "stock": p["stock"],
             "is_weight": int(p["is_weight"] or 0),
             "wholesale_price": p["wholesale_price"] if "wholesale_price" in p.keys() else 0,
             "pack_qty": p["pack_qty"] if "pack_qty" in p.keys() else 1}
            for p in products
        ],
    })


@bp.route("/sale/complete", methods=["POST"])
@login_required
def sale_complete():
    data = request.get_json() or {}
    customer_id = data.get("customer_id") or None
    customer_name = (data.get("customer_name") or "").strip()
    payment_type = data.get("payment_type", "cash")

    with get_db() as conn:
        # Debt sale with a typed name but no selected customer -> find or create.
        if payment_type == "installment" and not customer_id and customer_name:
            customer, _created = find_or_create_customer(conn, customer_name, data.get("customer_phone"))
            customer_id = customer["id"]

        invoice_id, error = complete_sale(
            conn,
            g.user["id"],
            data.get("items", []),
            payment_type,
            customer_id,
            _num(data, "cash_amount"),
            _num(data, "installment_amount"),
            _num(data, "discount"),
            data.get("notes", ""),
            0,
            _num(data, "surcharge"),
        )
        if error:
            return jsonify({"success": False, "error": error}), 400
        invoice = conn.execute("SELECT * FROM invoices WHERE id = ?", (invoice_id,)).fetchone()
        items = conn.execute(
            """SELECT ii.*, p.name FROM invoice_items ii
               JOIN products p ON p.id = ii.product_id WHERE ii.invoice_id = ?""",
            (invoice_id,),
        ).fetchall()
        customer_row = None
        if invoice["customer_id"]:
            customer_row = conn.execute(
                "SELECT name FROM customers WHERE id = ?", (invoice["customer_id"],)
            ).fetchone()
    return jsonify({
        "success": True,
        "invoice_id": invoice_id,
        "invoice_number": invoice["invoice_number"],
        "total": invoice["total_amount"],
        "discount": invoice["discount"],
        "surcharge": invoice["surcharge"] if "surcharge" in invoice.keys() else 0,
        "payment_type": invoice["payment_type"],
        "customer_id": invoice["customer_id"],
        "customer_name": customer_row["name"] if customer_row else None,
        "printed_at": invoice["printed_at"] if "printed_at" in invoice.keys() else None,
        "items": [dict(i) for i in items],
    })


@bp.route("/invoice/<int:invoice_id>/mark-printed", methods=["POST"])
@login_required
def mark_invoice_printed(invoice_id):
    from datetime import datetime as _dt

    force = bool((request.get_json() or {}).get("force"))
    with get_db() as conn:
        inv = conn.execute("SELECT id, printed_at FROM invoices WHERE id = ?", (invoice_id,)).fetchone()
        if not inv:
            return jsonify({"success": False, "error": "الفاتورة غير موجودة"}), 404
        if inv["printed_at"] and not force:
            return jsonify({
                "success": False,
                "already_printed": True,
                "printed_at": inv["printed_at"],
                "error": "هذه الفاتورة طُبعت مسبقاً — لن تُطبع مرة ثانية",
            }), 409
        now = _dt.now().isoformat(timespec="seconds")
        conn.execute("UPDATE invoices SET printed_at = ? WHERE id = ?", (now, invoice_id))
    return jsonify({"success": True, "printed_at": now})


@bp.route("/sale/hold", methods=["POST"])
@login_required
def sale_hold():
    data = request.get_json() or {}
    items = data.get("items") or []
    if not items:
        return jsonify({"success": False, "error": "السلة فارغة"}), 400
    customer_id = data.get("customer_id") or None
    if customer_id in ("", 0, "0"):
        customer_id = None
    try:
        with get_db() as conn:
            hold_id = hold_sale(
                conn, g.user["id"], items,
                customer_id, data.get("label"),
            )
        return jsonify({"success": True, "hold_id": hold_id})
    except Exception as exc:
        return jsonify({"success": False, "error": f"فشل التعليق: {exc}"}), 500


@bp.route("/sale/held")
@login_required
def sale_held_list():
    with get_db() as conn:
        held = get_held_sales(conn)
    return jsonify({"success": True, "held": [dict(h) for h in held]})


@bp.route("/sale/held/<int:hold_id>")
@login_required
def sale_held_get(hold_id):
    import json
    with get_db() as conn:
        row = conn.execute("SELECT * FROM held_sales WHERE id = ?", (hold_id,)).fetchone()
        if not row:
            return jsonify({"success": False}), 404
        return jsonify({"success": True, "cart": json.loads(row["cart_data"]), "customer_id": row["customer_id"]})


@bp.route("/customers/find-or-create", methods=["POST"])
@login_required
def customers_find_or_create():
    data = request.get_json() or {}
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"success": False, "error": "اكتب اسم الزبون"}), 400
    with get_db() as conn:
        customer, created = find_or_create_customer(conn, name, data.get("phone"))
        remaining = conn.execute(
            """SELECT COALESCE(SUM(remaining),0) as r FROM installment_accounts
               WHERE customer_id = ? AND status='active'""",
            (customer["id"],),
        ).fetchone()["r"]
    return jsonify({
        "success": True,
        "created": created,
        "customer": {
            "id": customer["id"],
            "name": customer["name"],
            "phone": customer["phone"],
            "remaining": remaining,
        },
    })


@bp.route("/shift/open", methods=["POST"])
@login_required
def shift_open():
    data = request.get_json() or {}
    with get_db() as conn:
        shift_id = open_shift(conn, g.user["id"], _num(data, "opening_balance"))
    return jsonify({"success": True, "shift_id": shift_id})


@bp.route("/shift/close", methods=["POST"])
@login_required
def shift_close():
    data = request.get_json() or {}
    with get_db() as conn:
        shift_id, error = close_shift(conn, g.user["id"], _num(data, "actual_cash"))
        if error:
            return jsonify({"success": False, "error": error}), 400
    return jsonify({"success": True, "shift_id": shift_id})


@bp.route("/return/process", methods=["POST"])
@login_required
def return_process():
    data = request.get_json() or {}
    with get_db() as conn:
        return_id, error = process_return(
            conn, g.user["id"], data.get("invoice_id"),
            data.get("items", []), data.get("reason", ""),
        )
        if error:
            return jsonify({"success": False, "error": error}), 400
    return jsonify({"success": True, "return_id": return_id})


@bp.route("/customers/search")
@login_required
def customers_search():
    q = request.args.get("q", "")
    with get_db() as conn:
        rows = conn.execute(
            """SELECT c.id, c.name, c.phone,
               COALESCE((SELECT SUM(remaining) FROM installment_accounts
                         WHERE customer_id = c.id AND status='active'), 0) as remaining
               FROM customers c WHERE c.is_active = 1
               AND (c.name LIKE ? OR c.phone LIKE ?) LIMIT 20""",
            (f"%{q}%", f"%{q}%"),
        ).fetchall()
    return jsonify({"success": True, "customers": [dict(r) for r in rows]})


@bp.route("/invoice/<invoice_ref>")
@login_required
def get_invoice(invoice_ref):
    with get_db() as conn:
        invoice = conn.execute("SELECT * FROM invoices WHERE id = ?", (invoice_ref,)).fetchone()
        if not invoice:
            invoice = conn.execute(
                "SELECT * FROM invoices WHERE invoice_number = ?", (invoice_ref,)
            ).fetchone()
        if not invoice and str(invoice_ref).isdigit():
            invoice = conn.execute("SELECT * FROM invoices WHERE id = ?", (int(invoice_ref),)).fetchone()
        if not invoice:
            return jsonify({"success": False, "error": "الفاتورة غير موجودة"}), 404
        inv_id = invoice["id"]
        items = conn.execute(
            """SELECT ii.*, p.name, p.barcode FROM invoice_items ii
               JOIN products p ON p.id = ii.product_id WHERE ii.invoice_id = ?""",
            (inv_id,),
        ).fetchall()
        customer = None
        if invoice["customer_id"]:
            customer = conn.execute("SELECT * FROM customers WHERE id = ?", (invoice["customer_id"],)).fetchone()
        account = conn.execute(
            "SELECT * FROM installment_accounts WHERE invoice_id = ? ORDER BY id DESC LIMIT 1",
            (inv_id,),
        ).fetchone()
        payments = []
        if account:
            payments = conn.execute(
                """SELECT ip.*, u.full_name as cashier FROM installment_payments ip
                   LEFT JOIN users u ON u.id = ip.user_id
                   WHERE ip.account_id = ? ORDER BY ip.created_at DESC""",
                (account["id"],),
            ).fetchall()
    return jsonify({
        "success": True,
        "invoice": dict(invoice),
        "items": [dict(i) for i in items],
        "customer": dict(customer) if customer else None,
        "account": dict(account) if account else None,
        "payments": [dict(p) for p in payments],
    })


@bp.route("/inventory/receive", methods=["POST"])
@login_required
def inventory_receive():
    from datetime import datetime as _dt

    data = request.get_json() or {}
    product_id = data.get("product_id")
    quantity = _num(data, "quantity")
    new_purchase_price = data.get("purchase_price")

    if not product_id or quantity <= 0:
        return jsonify({"success": False, "error": "بيانات غير صالحة"}), 400

    with get_db() as conn:
        product = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        if not product:
            return jsonify({"success": False, "error": "المنتج غير موجود"}), 404

        new_stock = float(product["stock"] or 0) + quantity
        if new_purchase_price is not None and str(new_purchase_price) != "":
            new_price = _num({"v": new_purchase_price}, "v", float(product["purchase_price"] or 0))
            if abs(new_price - float(product["purchase_price"] or 0)) > 0.001:
                conn.execute(
                    """INSERT INTO price_history (product_id, old_purchase, new_purchase,
                       old_sell, new_sell, user_id) VALUES (?, ?, ?, ?, ?, ?)""",
                    (product_id, product["purchase_price"], new_price,
                     product["sell_price"], product["sell_price"], g.user["id"]),
                )
            conn.execute(
                "UPDATE products SET stock = ?, purchase_price = ?, updated_at = ? WHERE id = ?",
                (new_stock, new_price, _dt.now().isoformat(), product_id),
            )
        else:
            conn.execute(
                "UPDATE products SET stock = ?, updated_at = ? WHERE id = ?",
                (new_stock, _dt.now().isoformat(), product_id),
            )

        conn.execute(
            """INSERT INTO stock_movements (product_id, movement_type, quantity,
               reference_type, user_id, notes)
               VALUES (?, 'receive', ?, 'quick_receive', ?, ?)""",
            (product_id, quantity, g.user["id"], "استلام بضاعة سريع"),
        )
        from app.database import log_audit as _log_audit
        _log_audit(conn, g.user["id"], "quick_receive", "product", product_id, f"+{quantity}")

    return jsonify({
        "success": True,
        "product_id": product_id,
        "name": product["name"],
        "new_stock": new_stock,
    })


@bp.route("/reports/sales-chart")
@login_required
def sales_chart():
    days = min(int(request.args.get("days", 30)), 180)
    with get_db() as conn:
        rows = conn.execute(
            f"""SELECT date(created_at) as d,
                   COALESCE(SUM(total_amount), 0) as total,
                   COALESCE(SUM(cash_amount), 0) as cash,
                   COALESCE(SUM(installment_amount), 0) as debt
               FROM invoices
               WHERE status = 'completed' AND date(created_at) >= date('now','localtime','-{days} days')
               GROUP BY date(created_at) ORDER BY d""",
        ).fetchall()

    from datetime import date, timedelta
    by_day = {r["d"]: r for r in rows}
    labels, totals, cash_vals, debt_vals = [], [], [], []
    for i in range(days - 1, -1, -1):
        d = (date.today() - timedelta(days=i)).isoformat()
        labels.append(d[5:])  # MM-DD
        row = by_day.get(d)
        totals.append(float(row["total"]) if row else 0)
        cash_vals.append(float(row["cash"]) if row else 0)
        debt_vals.append(float(row["debt"]) if row else 0)

    return jsonify({"success": True, "labels": labels, "totals": totals, "cash": cash_vals, "debt": debt_vals})


@bp.route("/update/check")
@login_required
def update_check_api():
    """Live network check - used only by the explicit 'check now' button."""
    from app.services.update_service import check_for_updates, get_current_version
    return jsonify({"success": True, "current": get_current_version(), "update": check_for_updates()})


@bp.route("/update/status")
@login_required
def update_status_api():
    """Fast, network-free cached status - safe to poll on every page load."""
    from app.services.update_service import get_cached_update_status
    return jsonify({"success": True, "update": get_cached_update_status()})
