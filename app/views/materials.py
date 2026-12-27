"""Materialet dhe përmbledhjet e tyre."""

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from pypdf import PdfReader
from werkzeug.utils import secure_filename

from ..ai_cache import cache_key, cached, forget, remember
from ..ai_service import AIServiceError, summarize_material
from ..extensions import db
from ..models import Material, Subject, content_digest, utc_now
from ..soft_delete import deleted_material
from ..summary_format import parse_summary
from .common import (
    MIN_AI_CHARS,
    flash_undo,
    owned_material,
    owned_subject,
    render_subject,
    too_short_for_ai,
    warn_if_truncated,
)


bp = Blueprint("materials", __name__)

MAX_MATERIAL_CHARS = 500_000


@bp.post("/subjects/<int:subject_id>/materials")
@login_required
def add_material(subject_id):
    subject = owned_subject(subject_id)
    title = request.form.get("title", "").strip()
    content = request.form.get("content", "").strip()
    uploaded = request.files.get("pdf_file")
    original_filename = None
    mime_type = "text/plain"
    errors = {}

    if not title:
        errors["title"] = "Titulli i materialit është i detyrueshëm."
    elif len(title) > 180:
        errors["title"] = "Titulli mund të ketë më së shumti 180 karaktere."

    if uploaded and uploaded.filename:
        if not uploaded.filename.lower().endswith(".pdf"):
            errors["pdf_file"] = "Lejohen vetëm dokumentet PDF."
        else:
            try:
                reader = PdfReader(uploaded.stream)
                content = "\n\n".join(
                    page.extract_text() or "" for page in reader.pages
                ).strip()
            except Exception:
                errors["pdf_file"] = (
                    "PDF-ja nuk mund të lexohej. Kontrollo që dokumenti të jetë i vlefshëm."
                )
            else:
                original_filename = (
                    secure_filename(uploaded.filename) or "dokument.pdf"
                )[-255:]
                mime_type = "application/pdf"
                if not content:
                    errors["pdf_file"] = (
                        "Në këtë PDF nuk u gjet tekst. Dokumentet e skanuara nuk "
                        "mbështeten, prandaj ngjite tekstin te fusha “Teksti”."
                    )

    # PostgreSQL nuk pranon karakterin NUL, që disa PDF e përmbajnë.
    content = content.replace("\x00", "")

    if not content and "pdf_file" not in errors:
        errors["content"] = "Shto tekst ose zgjidh një PDF me përmbajtje."
    elif len(content) > MAX_MATERIAL_CHARS:
        errors["content"] = "Teksti është shumë i gjatë. Ndaje në disa materiale."

    if errors:
        return render_subject(subject, errors)

    twin = (
        Material.query.join(Subject)
        .filter(Subject.user_id == current_user.id, Material.content_hash == content_digest(content))
        .first()
    )

    material = Material(
        subject=subject,
        title=title,
        content=content,
        original_filename=original_filename,
        mime_type=mime_type,
    )

    db.session.add(material)
    db.session.commit()

    flash("Materiali u ruajt dhe është gati për përpunim.", "success")
    if twin:
        flash(
            f"Kujdes: ky tekst është i njëjtë me materialin “{twin.title}” te lënda "
            f"“{twin.subject.name}”. Nëse e ngarkove dy herë, fshije njërin.",
            "warning",
        )
    return redirect(url_for("subjects.subject_detail", subject_id=subject.id))


@bp.post("/materials/<int:material_id>/delete")
@login_required
def delete_material(material_id):
    material = owned_material(material_id)
    subject_id = material.subject_id

    material.deleted_at = utc_now()
    db.session.commit()

    flash_undo("Materiali u fshi.", url_for("materials.restore_material", material_id=material_id))
    return redirect(url_for("subjects.subject_detail", subject_id=subject_id))


@bp.post("/materials/<int:material_id>/restore")
@login_required
def restore_material(material_id):
    material = deleted_material(material_id, current_user.id)
    if not material:
        flash("Koha për anulim ka kaluar.", "warning")
        return redirect(url_for("dashboard.dashboard"))

    material.deleted_at = None
    db.session.commit()
    flash("Materiali u kthye.", "success")
    return redirect(url_for("subjects.subject_detail", subject_id=material.subject_id))


@bp.post("/materials/<int:material_id>/summarize")
@login_required
def summarize(material_id):
    material = owned_material(material_id)

    if too_short_for_ai(material.content):
        flash(
            f"Materiali është shumë i shkurtër. Duhen të paktën {MIN_AI_CHARS} karaktere.",
            "warning",
        )
    else:
        offline = current_user.offline_ai
        key = cache_key(material.content)
        summary = cached(current_user.id, "summary", key)
        try:
            if summary:
                flash("I njëjti tekst ishte përmbledhur më parë, ndaj u përdor ajo përmbledhje.", "success")
            else:
                summary = summarize_material(material.content, offline=offline)
                remember(current_user.id, "summary", key, summary)
                flash("Përmbledhja u krijua.", "success")
            material.summary = summary
            db.session.commit()
            warn_if_truncated(material.content)
        except AIServiceError as exc:
            flash(str(exc), "danger")

    return redirect(
        url_for("subjects.subject_detail", subject_id=material.subject_id)
    )


@bp.get("/materials/<int:material_id>/summary")
@login_required
def material_summary(material_id):
    material = owned_material(material_id)

    if not material.summary:
        flash("Ky material ende nuk ka përmbledhje.", "warning")
        return redirect(
            url_for("subjects.subject_detail", subject_id=material.subject_id)
        )

    return render_template(
        "subjects/summary.html",
        material=material,
        blocks=parse_summary(material.summary, material.content),
    )


@bp.post("/materials/<int:material_id>/summary/delete")
@login_required
def delete_summary(material_id):
    material = owned_material(material_id)
    subject_id = material.subject_id

    material.summary = None
    # Kush e fshin përmbledhjen do një të re, jo të njëjtën nga cache-i.
    forget(current_user.id, "summary", cache_key(material.content))
    db.session.commit()

    flash(
        "Përmbledhja u fshi. Materiali origjinal u ruajt.",
        "success",
    )

    return redirect(
        url_for("subjects.subject_detail", subject_id=subject_id)
    )
