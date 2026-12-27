"""Gjërat që vlejnë për çdo faqe: pastrimi, shiriti anësor, ora lokale."""

from flask import Blueprint, request
from flask_login import current_user
from sqlalchemy import func

from ..extensions import db
from ..models import Material, QuizAttempt, Subject
from ..overview import local_time
from ..soft_delete import purge_expired


bp = Blueprint("shared", __name__)
# Në shabllone: (data|local).strftime(...)
bp.add_app_template_filter(local_time, "local")


@bp.before_app_request
def purge_deleted():
    if request.endpoint != "static" and current_user.is_authenticated:
        purge_expired(current_user.id)


@bp.app_context_processor
def sidebar_context():
    def sidebar_data():
        """Lëndët dhe numrat për shiritin anësor, pa ngarkuar tekstin e materialeve."""
        subjects = (
            db.session.query(
                Subject.id,
                Subject.name,
                Subject.color,
                func.count(Material.id).label("material_count"),
            )
            .outerjoin(Material, Material.subject_id == Subject.id)
            .filter(Subject.user_id == current_user.id)
            .group_by(Subject.id)
            .order_by(Subject.created_at.desc())
            .all()
        )
        attempts = QuizAttempt.query.filter_by(user_id=current_user.id)
        return {"subjects": subjects, "attempt_count": attempts.count()}

    return {"sidebar_data": sidebar_data}
