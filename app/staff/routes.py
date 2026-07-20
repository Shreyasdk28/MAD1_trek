"""Trek Staff functionality: dashboard, manage assigned treks, participants."""
from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import current_user

from ..extensions import db
from ..decorators import staff_required
from ..models import (
    Trek,
    TREK_OPEN, TREK_CLOSED, TREK_COMPLETED,
    BOOKING_BOOKED, BOOKING_COMPLETED,
)

staff_bp = Blueprint("staff", __name__, url_prefix="/staff")


def _own_trek_or_404(trek_id):
    trek = db.session.get(Trek, trek_id)
    if trek is None or trek.staff_id != current_user.id:
        return None
    return trek


@staff_bp.route("/dashboard")
@staff_required
def dashboard():
    my_treks = Trek.query.filter_by(staff_id=current_user.id).order_by(Trek.id).all()
    assigned = len(my_treks)
    total_participants = sum(t.booked_count for t in my_treks)
    open_treks = sum(1 for t in my_treks if t.status == TREK_OPEN)
    return render_template(
        "staff/dashboard.html",
        treks=my_treks, assigned=assigned,
        total_participants=total_participants, open_treks=open_treks,
    )


@staff_bp.route("/treks/<int:trek_id>", methods=["GET", "POST"])
@staff_required
def manage_trek(trek_id):
    trek = _own_trek_or_404(trek_id)
    if trek is None:
        flash("Trek not found or not assigned to you.", "danger")
        return redirect(url_for("staff.dashboard"))

    if request.method == "POST":
        status = request.form.get("status")
        dep_ids = request.form.getlist("dep_id")
        dep_totals = request.form.getlist("dep_total")
        errors = []
        for i, did in enumerate(dep_ids):
            dep = next((d for d in trek.departures if str(d.id) == did), None)
            if dep is None:
                continue
            try:
                new_total = int(dep_totals[i])
            except (ValueError, IndexError):
                continue
            booked = dep.booked_count
            if new_total < booked:
                errors.append(
                    f"{dep.label}: capacity can't be below {booked} already booked."
                )
                continue
            dep.total_slots = new_total
            dep.available_slots = new_total - booked
        trek.total_slots = sum(d.total_slots for d in trek.departures)
        trek.available_slots = sum(d.available_slots for d in trek.departures)
        if status in (TREK_OPEN, TREK_CLOSED):
            trek.status = status
        db.session.commit()
        for e in errors:
            flash(e, "warning")
        flash("Trek updated.", "success")
        return redirect(url_for("staff.manage_trek", trek_id=trek.id))

    participants = [b for b in trek.bookings if b.status in (BOOKING_BOOKED, BOOKING_COMPLETED)]
    return render_template("staff/manage_trek.html", trek=trek, participants=participants)


@staff_bp.route("/treks/<int:trek_id>/status", methods=["POST"])
@staff_required
def trek_lifecycle(trek_id):
    """Mark a trek as started (Open) or completed."""
    trek = _own_trek_or_404(trek_id)
    if trek is None:
        flash("Trek not found or not assigned to you.", "danger")
        return redirect(url_for("staff.dashboard"))

    action = request.form.get("action")
    if action == "start":
        trek.status = TREK_OPEN
        flash(f"{trek.name} marked as started.", "success")
    elif action == "complete":
        trek.status = TREK_COMPLETED
        for b in trek.bookings:
            if b.status == BOOKING_BOOKED:
                b.status = BOOKING_COMPLETED
                b.completed_on = (b.departure.end_date if b.departure else None) or trek.end_date
        flash(f"{trek.name} marked as completed.", "success")
    db.session.commit()
    return redirect(url_for("staff.manage_trek", trek_id=trek.id))


@staff_bp.route("/profile")
@staff_required
def profile():
    return render_template("staff/profile.html")
