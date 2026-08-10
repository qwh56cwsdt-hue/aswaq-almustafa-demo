from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from app.database import get_db, log_audit
from app.routes.auth import login_required

bp = Blueprint("expenses", __name__, url_prefix="/expenses")


@bp.route("/")
@login_required
def index():
    period = request.args.get("period", "monthly")
    if period == "daily":
        filt = "date(created_at) = date('now','localtime')"
    elif period == "weekly":
        filt = "date(created_at) >= date('now','localtime','-7 days')"
    else:
        filt = "date(created_at) >= date('now','localtime','-30 days')"

    with get_db() as conn:
        expenses = conn.execute(
            f"""SELECT e.*, u.full_name FROM expenses e
                LEFT JOIN users u ON u.id = e.user_id
                WHERE {filt.replace('created_at', 'e.created_at')} ORDER BY e.created_at DESC"""
        ).fetchall()
        total = conn.execute(f"SELECT COALESCE(SUM(amount),0) as t FROM expenses WHERE {filt}").fetchone()
        by_category = conn.execute(
            f"SELECT category, SUM(amount) as total FROM expenses WHERE {filt} GROUP BY category"
        ).fetchall()
    return render_template(
        "expenses/index.html", expenses=expenses, total=total, by_category=by_category, period=period
    )


@bp.route("/add", methods=["GET", "POST"])
@login_required
def add():
    if request.method == "POST":
        with get_db() as conn:
            cur = conn.execute(
                "INSERT INTO expenses (category, amount, description, user_id) VALUES (?, ?, ?, ?)",
                (
                    request.form.get("category", "").strip(),
                    float(request.form.get("amount", 0)),
                    request.form.get("description", ""),
                    g.user["id"],
                ),
            )
            log_audit(conn, g.user["id"], "add_expense", "expense", cur.lastrowid)
            flash("تم تسجيل المصروف", "success")
            return redirect(url_for("expenses.index"))
    return render_template("expenses/form.html")
