"""Main blueprint: landing / role-based redirect."""
from flask import Blueprint, redirect, url_for
from flask_login import current_user

from ..models import ROLE_ADMIN, ROLE_STAFF, STAFF_APPROVED

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    if not current_user.is_authenticated:
        return redirect(url_for("auth.login"))
    if current_user.role == ROLE_ADMIN:
        return redirect(url_for("admin.dashboard"))
    if current_user.role == ROLE_STAFF:
        if current_user.staff_status == STAFF_APPROVED:
            return redirect(url_for("staff.dashboard"))
        return redirect(url_for("auth.pending"))
    return redirect(url_for("user.dashboard"))
