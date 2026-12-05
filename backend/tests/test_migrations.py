from alembic import command

from tests.conftest import alembic_config


def test_models_match_migrations(test_settings):
    # Fails if someone changes models.py without writing a migration.
    command.check(alembic_config(test_settings.database_url))


def test_migrations_can_be_undone_and_redone(test_settings, app):
    app.state.engine.dispose()
    config = alembic_config(test_settings.database_url)
    command.downgrade(config, "base")
    command.upgrade(config, "head")
