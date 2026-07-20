"""Application configuration."""
import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "trek-dev-secret-key-change-me")
    SQLALCHEMY_DATABASE_URI = "sqlite:///" + os.path.join(BASE_DIR, "trek.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Pre-existing admin credentials (admin cannot self-register)
    ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@trek.com")
    ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin123")
    ADMIN_NAME = "Administrator"
