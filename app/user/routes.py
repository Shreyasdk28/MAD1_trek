"""User (Trekker) functionality: browse, book, bookings, history, profile."""
from datetime import date

from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import current_user

from ..extensions import db
from ..decorators import user_required
from ..models import (
    Trek, Booking, TrekDeparture,
    TREK_OPEN,
    BOOKING_BOOKED, BOOKING_CANCELLED, BOOKING_COMPLETED,
    DIFFICULTIES,
)

user_bp = Blueprint("user", __name__, url_prefix="/user")


def _browsable_treks(difficulty=None, location=None):
    query = Trek.query.filter_by(status=TREK_OPEN)
    if difficulty and difficulty in DIFFICULTIES:
        query = query.filter_by(difficulty=difficulty)
    if location:
        query = query.filter(Trek.location.ilike(f"%{location}%"))
    return query.order_by(Trek.name).all()


@user_bp.route("/dashboard")
@user_required
def dashboard():
    available = _browsable_treks()[:5]
    my_bookings = (
        Booking.query.filter_by(user_id=current_user.id)
        .order_by(Booking.id.desc()).all()
    )
    return render_template(
        "user/dashboard.html", available=available, bookings=my_bookings,
    )


@user_bp.route("/treks")
@user_required
def browse():
    difficulty = request.args.get("difficulty", "")
    location = request.args.get("location", "").strip()
    q = request.args.get("q", "").strip()

    treks = _browsable_treks(difficulty, location)
    if q:
        like = q.lower()
        treks = [t for t in treks if like in t.name.lower() or like in t.location.lower()]

    booked_ids = {
        b.trek_id for b in Booking.query.filter_by(
            user_id=current_user.id, status=BOOKING_BOOKED
        ).all()
    }
    return render_template(
        "user/browse.html", treks=treks, difficulties=DIFFICULTIES,
        difficulty=difficulty, location=location, q=q, booked_ids=booked_ids,
    )


@user_bp.route("/treks/<int:trek_id>")
@user_required
def trek_details(trek_id):
    trek = db.session.get(Trek, trek_id)
    if trek is None:
        flash("Trek not found.", "danger")
        return redirect(url_for("user.browse"))
    booked_dep_ids = {
        b.departure_id for b in Booking.query.filter_by(
            user_id=current_user.id, trek_id=trek.id, status=BOOKING_BOOKED
        ).all()
    }
    return render_template(
        "user/trek_details.html", trek=trek, booked_dep_ids=booked_dep_ids,
    )


@user_bp.route("/treks/<int:trek_id>/book", methods=["POST"])
@user_required
def book(trek_id):
    trek = db.session.get(Trek, trek_id)
    if trek is None:
        flash("Trek not found.", "danger")
        return redirect(url_for("user.browse"))

    if trek.status != TREK_OPEN:
        flash("This trek is not open for booking.", "warning")
        return redirect(url_for("user.trek_details", trek_id=trek.id))

    departure_id = request.form.get("departure_id", type=int)
    departure = db.session.get(TrekDeparture, departure_id) if departure_id else None
    if departure is None or departure.trek_id != trek.id:
        flash("Please select a valid departure date.", "warning")
        return redirect(url_for("user.trek_details", trek_id=trek.id))

    existing = Booking.query.filter_by(
        user_id=current_user.id, trek_id=trek.id,
        departure_id=departure.id, status=BOOKING_BOOKED,
    ).first()
    if existing:
        flash("You already booked this departure date.", "warning")
        return redirect(url_for("user.trek_details", trek_id=trek.id))

    if departure.available_slots <= 0:
        flash("Sorry, this departure date is fully booked.", "danger")
        return redirect(url_for("user.trek_details", trek_id=trek.id))

    booking = Booking(
        user_id=current_user.id, trek_id=trek.id, departure_id=departure.id,
        booking_date=date.today(), status=BOOKING_BOOKED,
    )
    departure.available_slots -= 1
    trek.available_slots = sum(d.available_slots for d in trek.departures)
    db.session.add(booking)
    db.session.commit()
    flash(f"Successfully booked {trek.name} ({departure.label})!", "success")
    return redirect(url_for("user.bookings"))


@user_bp.route("/bookings")
@user_required
def bookings():
    my_bookings = (
        Booking.query.filter_by(user_id=current_user.id)
        .order_by(Booking.id.desc()).all()
    )
    return render_template("user/bookings.html", bookings=my_bookings)


@user_bp.route("/bookings/<int:booking_id>/cancel", methods=["POST"])
@user_required
def cancel(booking_id):
    booking = db.session.get(Booking, booking_id)
    if booking is None or booking.user_id != current_user.id:
        flash("Booking not found.", "danger")
        return redirect(url_for("user.bookings"))
    if booking.status != BOOKING_BOOKED:
        flash("Only active bookings can be cancelled.", "warning")
        return redirect(url_for("user.bookings"))
    booking.status = BOOKING_CANCELLED
    if booking.departure:
        booking.departure.available_slots += 1
    if booking.trek:
        booking.trek.available_slots = sum(d.available_slots for d in booking.trek.departures)
    db.session.commit()
    flash("Booking cancelled.", "info")
    return redirect(url_for("user.bookings"))


@user_bp.route("/history")
@user_required
def history():
    completed = (
        Booking.query.filter_by(user_id=current_user.id, status=BOOKING_COMPLETED)
        .order_by(Booking.id.desc()).all()
    )
    return render_template("user/history.html", bookings=completed)


@user_bp.route("/profile", methods=["GET", "POST"])
@user_required
def profile():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        contact = request.form.get("contact", "").strip()
        password = request.form.get("password", "")
        if name:
            current_user.name = name
        current_user.contact = contact
        if password:
            if len(password) < 4:
                flash("Password must be at least 4 characters.", "danger")
                return redirect(url_for("user.profile"))
            current_user.set_password(password)
        db.session.commit()
        flash("Profile updated.", "success")
        return redirect(url_for("user.profile"))
    return render_template("user/profile.html")
