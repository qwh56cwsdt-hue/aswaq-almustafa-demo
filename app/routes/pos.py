import json

from flask import Blueprint, g, render_template, request

from app.database import get_db
from app.routes.auth import login_required
from app.services.pos_service import get_open_shift, get_held_sales

bp = Blueprint("pos", __name__, url_prefix="/pos")


@bp.route("/")
@login_required
def index():
    with get_db() as conn:
        shift = get_open_shift(conn, g.user["id"])
        quick_keys = conn.execute(
            """SELECT qk.*, p.name, p.sell_price, p.barcode, p.stock,
                      COALESCE(p.wholesale_price, 0) AS wholesale_price,
                      COALESCE(p.pack_qty, 1) AS pack_qty
               FROM quick_keys qk JOIN products p ON p.id = qk.product_id
               WHERE p.is_active = 1 ORDER BY qk.position"""
        ).fetchall()
        customers = conn.execute(
            "SELECT id, name, phone FROM customers WHERE is_active = 1 ORDER BY name LIMIT 100"
        ).fetchall()
        held = get_held_sales(conn)

    held_with_totals = []
    for h in held:
        row = dict(h)
        try:
            items = json.loads(row.get("cart_data") or "[]")
            row["total"] = sum(float(i.get("quantity", 0)) * float(i.get("price", 0)) for i in items)
        except (ValueError, TypeError):
            row["total"] = 0
        held_with_totals.append(row)

    return render_template(
        "pos/index.html",
        shift=shift,
        quick_keys=quick_keys,
        customers=customers,
        held_sales=held_with_totals,
    )


@bp.route("/shift")
@login_required
def shift_page():
    from flask import g
    with get_db() as conn:
        shift = get_open_shift(conn, g.user["id"])
        closed = conn.execute(
            "SELECT * FROM shifts WHERE user_id = ? AND status = 'closed' ORDER BY closed_at DESC LIMIT 10",
            (g.user["id"],),
        ).fetchall()
    return render_template("pos/shift.html", shift=shift, closed_shifts=closed)


@bp.route("/returns")
@login_required
def returns_page():
    return render_template("pos/returns.html")


@bp.route("/display")
@login_required
def customer_display():
    return render_template("pos/customer_display.html")
