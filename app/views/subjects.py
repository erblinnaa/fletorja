"""Lëndët."""

import re

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy.orm import selectinload

from ..extensions import db
from ..models import Quiz, Subject, utc_now
from ..overview import subject_rows
from ..soft_delete import deleted_subject
from .common import flash_undo, owned_subject, render_subject, subjects_and_attempts


bp = Blueprint("subjects", __name__)


def subject_form_errors(name):
    if not name:
        return {"name": "Emri i lëndës është i detyrueshëm."}
    if len(name) > 120:
        return {"name": "Emri mund të ketë më së shumti 120 karaktere."}
    return {}


def safe_color(value, default="#1f4d3a"):
    if re.fullmatch(r"#[0-9a-fA-F]{6}", value or ""):
        return value
    return default


@bp.get("/subjects")
@login_required
def subject_list():
    return render_template(
        "subjects/list.html",
        rows=subject_rows(*subjects_and_attempts()),
    )


@bp.route("/subjects/new", methods=["GET", "POST"])
@login_required
def create_subject():
    errors = {}

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        description = request.form.get("description", "").strip()
        color = safe_color(request.form.get("color"))
        errors = subject_form_errors(name)

        if not errors:
            subject = Subject(
                name=name,
                description=description,
                color=color,
                owner=current_user,
            )

            db.session.add(subject)
            db.session.commit()

            flash("Lënda u krijua. Tani shto materialin e parë.", "success")
            return redirect(
                url_for("subjects.subject_detail", subject_id=subject.id)
            )

    return render_template("subjects/form.html", subject=None, errors=errors)


@bp.route("/subjects/<int:subject_id>/edit", methods=["GET", "POST"])
@login_required
def edit_subject(subject_id):
    subject = owned_subject(subject_id)
    errors = {}

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        errors = subject_form_errors(name)

        if not errors:
            subject.name = name
            subject.description = request.form.get("description", "").strip()
            subject.color = safe_color(
                request.form.get("color"),
                subject.color,
            )
            db.session.commit()
            flash("Lënda u përditësua.", "success")
            return redirect(
                url_for("subjects.subject_detail", subject_id=subject.id)
            )

    return render_template("subjects/form.html", subject=subject, errors=errors)


@bp.post("/subjects/<int:subject_id>/delete")
@login_required
def delete_subject(subject_id):
    subject = owned_subject(subject_id)

    subject.deleted_at = utc_now()
    db.session.commit()

    flash_undo("Lënda u fshi.", url_for("subjects.restore_subject", subject_id=subject_id))
    return redirect(url_for("dashboard.dashboard"))


@bp.post("/subjects/<int:subject_id>/restore")
@login_required
def restore_subject(subject_id):
    subject = deleted_subject(subject_id, current_user.id)
    if not subject:
        flash("Koha për anulim ka kaluar.", "warning")
        return redirect(url_for("dashboard.dashboard"))

    subject.deleted_at = None
    db.session.commit()
    flash("Lënda u kthye.", "success")
    return redirect(url_for("subjects.subject_detail", subject_id=subject_id))


@bp.get("/subjects/<int:subject_id>")
@login_required
def subject_detail(subject_id):
    owned = owned_subject(subject_id)
    # Ngarkohen bashkë, që faqja të mos pyesë databazën për çdo test.
    Subject.query.filter_by(id=owned.id).options(
        selectinload(Subject.materials),
        selectinload(Subject.quizzes).selectinload(Quiz.attempts),
    ).populate_existing().one()
    return render_subject(owned)
