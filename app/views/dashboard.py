"""Faqja e parë dhe paneli."""

from flask import Blueprint, redirect, render_template, url_for
from flask_login import current_user, login_required

from ..overview import (
    activity_grid,
    average_percent,
    local_date,
    local_today,
    long_date,
    subject_rows,
    todo_items,
)
from .common import subjects_and_attempts


bp = Blueprint("dashboard", __name__)


def subjects_note(rows):
    if not rows:
        return "asnjë ende"
    untested = sum(not row["quizzes"] for row in rows)
    return f"{untested} pa test" if untested else "të gjitha me test"


def materials_note(rows):
    top = max(rows, key=lambda row: row["materials"], default=None)
    if not top or not top["materials"]:
        return "asnjë ende"
    return f"shumica te {top['subject'].name}"


def attempts_note(attempts):
    """`attempts` vjen nga më e reja."""
    if not attempts:
        return "asnjë ende"
    return f"i fundit më {local_date(attempts[0].created_at).strftime('%d.%m')}"


def average_note(average):
    """Shënimi nën mesataren dhe klasa e ngjyrës së tij."""
    if average is None:
        return "ende pa teste", ""
    if average >= 90:
        return "shkëlqyeshëm", "good"
    if average >= 70:
        return "mirë", ""
    if average >= 50:
        return "mesatare", ""
    return "ka vend për përmirësim", ""


@bp.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.dashboard"))
    return render_template("landing.html")


@bp.get("/dashboard")
@login_required
def dashboard():
    subjects, attempts = subjects_and_attempts()
    materials = [material for subject in subjects for material in subject.materials]
    average = average_percent(attempts)
    today = local_today()
    rows = subject_rows(subjects, attempts)

    # (etiketa, numri, shënimi, klasa e shënimit)
    stats = [
        ("Lëndë", len(subjects), subjects_note(rows), ""),
        ("Materiale", len(materials), materials_note(rows), ""),
        ("Teste të zgjidhura", len(attempts), attempts_note(attempts), ""),
        ("Mesatarja", "–" if average is None else f"{average}%", *average_note(average)),
    ]

    return render_template(
        "dashboard.html",
        rows=rows,
        stats=stats,
        attempts=attempts[:5],
        attempt_count=len(attempts),
        todo=todo_items(rows, today),
        activity=activity_grid(subjects, attempts, today),
        today_label=long_date(today),
    )
