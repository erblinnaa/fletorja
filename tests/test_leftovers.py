import pytest

from app import create_app
from app.extensions import db
from app.models import Material, User


@pytest.fixture()
def app():
    application = create_app({"TESTING": True, "WTF_CSRF_ENABLED": False, "SECRET_KEY": "test-secret",
                              "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:", "AI_MAX_INPUT_CHARS": 200})
    with application.app_context():
        db.create_all()
    return application


def register(client):
    client.post("/register", data={"full_name": "Student Test", "email": "s@example.com", "password": "strong-pass-123"})


def test_password_can_be_reset_from_the_command_line(app):
    client = app.test_client()
    register(client)
    runner = app.test_cli_runner()
    result = runner.invoke(args=["reset-password", "S@example.com"], input="fjalekalim-i-ri\nfjalekalim-i-ri\n")
    assert result.exit_code == 0 and "fjalekalim-i-ri" not in result.output
    with app.app_context():
        assert User.query.one().check_password("fjalekalim-i-ri")
    assert runner.invoke(args=["reset-password", "x@example.com", "--password", "12345678"]).exit_code != 0
    assert "Harrove" not in app.test_client().get("/login").get_data(as_text=True)


def test_student_is_told_when_only_part_of_the_material_is_used(app, monkeypatch):
    client = app.test_client()
    register(client)
    client.post("/subjects/new", data={"name": "A"})
    client.post("/subjects/1/materials", data={"title": "Gjatë", "content": "fjalë " * 100})
    monkeypatch.setattr("app.views.materials.summarize_material", lambda content, offline=False: "Titulli\n\nPërfundim:\nFund.")
    html = client.post("/materials/1/summarize", follow_redirects=True).get_data(as_text=True)
    assert "vetëm 200 shkronjat e para" in html
    with app.app_context():
        assert db.session.get(Material, 1).summary
