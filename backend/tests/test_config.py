"""Connection settings: what hosting dashboards really contain, and safe, clear errors."""

import psycopg
import pytest
from pydantic import ValidationError
from sqlalchemy.engine import make_url

from app import preflight
from app.config import Settings, get_settings

USER = "postgres.abcdefghijklmnopqrst"
HOST = "aws-0-region.pooler.supabase.com"
SECRET = "s3cret-Value"


def url_for(raw: str, **kw):
    return make_url(Settings(_env_file=None, database_url=raw, **{"database_password": "", **kw}).database_url)


@pytest.mark.parametrize("wrap", ["{}", " {}\n", '"{}"', "'{}'", "DATABASE_URL={}", 'DATABASE_URL="{}"'])
@pytest.mark.parametrize("scheme", ["postgres", "postgresql", "postgresql+psycopg"])
def test_pasted_urls_are_cleaned(wrap, scheme):
    url = url_for(wrap.format(f"{scheme}://{USER}:{SECRET}@{HOST}:5432/postgres"))
    assert (url.drivername, url.username, url.password, url.host, url.port, url.database) == (
        "postgresql+psycopg", USER, SECRET, HOST, 5432, "postgres")


@pytest.mark.parametrize(("written", "real"), [
    ("p@ss@1", "p@ss@1"), ("p%40ss", "p@ss"), ("p#s/s:x?y", "p#s/s:x?y"), ("a+b", "a+b"), ("100%", "100%")])
def test_special_characters_in_the_url_password(written, real):
    url = url_for(f"postgresql://{USER}:{written}@{HOST}:5432/postgres")
    assert (url.password, url.host) == (real, HOST)


def test_separate_password_is_used_exactly():
    raw = "a%41@:/?#[]+ &"
    url = url_for(f"postgresql://{USER}:[YOUR-PASSWORD]@{HOST}:5432/postgres", database_password=raw)
    assert (url.password, url.host, url.username) == (raw, HOST, USER)


@pytest.mark.parametrize(("raw", "says"), [
    ("", "is empty"),
    ("https://abc.supabase.co", "must start with postgresql://"),
    (f"psql 'postgresql://{USER}:{SECRET}@{HOST}:5432/postgres'", "must start with postgresql://"),
    (f"postgresql://{USER}:{SECRET}@{HOST}:port/postgres", "Expected postgresql://"),
    (f"postgresql://{USER}:{SECRET}@{HOST}:5432", "has no user, host or database"),
    (f"postgresql://{USER}:[YOUR-PASSWORD]@{HOST}:5432/postgres", "placeholder"),
    (f"postgresql://postgres:{SECRET}@{HOST}:5432/postgres", "postgres.PROJECT_REF"),
])
def test_bad_urls_are_explained_without_leaking(raw, says):
    with pytest.raises(ValidationError) as e:
        url_for(raw)
    assert says in str(e.value)
    assert SECRET not in str(e.value)


@pytest.mark.parametrize("where", [{"environment": "production"}, {"render": True}])
def test_hosted_server_refuses_the_local_default(where):
    with pytest.raises(ValidationError, match="points to localhost"):
        Settings(_env_file=None, database_url="postgresql://a:b@localhost/c", **where)


def test_preflight_passes_on_a_working_database(capsys):
    assert preflight.main() == 0
    assert "connection works" in capsys.readouterr().out


def test_preflight_explains_a_bad_setting(monkeypatch, capsys):
    monkeypatch.setenv("DATABASE_URL", f"mysql://u:{SECRET}@h/d")
    get_settings.cache_clear()
    try:
        assert preflight.main() == 1
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()
    out = "".join(capsys.readouterr())
    assert "CONFIGURATION ERROR: DATABASE_URL must start" in out and SECRET not in out


@pytest.mark.parametrize(("error", "says"), [
    ('FATAL: password authentication failed for user "postgres"', "refused the password"),
    ("FATAL: Tenant or user not found", "postgres.PROJECT_REF"),
    ("failed to resolve host 'x'", "host name does not exist"),
    ("connection timeout expired", "database is running"),
])
def test_preflight_explains_server_errors(error, says, settings, monkeypatch, capsys):
    settings.database_url = f"postgresql+psycopg://{USER}:{SECRET}@{HOST}:5432/postgres"

    def refuse(*_, **__):
        raise psycopg.OperationalError(error)

    monkeypatch.setattr(psycopg, "connect", refuse)
    assert preflight.main() == 1
    out = "".join(capsys.readouterr())
    assert says in out and SECRET not in out


def test_direct_supabase_address_is_explained():
    url = make_url("postgresql://postgres:x@db.abc.supabase.co:5432/postgres")
    assert "Session pooler" in preflight.advice("Network is unreachable", url)
