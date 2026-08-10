from datetime import datetime

from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from app.database import get_db, get_setting, log_audit
from app.routes.auth import login_required
from app.services.pdf_service import build_report_pdf, pdf_response

bp = Blueprint("inventory", __name__, url_prefix="/inventory")


def _money(amount):
    try:
        amount = float(amount or 0)
    except (TypeError, ValueError):
        amount = 0
    return f"{amount:,.0f} {get_setting('currency', 'د.ع')}"


PERIOD_LABEL = {"daily": "يومي", "weekly": "أسبوعي", "monthly": "شهري"}


def _data_inventory(q, filter_type):
    with get_db() as conn:
        sql = """SELECT p.*, c.name as category_name,
                 (p.stock * p.purchase_price) as stock_value
                 FROM products p LEFT JOIN categories c ON c.id = p.category_id
                 WHERE p.is_active = 1"""
        params = []
        if q:
            sql += " AND (p.name LIKE ? OR p.barcode LIKE ?)"
            params.extend([f"%{q}%", f"%{q}%"])
        if filter_type == "low":
            sql += " AND p.stock <= p.alert_level"
        elif filter_type == "expiry":
            sql += " AND p.expiry_date IS NOT NULL AND date(p.expiry_date) <= date('now','localtime','+30 days')"
        elif filter_type == "negative":
            sql += " AND p.stock < 0"
        elif filter_type == "dead":
            days = conn.execute(
                "SELECT value FROM settings WHERE key = 'dead_stock_days'"
            ).fetchone()
            dead_days = int(days["value"]) if days else 90
            sql += f""" AND p.id NOT IN (
                SELECT DISTINCT ii.product_id FROM invoice_items ii
                JOIN invoices i ON i.id = ii.invoice_id
                WHERE date(i.created_at) >= date('now','localtime','-{dead_days} days')
            )"""
        sql += " ORDER BY p.name"
        products = conn.execute(sql, params).fetchall()

        totals = conn.execute(
            """SELECT COUNT(*) as count,
                      COALESCE(SUM(stock * purchase_price), 0) as total_value,
                      COALESCE(SUM(stock * sell_price), 0) as retail_value
               FROM products WHERE is_active = 1"""
        ).fetchone()
    return products, totals


@bp.route("/")
@login_required
def index():
    q = request.args.get("q", "")
    filter_type = request.args.get("filter", "")
    products, totals = _data_inventory(q, filter_type)
    return render_template(
        "inventory/index.html", products=products, totals=totals, q=q, filter_type=filter_type
    )


@bp.route("/pdf")
@login_required
def index_pdf():
    q = request.args.get("q", "")
    filter_type = request.args.get("filter", "")
    products, totals = _data_inventory(q, filter_type)
    rows = [
        [p["name"], p["barcode"] or "-", p["stock"], _money(p["stock_value"])]
        for p in products
    ]
    pdf = build_report_pdf(
        title="تقرير الجرد العام - المخزون الحالي",
        store_name=get_setting("store_name", "أسواق المصطفى"),
        kpis=[
            ("عدد الأصناف", totals["count"]),
            ("قيمة المخزون (شراء)", _money(totals["total_value"])),
            ("قيمة البيع", _money(totals["retail_value"])),
        ],
        tables=[{"headers": ["الاسم", "باركود", "المخزون", "القيمة"], "rows": rows}],
    )
    return pdf_response(pdf, f"الجرد_العام_{datetime.now():%Y%m%d_%H%M}.pdf")


def _data_audit(period):
    with get_db() as conn:
        if period == "daily":
            date_filter = "date(sm.created_at) = date('now','localtime')"
        elif period == "weekly":
            date_filter = "date(sm.created_at) >= date('now','localtime','-7 days')"
        else:
            date_filter = "date(sm.created_at) >= date('now','localtime','-30 days')"

        movements = conn.execute(
            f"""SELECT sm.*, p.name as product_name, u.full_name as user_name
                FROM stock_movements sm
                JOIN products p ON p.id = sm.product_id
                LEFT JOIN users u ON u.id = sm.user_id
                WHERE {date_filter}
                ORDER BY sm.created_at DESC LIMIT 200"""
        ).fetchall()

        summary = conn.execute(
            f"""SELECT movement_type, COUNT(*) as cnt, SUM(quantity) as total_qty
                FROM stock_movements sm WHERE {date_filter}
                GROUP BY movement_type"""
        ).fetchall()
    return movements, summary


@bp.route("/audit")
@login_required
def audit():
    period = request.args.get("period", "daily")
    movements, summary = _data_audit(period)
    return render_template("inventory/audit.html", movements=movements, summary=summary, period=period)


@bp.route("/audit/pdf")
@login_required
def audit_pdf():
    period = request.args.get("period", "daily")
    movements, summary = _data_audit(period)
    rows = [
        [m["created_at"][:16], m["product_name"], m["movement_type"], m["quantity"], m["user_name"] or "", m["notes"] or ""]
        for m in movements
    ]
    pdf = build_report_pdf(
        title=f"جرد الحركة - {PERIOD_LABEL.get(period, period)}",
        store_name=get_setting("store_name", "أسواق المصطفى"),
        kpis=[(s["movement_type"], s["cnt"]) for s in summary] or None,
        tables=[{
            "headers": ["التاريخ", "المادة", "النوع", "الكمية", "المستخدم", "ملاحظات"],
            "rows": rows,
            "col_weights": [1, 1.3, 0.9, 0.7, 1, 1.4],
        }],
        landscape_mode=True,
    )
    return pdf_response(pdf, f"جرد_الحركة_{period}_{datetime.now():%Y%m%d_%H%M}.pdf")


@bp.route("/receive")
@login_required
def receive_page():
    return render_template("inventory/receive.html")


@bp.route("/wastage", methods=["GET", "POST"])
@login_required
def wastage():
    with get_db() as conn:
        products = conn.execute(
            "SELECT id, name, stock FROM products WHERE is_active = 1 ORDER BY name"
        ).fetchall()
        if request.method == "POST":
            product_id = int(request.form.get("product_id"))
            quantity = float(request.form.get("quantity", 0))
            reason = request.form.get("reason", "")
            product = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
            if quantity <= 0 or quantity > float(product["stock"]):
                flash("كمية غير صالحة", "danger")
            else:
                conn.execute(
                    "INSERT INTO wastage (product_id, quantity, reason, user_id) VALUES (?, ?, ?, ?)",
                    (product_id, quantity, reason, g.user["id"]),
                )
                conn.execute(
                    "UPDATE products SET stock = stock - ? WHERE id = ?",
                    (quantity, product_id),
                )
                conn.execute(
                    """INSERT INTO stock_movements (product_id, movement_type, quantity,
                       reference_type, user_id, notes) VALUES (?, 'wastage', ?, 'wastage', ?, ?)""",
                    (product_id, -quantity, g.user["id"], reason),
                )
                log_audit(conn, g.user["id"], "wastage", "product", product_id)
                flash("تم تسجيل التلف/الفاقد", "success")
                return redirect(url_for("inventory.wastage"))

        records = conn.execute(
            """SELECT w.*, p.name as product_name FROM wastage w
               JOIN products p ON p.id = w.product_id ORDER BY w.created_at DESC LIMIT 50"""
        ).fetchall()
    return render_template("inventory/wastage.html", products=products, records=records)


@bp.route("/adjust/<int:product_id>", methods=["POST"])
@login_required
def adjust(product_id):
    new_stock = float(request.form.get("new_stock", 0))
    notes = request.form.get("notes", "جرد يدوي")
    with get_db() as conn:
        product = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        diff = new_stock - float(product["stock"])
        conn.execute("UPDATE products SET stock = ? WHERE id = ?", (new_stock, product_id))
        conn.execute(
            """INSERT INTO stock_movements (product_id, movement_type, quantity,
               reference_type, user_id, notes) VALUES (?, 'adjustment', ?, 'audit', ?, ?)""",
            (product_id, diff, g.user["id"], notes),
        )
        log_audit(conn, g.user["id"], "stock_adjust", "product", product_id, str(diff))
    flash("تم تعديل الكمية", "success")
    return redirect(url_for("inventory.index"))
