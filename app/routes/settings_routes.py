import os
from pathlib import Path

from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from app.database import get_db, log_audit, set_setting
from app.routes.auth import admin_required, login_required
from app.services.backup_service import check_database_integrity, create_backup, export_portable_package, restore_backup
from app.services.reset_service import CONFIRM_PHRASE, reset_transactions
from app.services.sync_service import get_pending_count, sync_pending

bp = Blueprint("settings", __name__, url_prefix="/settings")


@bp.route("/")
@login_required
def index():
    category = request.args.get("category", "general")
    with get_db() as conn:
        settings = conn.execute(
            "SELECT * FROM settings WHERE category = ? OR ? = 'all' ORDER BY key",
            (category, category),
        ).fetchall()
        all_settings = conn.execute("SELECT key, value FROM settings").fetchall()
    settings_dict = {s["key"]: s["value"] for s in all_settings}
    return render_template(
        "settings/index.html",
        settings=settings,
        settings_dict=settings_dict,
        category=category,
        pending_sync=get_pending_count(),
    )


@bp.route("/save", methods=["POST"])
@login_required
@admin_required
def save():
    category = request.form.get("category", "general")
    for key, value in request.form.items():
        if key not in ("category", "csrf"):
            set_setting(key, value, category)
    with get_db() as conn:
        log_audit(conn, g.user["id"], "update_settings", "settings", None, category)
    flash("تم حفظ الإعدادات", "success")
    return redirect(url_for("settings.index", category=category))


@bp.route("/page/<page_name>")
@login_required
def page_settings(page_name):
    page_configs = {
        "pos": ["receipt_width_mm", "receipt_footer", "loyalty_points_rate"],
        "print": ["receipt_width_mm", "receipt_footer", "store_name"],
        "installments": ["currency"],
        "inventory": ["default_alert_level", "dead_stock_days"],
        "reports": ["low_margin_percent"],
        "sync": ["sync_enabled", "sync_server_url"],
        "theme": ["theme"],
    }
    keys = page_configs.get(page_name, [])
    with get_db() as conn:
        settings = {}
        for k in keys:
            row = conn.execute("SELECT value FROM settings WHERE key = ?", (k,)).fetchone()
            settings[k] = row["value"] if row else ""
    return render_template("settings/page.html", page_name=page_name, settings=settings, keys=keys)


@bp.route("/page/<page_name>/save", methods=["POST"])
@login_required
def save_page_settings(page_name):
    for key, value in request.form.items():
        set_setting(key, value, page_name)
    flash("تم حفظ إعدادات الصفحة", "success")
    referer = request.referrer or url_for("settings.index")
    return redirect(referer)


@bp.route("/backup")
@login_required
@admin_required
def backup_page():
    from app.config import BACKUP_DIR
    from app.database import get_setting
    backups = sorted(BACKUP_DIR.glob("*.zip"), reverse=True) if BACKUP_DIR.exists() else []
    ok, result = check_database_integrity()
    last_auto = get_setting("last_auto_backup", "")
    return render_template(
        "settings/backup.html", backups=backups, db_ok=ok, db_result=result, last_auto=last_auto
    )


@bp.route("/backup/create", methods=["POST"])
@login_required
@admin_required
def create_backup_action():
    path, ok, msg = create_backup(reason="manual")
    flash(f"{msg}: {path}" if ok else msg, "success" if ok else "danger")
    return redirect(url_for("settings.backup_page"))


@bp.route("/backup/export-portable", methods=["POST"])
@login_required
@admin_required
def export_portable():
    path = export_portable_package()
    flash(f"تم تصدير حزمة النقل: {path}", "success")
    return redirect(url_for("settings.backup_page"))


@bp.route("/backup/restore", methods=["POST"])
@login_required
@admin_required
def restore_backup_action():
    file = request.files.get("backup_file")
    if not file:
        flash("اختر ملف النسخة", "danger")
        return redirect(url_for("settings.backup_page"))
    from app.config import BACKUP_DIR
    save_path = BACKUP_DIR / file.filename
    file.save(save_path)
    ok, msg = restore_backup(save_path)
    flash(msg, "success" if ok else "danger")
    return redirect(url_for("settings.backup_page"))


@bp.route("/backup/restore-local", methods=["POST"])
@login_required
@admin_required
def restore_local_backup():
    from app.config import BACKUP_DIR

    filename = request.form.get("filename", "")
    safe_path = (BACKUP_DIR / filename).resolve()
    if not str(safe_path).startswith(str(BACKUP_DIR.resolve())) or not safe_path.exists():
        flash("ملف غير صالح", "danger")
        return redirect(url_for("settings.backup_page"))

    ok, msg = restore_backup(safe_path)
    if ok:
        with get_db() as conn:
            log_audit(conn, g.user["id"], "restore_backup", "backup", None, filename)
    flash(msg, "success" if ok else "danger")
    return redirect(url_for("settings.backup_page"))


@bp.route("/reset")
@login_required
@admin_required
def reset_page():
    return render_template("settings/reset.html", confirm_phrase=CONFIRM_PHRASE)


@bp.route("/reset/confirm", methods=["POST"])
@login_required
@admin_required
def reset_confirm():
    confirm_phrase = request.form.get("confirm_phrase", "")
    try:
        with get_db() as conn:
            ok, msg = reset_transactions(conn, g.user["id"], confirm_phrase)
    except Exception as exc:
        flash(f"فشل التصفير: {exc}", "danger")
        return redirect(url_for("settings.reset_page"))
    flash(msg, "success" if ok else "danger")
    return redirect(url_for("settings.reset_page") if not ok else url_for("main.dashboard"))


@bp.route("/errors")
@login_required
@admin_required
def errors():
    with get_db() as conn:
        errors_list = conn.execute(
            "SELECT * FROM errors_log ORDER BY created_at DESC LIMIT 100"
        ).fetchall()
    return render_template("settings/errors.html", errors=errors_list)


@bp.route("/errors/<int:error_id>/resolve", methods=["POST"])
@login_required
@admin_required
def resolve_error(error_id):
    with get_db() as conn:
        conn.execute("UPDATE errors_log SET resolved = 1 WHERE id = ?", (error_id,))
    return redirect(url_for("settings.errors"))


@bp.route("/audit")
@login_required
@admin_required
def audit_log():
    with get_db() as conn:
        logs = conn.execute(
            """SELECT a.*, u.full_name FROM audit_log a
               LEFT JOIN users u ON u.id = a.user_id
               ORDER BY a.created_at DESC LIMIT 200"""
        ).fetchall()
    return render_template("settings/audit.html", logs=logs)


@bp.route("/promotions", methods=["GET", "POST"])
@login_required
def promotions():
    with get_db() as conn:
        if request.method == "POST":
            conn.execute(
                """INSERT INTO promotions (name, promo_type, value, product_id, category_id,
                   start_date, end_date, is_active) VALUES (?, ?, ?, ?, ?, ?, ?, 1)""",
                (
                    request.form.get("name"),
                    request.form.get("promo_type"),
                    float(request.form.get("value", 0)),
                    request.form.get("product_id") or None,
                    request.form.get("category_id") or None,
                    request.form.get("start_date") or None,
                    request.form.get("end_date") or None,
                ),
            )
            flash("تمت إضافة العرض", "success")
        promos = conn.execute("SELECT * FROM promotions ORDER BY created_at DESC").fetchall()
        products = conn.execute("SELECT id, name FROM products WHERE is_active = 1 LIMIT 100").fetchall()
        categories = conn.execute("SELECT id, name FROM categories").fetchall()
    return render_template("settings/promotions.html", promos=promos, products=products, categories=categories)


@bp.route("/quick-keys", methods=["GET", "POST"])
@login_required
def quick_keys():
    with get_db() as conn:
        if request.method == "POST":
            conn.execute("DELETE FROM quick_keys")
            for i in range(1, 13):
                pid = request.form.get(f"key_{i}")
                label = request.form.get(f"label_{i}", "")
                if pid:
                    conn.execute(
                        "INSERT INTO quick_keys (product_id, position, label) VALUES (?, ?, ?)",
                        (int(pid), i, label),
                    )
            flash("تم حفظ الأزرار السريعة", "success")
        keys = conn.execute("SELECT * FROM quick_keys ORDER BY position").fetchall()
        products = conn.execute("SELECT id, name FROM products WHERE is_active = 1 ORDER BY name").fetchall()
        key_map = {k["position"]: k for k in keys}
    return render_template("settings/quick_keys.html", key_map=key_map, products=products)


@bp.route("/updates")
@login_required
@admin_required
def updates_page():
    from app.config import APP_BUILD, APP_VERSION
    from app.services.update_service import check_for_updates, get_update_info

    check = check_for_updates()
    info = get_update_info()
    return render_template(
        "settings/updates.html",
        check=check,
        info=info,
        app_version=APP_VERSION,
        app_build=APP_BUILD,
    )


@bp.route("/updates/check", methods=["POST"])
@login_required
@admin_required
def updates_check():
    from app.services.update_service import check_for_updates
    check = check_for_updates()
    if check.get("available"):
        flash(check.get("message", "تحديث متوفر"), "info")
    else:
        flash(check.get("message", "لا توجد تحديثات"), "success")
    return redirect(url_for("settings.updates_page"))


@bp.route("/updates/download", methods=["POST"])
@login_required
@admin_required
def updates_download():
    from app.services.update_service import check_for_updates, download_update
    check = check_for_updates()
    if not check.get("available") or not check.get("download_url"):
        flash("لا يوجد تحديث للتنزيل", "warning")
        return redirect(url_for("settings.updates_page"))
    try:
        path = download_update(check["download_url"])
        flash(f"تم تنزيل التحديث: {path}", "success")
    except Exception as e:
        flash(f"فشل التنزيل: {e}", "danger")
    return redirect(url_for("settings.updates_page"))


@bp.route("/updates/apply", methods=["POST"])
@login_required
@admin_required
def updates_apply():
    from app.services.backup_service import ensure_backup_before
    from app.services.update_service import apply_update

    _path, backup_ok, backup_msg = ensure_backup_before(reason="pre_update")
    if not backup_ok:
        flash(f"تم إيقاف التحديث للحماية: تعذّر إنشاء نسخة احتياطية أولاً ({backup_msg})", "danger")
        return redirect(url_for("settings.updates_page"))

    ok, msg, needs_exit = apply_update()
    if needs_exit:
        return (
            "<html dir='rtl'><body style='font-family:Tahoma;text-align:center;padding:40px'>"
            "<h2>جاري تطبيق التحديث...</h2><p>سيُعاد تشغيل البرنامج تلقائياً خلال ثوانٍ.</p>"
            "</body></html>",
            200,
            {"Content-Type": "text/html; charset=utf-8"},
        )
    flash(msg, "success" if ok else "danger")
    return redirect(url_for("settings.updates_page"))


@bp.route("/updates/apply-from-file", methods=["POST"])
@login_required
@admin_required
def updates_apply_from_file():
    """
    Simple manual-update path that needs no hosted server: pick the new
    .exe file (given to you directly - e.g. on a flash drive) and the app
    swaps itself out safely, keeping everything inside data/ untouched.
    """
    from app.config import BASE_DIR
    from app.services.backup_service import ensure_backup_before
    from app.services.update_service import apply_update

    file = request.files.get("update_file")
    if not file or not file.filename:
        flash("يرجى اختيار ملف التحديث (.exe)", "danger")
        return redirect(url_for("settings.updates_page"))
    if not file.filename.lower().endswith(".exe"):
        flash("يجب أن يكون ملف التحديث بصيغة .exe", "danger")
        return redirect(url_for("settings.updates_page"))

    _path, backup_ok, backup_msg = ensure_backup_before(reason="pre_update")
    if not backup_ok:
        flash(f"تم إيقاف التحديث للحماية: تعذّر إنشاء نسخة احتياطية أولاً ({backup_msg})", "danger")
        return redirect(url_for("settings.updates_page"))

    updates_dir = BASE_DIR / "updates"
    updates_dir.mkdir(exist_ok=True)
    dest = updates_dir / "manual_update.exe"
    file.save(dest)

    ok, msg, needs_exit = apply_update(str(dest))
    if needs_exit:
        return (
            "<html dir='rtl'><body style='font-family:Tahoma;text-align:center;padding:40px'>"
            "<h2>جاري تطبيق التحديث...</h2><p>سيُعاد تشغيل البرنامج تلقائياً خلال ثوانٍ.</p>"
            "</body></html>",
            200,
            {"Content-Type": "text/html; charset=utf-8"},
        )
    flash(msg, "success" if ok else "danger")
    return redirect(url_for("settings.updates_page"))
