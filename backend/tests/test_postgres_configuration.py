import pytest

from backend.app import migrate
from backend.app.postgres import PostgresConfigurationError, load_managed_postgres


PROFILE = "ks-rag-test-app-" + "0" * 32 + ".env"
NAMESPACE = "s012_" + "0" * 32


@pytest.fixture
def managed_environment(tmp_path, monkeypatch):
    monkeypatch.setenv("RAG_POSTGRES_HOST", "172.20.0.2")
    monkeypatch.setenv("RAG_DEV_MODE", "1")
    monkeypatch.setenv("RAG_TEST_MODE", "1")
    monkeypatch.setenv("RAG_TEST_POSTGRES_PROFILE", PROFILE)
    monkeypatch.setenv("DATABASE_URL", "ignored")
    path = tmp_path / PROFILE
    path.write_text(
        f"POSTGRES_USER={NAMESPACE}\nPOSTGRES_DB={NAMESPACE}\nPOSTGRES_PASSWORD=synthetic-secret_123\n",
        encoding="utf-8",
    )
    path.chmod(0o600)
    return path


def test_loads_only_selected_managed_namespace_and_redacts_repr(managed_environment, monkeypatch):
    settings = load_managed_postgres(managed_environment.parent)
    assert settings.host == "172.20.0.2"
    assert settings.database == settings.username == NAMESPACE
    assert "synthetic-secret" not in repr(settings)
    monkeypatch.setenv("RAG_TEST_MODE", "0")
    with pytest.raises(PostgresConfigurationError, match="invalid"):
        load_managed_postgres(managed_environment.parent)


def test_existing_managed_file_can_use_compose_defaults(managed_environment, monkeypatch):
    monkeypatch.setenv("RAG_TEST_MODE", "0")
    path = managed_environment.parent / "ks-rag-dev-db.env"
    path.write_text("POSTGRES_PASSWORD=synthetic-secret_123\n", encoding="utf-8")
    path.chmod(0o600)
    settings = load_managed_postgres(managed_environment.parent)
    assert settings.database == settings.username == "rag"


@pytest.mark.parametrize("defect", ["mode", "symlink", "namespace", "duplicate", "shell", "host", "profile"])
def test_managed_configuration_fails_closed(managed_environment, monkeypatch, defect):
    path = managed_environment
    content = path.read_text(encoding="utf-8")
    if defect == "mode":
        path.chmod(0o644)
    elif defect == "symlink":
        target = path.rename(path.with_suffix(".other"))
        path.symlink_to(target)
    elif defect == "namespace":
        path.write_text(content.replace(f"POSTGRES_DB={NAMESPACE}", "POSTGRES_DB=rag"), encoding="utf-8")
    elif defect == "duplicate":
        path.write_text(content + "POSTGRES_PASSWORD=another\n", encoding="utf-8")
    elif defect == "shell":
        path.write_text(content.replace("synthetic-secret_123", "$(synthetic-secret)"), encoding="utf-8")
    elif defect == "host":
        monkeypatch.setenv("RAG_POSTGRES_HOST", "postgresql://synthetic-secret@172.20.0.2")
    else:
        monkeypatch.setenv("RAG_TEST_POSTGRES_PROFILE", "ks-rag-dev-db.env")
    with pytest.raises(PostgresConfigurationError, match="invalid") as exc:
        load_managed_postgres(path.parent)
    assert "synthetic-secret" not in str(exc.value)


def test_migration_cli_does_not_display_driver_messages(monkeypatch, capsys):
    async def failing_upgrade(*args):
        raise RuntimeError("synthetic-secret in diagnostic")

    monkeypatch.setattr(migrate, "load_managed_postgres", lambda: None)
    monkeypatch.setattr(migrate, "upgrade", failing_upgrade)
    assert migrate.main() == 1
    assert capsys.readouterr().err == "PostgreSQL upgrade failed (RuntimeError).\n"
