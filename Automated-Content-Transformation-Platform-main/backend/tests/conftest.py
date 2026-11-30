import os
import tempfile
import pytest

import app.db.models  # noqa: F401 - Ensure all ORM models are registered on Base.metadata
import app.db.session as db_session
from app.core.config import get_settings


@pytest.fixture(scope="session", autouse=True)
def isolated_test_database():
    """
    Initialize an isolated temporary SQLite database for the test session
    so tests never depend on or mutate a pre-existing developer database.
    """
    fd, db_path = tempfile.mkstemp(prefix="actp_test_", suffix=".db")
    os.close(fd)
    test_db_url = f"sqlite:///{db_path}"

    settings = get_settings()
    orig_db_url = settings.DATABASE_URL
    orig_fallback_url = settings.SQLITE_FALLBACK_URL

    settings.DATABASE_URL = test_db_url
    settings.SQLITE_FALLBACK_URL = test_db_url

    # Reset cached engine/session factory so tests bind to the isolated test DB
    db_session._engine = None
    db_session._SessionFactory = None
    db_session._active_engine_name = "unknown"

    db_session.init_db()
    try:
        yield
    finally:
        if db_session._engine is not None:
            db_session._engine.dispose()
        db_session._engine = None
        db_session._SessionFactory = None
        settings.DATABASE_URL = orig_db_url
        settings.SQLITE_FALLBACK_URL = orig_fallback_url
        if os.path.exists(db_path):
            os.remove(db_path)
