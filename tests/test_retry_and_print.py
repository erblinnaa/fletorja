import pytest

from app import create_app
from app.extensions import db
from app.models import Material, Quiz, QuizAttempt, Subject


@pytest.fixture()
def app():
    application = create_app({"TESTING": True, "WTF_CSRF_ENABLED": False, "SECRET_KEY": "test-secret",
                              "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"})
    with application.app_context():
        db.create_all()
    return application


def question(text):
    return {"question": text, "options": ["po", "jo", "ndoshta", "kurrë"], "correct_index": 0}


def register(client, email="s@example.com"):
    client.post("/register", data={"full_name": "Student Test", "email": email, "password": "strong-pass-123"})


def test_only_wrong_questions_are_repeated_and_nothing_is_saved(app):
    client = app.test_client()
    register(client)
    client.post("/subjects/new", data={"name": "A"})
    with app.app_context():
        db.session.add(Quiz(subject=db.session.get(Subject, 1), title="T", questions_json=[question("E para?"), question("E dyta?")]))
        db.session.commit()
    result = client.post("/quizzes/1/submit", data={"answer_0": "0", "answer_1": "1"}).headers["Location"]
    assert "Përsërit vetëm gabimet" in client.get(result).get_data(as_text=True)

    form = client.get("/attempts/1/retry").get_data(as_text=True)
    assert "E dyta?" in form and "E para?" not in form and 'name="answer_1"' in form
    done = client.post("/attempts/1/retry", data={"answer_1": "0"}).get_data(as_text=True)
    assert "1 nga 1" in done and "E para?" not in done
    with app.app_context():
        assert QuizAttempt.query.count() == 1 and db.session.get(QuizAttempt, 1).score == 1

    other = app.test_client()
    register(other, "t@example.com")
    assert other.get("/attempts/1/retry").status_code == 404
    assert other.post("/attempts/1/retry", data={"answer_1": "0"}).status_code == 404

    client.post("/quizzes/1/submit", data={"answer_0": "0", "answer_1": "0"})
    assert client.get("/attempts/2/retry").status_code == 302


def test_summary_page_can_be_saved_as_pdf(app):
    client = app.test_client()
    register(client)
    client.post("/subjects/new", data={"name": "A"})
    with app.app_context():
        db.session.add(Material(subject_id=1, title="M", content="tekst", summary="Titulli\n\nPërfundim:\nFund."))
        db.session.commit()
    assert "data-print" in client.get("/materials/1/summary").get_data(as_text=True)
    assert "@media print" in client.get("/static/css/style.css").get_data(as_text=True)
