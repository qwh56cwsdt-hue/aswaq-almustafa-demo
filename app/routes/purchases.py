from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from app.database import get_db, log_audit
from app.routes.auth import login_required

bp = Blueprint("purchases", __name__, url_prefix="/purchases")


@bp.route("/")
@login_required
def index():
    with get_db() as conn:
        purchases = conn.execute(
            """SELECT pu.*, s.name as supplier_name, u.full_name as user_name
               FROM purchases pu
               LEFT JOIN suppliers s ON s.id = pu.supplier_id
               LEFT JOIN users u ON u.id = pu.user_id
               ORDER BY pu.created_at DESC LIMIT 50"""
        ).fetchall()
    return render_template("purchases/index.html", purchases=purchases)


@bp.route("/add", methods=["GET", "POST"])
@login_required
def add():
    with get_db() as conn:
        suppliers = conn.execute("SELECT * FROM suppliers ORDER BY name").fetchall()
        products = conn.execute(
            "SELECT id, name, barcode, purchase_price, stock FROM products WHERE is_active = 1 ORDER BY name"
        ).fetchall()

        if request.method == "POST":
            supplier_id = request.form.get("supplier_id") or None
            notes = request.form.get("notes", "")
            product_ids = request.form.getlist("product_id[]")
            quantities = request.form.getlist("quantity[]")
            prices = request.form.getlist("price[]")

            items = []
            total = 0
            for pid, qty, price in zip(product_ids, quantities, prices):
                if pid and float(qty or 0) > 0:
                    q = float(qty)
                    p = float(price or 0)
                    items.append({"product_id": int(pid), "quantity": q, "price": p})
                    total += q * p

            if not items:
                flash("أضف مواد للفاتورة", "danger")
            else:
                cur = conn.execute(
                    "INSERT INTO purchases (supplier_id, user_id, total_amount, notes) VALUES (?, ?, ?, ?)",
                    (supplier_id, g.user["id"], total, notes),
                )
                purchase_id = cur.lastrowid
                for item in items:
                    conn.execute(
                        "INSERT INTO purchase_items (purchase_id, product_id, quantity, price) VALUES (?, ?, ?, ?)",
                        (purchase_id, item["product_id"], item["quantity"], item["price"]),
                    )
                    product = conn.execute(
                        "SELECT * FROM products WHERE id = ?", (item["product_id"],)
                    ).fetchone()
                    conn.execute(
                        "UPDATE products SET stock = stock + ?, purchase_price = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                        (item["quantity"], item["price"], item["product_id"]),
                    )
                    conn.execute(
                        """INSERT INTO stock_movements (product_id, movement_type, quantity,
                           reference_type, reference_id, user_id)
                           VALUES (?, 'purchase', ?, 'purchase', ?, ?)""",
                        (item["product_id"], item["quantity"], purchase_id, g.user["id"]),
                    )
                log_audit(conn, g.user["id"], "add_purchase", "purchase", purchase_id)
                flash("تم تسجيل فاتورة المشتريات", "success")
                return redirect(url_for("purchases.index"))

    return render_template("purchases/form.html", suppliers=suppliers, products=products)


@bp.route("/suppliers", methods=["GET", "POST"])
@login_required
def suppliers():
    with get_db() as conn:
        if request.method == "POST":
            conn.execute(
                "INSERT INTO suppliers (name, phone, address, notes) VALUES (?, ?, ?, ?)",
                (
                    request.form.get("name", "").strip(),
                    request.form.get("phone", ""),
                    request.form.get("address", ""),
                    request.form.get("notes", ""),
                ),
            )
            flash("تمت إضافة المورد", "success")
        suppliers_list = conn.execute("SELECT * FROM suppliers ORDER BY name").fetchall()
    return render_template("purchases/suppliers.html", suppliers=suppliers_list)
