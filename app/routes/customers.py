from datetime import datetime

from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from app.database import get_db, get_setting, log_audit
from app.routes.auth import login_required
from app.services.pdf_service import build_report_pdf, pdf_response

bp = Blueprint("customers", __name__, url_prefix="/customers")


def _money(amount):
    try:
        amount = float(amount or 0)
    except (TypeError, ValueError):
        amount = 0
    return f"{amount:,.0f} {get_setting('currency', 'د.ع')}"


FILTER_LABELS = {
    "all": "كل الديون",
    "24h": "آخر 24 ساعة",
    "unprinted": "لم تُطبع بعد",
}


def _data_customers(q, filt="all"):
    where = ["c.is_active = 1"]
    params = []
    if q:
        where.append("(c.name LIKE ? OR c.phone LIKE ?)")
        params.extend([f"%{q}%", f"%{q}%"])
    if filt == "24h":
        where.append(
            """(
                EXISTS (
                    SELECT 1 FROM installment_accounts ia
                    WHERE ia.customer_id = c.id
                      AND datetime(ia.created_at) >= datetime('now', 'localtime', '-1 day')
                ) OR EXISTS (
                    SELECT 1 FROM invoices i
                    WHERE i.customer_id = c.id AND i.payment_type IN ('installment','split')
                      AND datetime(i.created_at) >= datetime('now', 'localtime', '-1 day')
                ) OR EXISTS (
                    SELECT 1 FROM installment_payments ip
                    WHERE ip.customer_id = c.id
                      AND datetime(ip.created_at) >= datetime('now', 'localtime', '-1 day')
                )
            )"""
        )
    elif filt == "unprinted":
        where.append("c.debts_printed_at IS NULL")
        where.append(
            """COALESCE((SELECT SUM(remaining) FROM installment_accounts
                         WHERE customer_id = c.id AND status = 'active'), 0) > 0"""
        )

    sql = f"""SELECT c.*,
               COALESCE((SELECT SUM(remaining) FROM installment_accounts
                         WHERE customer_id = c.id AND status = 'active'), 0) as total_remaining,
               COALESCE((SELECT SUM(paid_amount) FROM installment_accounts
                         WHERE customer_id = c.id AND status = 'active'), 0) as total_paid
               FROM customers c
               WHERE {' AND '.join(where)}
               ORDER BY c.name"""
    with get_db() as conn:
        return conn.execute(sql, params).fetchall()


@bp.route("/")
@login_required
def index():
    q = request.args.get("q", "").strip()
    filt = request.args.get("filter", "all")
    if filt not in FILTER_LABELS:
        filt = "all"
    customers = _data_customers(q, filt)
    return render_template(
        "customers/index.html",
        customers=customers,
        q=q,
        filt=filt,
        filter_labels=FILTER_LABELS,
    )


@bp.route("/debts/pdf")
@login_required
def debts_pdf():
    q = request.args.get("q", "").strip()
    filt = request.args.get("filter", "all")
    if filt not in FILTER_LABELS:
        filt = "all"
    customers = _data_customers(q, filt)
    rows = [
        [c["name"], c["phone"] or "-", _money(c["total_paid"]), _money(c["total_remaining"])]
        for c in customers
    ]
    total_paid = sum(float(c["total_paid"]) for c in customers)
    total_remaining = sum(float(c["total_remaining"]) for c in customers)
    if rows:
        rows.append(["الإجمالي", "", _money(total_paid), _money(total_remaining)])
    meta = [f"فلتر: {FILTER_LABELS[filt]}"]
    if q:
        meta.append(f"بحث: {q}")
    pdf = build_report_pdf(
        title="قائمة المديونين",
        store_name=get_setting("store_name", "أسواق المصطفى"),
        meta_lines=meta,
        kpis=[
            ("عدد الزبائن", len(customers)),
            ("المسدد", _money(total_paid)),
            ("المتبقي", _money(total_remaining)),
        ],
        tables=[{
            "headers": ["الاسم", "الهاتف", "المدفوع", "المتبقي"],
            "rows": rows,
            "bold_last_row": bool(rows),
        }],
    )
    # Mark exported customers so "لم تُطبع" excludes them next time.
    if customers:
        ids = [c["id"] for c in customers]
        placeholders = ",".join("?" * len(ids))
        with get_db() as conn:
            conn.execute(
                f"UPDATE customers SET debts_printed_at = ? WHERE id IN ({placeholders})",
                [datetime.now().isoformat(), *ids],
            )
    return pdf_response(pdf, f"قائمة_المديونين_{filt}_{datetime.now():%Y%m%d_%H%M}.pdf")


@bp.route("/add", methods=["GET", "POST"])
@login_required
def add():
    if request.method == "POST":
        with get_db() as conn:
            cur = conn.execute(
                """INSERT INTO customers (name, phone, credit_limit, notes)
                   VALUES (?, ?, ?, ?)""",
                (
                    request.form.get("name", "").strip(),
                    request.form.get("phone", "").strip(),
                    float(request.form.get("credit_limit") or 0),
                    request.form.get("notes", ""),
                ),
            )
            log_audit(conn, g.user["id"], "add_customer", "customer", cur.lastrowid)
            flash("تمت إضافة الزبون", "success")
            return redirect(url_for("customers.detail", customer_id=cur.lastrowid))
    return render_template("customers/form.html", customer=None)


def _data_customer_detail(customer_id):
    with get_db() as conn:
        customer = conn.execute("SELECT * FROM customers WHERE id = ?", (customer_id,)).fetchone()
        if not customer:
            return None

        # Only open (active) debts appear on the statement. When the customer
        # finishes paying, paid/remaining and both tables reset to empty/zero.
        accounts = conn.execute(
            """SELECT ia.*, i.invoice_number FROM installment_accounts ia
               LEFT JOIN invoices i ON i.id = ia.invoice_id
               WHERE ia.customer_id = ? AND ia.status = 'active' AND ia.remaining > 0
               ORDER BY ia.created_at DESC""",
            (customer_id,),
        ).fetchall()

        payments = conn.execute(
            """SELECT ip.*, u.full_name as cashier FROM installment_payments ip
               LEFT JOIN users u ON u.id = ip.user_id
               JOIN installment_accounts ia ON ia.id = ip.account_id
               WHERE ip.customer_id = ? AND ia.status = 'active' AND ia.remaining > 0
               ORDER BY ip.created_at DESC""",
            (customer_id,),
        ).fetchall()

        purchases = conn.execute(
            """SELECT i.* FROM invoices i
               WHERE i.customer_id = ? AND i.status = 'completed'
               ORDER BY i.created_at DESC LIMIT 20""",
            (customer_id,),
        ).fetchall()

        summary = conn.execute(
            """SELECT COALESCE(SUM(total_amount),0) as total_debt,
                      COALESCE(SUM(paid_amount),0) as total_paid,
                      COALESCE(SUM(remaining),0) as total_remaining
               FROM installment_accounts
               WHERE customer_id = ? AND status = 'active' AND remaining > 0""",
            (customer_id,),
        ).fetchone()

    return {
        "customer": customer,
        "accounts": accounts,
        "payments": payments,
        "purchases": purchases,
        "summary": summary,
    }


@bp.route("/<int:customer_id>")
@login_required
def detail(customer_id):
    d = _data_customer_detail(customer_id)
    if not d:
        flash("الزبون غير موجود", "danger")
        return redirect(url_for("customers.index"))
    return render_template("customers/detail.html", **d)


@bp.route("/<int:customer_id>/pdf")
@login_required
def detail_pdf(customer_id):
    d = _data_customer_detail(customer_id)
    if not d:
        flash("الزبون غير موجود", "danger")
        return redirect(url_for("customers.index"))

    customer, summary = d["customer"], d["summary"]
    account_rows = [
        [a["invoice_number"] or a["id"], _money(a["total_amount"]), _money(a["paid_amount"]),
         _money(a["remaining"]), "مسدد" if a["status"] == "closed" else "قائم"]
        for a in d["accounts"]
    ]
    payment_rows = [
        [p["created_at"][:16], _money(p["amount"]), p["cashier"] or "-", p["notes"] or ""]
        for p in d["payments"]
    ]
    pdf = build_report_pdf(
        title=f"كشف حساب - {customer['name']}",
        store_name=get_setting("store_name", "أسواق المصطفى"),
        meta_lines=[f"الهاتف: {customer['phone'] or 'لا يوجد'}"],
        kpis=[
            ("المدفوع", _money(summary["total_paid"])),
            ("المتبقي", _money(summary["total_remaining"])),
        ],
        tables=[
            {"heading": "حسابات الدين", "headers": ["الفاتورة", "المبلغ", "مدفوع", "متبقي", "الحالة"], "rows": account_rows},
            {"heading": "سجل الدفعات", "headers": ["التاريخ", "المبلغ", "الكاشير", "ملاحظات"], "rows": payment_rows},
        ],
    )
    safe_name = "".join(c for c in customer["name"] if c not in '\\/:*?"<>|')
    return pdf_response(pdf, f"كشف_حساب_{safe_name}_{datetime.now():%Y%m%d}.pdf")


@bp.route("/<int:customer_id>/pay", methods=["POST"])
@login_required
def pay(customer_id):
    amount = float(request.form.get("amount", 0))
    notes = request.form.get("notes", "")
    if amount <= 0:
        flash("المبلغ غير صالح", "danger")
        return redirect(url_for("customers.detail", customer_id=customer_id))

    with get_db() as conn:
        remaining_to_pay = amount
        accounts = conn.execute(
            """SELECT * FROM installment_accounts
               WHERE customer_id = ? AND status = 'active' AND remaining > 0
               ORDER BY created_at""",
            (customer_id,),
        ).fetchall()

        for acc in accounts:
            if remaining_to_pay <= 0:
                break
            pay_amount = min(remaining_to_pay, float(acc["remaining"]))
            new_paid = float(acc["paid_amount"]) + pay_amount
            new_remaining = float(acc["remaining"]) - pay_amount
            status = "closed" if new_remaining <= 0.01 else "active"
            conn.execute(
                """UPDATE installment_accounts SET paid_amount=?, remaining=?, status=?
                   WHERE id=?""",
                (new_paid, new_remaining, status, acc["id"]),
            )
            conn.execute(
                """INSERT INTO installment_payments (account_id, customer_id, amount, user_id, notes)
                   VALUES (?, ?, ?, ?, ?)""",
                (acc["id"], customer_id, pay_amount, g.user["id"], notes),
            )
            remaining_to_pay -= pay_amount

        log_audit(conn, g.user["id"], "installment_payment", "customer", customer_id, str(amount))

    flash(f"تم تسجيل دفعة {amount:,.0f} {get_setting('currency', 'د.ع')}", "success")
    return redirect(url_for("customers.detail", customer_id=customer_id))
