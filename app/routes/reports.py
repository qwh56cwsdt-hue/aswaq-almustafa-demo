from datetime import datetime

from flask import Blueprint, make_response, render_template, request

from app.database import get_db, get_setting
from app.routes.auth import login_required
from app.services.pdf_service import build_report_pdf, pdf_response

bp = Blueprint("reports", __name__, url_prefix="/reports")


def _store_name():
    return get_setting("store_name", "أسواق المصطفى")


def _currency():
    return get_setting("currency", "د.ع")


def _money(amount):
    try:
        amount = float(amount or 0)
    except (TypeError, ValueError):
        amount = 0
    return f"{amount:,.0f} {_currency()}"


def _pay_label(payment_type):
    return {"cash": "نقد", "installment": "دين"}.get(payment_type, payment_type or "-")


def _date_filter(date_from=None, date_to=None):
    parts = []
    params = []
    if date_from:
        parts.append("date(created_at) >= date(?)")
        params.append(date_from)
    if date_to:
        parts.append("date(created_at) <= date(?)")
        params.append(date_to)
    return (" AND ".join(parts), params) if parts else ("1=1", [])


def _period_filter(period):
    if period == "daily":
        return "date(i.created_at) = date('now','localtime')"
    if period == "weekly":
        return "date(i.created_at) >= date('now','localtime','-7 days')"
    return "date(i.created_at) >= date('now','localtime','-30 days')"


PERIOD_LABEL = {"daily": "يومي", "weekly": "أسبوعي", "monthly": "شهري"}


@bp.route("/")
@login_required
def index():
    return render_template("reports/index.html")


# ---------------------------------------------------------------- المبيعات
def _data_sales(date_from, date_to, payment_type, print_filter="all"):
    from app.services.finance_service import get_detailed_sales_report

    return get_detailed_sales_report(
        date_from, date_to, payment_type,
        print_filter=print_filter if print_filter in ("24h", "unprinted") else None,
    )


def _sales_args():
    from datetime import date, timedelta

    date_from = request.args.get("from", (date.today() - timedelta(days=30)).isoformat())
    date_to = request.args.get("to", date.today().isoformat())
    payment_type = request.args.get("payment", "") or None
    print_filter = request.args.get("filter", "all") or "all"
    if print_filter not in ("all", "24h", "unprinted"):
        print_filter = "all"
    return date_from, date_to, payment_type, print_filter


@bp.route("/sales")
@login_required
def sales():
    date_from, date_to, payment_type, print_filter = _sales_args()
    report = _data_sales(date_from, date_to, payment_type, print_filter)
    return render_template(
        "reports/sales_detailed.html",
        invoices=report["invoices"],
        stats=report["stats"],
        net_profit=report["net_profit"],
        date_from=date_from,
        date_to=date_to,
        payment_type=payment_type or "",
        print_filter=print_filter,
    )


@bp.route("/sales/pdf")
@login_required
def sales_pdf():
    date_from, date_to, payment_type, print_filter = _sales_args()
    report = _data_sales(date_from, date_to, payment_type, print_filter)
    stats = report["stats"]
    rows = [
        [
            inv["invoice_number"],
            inv["customer_name"] or "زبون نقدي",
            inv["cashier"] or "",
            _pay_label(inv["payment_type"]),
            _money(inv["total_amount"]),
            _money(inv["cash_amount"]),
            _money(inv["installment_amount"]),
            inv["created_at"][:16],
        ]
        for inv in report["invoices"]
    ]
    filter_labels = {"all": "الكل", "24h": "آخر 24 ساعة", "unprinted": "غير مطبوع"}
    meta = [f"فلتر: {filter_labels.get(print_filter, print_filter)}"]
    if print_filter != "24h":
        meta.append(f"من {date_from} إلى {date_to}")
    pdf = build_report_pdf(
        title="تقرير المبيعات التفصيلي",
        store_name=_store_name(),
        meta_lines=meta,
        kpis=[
            ("إجمالي المبيعات", _money(stats["total"])),
            ("عدد الفواتير", stats["cnt"]),
            ("نقد", _money(stats["cash"])),
            ("دين", _money(stats["inst"])),
            ("صافي الربح", _money(report["net_profit"])),
        ],
        tables=[{
            "headers": ["رقم الفاتورة", "الزبون", "الكاشير", "الدفع", "الإجمالي", "نقد", "دين", "التاريخ"],
            "rows": rows,
            "col_weights": [1.1, 1.3, 1, 0.8, 1.1, 1, 1, 1.2],
        }],
        landscape_mode=True,
    )
    # Exporting marks invoices printed so "غير مطبوع" won't include them again.
    if report["invoices"]:
        ids = [inv["id"] for inv in report["invoices"]]
        placeholders = ",".join("?" * len(ids))
        with get_db() as conn:
            conn.execute(
                f"UPDATE invoices SET printed_at = COALESCE(printed_at, ?) WHERE id IN ({placeholders})",
                [datetime.now().isoformat(timespec="seconds"), *ids],
            )
    return pdf_response(pdf, f"تقرير_المبيعات_{print_filter}_{datetime.now():%Y%m%d}.pdf")


# ----------------------------------------------------------------- الأرباح
def _period_bounds(period):
    return {"daily": 1, "weekly": 7, "monthly": 30}.get(period, 30)


def _data_profits(period):
    days = _period_bounds(period)
    filt = _period_filter(period)
    prev_filt = (
        f"date(i.created_at) >= date('now','localtime','-{days * 2} days') "
        f"AND date(i.created_at) < date('now','localtime','-{days} days')"
    )

    with get_db() as conn:
        profit = conn.execute(
            f"""SELECT COALESCE(SUM(ii.quantity * ii.price), 0) as revenue,
                       COALESCE(SUM(ii.quantity * ii.purchase_price), 0) as cost,
                       COUNT(DISTINCT i.id) as invoice_count
                FROM invoice_items ii
                JOIN invoices i ON i.id = ii.invoice_id
                WHERE i.status='completed' AND {filt}"""
        ).fetchone()

        prev_profit = conn.execute(
            f"""SELECT COALESCE(SUM(ii.quantity * ii.price), 0) as revenue,
                       COALESCE(SUM(ii.quantity * ii.purchase_price), 0) as cost
                FROM invoice_items ii
                JOIN invoices i ON i.id = ii.invoice_id
                WHERE i.status='completed' AND {prev_filt}"""
        ).fetchone()

        expenses = conn.execute(
            f"""SELECT COALESCE(SUM(amount), 0) as total FROM expenses
                WHERE {filt.replace('i.created_at', 'created_at')}"""
        ).fetchone()
        prev_expenses = conn.execute(
            f"""SELECT COALESCE(SUM(amount), 0) as total FROM expenses
                WHERE {prev_filt.replace('i.created_at', 'created_at')}"""
        ).fetchone()

        daily_breakdown = conn.execute(
            f"""SELECT date(i.created_at) as d,
                       COALESCE(SUM(ii.quantity * ii.price), 0) as revenue,
                       COALESCE(SUM(ii.quantity * (ii.price - ii.purchase_price)), 0) as profit
                FROM invoice_items ii JOIN invoices i ON i.id = ii.invoice_id
                WHERE i.status='completed' AND {filt}
                GROUP BY date(i.created_at) ORDER BY d DESC"""
        ).fetchall()

        net = float(profit["revenue"]) - float(profit["cost"]) - float(expenses["total"])
        prev_net = float(prev_profit["revenue"]) - float(prev_profit["cost"]) - float(prev_expenses["total"])

    def pct_change(current, previous):
        if not previous:
            return None
        return round((current - previous) / abs(previous) * 100, 1)

    comparison = {
        "revenue_change": pct_change(float(profit["revenue"]), float(prev_profit["revenue"])),
        "net_change": pct_change(net, prev_net),
        "prev_revenue": float(prev_profit["revenue"]),
        "prev_net": prev_net,
    }
    return {
        "profit": profit,
        "expenses": expenses,
        "net_profit": net,
        "comparison": comparison,
        "daily_breakdown": daily_breakdown,
    }


@bp.route("/profits")
@login_required
def profits():
    period = request.args.get("period", "monthly")
    d = _data_profits(period)
    return render_template("reports/profits.html", period=period, **d)


@bp.route("/profits/pdf")
@login_required
def profits_pdf():
    period = request.args.get("period", "monthly")
    d = _data_profits(period)
    profit = d["profit"]
    rows = [[r["d"], _money(r["revenue"]), _money(r["profit"])] for r in d["daily_breakdown"]]
    avg_invoice = (float(profit["revenue"]) / profit["invoice_count"]) if profit["invoice_count"] else 0
    pdf = build_report_pdf(
        title=f"تقرير الأرباح ({PERIOD_LABEL.get(period, period)})",
        store_name=_store_name(),
        kpis=[
            ("الإيرادات", _money(profit["revenue"])),
            ("تكلفة البضاعة", _money(profit["cost"])),
            ("المصاريف", _money(d["expenses"]["total"])),
            ("صافي الربح", _money(d["net_profit"])),
            ("عدد الفواتير", profit["invoice_count"] or 0),
            ("متوسط الفاتورة", _money(avg_invoice)),
        ],
        tables=[{
            "heading": "الربح يوماً بيوم",
            "headers": ["التاريخ", "الإيرادات", "الربح"],
            "rows": rows,
        }],
    )
    return pdf_response(pdf, f"تقرير_الارباح_{datetime.now():%Y%m%d}.pdf")


# -------------------------------------------------------------- الأكثر مبيعاً
def _data_top_products(period):
    filt = _period_filter(period)
    with get_db() as conn:
        products = conn.execute(
            f"""SELECT p.name, p.barcode, SUM(ii.quantity) as qty,
                       SUM(ii.quantity * ii.price) as revenue,
                       SUM(ii.quantity * (ii.price - ii.purchase_price)) as profit
                FROM invoice_items ii
                JOIN products p ON p.id = ii.product_id
                JOIN invoices i ON i.id = ii.invoice_id
                WHERE i.status='completed' AND {filt}
                GROUP BY p.id ORDER BY qty DESC LIMIT 30"""
        ).fetchall()
    return products


@bp.route("/top-products")
@login_required
def top_products():
    period = request.args.get("period", "weekly")
    products = _data_top_products(period)
    return render_template("reports/top_products.html", products=products, period=period)


@bp.route("/top-products/pdf")
@login_required
def top_products_pdf():
    period = request.args.get("period", "weekly")
    products = _data_top_products(period)
    rows = [
        [str(i + 1), p["name"], int(p["qty"] or 0), _money(p["revenue"]), _money(p["profit"])]
        for i, p in enumerate(products)
    ]
    pdf = build_report_pdf(
        title=f"الأكثر مبيعاً ({PERIOD_LABEL.get(period, period)})",
        store_name=_store_name(),
        tables=[{
            "headers": ["#", "المادة", "الكمية", "الإيراد", "الربح"],
            "rows": rows,
            "col_weights": [0.4, 1.6, 0.7, 1, 1],
        }],
    )
    return pdf_response(pdf, f"الاكثر_مبيعا_{datetime.now():%Y%m%d}.pdf")


# ------------------------------------------------------------------ تقرير Z
def _data_z_report():
    with get_db() as conn:
        today_stats = conn.execute(
            """SELECT COUNT(*) as invoices, COALESCE(SUM(total_amount),0) as sales,
                      COALESCE(SUM(cash_amount),0) as cash,
                      COALESCE(SUM(installment_amount),0) as installments
               FROM invoices WHERE status='completed'
               AND date(created_at) = date('now','localtime')"""
        ).fetchone()

        returns = conn.execute(
            """SELECT COALESCE(SUM(total_refund),0) as total FROM returns
               WHERE date(created_at) = date('now','localtime')"""
        ).fetchone()

        shifts = conn.execute(
            """SELECT s.*, u.full_name FROM shifts s
               JOIN users u ON u.id = s.user_id
               WHERE date(s.opened_at) = date('now','localtime')
               ORDER BY s.opened_at"""
        ).fetchall()
    return today_stats, returns, shifts


@bp.route("/z-report")
@login_required
def z_report():
    today_stats, returns, shifts = _data_z_report()
    return render_template("reports/z_report.html", today=today_stats, returns=returns, shifts=shifts)


@bp.route("/z-report/pdf")
@login_required
def z_report_pdf():
    today_stats, returns, shifts = _data_z_report()
    rows = [[s["full_name"], _money(s["total_sales"] or 0), _money(s["difference"] or 0)] for s in shifts]
    pdf = build_report_pdf(
        title=f"تقرير Z - إغلاق اليوم {datetime.now():%Y-%m-%d}",
        store_name=_store_name(),
        kpis=[
            ("فواتير", today_stats["invoices"]),
            ("مبيعات", _money(today_stats["sales"])),
            ("نقد", _money(today_stats["cash"])),
            ("دين", _money(today_stats["installments"])),
            ("مرتجعات", _money(returns["total"])),
        ],
        tables=[{
            "heading": "الورديات",
            "headers": ["الكاشير", "مبيعات", "الفرق"],
            "rows": rows,
        }],
    )
    return pdf_response(pdf, f"تقرير_Z_{datetime.now():%Y%m%d}.pdf")


# --------------------------------------------------------- اقتراح إعادة الطلب
def _data_reorder():
    with get_db() as conn:
        return conn.execute(
            """SELECT * FROM (
                   SELECT p.*,
                       COALESCE((
                           SELECT SUM(ii.quantity) / 30.0 FROM invoice_items ii
                           JOIN invoices i ON i.id = ii.invoice_id
                           WHERE ii.product_id = p.id
                           AND date(i.created_at) >= date('now','localtime','-30 days')
                       ), 0) as daily_avg
                   FROM products p WHERE p.is_active = 1
               ) WHERE stock <= alert_level OR daily_avg * 7 > stock
               ORDER BY stock ASC"""
        ).fetchall()


@bp.route("/reorder")
@login_required
def reorder_suggestions():
    return render_template("reports/reorder.html", products=_data_reorder())


@bp.route("/reorder/pdf")
@login_required
def reorder_pdf():
    products = _data_reorder()
    rows = [
        [
            p["name"], p["stock"], p["alert_level"], f"{(p['daily_avg'] or 0):.2f}",
            "ناقص" if p["stock"] <= p["alert_level"] else "يُنصح بالطلب",
        ]
        for p in products
    ]
    pdf = build_report_pdf(
        title="اقتراح إعادة الطلب",
        store_name=_store_name(),
        tables=[{"headers": ["المادة", "المخزون", "حد التنبيه", "معدل يومي", "الحالة"], "rows": rows}],
    )
    return pdf_response(pdf, f"اعادة_الطلب_{datetime.now():%Y%m%d}.pdf")


# ------------------------------------------------------------ هامش ربح منخفض
def _data_low_margin():
    threshold = float(get_setting("low_margin_percent", "5"))
    with get_db() as conn:
        products = conn.execute(
            """SELECT * FROM (
                   SELECT *,
                       CASE WHEN sell_price > 0 THEN ((sell_price - purchase_price) / sell_price * 100) ELSE 0 END as margin
                   FROM products WHERE is_active = 1 AND sell_price > 0
               ) WHERE margin <= ? ORDER BY margin""",
            (threshold,),
        ).fetchall()
    return products, threshold


@bp.route("/low-margin")
@login_required
def low_margin():
    products, threshold = _data_low_margin()
    return render_template("reports/low_margin.html", products=products, threshold=threshold)


@bp.route("/low-margin/pdf")
@login_required
def low_margin_pdf():
    products, threshold = _data_low_margin()
    rows = [[p["name"], _money(p["purchase_price"]), _money(p["sell_price"]), f"{p['margin']:.1f}%"] for p in products]
    pdf = build_report_pdf(
        title="هامش ربح منخفض",
        store_name=_store_name(),
        meta_lines=[f"منتجات بهامش ≤ {threshold}%"],
        tables=[{"headers": ["المادة", "شراء", "بيع", "الهامش %"], "rows": rows}],
    )
    return pdf_response(pdf, f"هامش_ربح_منخفض_{datetime.now():%Y%m%d}.pdf")


# --------------------------------------------------------------- قائمة الأسعار
def _data_price_list(q):
    with get_db() as conn:
        sql = """SELECT p.*, c.name as category_name,
                   CASE WHEN sell_price > 0 THEN ((sell_price - purchase_price) / sell_price * 100) ELSE 0 END as margin
                 FROM products p LEFT JOIN categories c ON c.id = p.category_id
                 WHERE p.is_active = 1"""
        params = []
        if q:
            sql += " AND (p.name LIKE ? OR p.barcode LIKE ?)"
            params.extend([f"%{q}%", f"%{q}%"])
        sql += " ORDER BY p.name"
        return conn.execute(sql, params).fetchall()


@bp.route("/price-list")
@login_required
def price_list():
    q = request.args.get("q", "")
    return render_template("reports/price_list.html", products=_data_price_list(q), q=q)


@bp.route("/price-list/pdf")
@login_required
def price_list_pdf():
    q = request.args.get("q", "")
    products = _data_price_list(q)
    rows = [
        [p["barcode"] or "-", p["name"], p["category_name"] or "-", _money(p["purchase_price"]),
         _money(p["sell_price"]), f"{p['margin']:.1f}%"]
        for p in products
    ]
    pdf = build_report_pdf(
        title="قائمة الأسعار",
        store_name=_store_name(),
        meta_lines=[f"بحث: {q}"] if q else None,
        tables=[{
            "headers": ["باركود", "الاسم", "التصنيف", "سعر الشراء", "سعر البيع", "الهامش %"],
            "rows": rows,
            "col_weights": [0.9, 1.4, 1, 1, 1, 0.8],
        }],
        landscape_mode=True,
    )
    return pdf_response(pdf, f"قائمة_الاسعار_{datetime.now():%Y%m%d}.pdf")


# -------------------------------------------------------------- المتأخرين
def _data_overdue():
    with get_db() as conn:
        return conn.execute(
            """SELECT c.id, c.name, c.phone, ia.remaining, ia.due_date, ia.invoice_id,
                      CAST(julianday('now','localtime') - julianday(ia.due_date) AS INTEGER) as days_overdue
               FROM installment_accounts ia
               JOIN customers c ON c.id = ia.customer_id
               WHERE ia.status = 'active' AND ia.remaining > 0
                 AND ia.due_date IS NOT NULL AND date(ia.due_date) < date('now','localtime')
               ORDER BY days_overdue DESC"""
        ).fetchall()


@bp.route("/overdue")
@login_required
def overdue():
    return render_template("reports/overdue.html", rows=_data_overdue())


@bp.route("/overdue/pdf")
@login_required
def overdue_pdf():
    rows_data = _data_overdue()
    rows = [
        [r["name"], r["phone"] or "-", _money(r["remaining"]), r["due_date"], f"{r['days_overdue']} يوم"]
        for r in rows_data
    ]
    pdf = build_report_pdf(
        title="المتأخرين عن السداد",
        store_name=_store_name(),
        kpis=[("عدد المتأخرين", len(rows_data)), ("إجمالي المتأخر", _money(sum(float(r["remaining"]) for r in rows_data)))],
        tables=[{"headers": ["الزبون", "الهاتف", "المتبقي", "تاريخ الاستحقاق", "أيام التأخير"], "rows": rows}],
    )
    return pdf_response(pdf, f"المتاخرين_{datetime.now():%Y%m%d}.pdf")


# ---------------------------------------------------------- فواتير مستحقة
def _data_due_invoices():
    with get_db() as conn:
        rows = conn.execute(
            """SELECT c.id, c.name, c.phone, ia.remaining, ia.due_date, ia.total_amount, ia.paid_amount,
                      ia.invoice_id, i.invoice_number
               FROM installment_accounts ia
               JOIN customers c ON c.id = ia.customer_id
               LEFT JOIN invoices i ON i.id = ia.invoice_id
               WHERE ia.status = 'active' AND ia.remaining > 0
               ORDER BY (ia.due_date IS NULL), ia.due_date"""
        ).fetchall()
        total_due = sum(float(r["remaining"]) for r in rows)
    return rows, total_due


@bp.route("/due-invoices")
@login_required
def due_invoices():
    rows, total_due = _data_due_invoices()
    return render_template("reports/due_invoices.html", rows=rows, total_due=total_due)


@bp.route("/due-invoices/pdf")
@login_required
def due_invoices_pdf():
    rows_data, total_due = _data_due_invoices()
    rows = [
        [r["name"], r["phone"] or "-", _money(r["total_amount"]), _money(r["paid_amount"]),
         _money(r["remaining"]), r["due_date"] or "-"]
        for r in rows_data
    ]
    pdf = build_report_pdf(
        title="فواتير مستحقة التسديد",
        store_name=_store_name(),
        kpis=[("إجمالي المستحق", _money(total_due)), ("عدد الحسابات", len(rows_data))],
        tables=[{"headers": ["الزبون", "الهاتف", "الإجمالي", "مدفوع", "المتبقي", "الاستحقاق"], "rows": rows}],
    )
    return pdf_response(pdf, f"فواتير_مستحقة_{datetime.now():%Y%m%d}.pdf")


# -------------------------------------------------------------- تقرير السندات
def _data_vouchers(date_from, date_to):
    df, dp = _date_filter(date_from or None, date_to or None)
    with get_db() as conn:
        receipts = conn.execute(
            f"""SELECT ip.created_at, 'قبض من زبون' as voucher_type, ip.amount, c.name as party, u.full_name as cashier, ip.notes
                FROM installment_payments ip
                JOIN customers c ON c.id = ip.customer_id
                LEFT JOIN users u ON u.id = ip.user_id
                WHERE {df.replace('created_at', 'ip.created_at')}""",
            dp,
        ).fetchall()

        payments = conn.execute(
            f"""SELECT e.created_at, 'دفع مصروف' as voucher_type, e.amount, e.category as party, u.full_name as cashier, e.description as notes
                FROM expenses e LEFT JOIN users u ON u.id = e.user_id
                WHERE {df.replace('created_at', 'e.created_at')}""",
            dp,
        ).fetchall()

        capital = conn.execute(
            f"""SELECT ct.created_at,
                      (CASE WHEN ct.transaction_type = 'inject' THEN 'قبض رأس مال' ELSE 'سحب رأس مال' END) as voucher_type,
                      ct.amount, 'رأس المال' as party, u.full_name as cashier, ct.notes
                FROM capital_transactions ct LEFT JOIN users u ON u.id = ct.user_id
                WHERE {df.replace('created_at', 'ct.created_at')}""",
            dp,
        ).fetchall()

    return sorted(
        [dict(r) for r in receipts] + [dict(r) for r in payments] + [dict(r) for r in capital],
        key=lambda r: r["created_at"], reverse=True,
    )


@bp.route("/vouchers")
@login_required
def vouchers():
    date_from = request.args.get("from", "")
    date_to = request.args.get("to", "")
    all_vouchers = _data_vouchers(date_from, date_to)
    return render_template("reports/vouchers.html", vouchers=all_vouchers, date_from=date_from, date_to=date_to)


@bp.route("/vouchers/pdf")
@login_required
def vouchers_pdf():
    date_from = request.args.get("from", "")
    date_to = request.args.get("to", "")
    all_vouchers = _data_vouchers(date_from, date_to)
    rows = [
        [v["created_at"][:16], v["voucher_type"], v["party"] or "-", _money(v["amount"]), v["cashier"] or "-", v["notes"] or ""]
        for v in all_vouchers
    ]
    pdf = build_report_pdf(
        title="تقرير السندات",
        store_name=_store_name(),
        meta_lines=[f"من {date_from or '—'} إلى {date_to or '—'}"],
        tables=[{
            "headers": ["التاريخ", "النوع", "الطرف", "المبلغ", "المستخدم", "ملاحظات"],
            "rows": rows,
            "col_weights": [1, 1, 1, 1, 1, 1.4],
        }],
        landscape_mode=True,
    )
    return pdf_response(pdf, f"السندات_{datetime.now():%Y%m%d}.pdf")


# ------------------------------------------------------------- القاصة اليومية
def _data_daily_till(date_from, date_to):
    df, dp = _date_filter(date_from or None, date_to or None)
    with get_db() as conn:
        shifts = conn.execute(
            f"""SELECT s.*, u.full_name FROM shifts s JOIN users u ON u.id = s.user_id
                WHERE s.status = 'closed' AND {df.replace('created_at', 's.closed_at')}
                ORDER BY s.closed_at DESC""",
            dp,
        ).fetchall()
        total_variance = sum(float(s["difference"] or 0) for s in shifts)
    return shifts, total_variance


@bp.route("/daily-till")
@login_required
def daily_till():
    date_from = request.args.get("from", "")
    date_to = request.args.get("to", "")
    shifts, total_variance = _data_daily_till(date_from, date_to)
    return render_template(
        "reports/daily_till.html", shifts=shifts, date_from=date_from, date_to=date_to, total_variance=total_variance
    )


@bp.route("/daily-till/pdf")
@login_required
def daily_till_pdf():
    date_from = request.args.get("from", "")
    date_to = request.args.get("to", "")
    shifts, total_variance = _data_daily_till(date_from, date_to)
    rows = [
        [
            s["full_name"], s["opened_at"][:16], s["closed_at"][:16] if s["closed_at"] else "-",
            _money(s["opening_balance"]), _money(s["total_cash"]), _money(s["expected_cash"]),
            _money(s["actual_cash"]), _money(s["difference"]),
        ]
        for s in shifts
    ]
    pdf = build_report_pdf(
        title="القاصة اليومية والمطابقة",
        store_name=_store_name(),
        meta_lines=[f"من {date_from or '—'} إلى {date_to or '—'}"],
        kpis=[("إجمالي الفرق (نقص/زيادة)", _money(total_variance)), ("عدد الورديات", len(rows))],
        tables=[{
            "headers": ["الكاشير", "فُتحت", "أُغلقت", "افتتاحية", "مبيعات نقد", "متوقع", "فعلي", "الفرق"],
            "rows": rows,
            "col_weights": [1, 1, 1, 0.9, 0.9, 0.9, 0.9, 0.9],
        }],
        landscape_mode=True,
    )
    return pdf_response(pdf, f"القاصة_اليومية_{datetime.now():%Y%m%d}.pdf")


# --------------------------------------------------------- الأرباح حسب التصنيف
def _data_profit_by_category(period):
    filt = _period_filter(period)
    with get_db() as conn:
        return conn.execute(
            f"""SELECT COALESCE(c.name, 'بدون تصنيف') as category_name,
                       SUM(ii.quantity * ii.price) as revenue,
                       SUM(ii.quantity * (ii.price - ii.purchase_price)) as profit
                FROM invoice_items ii
                JOIN invoices i ON i.id = ii.invoice_id
                JOIN products p ON p.id = ii.product_id
                LEFT JOIN categories c ON c.id = p.category_id
                WHERE i.status='completed' AND {filt}
                GROUP BY category_name ORDER BY profit DESC"""
        ).fetchall()


@bp.route("/profit-by-category")
@login_required
def profit_by_category():
    period = request.args.get("period", "monthly")
    return render_template("reports/profit_by_category.html", rows=_data_profit_by_category(period), period=period)


@bp.route("/profit-by-category/pdf")
@login_required
def profit_by_category_pdf():
    period = request.args.get("period", "monthly")
    rows_data = _data_profit_by_category(period)
    rows = [
        [
            r["category_name"], _money(r["revenue"]), _money(r["profit"]),
            f"{((r['profit'] / r['revenue'] * 100) if r['revenue'] else 0):.1f}%",
        ]
        for r in rows_data
    ]
    pdf = build_report_pdf(
        title=f"الأرباح حسب التصنيف ({PERIOD_LABEL.get(period, period)})",
        store_name=_store_name(),
        tables=[{"headers": ["التصنيف", "الإيرادات", "الربح", "نسبة الربح"], "rows": rows}],
    )
    return pdf_response(pdf, f"الارباح_حسب_التصنيف_{datetime.now():%Y%m%d}.pdf")


@bp.route("/export/excel")
@login_required
def export_excel():
    from openpyxl import Workbook
    from io import BytesIO

    wb = Workbook()
    ws = wb.active
    ws.title = "المنتجات"
    ws.append(["الباركود", "الاسم", "سعر الشراء", "سعر البيع", "المخزون"])

    with get_db() as conn:
        for p in conn.execute("SELECT * FROM products WHERE is_active = 1"):
            ws.append([p["barcode"], p["name"], p["purchase_price"], p["sell_price"], p["stock"]])

    output = BytesIO()
    wb.save(output)
    output.seek(0)
    resp = make_response(output.read())
    resp.headers["Content-Type"] = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    resp.headers["Content-Disposition"] = f"attachment; filename=products_{datetime.now():%Y%m%d}.xlsx"
    return resp
