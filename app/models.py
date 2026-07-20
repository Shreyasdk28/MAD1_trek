"""Database models for the Trekking Management Application."""
from datetime import datetime, date

from flask import current_app
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

from .extensions import db

# ---- Role / status constants -------------------------------------------------
ROLE_ADMIN = "admin"
ROLE_STAFF = "staff"
ROLE_USER = "user"

# Staff approval states
STAFF_PENDING = "pending"
STAFF_APPROVED = "approved"
STAFF_BLACKLISTED = "blacklisted"

# Trek status
TREK_PENDING = "Pending"
TREK_APPROVED = "Approved"
TREK_OPEN = "Open"
TREK_CLOSED = "Closed"
TREK_COMPLETED = "Completed"

# Booking status
BOOKING_BOOKED = "Booked"
BOOKING_CANCELLED = "Cancelled"
BOOKING_COMPLETED = "Completed"

DIFFICULTIES = ["Easy", "Moderate", "Hard"]


class User(UserMixin, db.Model):
    """A single account table covering Admin, Staff and Trekkers."""
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default=ROLE_USER)
    contact = db.Column(db.String(30))

    # active=False means blacklisted / deactivated
    active = db.Column(db.Boolean, default=True, nullable=False)

    # Staff approval workflow (only meaningful for staff)
    staff_status = db.Column(db.String(20), default=STAFF_PENDING)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    bookings = db.relationship(
        "Booking", backref="user", lazy=True, foreign_keys="Booking.user_id"
    )
    assigned_treks = db.relationship(
        "Trek", backref="staff", lazy=True, foreign_keys="Trek.staff_id"
    )

    # ---- password helpers ----
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    # ---- role helpers ----
    @property
    def is_admin(self):
        return self.role == ROLE_ADMIN

    @property
    def is_staff(self):
        return self.role == ROLE_STAFF

    @property
    def is_trekker(self):
        return self.role == ROLE_USER

    @property
    def is_approved_staff(self):
        return self.is_staff and self.staff_status == STAFF_APPROVED and self.active

    def __repr__(self):
        return f"<User {self.id} {self.email} ({self.role})>"


class Trek(db.Model):
    __tablename__ = "treks"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    location = db.Column(db.String(150), nullable=False)
    difficulty = db.Column(db.String(20), nullable=False, default="Easy")
    duration = db.Column(db.Integer, default=1)  # days
    total_slots = db.Column(db.Integer, default=0)
    available_slots = db.Column(db.Integer, default=0)
    status = db.Column(db.String(20), default=TREK_OPEN)
    description = db.Column(db.Text)
    image_url = db.Column(db.String(500))
    start_date = db.Column(db.Date)
    end_date = db.Column(db.Date)

    staff_id = db.Column(db.Integer, db.ForeignKey("users.id"))

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    bookings = db.relationship("Booking", backref="trek", lazy=True)
    departures = db.relationship(
        "TrekDeparture", backref="trek", lazy=True,
        cascade="all, delete-orphan", order_by="TrekDeparture.start_date",
    )

    @property
    def booked_count(self):
        return sum(
            1 for b in self.bookings if b.status in (BOOKING_BOOKED, BOOKING_COMPLETED)
        )

    @property
    def upcoming_departures(self):
        """Departures that still have room, cheapest sort by date."""
        return [d for d in self.departures if d.available_slots > 0]

    @property
    def is_bookable(self):
        return self.status == TREK_OPEN and len(self.upcoming_departures) > 0

    @property
    def image(self):
        return self.image_url or (
            "https://placehold.co/600x400?text=" + self.name.replace(" ", "+")
        )

    def __repr__(self):
        return f"<Trek {self.id} {self.name}>"


class TrekDeparture(db.Model):
    """A specific bookable date batch for a trek, each with its own slots."""
    __tablename__ = "trek_departures"

    id = db.Column(db.Integer, primary_key=True)
    trek_id = db.Column(db.Integer, db.ForeignKey("treks.id"), nullable=False)
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date)
    total_slots = db.Column(db.Integer, default=0)
    available_slots = db.Column(db.Integer, default=0)

    bookings = db.relationship("Booking", backref="departure", lazy=True)

    @property
    def label(self):
        s = self.start_date.strftime("%d %b %Y") if self.start_date else "?"
        e = self.end_date.strftime("%d %b %Y") if self.end_date else "?"
        return f"{s} – {e}"

    @property
    def booked_count(self):
        return sum(
            1 for b in self.bookings if b.status in (BOOKING_BOOKED, BOOKING_COMPLETED)
        )

    def __repr__(self):
        return f"<TrekDeparture {self.id} trek={self.trek_id} {self.label}>"


class Booking(db.Model):
    __tablename__ = "bookings"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    trek_id = db.Column(db.Integer, db.ForeignKey("treks.id"), nullable=False)
    departure_id = db.Column(db.Integer, db.ForeignKey("trek_departures.id"))
    booking_date = db.Column(db.Date, default=date.today)
    status = db.Column(db.String(20), default=BOOKING_BOOKED)
    completed_on = db.Column(db.Date)

    def __repr__(self):
        return f"<Booking {self.id} user={self.user_id} trek={self.trek_id}>"


def seed_admin():
    """Create the pre-existing admin account if it does not exist."""
    email = current_app.config["ADMIN_EMAIL"]
    admin = User.query.filter_by(email=email).first()
    if admin is None:
        admin = User(
            name=current_app.config["ADMIN_NAME"],
            email=email,
            role=ROLE_ADMIN,
            staff_status=STAFF_APPROVED,
            active=True,
        )
        admin.set_password(current_app.config["ADMIN_PASSWORD"])
        db.session.add(admin)
        db.session.commit()
