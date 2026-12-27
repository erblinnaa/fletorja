import io

import pytest

from app import create_app
from app.extensions import db
from app.models import Material, Quiz, QuizAttempt, Subject, User
from app.security import check_debug_host, check_secret_key

CONFIG = {"TESTING": True, "WTF_CSRF_ENABLED": False, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:", "SECRET_KEY": "test-secret"}
PASSWORD = "strong-pass-123"


def make_app(tmp_path, **extra):
    application = create_app({**CONFIG, "UPLOAD_FOLDER": str(tmp_path), **extra})
    with application.app_context():
        db.create_all()
    return application


def register(client, email):
    client.post("/register", data={"full_name": "Student Test", "email": email, "password": PASSWORD})


@pytest.mark.parametrize("key", ["", "shkurt", "vendos-nje-celes-te-gjate-dhe-te-rastesishem", "dev-only-change-this-key-please-now"])
def test_weak_secret_key_is_refused(key):
    with pytest.raises(RuntimeError):
        check_secret_key(key)


def test_debugger_is_only_for_this_computer():
    check_secret_key("a" * 64)
    check_debug_host(False, ["flask", "run", "--host", "0.0.0.0"], {})
    check_debug_host(True, ["flask", "run", "--debug"], {})
    for argv, environ in (
        (["flask", "run", "--host", "0.0.0.0"], {}),
        (["flask", "run", "--host=192.168.1.5"], {}),
        (["flask", "run"], {"FLASK_RUN_HOST": "0.0.0.0"}),
    ):
        with pytest.raises(RuntimeError):
            check_debug_host(True, argv, environ)


def test_headers_nonce_and_cookie_flags(tmp_path):
    app = make_app(tmp_path)
    client = app.test_client()
    response = client.get("/")
    policy = response.headers["Content-Security-Policy"]
    nonce = policy.split("'nonce-")[1].split("'")[0]
    assert f'<script nonce="{nonce}">' in response.get_data(as_text=True)
    assert "frame-ancestors 'none'" in policy
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"

    local = client.get("/login").headers["Set-Cookie"]
    assert "HttpOnly" in local and "SameSite=Lax" in local and "Secure" not in local
    remote = app.test_client().get("/login", base_url="http://fletorja.example").headers["Set-Cookie"]
    assert "Secure" in remote


def test_failed_logins_are_limited_but_successful_ones_are_not(tmp_path):
    app = make_app(tmp_path, RATELIMIT_ENABLED=True)
    client = app.test_client()
    register(client, "a@example.com")
    client.post("/logout")
    good = {"email": "a@example.com", "password": PASSWORD}
    bad = {"email": "a@example.com", "password": "gabim"}
    for _ in range(7):
        assert client.post("/login", data=good).status_code == 302
        client.post("/logout")
    assert [client.post("/login", data=bad).status_code for _ in range(5)] == [200] * 5
    response = client.post("/login", data=good)
    assert response.status_code == 429 and "Shumë përpjekje" in response.get_data(as_text=True)


def test_too_long_text_and_broken_pdf_are_refused(tmp_path):
    app = make_app(tmp_path)
    client = app.test_client()
    register(client, "a@example.com")
    client.post("/subjects/new", data={"name": "A"})
    for data in (
        {"title": "t", "content": "a " * 300_000},
        {"title": "t", "pdf_file": (io.BytesIO(b"not a pdf"), "x.pdf")},
    ):
        response = client.post("/subjects/1/materials", data=data, content_type="multipart/form-data")
        assert "Materiali nuk u ruajt" in response.get_data(as_text=True)


def test_another_student_gets_nothing_from_any_route(tmp_path):
    app = make_app(tmp_path)
    owner, other = app.test_client(), app.test_client()
    register(owner, "a@example.com")
    register(other, "b@example.com")
    with app.app_context():
        student = User.query.filter_by(email="a@example.com").one()
        subject = Subject(owner=student, name="Sekret")
        material = Material(subject=subject, title="m", content="tekst " * 40, summary="T\n\nP")
        quiz = Quiz(subject=subject, title="Test: m", questions_json=[{"question": "q", "options": list("abcd"), "correct_index": 0}])
        attempt = QuizAttempt(quiz=quiz, student=student, score=1, total_questions=1, answers_json={})
        db.session.add_all([subject, material, quiz, attempt])
        db.session.commit()

    for method, url in (
        ("get", "/subjects/1"), ("get", "/subjects/1/edit"), ("post", "/subjects/1/edit"),
        ("post", "/subjects/1/delete"), ("post", "/subjects/1/materials"), ("post", "/materials/1/delete"),
        ("post", "/materials/1/summarize"), ("get", "/materials/1/summary"), ("post", "/materials/1/summary/delete"),
        ("post", "/subjects/1/quizzes"), ("get", "/quizzes/1"), ("post", "/quizzes/1/submit"), ("get", "/attempts/1"),
    ):
        response = getattr(other, method)(url, data={"name": "hack", "title": "h", "content": "h"})
        assert response.status_code == 404, url
    for url in ("/subjects/1/restore", "/materials/1/restore"):
        assert other.post(url).headers["Location"].endswith("/dashboard")
    assert "Sekret" not in other.get("/dashboard").get_data(as_text=True)
