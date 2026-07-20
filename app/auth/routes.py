"""Authentication: register, login, logout."""
from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, login_required, current_user

from ..extensions import db
from ..models import (
    User, ROLE_STAFF, ROLE_USER, STAFF_PENDING, STAFF_APPROVED, STAFF_BLACKLISTED,
)

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("main.index"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        role = request.form.get("role", "")
        contact = request.form.get("contact", "").strip()

        errors = []
        if not name:
            errors.append("Full name is required.")
        if not email:
            errors.append("Email is required.")
        if role not in (ROLE_STAFF, ROLE_USER):
            errors.append("Please select a valid role.")
        if len(password) < 4:
            errors.append("Password must be at least 4 characters.")
        if password != confirm:
            errors.append("Passwords do not match.")
        if email and User.query.filter_by(email=email).first():
            errors.append("An account with that email already exists.")

        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("auth/register.html", form=request.form)

        user = User(name=name, email=email, role=role, contact=contact)
        user.set_password(password)
        if role == ROLE_STAFF:
            user.staff_status = STAFF_PENDING
        else:
            user.staff_status = STAFF_APPROVED
        db.session.add(user)
        db.session.commit()

        if role == ROLE_STAFF:
            flash("Registration successful! An admin must approve your account before you can log in.", "info")
        else:
            flash("Registration successful! Please log in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/register.html", form={})


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.index"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        remember = bool(request.form.get("remember"))

        user = User.query.filter_by(email=email).first()
        if user is None or not user.check_password(password):
            flash("Invalid email or password.", "danger")
            return render_template("auth/login.html", email=email)

        if not user.active:
            flash("Your account has been blacklisted/deactivated. Contact the admin.", "danger")
            return render_template("auth/login.html", email=email)

        if user.role == ROLE_STAFF and user.staff_status == STAFF_BLACKLISTED:
            flash("Your staff account has been blacklisted.", "danger")
            return render_template("auth/login.html", email=email)

        login_user(user, remember=remember)
        flash(f"Welcome back, {user.name}!", "success")

        next_page = request.args.get("next")
        if next_page and next_page.startswith("/"):
            return redirect(next_page)
        return redirect(url_for("main.index"))

    return render_template("auth/login.html", email="")


@auth_bp.route("/pending")
@login_required
def pending():
    """Landing page for staff whose account is not yet approved."""
    return render_template("auth/pending.html")


@auth_bp.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))
