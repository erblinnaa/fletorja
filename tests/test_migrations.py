from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from flask_migrate import downgrade, stamp, upgrade
from sqlalchemy import inspect, text

from app import create_app
from app.extensions import db


def make_app(tmp_path):
    return create_app({
        "TESTING": True, "SECRET_KEY": "test-secret", "UPLOAD_FOLDER": str(tmp_path),
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{(tmp_path / 'm.db').as_posix()}",
    })


def test_migrations_build_the_same_schema_as_the_models(tmp_path):
    with make_app(tmp_path).app_context():
        upgrade()
        with db.engine.connect() as connection:
            context = MigrationContext.configure(connection, opts={"compare_type": True})
            differences = compare_metadata(context, db.metadata)
        assert differences == []
        downgrade(revision="base")
        assert inspect(db.engine).get_table_names() == ["alembic_version"]
        db.engine.dispose()


def test_existing_database_is_stamped_upgraded_and_old_quizzes_are_linked(tmp_path):
    with make_app(tmp_path).app_context():
        upgrade(revision="0001")
        with db.engine.begin() as connection:
            connection.execute(text("DROP TABLE alembic_version"))
            for statement in (
                "INSERT INTO users VALUES (1,'A','a@x.com','h','light','2026-01-01')",
                "INSERT INTO subjects VALUES (1,1,'S','','#000000','2026-01-01',NULL)",
                "INSERT INTO materials VALUES (1,1,'Një','t',NULL,NULL,NULL,'2026-01-01',NULL)",
                "INSERT INTO materials VALUES (2,1,'Dy','t',NULL,NULL,NULL,'2026-01-01',NULL)",
                "INSERT INTO materials VALUES (3,1,'Dy','t',NULL,NULL,NULL,'2026-01-01',NULL)",
                "INSERT INTO quizzes VALUES (1,1,'Test: Një','[]','2026-01-01')",
                "INSERT INTO quizzes VALUES (2,1,'Test: Dy','[]','2026-01-01')",
            ):
                connection.execute(text(statement))
        stamp(revision="0001")
        upgrade()
        rows = db.session.execute(text("SELECT id, material_id FROM quizzes ORDER BY id")).all()
        # Titulli i dyfishtë nuk hamendësohet.
        assert [tuple(row) for row in rows] == [(1, 1), (2, None)]
        db.session.remove()
        db.engine.dispose()
