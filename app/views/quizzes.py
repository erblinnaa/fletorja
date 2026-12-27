"""Testet, rezultatet dhe historiku."""

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from ..ai_cache import cache_key, cached, remember
from ..ai_service import AIServiceError, generate_quiz
from ..extensions import db
from ..models import Quiz, QuizAttempt, Subject
from ..overview import quiz_title
from .common import MIN_AI_CHARS, owned_quiz, owned_subject, too_short_for_ai, user_attempts, warn_if_truncated


bp = Blueprint("quizzes", __name__)


def has_quiz_with(questions):
    own = Quiz.query.join(Subject).filter(Subject.user_id == current_user.id)
    return any(quiz.questions_json == questions for quiz in own)


def chosen_index(answer):
    """Alternativa e zgjedhur, ose None kur s'ka përgjigje të vlefshme."""
    return int(answer) if answer.isdecimal() else None


@bp.post("/subjects/<int:subject_id>/quizzes")
@login_required
def create_quiz(subject_id):
    subject = owned_subject(subject_id)
    material_id = request.form.get("material_id", type=int)
    question_count = request.form.get("question_count", 5, type=int)

    material = (
        next(
            (item for item in subject.materials if item.id == material_id),
            None,
        )
        if material_id
        else None
    )

    if not material:
        flash("Zgjidh një material për krijimin e testit.", "danger")
        return redirect(
            url_for("subjects.subject_detail", subject_id=subject.id)
        )

    if too_short_for_ai(material.content):
        flash(
            f"Materiali është shumë i shkurtër. Duhen të paktën {MIN_AI_CHARS} karaktere.",
            "warning",
        )
        return redirect(
            url_for("subjects.subject_detail", subject_id=subject.id)
        )

    try:
        key = cache_key(material.content, question_count)
        questions = cached(current_user.id, "quiz", key)
        # Nëse studenti e ka ende atë test, ai do pyetje të reja.
        if not questions or has_quiz_with(questions):
            questions = generate_quiz(
                material.content, question_count, offline=current_user.offline_ai
            )
            remember(current_user.id, "quiz", key, questions)

        quiz = Quiz(
            subject=subject,
            material=material,
            title=quiz_title(material.title),
            questions_json=questions,
        )

        db.session.add(quiz)
        db.session.commit()

        flash("Testi u krijua me sukses.", "success")
        warn_if_truncated(material.content)
        return redirect(url_for("quizzes.quiz_detail", quiz_id=quiz.id))

    except AIServiceError as exc:
        flash(str(exc), "danger")
        return redirect(
            url_for("subjects.subject_detail", subject_id=subject.id)
        )


@bp.get("/quizzes/<int:quiz_id>")
@login_required
def quiz_detail(quiz_id):
    quiz = owned_quiz(quiz_id)
    return render_template("quiz.html", quiz=quiz)


@bp.post("/quizzes/<int:quiz_id>/submit")
@login_required
def submit_quiz(quiz_id):
    quiz = owned_quiz(quiz_id)
    answers = {}
    score = 0

    for index, question in enumerate(quiz.questions_json):
        answer = request.form.get(f"answer_{index}", "")
        answers[str(index)] = answer

        chosen = chosen_index(answer)
        if chosen is not None and chosen == question.get("correct_index"):
            score += 1

    attempt = QuizAttempt(
        quiz=quiz,
        student=current_user,
        score=score,
        total_questions=len(quiz.questions_json),
        answers_json=answers,
    )

    db.session.add(attempt)
    db.session.commit()

    # Post/Redirect/Get: rifreskimi i rezultatit nuk e dërgon testin sërish.
    return redirect(
        url_for("quizzes.attempt_detail", attempt_id=attempt.id),
        code=303,
    )


def review_answers(questions, answers, only=None):
    """Lidh çdo pyetje me përgjigjen e studentit dhe atë të saktë."""
    review = []

    for index, question in enumerate(questions):
        if only is not None and index not in only:
            continue
        options = question.get("options") or []
        correct_index = question.get("correct_index")
        answer = str(answers.get(str(index), ""))
        chosen = chosen_index(answer)

        def option_text(position):
            if isinstance(position, int) and 0 <= position < len(options):
                return options[position]
            return None

        review.append(
            {
                "number": len(review) + 1,
                "question": question.get("question", ""),
                "chosen": option_text(chosen),
                "correct": option_text(correct_index),
                "is_correct": chosen is not None and chosen == correct_index,
                "explanation": question.get("explanation"),
                "source_excerpt": question.get("source_excerpt"),
            }
        )

    return review


def owned_attempt(attempt_id):
    return QuizAttempt.query.filter_by(id=attempt_id, user_id=current_user.id).first_or_404()


def attempt_review(attempt):
    return review_answers(attempt.quiz.questions_json, attempt.answers_json or {})


@bp.route("/attempts/<int:attempt_id>/retry", methods=["GET", "POST"])
@login_required
def retry_wrong(attempt_id):
    """Ushtrim vetëm me pyetjet e gabuara. Nuk ruhet, që mesatarja të mos ndryshojë."""
    attempt = owned_attempt(attempt_id)
    questions = attempt.quiz.questions_json
    wrong = {index for index, item in enumerate(attempt_review(attempt)) if not item["is_correct"]}
    if not wrong:
        flash("Nuk ke asnjë gabim për të përsëritur.", "success")
        return redirect(url_for("quizzes.attempt_detail", attempt_id=attempt.id))

    review = None
    if request.method == "POST":
        answers = {str(index): request.form.get(f"answer_{index}", "") for index in wrong}
        review = review_answers(questions, answers, only=wrong)

    return render_template(
        "retry.html",
        attempt=attempt,
        wrong=[(index, questions[index]) for index in sorted(wrong)],
        review=review,
        score=sum(item["is_correct"] for item in review or []),
    )


@bp.get("/attempts/<int:attempt_id>")
@login_required
def attempt_detail(attempt_id):
    attempt = owned_attempt(attempt_id)

    return render_template(
        "result.html",
        attempt=attempt,
        review=attempt_review(attempt),
    )


@bp.get("/history")
@login_required
def history():
    attempts = user_attempts()

    return render_template("history.html", attempts=attempts)
