from flask import Blueprint, flash, jsonify, redirect, render_template, url_for

from app.routes.auth import admin_required, login_required
from app.services.sync_service import get_pending_count, is_sync_enabled, sync_pending

bp = Blueprint("sync", __name__, url_prefix="/sync")


@bp.route("/")
@login_required
@admin_required
def index():
    return render_template(
        "sync/index.html",
        enabled=is_sync_enabled(),
        pending=get_pending_count(),
    )


@bp.route("/now", methods=["POST"])
@login_required
@admin_required
def sync_now():
    result = sync_pending()
    if result.get("success"):
        flash(result.get("message", "تمت المزامنة"), "success")
    else:
        flash(result.get("message", "فشلت المزامنة"), "warning")
    return redirect(url_for("sync.index"))


@bp.route("/status")
@login_required
def status():
    return jsonify({
        "enabled": is_sync_enabled(),
        "pending": get_pending_count(),
    })
