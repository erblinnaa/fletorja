"""Mbrojtjet e përbashkëta: çelësi, debugger-i, cookie-t dhe header-at."""

import secrets
from urllib.parse import urlsplit

from flask import g, request
from flask.sessions import SecureCookieSessionInterface


LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
MINIMUM_SECRET_LENGTH = 32
_PLACEHOLDERS = ("vendos", "change", "dev-only")


def check_secret_key(key) -> None:
    """Pa çelës të fortë kushdo mund të falsifikojë cookie-n e hyrjes."""
    text = str(key or "")
    if len(text) < MINIMUM_SECRET_LENGTH or any(word in text.lower() for word in _PLACEHOLDERS):
        raise RuntimeError(
            "SECRET_KEY mungon ose është i dobët. Vendos në .env një vlerë të rastësishme, p.sh. "
            'nga: python -c "import secrets; print(secrets.token_hex(32))"'
        )


def check_debug_host(debug, argv, environ) -> None:
    """Debugger-i i Werkzeug lejon ekzekutim kodi, prandaj vetëm në këtë kompjuter."""
    if not debug and "--debugger" not in argv:
        return
    host = environ.get("FLASK_RUN_HOST")
    for position, argument in enumerate(argv):
        if argument in ("--host", "-h") and position + 1 < len(argv):
            host = argv[position + 1]
        elif argument.startswith("--host="):
            host = argument.split("=", 1)[1]
    if host and host not in LOCAL_HOSTS:
        raise RuntimeError("Debug-u nuk lejohet kur aplikacioni hapet për kompjuterë të tjerë.")


class LocalAwareSessions(SecureCookieSessionInterface):
    """`Secure` kudo, përveç kur aplikacioni hapet në këtë kompjuter."""

    def get_cookie_secure(self, app):
        configured = app.config.get("SESSION_COOKIE_SECURE")
        if configured is not None:
            return configured
        return urlsplit(f"//{request.host}").hostname not in LOCAL_HOSTS


def csp_nonce() -> str:
    if "csp_nonce" not in g:
        g.csp_nonce = secrets.token_urlsafe(16)
    return g.csp_nonce


def add_security_headers(response):
    nonce = f" 'nonce-{g.csp_nonce}'" if "csp_nonce" in g else ""
    response.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; "
        f"script-src 'self'{nonce}; "
        # Ngjyrat e lëndëve dhe shiritat përdorin atributin style.
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com; "
        "img-src 'self' data:; object-src 'none'; base-uri 'self'; "
        "form-action 'self'; frame-ancestors 'none'",
    )
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return response


def init_security(app) -> None:
    app.session_interface = LocalAwareSessions()
    app.jinja_env.globals["csp_nonce"] = csp_nonce
    app.after_request(add_security_headers)
