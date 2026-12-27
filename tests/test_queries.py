"""Numri i query-ve nuk duhet të rritet me numrin e lëndëve dhe testeve."""

import pytest
from sqlalchemy import event

from app import create_app
from app.extensions import db
from app.models import Material, Quiz, QuizAttempt, Subject, User


@pytest.fixture()
def app(tmp_path):
    application = create_app({"TESTING": True, "WTF_CSRF_ENABLED": False, "SECRET_KEY": "test-secret", "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"})
    with application.app_context():
        db.create_all()
    return application


def add_subjects(app, count):
    with app.app_context():
        student = User.query.one()
        for number in range(count):
            subject = Subject(owner=student, name=f"Lënda {number}")
            for index in range(2):
                material = Material(subject=subject, title=f"m{index}", content="tekst")
                quiz = Quiz(subject=subject, material=material, title=f"Test: m{index}", questions_json=[])
                QuizAttempt(quiz=quiz, student=student, score=1, total_questions=2, answers_json={})
            db.session.add(subject)
        db.session.commit()


def queries(app, client, url):
    with app.app_context():
        engine = db.engine
    seen = []
    listener = lambda *args: seen.append(args[2])
    event.listen(engine, "before_cursor_execute", listener)
    try:
        assert client.get(url).status_code == 200
    finally:
        event.remove(engine, "before_cursor_execute", listener)
    return len(seen)


@pytest.mark.parametrize("url", ["/dashboard", "/subjects", "/history", "/subjects/1"])
def test_query_count_does_not_grow_with_the_data(app, url):
    client = app.test_client()
    client.post("/register", data={"full_name": "Student Test", "email": "s@example.com", "password": "strong-pass-123"})
    add_subjects(app, 1)
    small = queries(app, client, url)
    add_subjects(app, 5)
    assert queries(app, client, url) == small <= 14
