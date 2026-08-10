"""Flask application factory."""

import traceback
from datetime import datetime

from flask import Flask, g, redirect, request, session, url_for
from werkzeug.exceptions import HTTPException

from app.config import DEMO_MODE, RESOURCE_DIR
from app.database import get_db, init_db, log_error


def create_app():
    app = Flask(
        __name__,
        template_folder=str(RESOURCE_DIR / "app" / "templates"),
        static_folder=str(RESOURCE_DIR / "app" / "static"),
    )
    app.config.from_object("app.config")
    app.secret_key = app.config["SECRET_KEY"]

    init_db()
    if DEMO_MODE:
        from app.services.demo_seed import ensure_demo_data

        ensure_demo_data()

    @app.before_request
    def load_user():
        g.user = None
        g.settings = {}
        if "user_id" in session:
            with get_db() as conn:
                g.user = conn.execute(
                    "SELECT * FROM users WHERE id = ? AND is_active = 1",
                    (session["user_id"],),
                ).fetchone()
                rows = conn.execute("SELECT key, value FROM settings").fetchall()
                g.settings = {r["key"]: r["value"] for r in rows}

    @app.context_processor
    def inject_globals():
        switch_staff = []
        if g.user and session.get("staff_selected"):
            with get_db() as conn:
                switch_staff = conn.execute(
                    """SELECT id, username, full_name, role FROM users
                       WHERE is_active = 1 AND username NOT IN ('shop')
                       ORDER BY CASE role WHEN 'admin' THEN 0 ELSE 1 END, full_name, username"""
                ).fetchall()
        return {
            "store_name": g.settings.get("store_name", "أسواق المصطفى"),
            "currency": g.settings.get("currency", "د.ع"),
            "settings_dict": g.settings,
            "now": datetime.now(),
            "current_user": g.user,
            "switch_staff": switch_staff,
            "demo_mode": DEMO_MODE,
        }

    @app.errorhandler(HTTPException)
    def handle_http_error(e):
        # Preserve the real status code (404, 403, ...) - don't log or treat as a crash.
        if request.path.startswith("/api/"):
            return {"success": False, "error": e.description}, e.code
        if e.code == 404:
            return f"<h1>الصفحة غير موجودة</h1><a href='/'>العودة للرئيسية</a>", 404
        return f"<h1>خطأ {e.code}</h1><p>{e.description}</p><a href='/'>العودة</a>", e.code

    @app.errorhandler(Exception)
    def handle_error(e):
        log_error(str(e), traceback.format_exc())
        if request.path.startswith("/api/"):
            return {"success": False, "error": str(e)}, 500
        return f"<h1>حدث خطأ غير متوقع</h1><p>{e}</p><a href='/'>العودة</a>", 500

    @app.route("/favicon.ico")
    def favicon():
        return "", 204

    from app.routes.auth import bp as auth_bp
    from app.routes.main import bp as main_bp
    from app.routes.pos import bp as pos_bp
    from app.routes.products import bp as products_bp
    from app.routes.customers import bp as customers_bp
    from app.routes.purchases import bp as purchases_bp
    from app.routes.inventory import bp as inventory_bp
    from app.routes.reports import bp as reports_bp
    from app.routes.employees import bp as employees_bp
    from app.routes.expenses import bp as expenses_bp
    from app.routes.settings_routes import bp as settings_bp
    from app.routes.api import bp as api_bp
    from app.routes.sync import bp as sync_bp
    from app.routes.finance import bp as finance_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(pos_bp)
    app.register_blueprint(products_bp)
    app.register_blueprint(customers_bp)
    app.register_blueprint(purchases_bp)
    app.register_blueprint(inventory_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(employees_bp)
    app.register_blueprint(expenses_bp)
    app.register_blueprint(settings_bp)
    app.register_blueprint(api_bp)
    app.register_blueprint(sync_bp)
    app.register_blueprint(finance_bp)

    return app
