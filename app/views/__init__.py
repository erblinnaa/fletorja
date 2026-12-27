"""Route-t e aplikacionit, të ndara sipas pjesëve."""

from . import auth, dashboard, materials, quizzes, shared, subjects


def register_blueprints(app):
    for module in (shared, auth, dashboard, subjects, materials, quizzes):
        app.register_blueprint(module.bp)
