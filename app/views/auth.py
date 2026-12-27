"""Regjistrimi, hyrja, dalja dhe cilësimet e llogarisë."""

import re
from urllib.parse import urlsplit

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from ..extensions import db, limiter
from ..models import User


bp = Blueprint("auth", __name__)

EMAIL_PATTERN = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


def safe_next_url(target):
    """Lejon vetëm adresa brenda aplikacionit pas hyrjes."""
    if not target or not target.startswith("/") or "\\" in target:
        return None
    if any(ord(char) < 32 for char in target):
        return None
    parts = urlsplit(target)
    if parts.scheme or parts.netloc:
        return None
    return target


def failed_login(response):
    """Vetëm përpjekjet e dështuara harxhojnë kufirin."""
    return response.status_code != 302


def login_key():
    return f"{request.remote_addr}|{request.form.get('email', '').strip().lower()}"


@bp.route("/register", methods=["GET", "POST"])
@limiter.limit("20 per hour", methods=["POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.dashboard"))

    errors = {}

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        theme = request.form.get("theme", "light")

        if not 2 <= len(full_name) <= 120:
            errors["full_name"] = "Shkruaj emrin e plotë (2 deri në 120 karaktere)."
        if len(email) > 255 or not EMAIL_PATTERN.fullmatch(email):
            errors["email"] = "Shkruaj një adresë email-i të vlefshme."
        elif User.query.filter_by(email=email).first():
            errors["email"] = "Ky email është i regjistruar tashmë."
        if len(password) < 8:
            errors["password"] = "Fjalëkalimi duhet të ketë të paktën 8 karaktere."

        if not errors:
            user = User(
                full_name=full_name,
                email=email,
                theme=theme if theme in {"light", "dark"} else "light",
            )
            user.set_password(password)

            db.session.add(user)
            db.session.commit()

            login_user(user)
            flash("Llogaria u krijua me sukses. Mirë se erdhe!", "success")
            return redirect(url_for("dashboard.dashboard"))

    return render_template("auth/register.html", errors=errors)


@bp.route("/login", methods=["GET", "POST"])
@limiter.limit("5 per minute;20 per hour", methods=["POST"], key_func=login_key, deduct_when=failed_login)
@limiter.limit("30 per minute", methods=["POST"], deduct_when=failed_login)
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.dashboard"))

    errors = {}

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = User.query.filter_by(email=email).first()

        if not user or not user.check_password(password):
            errors["form"] = "Email ose fjalëkalim i pasaktë."
        else:
            login_user(user)
            return redirect(
                safe_next_url(request.args.get("next"))
                or url_for("dashboard.dashboard")
            )

    return render_template("auth/login.html", errors=errors)


@bp.post("/logout")
@login_required
def logout():
    logout_user()
    flash("Dole nga llogaria.", "success")
    return redirect(url_for("dashboard.index"))


@bp.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    if request.method == "POST" and request.form.get("section") == "ai":
        current_user.offline_ai = request.form.get("offline_ai") == "1"
        db.session.commit()
        flash("Zgjedhja e AI u ruajt.", "success")
        return redirect(url_for("auth.settings"))

    if request.method == "POST":
        selected_theme = request.form.get("theme", "").strip().lower()

        # Ndërruesi i temës në shirit e ruan zgjedhjen në sfond.
        in_background = request.headers.get("X-Requested-With") == "fetch"

        if selected_theme not in {"light", "dark"}:
            if in_background:
                return ("", 400)
            flash("Zgjidh një temë të vlefshme.", "danger")
            return redirect(url_for("auth.settings"))

        current_user.theme = selected_theme
        db.session.commit()

        if in_background:
            return ("", 204)

        flash("Preferenca e pamjes u ruajt.", "success")
        return redirect(url_for("auth.settings"))

    return render_template("settings.html")
