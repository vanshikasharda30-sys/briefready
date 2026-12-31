"""Checks settings and the database before the server starts: python -m app.preflight

Turns long driver tracebacks into one clear message. Never prints a password.
"""

import sys

import psycopg
from pydantic import ValidationError
from sqlalchemy.engine import URL, make_url

from app.config import get_settings


def advice(error: str, url: URL) -> str:
    e = error.lower()
    if "password authentication failed" in e:
        lines = ["The server was reached but refused the password."]
        if url.password and url.password.startswith("[") and url.password.endswith("]"):
            lines.append("The password is wrapped in [ ]. Those brackets belong to the placeholder: remove them.")
        lines.append(
            "Use the database password, not your Supabase login or an API key. "
            "Set it as plain text in DATABASE_PASSWORD to avoid URL encoding problems.")
        return " ".join(lines)
    if "tenant" in e and "not found" in e:
        return "Supabase does not know this user or host. Copy the Session pooler string again: the user is postgres.PROJECT_REF."
    if "circuit breaker" in e or "too many authentication" in e:
        return "Too many failed sign-ins. Correct the password, wait a few minutes, then deploy again."
    if (url.host or "").startswith("db.") and (url.host or "").endswith(".supabase.co"):
        return "This is Supabase's direct address, which is IPv6 only by default. Use the Session pooler string instead."
    if "resolve" in e or "name or service" in e or "getaddrinfo" in e:
        return "The host name does not exist. Copy the connection string again."
    if "does not exist" in e:
        return "Check the user and database name at the end of DATABASE_URL."
    return "Check that the database is running (free Supabase projects pause when idle) and that the host and port are right."


def main() -> int:
    try:
        url = make_url(get_settings().database_url)
    except ValidationError as e:
        for problem in e.errors(include_input=False, include_url=False, include_context=False):
            name = ".".join(str(p) for p in problem["loc"]).upper()
            print(f"CONFIGURATION ERROR: {name + ': ' if name else ''}{problem['msg'].removeprefix('Value error, ')}", file=sys.stderr)
        return 1
    print(f"Database: user={url.username} host={url.host} port={url.port or 5432} name={url.database} password={'set' if url.password else 'NOT SET'}", flush=True)
    try:
        psycopg.connect(
            url.set(drivername="postgresql").render_as_string(hide_password=False), connect_timeout=15).close()
    except psycopg.Error as e:
        detail = " ".join(str(e).split())[:400]
        print(f"DATABASE ERROR: {advice(detail, url)}\nServer said: {detail}", file=sys.stderr)
        return 1
    print("Database connection works.", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
