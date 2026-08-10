from datetime import date

from flask import Blueprint, flash, g, redirect, render_template, request, url_for
from werkzeug.security import generate_password_hash

from app.database import get_db, log_audit
from app.routes.auth import admin_required, login_required

bp = Blueprint("employees", __name__, url_prefix="/employees")


@bp.route("/")
@login_required
@admin_required
def index():
    with get_db() as conn:
        users = conn.execute("SELECT * FROM users ORDER BY role, full_name").fetchall()
    return render_template("employees/index.html", users=users)


@bp.route("/add", methods=["GET", "POST"])
@login_required
@admin_required
def add():
    if request.method == "POST":
        with get_db() as conn:
            try:
                conn.execute(
                    """INSERT INTO users (username, password_hash, role, full_name, phone, pin_hash)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (
                        request.form.get("username", "").strip(),
                        generate_password_hash(request.form.get("password", "")),
                        request.form.get("role", "cashier"),
                        request.form.get("full_name", ""),
                        request.form.get("phone", ""),
                        generate_password_hash("1234"),
                    ),
                )
                flash("تمت إضافة الموظف", "success")
                return redirect(url_for("employees.index"))
            except Exception:
                flash("اسم المستخدم موجود مسبقاً", "danger")
    return render_template("employees/form.html", user=None)


@bp.route("/attendance")
@login_required
def attendance():
    today = date.today().isoformat()
    with get_db() as conn:
        if request.method == "POST" if False else False:
            pass
        records = conn.execute(
            """SELECT a.*, u.full_name, u.username FROM attendance a
               JOIN users u ON u.id = a.user_id
               WHERE a.work_date >= date('now','localtime','-30 days')
               ORDER BY a.work_date DESC, a.check_in DESC"""
        ).fetchall()
        users = conn.execute("SELECT id, full_name FROM users WHERE is_active = 1").fetchall()
    return render_template("employees/attendance.html", records=records, users=users, today=today)


@bp.route("/attendance/check-in", methods=["POST"])
@login_required
def check_in():
    user_id = int(request.form.get("user_id", g.user["id"]))
    today = date.today().isoformat()
    with get_db() as conn:
        existing = conn.execute(
            "SELECT * FROM attendance WHERE user_id = ? AND work_date = ? AND check_out IS NULL",
            (user_id, today),
        ).fetchone()
        if existing:
            flash("تم تسجيل الحضور مسبقاً", "warning")
        else:
            from datetime import datetime
            conn.execute(
                "INSERT INTO attendance (user_id, check_in, work_date) VALUES (?, ?, ?)",
                (user_id, datetime.now().isoformat(), today),
            )
            log_audit(conn, g.user["id"], "check_in", "attendance", user_id)
            flash("تم تسجيل الحضور", "success")
    return redirect(url_for("employees.attendance"))


@bp.route("/attendance/check-out", methods=["POST"])
@login_required
def check_out():
    user_id = int(request.form.get("user_id", g.user["id"]))
    today = date.today().isoformat()
    with get_db() as conn:
        record = conn.execute(
            "SELECT * FROM attendance WHERE user_id = ? AND work_date = ? AND check_out IS NULL",
            (user_id, today),
        ).fetchone()
        if not record:
            flash("لا يوجد حضور مسجل", "warning")
        else:
            from datetime import datetime
            conn.execute(
                "UPDATE attendance SET check_out = ? WHERE id = ?",
                (datetime.now().isoformat(), record["id"]),
            )
            log_audit(conn, g.user["id"], "check_out", "attendance", user_id)
            flash("تم تسجيل الانصراف", "success")
    return redirect(url_for("employees.attendance"))


@bp.route("/salaries")
@login_required
@admin_required
def salaries():
    with get_db() as conn:
        users = conn.execute(
            """SELECT u.*,
               (SELECT COALESCE(SUM(amount),0) FROM salary_payments WHERE user_id = u.id
                AND strftime('%Y-%m', created_at) = strftime('%Y-%m', 'now', 'localtime')) as paid_this_month
               FROM users u WHERE u.is_active = 1 ORDER BY u.role, u.full_name"""
        ).fetchall()
        history = conn.execute(
            """SELECT sp.*, u.full_name FROM salary_payments sp
               JOIN users u ON u.id = sp.user_id
               ORDER BY sp.created_at DESC LIMIT 50"""
        ).fetchall()
    return render_template("employees/salaries.html", users=users, history=history)


@bp.route("/salaries/set", methods=["POST"])
@login_required
@admin_required
def set_salary():
    user_id = int(request.form.get("user_id"))
    amount = float(request.form.get("monthly_salary") or 0)
    with get_db() as conn:
        conn.execute("UPDATE users SET monthly_salary = ? WHERE id = ?", (amount, user_id))
        log_audit(conn, g.user["id"], "set_salary", "user", user_id, str(amount))
    flash("تم تحديث الراتب", "success")
    return redirect(url_for("employees.salaries"))


@bp.route("/salaries/pay", methods=["POST"])
@login_required
@admin_required
def pay_salary():
    from datetime import datetime

    user_id = int(request.form.get("user_id"))
    amount = float(request.form.get("amount") or 0)
    period = request.form.get("period") or datetime.now().strftime("%Y-%m")
    notes = request.form.get("notes", "")

    if amount <= 0:
        flash("مبلغ غير صالح", "danger")
        return redirect(url_for("employees.salaries"))

    with get_db() as conn:
        employee = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        conn.execute(
            """INSERT INTO salary_payments (user_id, amount, period_month, notes, paid_by)
               VALUES (?, ?, ?, ?, ?)""",
            (user_id, amount, period, notes, g.user["id"]),
        )
        conn.execute(
            "INSERT INTO expenses (category, amount, description, user_id) VALUES (?, ?, ?, ?)",
            ("رواتب", amount, f"راتب {employee['full_name'] or employee['username']} - {period}", g.user["id"]),
        )
        log_audit(conn, g.user["id"], "pay_salary", "user", user_id, f"{amount} - {period}")

    flash(f"تم دفع راتب {employee['full_name'] or employee['username']}", "success")
    return redirect(url_for("employees.salaries"))
