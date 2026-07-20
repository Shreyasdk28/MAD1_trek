"""Admin functionality: dashboard, treks, staff, users, bookings, search."""
from datetime import datetime

from flask import Blueprint, render_template, redirect, url_for, flash, request

from ..extensions import db
from ..decorators import admin_required
from ..models import (
    User, Trek, Booking, TrekDeparture,
    ROLE_STAFF, ROLE_USER,
    STAFF_PENDING, STAFF_APPROVED, STAFF_BLACKLISTED,
    TREK_OPEN,
    DIFFICULTIES,
)

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def _parse_date(value):
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        return None


@admin_bp.route("/dashboard")
@admin_required
def dashboard():
    total_treks = Trek.query.count()
    total_users = User.query.filter_by(role=ROLE_USER).count()
    total_staff = User.query.filter_by(role=ROLE_STAFF).count()
    total_bookings = Booking.query.count()
    recent_bookings = (
        Booking.query.order_by(Booking.id.desc()).limit(5).all()
    )
    return render_template(
        "admin/dashboard.html",
        total_treks=total_treks,
        total_users=total_users,
        total_staff=total_staff,
        total_bookings=total_bookings,
        recent_bookings=recent_bookings,
    )


@admin_bp.route("/treks")
@admin_required
def treks():
    q = request.args.get("q", "").strip()
    query = Trek.query
    if q:
        like = f"%{q}%"
        query = query.filter(
            db.or_(Trek.name.ilike(like), Trek.location.ilike(like))
        )
    trek_list = query.order_by(Trek.id).all()
    return render_template("admin/treks.html", treks=trek_list, q=q)


@admin_bp.route("/treks/new", methods=["GET", "POST"])
@admin_bp.route("/treks/<int:trek_id>/edit", methods=["GET", "POST"])
@admin_required
def trek_form(trek_id=None):
    trek = db.session.get(Trek, trek_id) if trek_id else None
    if trek_id and trek is None:
        flash("Trek not found.", "danger")
        return redirect(url_for("admin.treks"))

    staff_members = User.query.filter_by(
        role=ROLE_STAFF, staff_status=STAFF_APPROVED, active=True
    ).order_by(User.name).all()

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        location = request.form.get("location", "").strip()
        difficulty = request.form.get("difficulty", "Easy")
        duration = request.form.get("duration", type=int) or 1
        status = request.form.get("status", TREK_OPEN)
        staff_id = request.form.get("staff_id", type=int)
        description = request.form.get("description", "").strip()
        image_url = request.form.get("image_url", "").strip()

        dep_ids = request.form.getlist("dep_id")
        dep_starts = request.form.getlist("dep_start")
        dep_ends = request.form.getlist("dep_end")
        dep_slots = request.form.getlist("dep_slots")

        parsed_deps = []
        for i in range(len(dep_starts)):
            sd = _parse_date(dep_starts[i])
            if sd is None:
                continue  # skip empty rows
            ed = _parse_date(dep_ends[i]) if i < len(dep_ends) else None
            try:
                slots = int(dep_slots[i]) if i < len(dep_slots) and dep_slots[i] else 0
            except ValueError:
                slots = 0
            existing_id = int(dep_ids[i]) if i < len(dep_ids) and dep_ids[i] else None
            parsed_deps.append((existing_id, sd, ed, slots))

        errors = []
        if not name:
            errors.append("Trek name is required.")
        if not location:
            errors.append("Location is required.")
        if difficulty not in DIFFICULTIES:
            errors.append("Invalid difficulty.")
        if not parsed_deps:
            errors.append("Add at least one departure date.")

        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template(
                "admin/trek_form.html", trek=trek, form=request.form,
                staff_members=staff_members, difficulties=DIFFICULTIES,
            )

        if trek is None:
            trek = Trek()
            db.session.add(trek)
        trek.name = name
        trek.location = location
        trek.difficulty = difficulty
        trek.duration = duration
        trek.status = status
        trek.staff_id = staff_id if staff_id else None
        trek.description = description
        trek.image_url = image_url or None

        # Reconcile departures: update kept ones, delete removed ones, add new ones
        kept_ids = {d[0] for d in parsed_deps if d[0]}
        if trek.id:
            for existing in list(trek.departures):
                if existing.id not in kept_ids:
                    db.session.delete(existing)

        for existing_id, sd, ed, slots in parsed_deps:
            dep = db.session.get(TrekDeparture, existing_id) if existing_id else None
            if dep is None or dep.trek_id not in (None, trek.id):
                dep = TrekDeparture(trek=trek)
                dep.available_slots = slots
                db.session.add(dep)
            else:
                booked = dep.booked_count
                dep.available_slots = max(0, slots - booked)
            dep.start_date = sd
            dep.end_date = ed
            dep.total_slots = slots

        trek.total_slots = sum(d[3] for d in parsed_deps)
        trek.available_slots = sum(
            dep.available_slots for dep in trek.departures
        ) if trek.id else trek.total_slots
        dates = [d[1] for d in parsed_deps]
        end_dates = [d[2] for d in parsed_deps if d[2]]
        trek.start_date = min(dates) if dates else None
        trek.end_date = max(end_dates) if end_dates else None

        db.session.commit()
        flash("Trek saved successfully.", "success")
        return redirect(url_for("admin.treks"))

    return render_template(
        "admin/trek_form.html", trek=trek, form={},
        staff_members=staff_members, difficulties=DIFFICULTIES,
    )


@admin_bp.route("/treks/<int:trek_id>/delete", methods=["POST"])
@admin_required
def trek_delete(trek_id):
    trek = db.session.get(Trek, trek_id)
    if trek is None:
        flash("Trek not found.", "danger")
        return redirect(url_for("admin.treks"))
    Booking.query.filter_by(trek_id=trek.id).delete()
    db.session.delete(trek)
    db.session.commit()
    flash("Trek removed.", "info")
    return redirect(url_for("admin.treks"))


@admin_bp.route("/staff")
@admin_required
def staff():
    tab = request.args.get("tab", "pending")
    q = request.args.get("q", "").strip()
    query = User.query.filter_by(role=ROLE_STAFF)
    if tab == "pending":
        query = query.filter_by(staff_status=STAFF_PENDING)
    elif tab == "approved":
        query = query.filter_by(staff_status=STAFF_APPROVED)
    elif tab == "blacklisted":
        query = query.filter_by(staff_status=STAFF_BLACKLISTED)
    if q:
        like = f"%{q}%"
        query = query.filter(
            db.or_(User.name.ilike(like), User.email.ilike(like))
        )
    staff_list = query.order_by(User.id).all()

    counts = {
        "pending": User.query.filter_by(role=ROLE_STAFF, staff_status=STAFF_PENDING).count(),
        "approved": User.query.filter_by(role=ROLE_STAFF, staff_status=STAFF_APPROVED).count(),
        "blacklisted": User.query.filter_by(role=ROLE_STAFF, staff_status=STAFF_BLACKLISTED).count(),
    }
    return render_template("admin/staff.html", staff_list=staff_list, tab=tab, counts=counts, q=q)


@admin_bp.route("/staff/<int:staff_id>/action", methods=["POST"])
@admin_required
def staff_action(staff_id):
    member = db.session.get(User, staff_id)
    if member is None or member.role != ROLE_STAFF:
        flash("Staff member not found.", "danger")
        return redirect(url_for("admin.staff"))
    action = request.form.get("action")
    if action == "approve":
        member.staff_status = STAFF_APPROVED
        member.active = True
        flash(f"{member.name} approved.", "success")
    elif action == "reject" or action == "blacklist":
        member.staff_status = STAFF_BLACKLISTED
        member.active = False
        flash(f"{member.name} blacklisted.", "info")
    db.session.commit()
    return redirect(request.referrer or url_for("admin.staff"))


@admin_bp.route("/users")
@admin_required
def users():
    q = request.args.get("q", "").strip()
    query = User.query.filter_by(role=ROLE_USER)
    if q:
        like = f"%{q}%"
        query = query.filter(
            db.or_(User.name.ilike(like), User.email.ilike(like))
        )
    user_list = query.order_by(User.id).all()
    return render_template("admin/users.html", users=user_list, q=q)


@admin_bp.route("/users/<int:user_id>/toggle", methods=["POST"])
@admin_required
def user_toggle(user_id):
    member = db.session.get(User, user_id)
    if member is None or member.is_admin:
        flash("Cannot modify this account.", "danger")
        return redirect(url_for("admin.users"))
    member.active = not member.active
    db.session.commit()
    state = "activated" if member.active else "blacklisted"
    flash(f"{member.name} {state}.", "info")
    return redirect(request.referrer or url_for("admin.users"))


@admin_bp.route("/bookings")
@admin_required
def bookings():
    booking_list = Booking.query.order_by(Booking.id.desc()).all()
    return render_template("admin/bookings.html", bookings=booking_list)


@admin_bp.route("/search")
@admin_required
def search():
    q = request.args.get("q", "").strip()
    treks = staff = users = []
    if q:
        like = f"%{q}%"
        treks = Trek.query.filter(
            db.or_(Trek.name.ilike(like), Trek.location.ilike(like))
        ).all()
        staff = User.query.filter(
            User.role == ROLE_STAFF,
            db.or_(User.name.ilike(like), User.email.ilike(like)),
        ).all()
        users = User.query.filter(
            User.role == ROLE_USER,
            db.or_(User.name.ilike(like), User.email.ilike(like)),
        ).all()
        if q.isdigit():
            t = db.session.get(Trek, int(q))
            if t and t not in treks:
                treks = list(treks) + [t]
    return render_template("admin/search.html", q=q, treks=treks, staff=staff, users=users)
