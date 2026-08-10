from flask import Blueprint, render_template

from app.database import get_db
from app.routes.auth import login_required

bp = Blueprint("main", __name__)


@bp.route("/")
@login_required
def dashboard():
    with get_db() as conn:
        # SQLite CURRENT_TIMESTAMP is UTC; convert both sides to local date
        # so "فواتير اليوم" matches what the cashier sees on the wall clock.
        today_row = conn.execute(
            """SELECT COUNT(*) as invoices,
                      COALESCE(SUM(total_amount),0) as sales,
                      COALESCE(SUM(cash_amount),0) as cash
               FROM invoices
               WHERE status = 'completed'
                 AND date(created_at, 'localtime') = date('now', 'localtime')"""
        ).fetchone()
        today = {
            "invoices": int(today_row["invoices"] or 0),
            "sales": float(today_row["sales"] or 0),
            "cash": float(today_row["cash"] or 0),
        }

        low_stock = conn.execute(
            """SELECT COUNT(*) as c FROM products
               WHERE is_active = 1 AND IFNULL(deleted_at,'') = ''
                 AND stock <= alert_level"""
        ).fetchone()["c"]

        active_installments = conn.execute(
            """SELECT COALESCE(SUM(remaining),0) as total FROM installment_accounts
               WHERE status = 'active'"""
        ).fetchone()["total"]

        top_products = conn.execute(
            """SELECT p.name, SUM(ii.quantity) as qty, SUM(ii.quantity * ii.price) as revenue
               FROM invoice_items ii
               JOIN products p ON p.id = ii.product_id
               JOIN invoices i ON i.id = ii.invoice_id
               WHERE i.created_at >= date('now','localtime','-7 days')
               GROUP BY p.id ORDER BY qty DESC LIMIT 5"""
        ).fetchall()

        due_installments = conn.execute(
            """SELECT c.id, c.name, c.phone, ia.remaining, ia.due_date
               FROM installment_accounts ia
               JOIN customers c ON c.id = ia.customer_id
               WHERE ia.status = 'active' AND ia.remaining > 0
               AND (ia.due_date IS NULL OR date(ia.due_date) <= date('now','localtime','+7 days'))
               ORDER BY ia.due_date LIMIT 5"""
        ).fetchall()

        today_invoices = conn.execute(
            """SELECT i.invoice_number, i.total_amount, i.payment_type, i.created_at,
                      c.name as customer_name
               FROM invoices i
               LEFT JOIN customers c ON c.id = i.customer_id
               WHERE i.status = 'completed'
                 AND date(i.created_at, 'localtime') = date('now', 'localtime')
               ORDER BY i.created_at DESC LIMIT 15"""
        ).fetchall()

    return render_template(
        "main/dashboard.html",
        today=today,
        low_stock=low_stock,
        active_installments=active_installments,
        top_products=top_products,
        due_installments=due_installments,
        today_invoices=today_invoices,
    )
