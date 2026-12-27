"""Ndihmësit që përdorin disa blueprint-e."""


from flask import current_app, flash, render_template
from flask_login import current_user
from sqlalchemy.orm import joinedload, selectinload

from ..models import Material, Quiz, QuizAttempt, Subject
from ..overview import average_percent
from ..soft_delete import UNDO_SECONDS


# I njëjti kufi që kontrollon shërbimi AI para përpunimit.
MIN_AI_CHARS = 80


def too_short_for_ai(content):
    return len(" ".join(content.split())) < MIN_AI_CHARS


def warn_if_truncated(content):
    """AI lexon vetëm fillimin e materialeve shumë të gjata; studenti duhet ta dijë."""
    limit = current_app.config["AI_MAX_INPUT_CHARS"]
    if len(content) > limit:
        flash(
            f"Materiali është i gjatë: AI përdori vetëm {limit:,} shkronjat e para nga "
            f"{len(content):,}. Për pjesën tjetër, ndaje në materiale më të vogla.".replace(",", " "),
            "warning",
        )


def owned_subject(subject_id):
    return Subject.query.filter_by(
        id=subject_id,
        user_id=current_user.id,
    ).first_or_404()


def owned_material(material_id):
    return (
        Material.query.join(Subject)
        .filter(
            Material.id == material_id,
            Subject.user_id == current_user.id,
        )
        .first_or_404()
    )


def owned_quiz(quiz_id):
    return (
        Quiz.query.join(Subject)
        .filter(
            Quiz.id == quiz_id,
            Subject.user_id == current_user.id,
        )
        .first_or_404()
    )


def flash_undo(text, restore_url):
    """Mesazhi me butonin "Anulo", që shfaqet për pak sekonda."""
    flash({"text": text, "url": restore_url, "seconds": UNDO_SECONDS}, "undo")


def user_attempts():
    """Përpjekjet e studentit, nga më të rejat, bashkë me testin dhe lëndën."""
    return (
        QuizAttempt.query.filter_by(user_id=current_user.id)
        .options(joinedload(QuizAttempt.quiz).joinedload(Quiz.subject))
        .order_by(QuizAttempt.created_at.desc())
        .all()
    )


def subjects_and_attempts():
    """Lëndët e studentit dhe përpjekjet e tij, pa tekstet e gjata."""
    subjects = (
        Subject.query.filter_by(user_id=current_user.id)
        .options(
            selectinload(Subject.materials).defer(Material.content).defer(Material.summary),
            selectinload(Subject.quizzes).defer(Quiz.questions_json),
        )
        .order_by(Subject.created_at.desc())
        .all()
    )
    return subjects, user_attempts()


def render_subject(subject, errors=None):
    return render_template(
        "subjects/detail.html",
        subject=subject,
        errors=errors or {},
        average=average_percent(
            [attempt for quiz in subject.quizzes for attempt in quiz.attempts]
        ),
        min_ai_chars=MIN_AI_CHARS,
    )
