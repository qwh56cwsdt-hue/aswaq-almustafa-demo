"""Generate Arabic PDF reports for the Telegram bot (read-only DB)."""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

# Allow importing app.pdf_service from the project root.
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.services.pdf_service import build_report_pdf  # noqa: E402


def _money(amount, currency="د.ع"):
    try:
        return f"{float(amount or 0):,.0f} {currency}"
    except (TypeError, ValueError):
        return f"0 {currency}"


def _pay_label(payment_type):
    if payment_type == "installment":
        return "دين"
    if payment_type == "split":
        return "مقسّم"
    return "نقد"


def _last_24h_sql(column="created_at"):
    """SQLite filter: events in the last 24 hours (local time)."""
    return f"datetime({column}) >= datetime('now', 'localtime', '-1 day')"


def pdf_today_pack(conn, currency="د.ع"):
    """Full statement PDF for everything that happened in the last 24 hours."""
    now = datetime.now()
    stamp = now.strftime("%Y%m%d_%H%M")
    win = _last_24h_sql("created_at")

    sales = conn.execute(
        f"""SELECT COUNT(*) AS cnt,
                   COALESCE(SUM(total_amount),0) AS total,
                   COALESCE(SUM(cash_amount),0) AS cash,
                   COALESCE(SUM(installment_amount),0) AS debt
            FROM invoices
            WHERE status='completed' AND {win}"""
    ).fetchone()

    invoices = conn.execute(
        f"""SELECT i.id, i.invoice_number, i.total_amount, i.cash_amount, i.installment_amount,
                   i.discount, i.payment_type, i.created_at,
                   COALESCE((SELECT name FROM customers c WHERE c.id=i.customer_id),'زبون نقدي') AS customer
            FROM invoices i
            WHERE i.status='completed' AND {win}
            ORDER BY i.created_at ASC"""
    ).fetchall()

    items = conn.execute(
        f"""SELECT i.invoice_number, i.created_at, p.name AS product_name,
                   ii.quantity, ii.price, (ii.quantity * ii.price) AS line_total,
                   COALESCE((SELECT name FROM customers c WHERE c.id=i.customer_id),'زبون نقدي') AS customer
            FROM invoice_items ii
            JOIN invoices i ON i.id = ii.invoice_id
            JOIN products p ON p.id = ii.product_id
            WHERE i.status='completed' AND {_last_24h_sql('i.created_at')}
            ORDER BY i.created_at ASC, ii.id ASC"""
    ).fetchall()

    payments = conn.execute(
        f"""SELECT ip.created_at, ip.amount, ip.notes, c.name AS customer,
                   COALESCE(u.full_name, '') AS cashier
            FROM installment_payments ip
            JOIN customers c ON c.id = ip.customer_id
            LEFT JOIN users u ON u.id = ip.user_id
            WHERE {_last_24h_sql('ip.created_at')}
            ORDER BY ip.created_at ASC"""
    ).fetchall()
    payments_total = sum(float(r["amount"] or 0) for r in payments)

    expenses = []
    expenses_total = 0.0
    tables_exist = {
        r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    }
    if "expenses" in tables_exist:
        expenses = conn.execute(
            f"""SELECT created_at, category, amount, description FROM expenses
                WHERE {_last_24h_sql('created_at')}
                ORDER BY created_at ASC"""
        ).fetchall()
        expenses_total = sum(float(r["amount"] or 0) for r in expenses)

    returns = []
    returns_total = 0.0
    if "returns" in tables_exist:
        returns = conn.execute(
            f"""SELECT created_at, total_refund, reason, invoice_id FROM returns
                WHERE {_last_24h_sql('created_at')}
                ORDER BY created_at ASC"""
        ).fetchall()
        returns_total = sum(float(r["total_refund"] or 0) for r in returns)

    debts = conn.execute(
        """SELECT c.name, c.phone,
                  COALESCE(SUM(ia.total_amount),0) AS total_amount,
                  COALESCE(SUM(ia.paid_amount),0) AS paid,
                  COALESCE(SUM(ia.remaining),0) AS remaining
           FROM installment_accounts ia
           JOIN customers c ON c.id = ia.customer_id
           WHERE ia.status='active' AND ia.remaining>0
           GROUP BY c.id
           ORDER BY remaining DESC"""
    ).fetchall()
    debt_total = sum(float(r["remaining"] or 0) for r in debts)

    inv_rows = [
        [
            r["invoice_number"],
            r["customer"],
            _pay_label(r["payment_type"]),
            _money(r["total_amount"], currency),
            _money(r["cash_amount"], currency),
            _money(r["installment_amount"], currency),
            _money(r["discount"], currency),
            (r["created_at"] or "")[:16],
        ]
        for r in invoices
    ]
    item_rows = [
        [
            (r["created_at"] or "")[:16],
            r["invoice_number"],
            r["customer"],
            r["product_name"],
            str(r["quantity"]),
            _money(r["price"], currency),
            _money(r["line_total"], currency),
        ]
        for r in items
    ]
    pay_rows = [
        [
            (r["created_at"] or "")[:16],
            r["customer"],
            _money(r["amount"], currency),
            r["cashier"] or "-",
            r["notes"] or "-",
        ]
        for r in payments
    ]
    expense_rows = [
        [
            (r["created_at"] or "")[:16],
            r["category"] or "-",
            _money(r["amount"], currency),
            r["description"] or "-",
        ]
        for r in expenses
    ]
    return_rows = [
        [
            (r["created_at"] or "")[:16],
            str(r["invoice_id"] or "-"),
            _money(r["total_refund"], currency),
            r["reason"] or "-",
        ]
        for r in returns
    ]
    debt_rows = [
        [
            r["name"],
            r["phone"] or "-",
            _money(r["total_amount"], currency),
            _money(r["paid"], currency),
            _money(r["remaining"], currency),
        ]
        for r in debts
    ]

    tables = [
        {
            "heading": "1) فواتير آخر 24 ساعة",
            "headers": ["الفاتورة", "الزبون", "الدفع", "الإجمالي", "نقد", "دين", "خصم", "الوقت"],
            "rows": inv_rows or [["-", "لا توجد فواتير", "-", "-", "-", "-", "-", "-"]],
        },
        {
            "heading": "2) تفاصيل المواد المباعة (كشف كامل)",
            "headers": ["الوقت", "الفاتورة", "الزبون", "المادة", "الكمية", "السعر", "المجموع"],
            "rows": item_rows or [["-", "-", "-", "لا توجد مواد", "-", "-", "-"]],
        },
        {
            "heading": "3) تسديدات الديون خلال 24 ساعة",
            "headers": ["الوقت", "الزبون", "المبلغ", "الكاشير", "ملاحظات"],
            "rows": pay_rows or [["-", "-", "-", "-", "لا توجد تسديدات"]],
        },
    ]
    tables.append({
        "heading": "4) المصاريف خلال 24 ساعة",
        "headers": ["الوقت", "الباب", "المبلغ", "الوصف"],
        "rows": expense_rows or [["-", "-", "-", "لا توجد مصاريف"]],
    })
    tables.append({
        "heading": "5) المرتجعات خلال 24 ساعة",
        "headers": ["الوقت", "فاتورة", "المبلغ", "السبب"],
        "rows": return_rows or [["-", "-", "-", "لا توجد مرتجعات"]],
    })
    tables.append({
        "heading": "6) رصيد الديون القائمة حالياً (كشف)",
        "headers": ["الزبون", "الهاتف", "الإجمالي", "مدفوع", "متبقي"],
        "rows": debt_rows or [["-", "-", "-", "-", "لا توجد ديون"]],
    })

    pdf = build_report_pdf(
        title="كشف كامل - آخر 24 ساعة",
        store_name="أسواق المصطفى",
        meta_lines=[
            "الفترة: آخر 24 ساعة من وقت التصدير",
            f"وقت التصدير: {now:%Y-%m-%d %H:%M}",
            f"عدد الفواتير: {sales['cnt']} | بنود المواد: {len(items)} | تسديدات: {len(payments)}",
        ],
        kpis=[
            ("فواتير 24س", str(sales["cnt"])),
            ("مبيعات", _money(sales["total"], currency)),
            ("نقد", _money(sales["cash"], currency)),
            ("دين مبيعات", _money(sales["debt"], currency)),
            ("تسديدات قبض", _money(payments_total, currency)),
            ("مصاريف", _money(expenses_total, currency)),
            ("مرتجعات", _money(returns_total, currency)),
            ("ديون قائمة", _money(debt_total, currency)),
        ],
        tables=tables,
        landscape_mode=True,
    )
    return pdf, f"كشف_24ساعة_{stamp}.pdf"


def pdf_sales_today(conn, currency="د.ع"):
    win = _last_24h_sql("created_at")
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    invoices = conn.execute(
        f"""SELECT invoice_number, total_amount, cash_amount, installment_amount, payment_type, created_at,
                   COALESCE((SELECT name FROM customers c WHERE c.id=i.customer_id),'زبون نقدي') AS customer
            FROM invoices i
            WHERE status='completed' AND {win}
            ORDER BY created_at ASC"""
    ).fetchall()
    total = sum(float(r["total_amount"] or 0) for r in invoices)
    rows = [
        [
            r["invoice_number"],
            r["customer"],
            _pay_label(r["payment_type"]),
            _money(r["total_amount"], currency),
            _money(r["cash_amount"], currency),
            _money(r["installment_amount"], currency),
            (r["created_at"] or "")[:16],
        ]
        for r in invoices
    ]
    pdf = build_report_pdf(
        title="مبيعات آخر 24 ساعة",
        store_name="أسواق المصطفى",
        meta_lines=[f"وقت التصدير: {datetime.now():%Y-%m-%d %H:%M}"],
        kpis=[("عدد الفواتير", str(len(invoices))), ("الإجمالي", _money(total, currency))],
        tables=[{
            "headers": ["الفاتورة", "الزبون", "الدفع", "الإجمالي", "نقد", "دين", "الوقت"],
            "rows": rows or [["-", "لا توجد فواتير", "-", "-", "-", "-", "-"]],
        }],
        landscape_mode=True,
    )
    return pdf, f"مبيعات_24س_{stamp}.pdf"


def pdf_debts(conn, currency="د.ع"):
    rows_data = conn.execute(
        """SELECT c.name, c.phone,
                  COALESCE(SUM(ia.total_amount),0) AS total_amount,
                  COALESCE(SUM(ia.paid_amount),0) AS paid,
                  COALESCE(SUM(ia.remaining),0) AS remaining
           FROM installment_accounts ia
           JOIN customers c ON c.id = ia.customer_id
           WHERE ia.status='active' AND ia.remaining>0
           GROUP BY c.id
           ORDER BY remaining DESC"""
    ).fetchall()
    total = sum(float(r["remaining"] or 0) for r in rows_data)
    rows = [
        [
            r["name"],
            r["phone"] or "-",
            _money(r["total_amount"], currency),
            _money(r["paid"], currency),
            _money(r["remaining"], currency),
        ]
        for r in rows_data
    ]
    pdf = build_report_pdf(
        title="قائمة الديون",
        store_name="أسواق المصطفى",
        meta_lines=[f"تاريخ التصدير: {datetime.now():%Y-%m-%d %H:%M}"],
        kpis=[("عدد الزبائن", str(len(rows_data))), ("إجمالي المتبقي", _money(total, currency))],
        tables=[{
            "headers": ["الزبون", "الهاتف", "الإجمالي", "مدفوع", "متبقي"],
            "rows": rows or [["-", "-", "-", "-", "لا توجد ديون"]],
        }],
    )
    return pdf, f"ديون_{datetime.now():%Y%m%d}.pdf"


def pdf_prices(conn, currency="د.ع"):
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(products)")}
    active = "is_active=1"
    if "deleted_at" in cols:
        active += " AND IFNULL(deleted_at,'')=''"
    products = conn.execute(
        f"""SELECT name, barcode, sell_price, stock, unit FROM products
            WHERE {active}
            ORDER BY name LIMIT 500"""
    ).fetchall()
    rows = [
        [
            r["name"],
            r["barcode"] or "-",
            _money(r["sell_price"], currency),
            str(r["stock"]),
            r["unit"] or "قطعة",
        ]
        for r in products
    ]
    pdf = build_report_pdf(
        title="قائمة الأسعار",
        store_name="أسواق المصطفى",
        meta_lines=[f"عدد المنتجات: {len(products)}", f"{datetime.now():%Y-%m-%d %H:%M}"],
        kpis=[("المنتجات", str(len(products)))],
        tables=[{
            "headers": ["المادة", "الباركود", "سعر البيع", "الكمية", "الوحدة"],
            "rows": rows or [["-", "-", "-", "-", "-"]],
        }],
    )
    return pdf, f"اسعار_{datetime.now():%Y%m%d}.pdf"


def pdf_low_stock(conn, currency="د.ع"):
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(products)")}
    active = "is_active=1"
    if "deleted_at" in cols:
        active += " AND IFNULL(deleted_at,'')=''"
    products = conn.execute(
        f"""SELECT name, barcode, sell_price, stock, alert_level FROM products
            WHERE {active} AND stock<=alert_level
            ORDER BY stock ASC LIMIT 300"""
    ).fetchall()
    rows = [
        [
            r["name"],
            r["barcode"] or "-",
            str(r["stock"]),
            str(r["alert_level"]),
            _money(r["sell_price"], currency),
        ]
        for r in products
    ]
    pdf = build_report_pdf(
        title="تقرير النواقص",
        store_name="أسواق المصطفى",
        meta_lines=[f"{datetime.now():%Y-%m-%d %H:%M}"],
        kpis=[("عدد النواقص", str(len(products)))],
        tables=[{
            "headers": ["المادة", "الباركود", "الكمية", "حد التنبيه", "السعر"],
            "rows": rows or [["-", "-", "-", "-", "لا توجد نواقص"]],
        }],
    )
    return pdf, f"نواقص_{datetime.now():%Y%m%d}.pdf"
