import logging
import os
import sys
from pathlib import Path

import click
from dotenv import load_dotenv
from flask import Flask

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

from .config import Config
from .extensions import csrf, db, limiter, login_manager, migrate
from .security import check_debug_host, check_secret_key, init_security


def configure_ai_log():
    """Mesazhet e AI shfaqen në terminal me orë, që të gjendet shkaku i vonesave."""
    logger = logging.getLogger("app.ai")
    if logger.handlers:
        return
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


def create_app(test_config=None):
    configure_ai_log()
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)
    if app.config.get("TESTING"):
        # Testet bëjnë shumë hyrje; kufizimi ka testet e veta.
        app.config.setdefault("RATELIMIT_ENABLED", False)
    else:
        check_secret_key(app.config.get("SECRET_KEY"))
    check_debug_host(app.debug, sys.argv, os.environ)

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)

    db.init_app(app)
    migrate.init_app(app, db, directory=str(Path(__file__).resolve().parent.parent / "migrations"))
    login_manager.init_app(app)
    csrf.init_app(app)
    limiter.init_app(app)
    init_security(app)

    from . import models, soft_delete  # noqa: F401
    from .error_pages import register_error_pages
    from .views import register_blueprints

    register_blueprints(app)
    register_error_pages(app)

    register_commands(app)
    return app


def register_commands(app):
    @app.cli.command("reset-password")
    @click.argument("email")
    @click.password_option("--password", prompt="Fjalëkalimi i ri", confirmation_prompt="Përsërite")
    def reset_password_command(email, password):
        """Vendos fjalëkalim të ri për një llogari (kur studenti e harron)."""
        from .models import User

        user = User.query.filter_by(email=email.strip().lower()).first()
        if not user:
            raise click.ClickException("Nuk ka llogari me këtë email.")
        if len(password) < 8:
            raise click.ClickException("Fjalëkalimi duhet të ketë të paktën 8 karaktere.")
        user.set_password(password)
        db.session.commit()
        click.echo("Fjalëkalimi u ndryshua.")

    @app.cli.command("ai-check")
    def ai_check_command():
        """Kontrollon shërbimet AI të konfiguruara (një ose zinxhir)."""
        from .ai.factory import create_provider, provider_names
        from .ai.errors import (
            AIProviderConfigurationError,
            AIProviderError,
        )

        print(f"Rendi i shërbimeve AI: {' -> '.join(provider_names())}")

        try:
            provider = create_provider()
            status = provider.healthcheck()
        except AIProviderConfigurationError as exc:
            raise click.ClickException(f"Gabim konfigurimi: {exc}") from exc
        except AIProviderError as exc:
            raise click.ClickException(f"Gabim gjatë kontrollit të API-së: {exc}") from exc

        for item in status.get("providers", [status]):
            state = "po" if item.get("available") else "jo"
            line = f"- {item.get('provider')} ({item.get('model')}): punon = {state}"
            if item.get("error"):
                line += f"  [{item['error']}]"
            print(line)
