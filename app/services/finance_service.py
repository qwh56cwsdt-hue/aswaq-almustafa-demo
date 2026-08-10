"""Financial analytics - accounts dashboard like professional ERP."""

from app.database import get_db, get_setting


ACCOUNT_DEFS = [
    {"key": "cash_box", "name": "الصندوق / النقد", "type": "asset", "icon": "fa-cash-register", "color": "#1a7f4e"},
    {"key": "capital", "name": "رأس المال المضاف", "type": "equity", "icon": "fa-piggy-bank", "color": "#16a34a"},
    {"key": "electronic", "name": "دفع إلكتروني", "type": "card", "icon": "fa-credit-card", "color": "#6366f1"},
    {"key": "inventory", "name": "المخزون والبضاعة", "type": "asset", "icon": "fa-boxes", "color": "#0ea5e9"},
    {"key": "installments", "name": "ذمم / أقساط", "type": "asset", "icon": "fa-hand-holding-usd", "color": "#f59e0b"},
    {"key": "cogs", "name": "تكلفة البضاعة المباعة", "type": "cogs", "icon": "fa-chart-line", "color": "#ef4444"},
    {"key": "salaries", "name": "حساب الرواتب", "type": "expense", "icon": "fa-users", "color": "#dc2626"},
    {"key": "maintenance", "name": "حساب الصيانة", "type": "expense", "icon": "fa-tools", "color": "#b91c1c"},
    {"key": "bills", "name": "حساب الفواتير", "type": "expense", "icon": "fa-file-invoice", "color": "#991b1b"},
    {"key": "hospitality", "name": "الضيافة والنثرية", "type": "expense", "icon": "fa-coffee", "color": "#7f1d1d"},
    {"key": "rent", "name": "الإيجار", "type": "expense", "icon": "fa-building", "color": "#450a0a"},
    {"key": "opening", "name": "الأرصدة الافتتاحية", "type": "equity", "icon": "fa-balance-scale", "color": "#8b5cf6"},
    {"key": "net_profit", "name": "صافي الربح", "type": "income", "icon": "fa-coins", "color": "#059669"},
]

EXPENSE_CATEGORY_MAP = {
    "رواتب": "salaries",
    "salaries": "salaries",
    "صيانة": "maintenance",
    "maintenance": "maintenance",
    "فواتير": "bills",
    "bills": "bills",
    "كهرباء": "bills",
    "ضيافة": "hospitality",
    "نثرية": "hospitality",
    "إيجار": "rent",
    "rent": "rent",
}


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


def get_financial_summary(date_from=None, date_to=None):
    with get_db() as conn:
        df, dp = _date_filter(date_from, date_to)

        sales = conn.execute(
            f"""SELECT COALESCE(SUM(total_amount),0) as total,
                       COALESCE(SUM(cash_amount),0) as cash,
                       COALESCE(SUM(installment_amount),0) as inst
                FROM invoices WHERE status='completed' AND {df}""",
            dp,
        ).fetchone()

        cogs = conn.execute(
            f"""SELECT COALESCE(SUM(ii.quantity * ii.purchase_price),0) as v
                FROM invoice_items ii JOIN invoices i ON i.id=ii.invoice_id
                WHERE i.status='completed' AND {df.replace('created_at', 'i.created_at')}""",
            dp,
        ).fetchone()["v"]

        inventory = conn.execute(
            "SELECT COALESCE(SUM(stock * purchase_price),0) as v FROM products WHERE is_active=1"
        ).fetchone()["v"]

        total_installments = conn.execute(
            "SELECT COALESCE(SUM(remaining),0) as v FROM installment_accounts WHERE status='active'"
        ).fetchone()["v"]

        capital_rows = conn.execute(
            f"""SELECT transaction_type, COALESCE(SUM(amount),0) as total
                FROM capital_transactions WHERE {df} GROUP BY transaction_type""",
            dp,
        ).fetchall()
        capital_net = 0.0
        for row in capital_rows:
            if row["transaction_type"] == "inject":
                capital_net += float(row["total"])
            else:
                capital_net -= float(row["total"])

        expenses_rows = conn.execute(
            f"SELECT category, COALESCE(SUM(amount),0) as total FROM expenses WHERE {df} GROUP BY category",
            dp,
        ).fetchall()

        expense_by_key = {k: 0.0 for k in EXPENSE_CATEGORY_MAP.values()}
        other_expenses = 0.0
        for row in expenses_rows:
            cat = (row["category"] or "").strip()
            mapped = None
            for pattern, key in EXPENSE_CATEGORY_MAP.items():
                if pattern.lower() in cat.lower():
                    mapped = key
                    break
            if mapped:
                expense_by_key[mapped] += float(row["total"])
            else:
                other_expenses += float(row["total"])

        opening = float(get_setting("opening_balance_equity", "0") or 0)
        revenue = float(sales["total"] or 0)
        net_profit = revenue - float(cogs) - sum(expense_by_key.values()) - other_expenses

        accounts = []
        values = {
            "cash_box": float(sales["cash"] or 0) + capital_net,
            "capital": capital_net,
            "electronic": float(get_setting("electronic_payments_total", "0") or 0),
            "inventory": float(inventory),
            "installments": float(total_installments),
            "cogs": float(cogs),
            "salaries": expense_by_key.get("salaries", 0),
            "maintenance": expense_by_key.get("maintenance", 0),
            "bills": expense_by_key.get("bills", 0) + other_expenses * 0.5,
            "hospitality": expense_by_key.get("hospitality", 0),
            "rent": expense_by_key.get("rent", 0),
            "opening": opening,
            "net_profit": net_profit,
        }

        for acc in ACCOUNT_DEFS:
            accounts.append({**acc, "value": values.get(acc["key"], 0)})

        debt_ratio = (float(total_installments) / revenue * 100) if revenue else 0.0

        return {
            "accounts": accounts,
            "total_sales": revenue,
            "cash_collected": float(sales["cash"] or 0),
            "installments_outstanding": float(total_installments),
            "net_profit": net_profit,
            "cogs": float(cogs),
            "inventory_value": float(inventory),
            "total_expenses": sum(expense_by_key.values()) + other_expenses,
            "debt_ratio": round(debt_ratio, 1),
        }


def add_capital_transaction(conn, transaction_type, amount, notes, user_id):
    from app.database import log_audit

    if amount <= 0:
        return None, "المبلغ يجب أن يكون أكبر من صفر"
    if transaction_type not in ("inject", "withdraw"):
        return None, "نوع العملية غير صالح"

    cur = conn.execute(
        "INSERT INTO capital_transactions (transaction_type, amount, notes, user_id) VALUES (?, ?, ?, ?)",
        (transaction_type, amount, notes, user_id),
    )
    log_audit(conn, user_id, f"capital_{transaction_type}", "capital_transactions", cur.lastrowid, str(amount))
    return cur.lastrowid, None


def get_capital_history(conn, limit=100):
    return conn.execute(
        """SELECT ct.*, u.full_name FROM capital_transactions ct
           LEFT JOIN users u ON u.id = ct.user_id
           ORDER BY ct.created_at DESC LIMIT ?""",
        (limit,),
    ).fetchall()


def get_capital_balance(conn):
    rows = conn.execute(
        "SELECT transaction_type, COALESCE(SUM(amount),0) as total FROM capital_transactions GROUP BY transaction_type"
    ).fetchall()
    balance = 0.0
    for row in rows:
        balance += float(row["total"]) if row["transaction_type"] == "inject" else -float(row["total"])
    return balance


def get_detailed_sales_report(date_from=None, date_to=None, payment_type=None, print_filter=None):
    """print_filter: None | '24h' | 'unprinted'"""
    with get_db() as conn:
        sql = """SELECT i.*, c.name as customer_name, u.full_name as cashier
                 FROM invoices i
                 LEFT JOIN customers c ON c.id = i.customer_id
                 LEFT JOIN users u ON u.id = i.user_id
                 WHERE i.status = 'completed'"""
        params = []
        if print_filter == "24h":
            sql += " AND datetime(i.created_at) >= datetime('now','localtime','-1 day')"
        else:
            if date_from:
                sql += " AND date(i.created_at) >= date(?)"
                params.append(date_from)
            if date_to:
                sql += " AND date(i.created_at) <= date(?)"
                params.append(date_to)
        if print_filter == "unprinted":
            sql += " AND i.printed_at IS NULL"
        if payment_type:
            sql += " AND i.payment_type = ?"
            params.append(payment_type)
        sql += " ORDER BY i.created_at DESC LIMIT 500"
        invoices = conn.execute(sql, params).fetchall()

        stats_sql = """SELECT COUNT(*) as cnt,
                              COALESCE(SUM(total_amount),0) as total,
                              COALESCE(SUM(cash_amount),0) as cash,
                              COALESCE(SUM(installment_amount),0) as inst,
                              COALESCE(SUM(discount),0) as discount
                       FROM invoices WHERE status='completed'"""
        stats_params = []
        if print_filter == "24h":
            stats_sql += " AND datetime(created_at) >= datetime('now','localtime','-1 day')"
        else:
            if date_from:
                stats_sql += " AND date(created_at) >= date(?)"
                stats_params.append(date_from)
            if date_to:
                stats_sql += " AND date(created_at) <= date(?)"
                stats_params.append(date_to)
        if print_filter == "unprinted":
            stats_sql += " AND printed_at IS NULL"
        if payment_type:
            stats_sql += " AND payment_type = ?"
            stats_params.append(payment_type)

        stats = conn.execute(stats_sql, stats_params).fetchone()

        profit_sql = """SELECT COALESCE(SUM(ii.quantity * (ii.price - ii.purchase_price)),0) as p
                        FROM invoice_items ii JOIN invoices i ON i.id=ii.invoice_id
                        WHERE i.status='completed'"""
        profit_params = []
        if print_filter == "24h":
            profit_sql += " AND datetime(i.created_at) >= datetime('now','localtime','-1 day')"
        else:
            if date_from:
                profit_sql += " AND date(i.created_at) >= date(?)"
                profit_params.append(date_from)
            if date_to:
                profit_sql += " AND date(i.created_at) <= date(?)"
                profit_params.append(date_to)
        if print_filter == "unprinted":
            profit_sql += " AND i.printed_at IS NULL"
        if payment_type:
            profit_sql += " AND i.payment_type = ?"
            profit_params.append(payment_type)
        net_profit = conn.execute(profit_sql, profit_params).fetchone()["p"]

        return {
            "invoices": invoices,
            "stats": stats,
            "net_profit": float(net_profit or 0),
        }
