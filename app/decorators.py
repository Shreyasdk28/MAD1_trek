"""Role-based access control decorators."""
from functools import wraps

from flask import abort, flash, redirect, url_for
from flask_login import current_user

from .models import ROLE_ADMIN, ROLE_STAFF, ROLE_USER, STAFF_APPROVED


def role_required(*roles):
    """Allow access only to logged-in users whose role is in *roles*."""
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if not current_user.is_authenticated:
                return redirect(url_for("auth.login"))
            if not current_user.active:
                flash("Your account has been deactivated.", "danger")
                return redirect(url_for("auth.logout"))
            if current_user.role not in roles:
                abort(403)
            # Staff must be approved to reach staff pages
            if current_user.role == ROLE_STAFF and current_user.staff_status != STAFF_APPROVED:
                flash("Your staff account is awaiting admin approval.", "warning")
                return redirect(url_for("auth.pending"))
            return fn(*args, **kwargs)
        return wrapper
    return decorator


admin_required = role_required(ROLE_ADMIN)
staff_required = role_required(ROLE_STAFF)
user_required = role_required(ROLE_USER)
