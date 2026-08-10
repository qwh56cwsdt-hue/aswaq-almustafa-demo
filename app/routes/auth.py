"""Authentication helpers and routes."""

from functools import wraps

from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from app.database import get_db, log_audit

bp = Blueprint("auth", __name__)

DEFAULT_PIN = "1234"


def _staff_query(conn):
    return conn.execute(
        """SELECT id, username, full_name, role FROM users
           WHERE is_active = 1 AND username NOT IN ('shop')
           ORDER BY CASE role WHEN 'admin' THEN 0 ELSE 1 END, full_name, username"""
    ).fetchall()


def _verify_pin(user, pin):
    pin = (pin or "").strip()
    if not pin:
        return False
    pin_hash = user["pin_hash"] if "pin_hash" in user.keys() else None
    if not pin_hash:
        return pin == DEFAULT_PIN
    return check_password_hash(pin_hash, pin)


def _activate_staff(conn, chosen):
    session["user_id"] = chosen["id"]
    session["username"] = chosen["username"]
    session["role"] = chosen["role"]
    session["staff_selected"] = True
    log_audit(conn, chosen["id"], "staff_select", "user", chosen["id"])


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not g.user:
            if request.path.startswith("/api/"):
                return {"success": False, "error": "يجب تسجيل الدخول"}, 401
            return redirect(url_for("auth.login", next=request.url))
        # After store login, force staff selection before using the POS.
        if not session.get("staff_selected") and request.endpoint not in (
            "auth.select_staff",
            "auth.logout",
            "static",
        ):
            if request.path.startswith("/api/"):
                return {"success": False, "error": "اختر الموظف أولاً"}, 403
            return redirect(url_for("auth.select_staff"))
        return f(*args, **kwargs)

    return decorated


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not g.user or g.user["role"] != "admin":
            flash("صلاحية المدير مطلوبة", "danger")
            return redirect(url_for("main.dashboard"))
        return f(*args, **kwargs)

    return decorated


@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.user and session.get("staff_selected"):
        return redirect(url_for("main.dashboard"))

    error = None
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        with get_db() as conn:
            user = conn.execute(
                "SELECT * FROM users WHERE username = ? AND is_active = 1", (username,)
            ).fetchone()
            if user and check_password_hash(user["password_hash"], password):
                session.clear()
                session["user_id"] = user["id"]
                session["username"] = user["username"]
                session["role"] = user["role"]
                session["staff_selected"] = False
                log_audit(conn, user["id"], "login", "user", user["id"])
                return redirect(url_for("auth.select_staff"))
            error = "اسم المستخدم أو كلمة المرور غير صحيحة"

    return render_template("auth/login.html", error=error)


@bp.route("/select-staff", methods=["GET", "POST"])
def select_staff():
    if "user_id" not in session:
        return redirect(url_for("auth.login"))

    with get_db() as conn:
        staff = _staff_query(conn)

        if request.method == "POST":
            user_id = request.form.get("user_id", type=int)
            pin = request.form.get("pin", "")
            chosen = conn.execute(
                "SELECT * FROM users WHERE id = ? AND is_active = 1", (user_id,)
            ).fetchone()
            if not chosen or chosen["username"] == "shop":
                flash("اختر موظفاً صالحاً", "danger")
                return redirect(url_for("auth.select_staff"))
            if not _verify_pin(chosen, pin):
                flash("رمز الدخول غير صحيح", "danger")
                return redirect(url_for("auth.select_staff"))
            _activate_staff(conn, chosen)
            return redirect(url_for("main.dashboard"))

    return render_template("auth/select_staff.html", staff=staff)


def _safe_next_url(raw):
    """Only allow same-site paths (block open redirects)."""
    from urllib.parse import urlparse

    raw = (raw or "").strip()
    if not raw:
        return url_for("main.dashboard")
    if raw.startswith("/") and not raw.startswith("//"):
        return raw
    parsed = urlparse(raw)
    if parsed.scheme in ("http", "https") and parsed.netloc == request.host:
        path = parsed.path or "/"
        if parsed.query:
            path = f"{path}?{parsed.query}"
        return path
    return url_for("main.dashboard")


@bp.route("/switch-user", methods=["POST"])
@login_required
def switch_user():
    user_id = request.form.get("user_id", type=int)
    pin = request.form.get("pin", "")
    next_url = _safe_next_url(request.form.get("next") or request.referrer)

    with get_db() as conn:
        chosen = conn.execute(
            "SELECT * FROM users WHERE id = ? AND is_active = 1", (user_id,)
        ).fetchone()
        if not chosen or chosen["username"] == "shop":
            flash("اختر موظفاً صالحاً", "danger")
            return redirect(next_url)
        if not _verify_pin(chosen, pin):
            flash("رمز الدخول غير صحيح", "danger")
            return redirect(next_url)
        _activate_staff(conn, chosen)
        flash(f"تم التبديل إلى: {chosen['full_name'] or chosen['username']}", "success")
    return redirect(next_url)


@bp.route("/change-pin", methods=["GET", "POST"])
@login_required
def change_pin():
    error = None
    if request.method == "POST":
        current_pin = request.form.get("current_pin", "")
        new_pin = (request.form.get("new_pin", "") or "").strip()
        confirm_pin = (request.form.get("confirm_pin", "") or "").strip()

        if not _verify_pin(g.user, current_pin):
            error = "الرمز الحالي غير صحيح"
        elif not new_pin.isdigit() or len(new_pin) < 4 or len(new_pin) > 8:
            error = "الرمز الجديد يجب أن يكون أرقاماً من 4 إلى 8 خانات"
        elif new_pin != confirm_pin:
            error = "تأكيد الرمز غير مطابق"
        else:
            with get_db() as conn:
                conn.execute(
                    "UPDATE users SET pin_hash = ? WHERE id = ?",
                    (generate_password_hash(new_pin), g.user["id"]),
                )
                log_audit(conn, g.user["id"], "change_pin", "user", g.user["id"])
            flash("تم تغيير رمزك بنجاح", "success")
            return redirect(url_for("main.dashboard"))

    return render_template("auth/change_pin.html", error=error)


@bp.route("/logout")
def logout():
    if g.user:
        with get_db() as conn:
            log_audit(conn, g.user["id"], "logout", "user", g.user["id"])
    session.clear()
    return redirect(url_for("auth.login"))
