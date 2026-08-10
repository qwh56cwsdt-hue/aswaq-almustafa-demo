from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from app.database import get_db, get_setting, set_setting
from app.routes.auth import admin_required, login_required
from app.services.finance_service import (
    add_capital_transaction,
    get_capital_balance,
    get_capital_history,
    get_financial_summary,
)

bp = Blueprint("finance", __name__, url_prefix="/finance")


@bp.route("/")
@login_required
def index():
    date_from = request.args.get("from", "")
    date_to = request.args.get("to", "")
    summary = get_financial_summary(date_from or None, date_to or None)
    return render_template(
        "finance/index.html",
        summary=summary,
        date_from=date_from,
        date_to=date_to,
    )


@bp.route("/account/<account_key>")
@login_required
def account_detail(account_key):
    date_from = request.args.get("from", "")
    date_to = request.args.get("to", "")
    summary = get_financial_summary(date_from or None, date_to or None)
    account = next((a for a in summary["accounts"] if a["key"] == account_key), None)
    if not account:
        flash("الحساب غير موجود", "danger")
        return redirect(url_for("finance.index"))
    return render_template(
        "finance/account.html",
        account=account,
        summary=summary,
        date_from=date_from,
        date_to=date_to,
    )


@bp.route("/capital")
@login_required
@admin_required
def capital():
    with get_db() as conn:
        balance = get_capital_balance(conn)
        history = get_capital_history(conn)
    return render_template("finance/capital.html", balance=balance, history=history)


@bp.route("/capital/add", methods=["POST"])
@login_required
@admin_required
def capital_add():
    transaction_type = request.form.get("transaction_type", "inject")
    amount = float(request.form.get("amount") or 0)
    notes = request.form.get("notes", "")

    with get_db() as conn:
        _id, error = add_capital_transaction(conn, transaction_type, amount, notes, g.user["id"])
        if error:
            flash(error, "danger")
        else:
            label = "إضافة أموال" if transaction_type == "inject" else "سحب أموال"
            flash(f"تم تسجيل {label} بمقدار {amount:,.0f}", "success")

    return redirect(url_for("finance.capital"))


@bp.route("/budget", methods=["GET", "POST"])
@login_required
@admin_required
def budget():
    if request.method == "POST":
        set_setting("budget_monthly_sales_target", request.form.get("sales_target", "0"), "finance")
        set_setting("budget_monthly_expense_limit", request.form.get("expense_limit", "0"), "finance")
        flash("تم حفظ الموازنة", "success")
        return redirect(url_for("finance.budget"))

    sales_target = float(get_setting("budget_monthly_sales_target", "0") or 0)
    expense_limit = float(get_setting("budget_monthly_expense_limit", "0") or 0)

    with get_db() as conn:
        actual_sales = conn.execute(
            """SELECT COALESCE(SUM(total_amount),0) as v FROM invoices
               WHERE status='completed' AND strftime('%Y-%m', created_at) = strftime('%Y-%m', 'now', 'localtime')"""
        ).fetchone()["v"]
        actual_expenses = conn.execute(
            """SELECT COALESCE(SUM(amount),0) as v FROM expenses
               WHERE strftime('%Y-%m', created_at) = strftime('%Y-%m', 'now', 'localtime')"""
        ).fetchone()["v"]

    sales_pct = round(actual_sales / sales_target * 100, 1) if sales_target else None
    expense_pct = round(actual_expenses / expense_limit * 100, 1) if expense_limit else None

    return render_template(
        "finance/budget.html",
        sales_target=sales_target,
        expense_limit=expense_limit,
        actual_sales=actual_sales,
        actual_expenses=actual_expenses,
        sales_pct=sales_pct,
        expense_pct=expense_pct,
    )
