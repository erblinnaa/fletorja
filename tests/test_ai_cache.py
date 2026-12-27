import pytest

from app import create_app
from app.extensions import db
from app.models import Material, Quiz


@pytest.fixture()
def app():
    application = create_app({"TESTING": True, "WTF_CSRF_ENABLED": False, "SECRET_KEY": "test-secret",
                              "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"})
    with application.app_context():
        db.create_all()
    return application


@pytest.fixture()
def calls(monkeypatch):
    made = []

    def summarize(content, offline=False):
        made.append("summary")
        return f"Titulli {len(made)}\n\nPërfundim:\nFund."

    def quiz(content, count, offline=False):
        made.append("quiz")
        return [{"question": f"Pyetja {len(made)}", "options": list("abcd"), "correct_index": 0}]

    monkeypatch.setattr("app.views.materials.summarize_material", summarize)
    monkeypatch.setattr("app.views.quizzes.generate_quiz", quiz)
    return made


TEXT = "Ky është një material studimi mjaftueshëm i gjatë për përmbledhje dhe test. " * 3


def student(app, email):
    client = app.test_client()
    client.post("/register", data={"full_name": "Student Test", "email": email, "password": "strong-pass-123"})
    client.post("/subjects/new", data={"name": "A"})
    return client


def add(client, subject_id, title, text=TEXT):
    return client.post(f"/subjects/{subject_id}/materials", data={"title": title, "content": text},
                       follow_redirects=True).get_data(as_text=True)


def summary_of(app, material_id):
    with app.app_context():
        return db.session.get(Material, material_id).summary


def test_same_text_is_summarised_once_per_student_and_flagged_as_duplicate(app, calls):
    first = student(app, "a@example.com")
    assert "Kujdes" not in add(first, 1, "Një")
    assert "materialin “Një”" in add(first, 1, "Dy", TEXT.replace(". ", ".\n"))
    first.post("/materials/1/summarize")
    first.post("/materials/2/summarize")
    assert calls == ["summary"] and summary_of(app, 2) == summary_of(app, 1)

    other = student(app, "b@example.com")
    assert "Kujdes" not in add(other, 2, "Tre")
    other.post("/materials/3/summarize")
    assert calls == ["summary"] * 2

    # Fshirja e përmbledhjes kërkon një të re.
    first.post("/materials/1/summary/delete")
    first.post("/materials/1/summarize")
    assert calls == ["summary"] * 3


def test_cached_quiz_is_reused_only_when_the_student_no_longer_has_it(app, calls):
    client = student(app, "a@example.com")
    add(client, 1, "Një")
    client.post("/subjects/1/quizzes", data={"material_id": 1})
    client.post("/subjects/1/quizzes", data={"material_id": 1})
    assert calls == ["quiz", "quiz"]
    with app.app_context():
        Quiz.query.delete()
        db.session.commit()
    client.post("/subjects/1/quizzes", data={"material_id": 1})
    assert calls == ["quiz", "quiz"]
    with app.app_context():
        assert Quiz.query.one().questions_json[0]["question"] == "Pyetja 2"
