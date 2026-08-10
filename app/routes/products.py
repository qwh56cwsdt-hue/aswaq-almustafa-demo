from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from app.database import get_db, log_audit, queue_sync
from app.routes.auth import login_required

bp = Blueprint("products", __name__, url_prefix="/products")


@bp.route("/")
@login_required
def index():
    q = request.args.get("q", "")
    category_id = request.args.get("category", "")
    with get_db() as conn:
        categories = conn.execute("SELECT * FROM categories ORDER BY name").fetchall()
        sql = """SELECT p.*, c.name as category_name FROM products p
                 LEFT JOIN categories c ON c.id = p.category_id WHERE p.is_active = 1"""
        params = []
        if q:
            sql += " AND (p.name LIKE ? OR p.barcode LIKE ?)"
            params.extend([f"%{q}%", f"%{q}%"])
        if category_id:
            sql += " AND p.category_id = ?"
            params.append(category_id)
        sql += " ORDER BY p.name"
        products = conn.execute(sql, params).fetchall()
    return render_template("products/index.html", products=products, categories=categories, q=q)


@bp.route("/add", methods=["GET", "POST"])
@login_required
def add():
    prefill_barcode = request.args.get("barcode", "")
    with get_db() as conn:
        categories = conn.execute("SELECT * FROM categories ORDER BY name").fetchall()
        if request.method == "POST":
            data = _product_form_data(request.form)
            existing = conn.execute(
                "SELECT id FROM products WHERE barcode = ?", (data["barcode"],)
            ).fetchone()
            if existing and data["barcode"]:
                flash("الباركود موجود مسبقاً", "danger")
            else:
                cur = conn.execute(
                    """INSERT INTO products (barcode, name, category_id, purchase_price,
                       sell_price, wholesale_price, pack_qty, stock, alert_level, is_weight, expiry_date, unit)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        data["barcode"], data["name"], data["category_id"],
                        data["purchase_price"], data["sell_price"], data["wholesale_price"],
                        data["pack_qty"], data["stock"],
                        data["alert_level"], data["is_weight"], data["expiry_date"], data["unit"],
                    ),
                )
                if data["stock"]:
                    conn.execute(
                        """INSERT INTO stock_movements (product_id, movement_type, quantity,
                           reference_type, user_id, notes) VALUES (?, 'opening_balance', ?, 'product', ?, ?)""",
                        (cur.lastrowid, data["stock"], g.user["id"], "الرصيد الافتتاحي عند إضافة المنتج"),
                    )
                log_audit(conn, g.user["id"], "add_product", "product", cur.lastrowid)
                queue_sync(conn, "products", cur.lastrowid, "insert")
                flash("تمت إضافة المنتج", "success")
                return redirect(url_for("products.index"))
    return render_template("products/form.html", product=None, categories=categories, prefill_barcode=prefill_barcode)


@bp.route("/<int:product_id>/edit", methods=["GET", "POST"])
@login_required
def edit(product_id):
    with get_db() as conn:
        product = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        categories = conn.execute("SELECT * FROM categories ORDER BY name").fetchall()
        if not product:
            flash("المنتج غير موجود", "danger")
            return redirect(url_for("products.index"))
        if request.method == "POST":
            data = _product_form_data(request.form)
            dup = conn.execute(
                "SELECT id FROM products WHERE barcode = ? AND id != ?",
                (data["barcode"], product_id),
            ).fetchone()
            if dup and data["barcode"]:
                flash("الباركود مستخدم لمنتج آخر", "danger")
            else:
                conn.execute(
                    """INSERT INTO price_history (product_id, old_purchase, new_purchase,
                       old_sell, new_sell, user_id) VALUES (?, ?, ?, ?, ?, ?)""",
                    (
                        product_id, product["purchase_price"], data["purchase_price"],
                        product["sell_price"], data["sell_price"], g.user["id"],
                    ),
                )
                conn.execute(
                    """UPDATE products SET barcode=?, name=?, category_id=?, purchase_price=?,
                       sell_price=?, wholesale_price=?, pack_qty=?, stock=?, alert_level=?, is_weight=?, expiry_date=?,
                       unit=?, updated_at=CURRENT_TIMESTAMP WHERE id=?""",
                    (
                        data["barcode"], data["name"], data["category_id"],
                        data["purchase_price"], data["sell_price"], data["wholesale_price"],
                        data["pack_qty"], data["stock"],
                        data["alert_level"], data["is_weight"], data["expiry_date"],
                        data["unit"], product_id,
                    ),
                )
                log_audit(conn, g.user["id"], "edit_product", "product", product_id)
                flash("تم تحديث المنتج", "success")
                return redirect(url_for("products.index"))
    return render_template("products/form.html", product=product, categories=categories)


@bp.route("/<int:product_id>/delete", methods=["POST"])
@login_required
def delete(product_id):
    """Soft delete - moves the product to the Trash. Nothing is lost; it can be restored."""
    with get_db() as conn:
        product = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        if not product:
            flash("المنتج غير موجود", "danger")
        else:
            conn.execute(
                "UPDATE products SET is_active = 0, deleted_at = CURRENT_TIMESTAMP WHERE id = ?",
                (product_id,),
            )
            log_audit(conn, g.user["id"], "delete_product", "product", product_id, product["name"])
            flash(f"تم نقل \"{product['name']}\" إلى سلة المحذوفات - يمكنك استرجاعه من هناك", "warning")
    return redirect(request.referrer or url_for("products.index"))


@bp.route("/trash")
@login_required
def trash():
    with get_db() as conn:
        products = conn.execute(
            "SELECT * FROM products WHERE is_active = 0 AND deleted_at IS NOT NULL ORDER BY deleted_at DESC"
        ).fetchall()
    return render_template("products/trash.html", products=products)


@bp.route("/<int:product_id>/restore", methods=["POST"])
@login_required
def restore(product_id):
    with get_db() as conn:
        product = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        conn.execute(
            "UPDATE products SET is_active = 1, deleted_at = NULL WHERE id = ?", (product_id,)
        )
        log_audit(conn, g.user["id"], "restore_product", "product", product_id, product["name"] if product else "")
    flash("تم استرجاع المنتج بنجاح", "success")
    return redirect(url_for("products.trash"))


@bp.route("/<int:product_id>/delete-forever", methods=["POST"])
@login_required
def delete_forever(product_id):
    with get_db() as conn:
        product = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        if not product:
            flash("المنتج غير موجود", "danger")
            return redirect(url_for("products.trash"))
        try:
            conn.execute("DELETE FROM products WHERE id = ?", (product_id,))
            log_audit(conn, g.user["id"], "delete_product_forever", "product", product_id, product["name"])
            flash(f"تم حذف \"{product['name']}\" نهائياً", "success")
        except Exception:
            flash("لا يمكن الحذف النهائي لوجود فواتير أو سجلات مرتبطة بهذا المنتج - يمكن تركه في سلة المحذوفات", "danger")
    return redirect(url_for("products.trash"))


@bp.route("/bulk-price", methods=["GET", "POST"])
@login_required
def bulk_price():
    with get_db() as conn:
        if request.method == "POST":
            change_type = request.form.get("change_type")
            value = float(request.form.get("value", 0))
            target = request.form.get("target", "sell")
            category_id = request.form.get("category_id") or None

            sql = "SELECT * FROM products WHERE is_active = 1"
            params = []
            if category_id:
                sql += " AND category_id = ?"
                params.append(category_id)
            products = conn.execute(sql, params).fetchall()

            for p in products:
                if target in ("sell", "both"):
                    old_sell = float(p["sell_price"])
                    new_sell = old_sell * (1 + value / 100) if change_type == "percent" else old_sell + value
                    conn.execute("UPDATE products SET sell_price = ? WHERE id = ?", (max(0, new_sell), p["id"]))
                if target in ("purchase", "both"):
                    old_p = float(p["purchase_price"])
                    new_p = old_p * (1 + value / 100) if change_type == "percent" else old_p + value
                    conn.execute("UPDATE products SET purchase_price = ? WHERE id = ?", (max(0, new_p), p["id"]))

            flash(f"تم تعديل أسعار {len(products)} منتج", "success")
            return redirect(url_for("products.index"))

        categories = conn.execute("SELECT * FROM categories ORDER BY name").fetchall()
    return render_template("products/bulk_price.html", categories=categories)


@bp.route("/categories", methods=["GET", "POST"])
@login_required
def categories():
    with get_db() as conn:
        if request.method == "POST":
            name = request.form.get("name", "").strip()
            if name:
                conn.execute("INSERT INTO categories (name) VALUES (?)", (name,))
                flash("تمت إضافة التصنيف", "success")
        cats = conn.execute("SELECT * FROM categories ORDER BY name").fetchall()
    return render_template("products/categories.html", categories=cats)


def _product_form_data(form):
    pack_qty = float(form.get("pack_qty") or 1)
    if pack_qty < 1:
        pack_qty = 1
    return {
        "barcode": form.get("barcode", "").strip() or None,
        "name": form.get("name", "").strip(),
        "category_id": form.get("category_id") or None,
        "purchase_price": float(form.get("purchase_price") or 0),
        "sell_price": float(form.get("sell_price") or 0),
        "wholesale_price": float(form.get("wholesale_price") or 0),
        "pack_qty": pack_qty,
        "stock": float(form.get("stock") or 0),
        "alert_level": float(form.get("alert_level") or 5),
        "is_weight": 1 if form.get("is_weight") else 0,
        "expiry_date": form.get("expiry_date") or None,
        "unit": form.get("unit", "قطعة"),
    }
