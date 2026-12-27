from app import create_app
from app.ai_service import _service
from app.extensions import db
from app.models import User

CONFIG = {"TESTING": True, "WTF_CSRF_ENABLED": False, "SECRET_KEY": "test-secret",
          "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:", "AI_PROVIDER": "groq,gemini",
          "GROQ_API_KEY": "g", "GEMINI_API_KEY": "m",
          "AI_TOTAL_TIMEOUT_SECONDS": 90, "OLLAMA_TIMEOUT_SECONDS": 600}


def test_offline_choice_uses_only_the_local_model_with_its_own_time_limit():
    app = create_app(CONFIG)
    with app.app_context():
        offline, online = _service(offline=True).provider, _service().provider
    assert [item.name for item in offline.providers] == ["ollama"] and offline.deadline.seconds == 600
    assert [item.name for item in online.providers] == ["groq", "gemini"] and online.deadline.seconds == 90


def test_choice_is_saved_in_settings_with_a_warning():
    app = create_app(CONFIG)
    with app.app_context():
        db.create_all()
    client = app.test_client()
    client.post("/register", data={"full_name": "Student Test", "email": "s@example.com", "password": "strong-pass-123"})
    assert "shumë e ngadaltë" in client.get("/settings").get_data(as_text=True)
    for data, expected in (({"section": "ai", "offline_ai": "1"}, True), ({"section": "ai"}, False)):
        client.post("/settings", data=data)
        with app.app_context():
            assert User.query.one().offline_ai is expected
