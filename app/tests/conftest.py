import os
import sys
import time
import types

# Pin the test process to UTC for production parity. Railway containers run
# TZ=UTC; asyncpg encodes NAIVE datetime params via the process-local
# timezone, so on a developer machine in Europe/Sofia every naive-bound
# window shifted by 3h and date-boundary tests failed only between local
# midnight and 03:00. Must happen before any engine/datetime use.
os.environ["TZ"] = "UTC"
time.tzset()

# Set DATABASE_URL for test environment BEFORE any imports
# This prevents "Could not parse SQLAlchemy URL from string ''" errors
os.environ.setdefault(
    "DATABASE_URL", "postgresql://test:test@localhost:5432/test_mita?sslmode=disable"
)
os.environ.setdefault("SECRET_KEY", "test_secret_key_for_testing_only")
os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("TESTING", "true")
os.environ.setdefault("FIREBASE_JSON", "{}")

# SMTP Configuration for tests (prevent validation errors)
os.environ.setdefault("SMTP_HOST", "smtp.gmail.com")
os.environ.setdefault("SMTP_PORT", "587")
os.environ.setdefault("SMTP_USERNAME", "test@example.com")
os.environ.setdefault("SMTP_PASSWORD", "test_password")

# JWT Configuration
os.environ.setdefault("JWT_SECRET", "test_jwt_secret_key_min_32_chars_long_for_testing")

# Redis Configuration (optional for tests)
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/1")

# External APIs (optional for tests)
os.environ.setdefault("OPENAI_API_KEY", "sk-test-key")
os.environ.setdefault(
    "GOOGLE_APPLICATION_CREDENTIALS", "/tmp/test-credentials.json"
)  # nosec B108 - fake path for test env

dummy = types.ModuleType("firebase_admin")
dummy._apps = []
dummy.credentials = types.SimpleNamespace(
    ApplicationDefault=lambda: None,
    Certificate=lambda *a, **k: None,
)
dummy.initialize_app = lambda cred=None: None

dummy.firestore = types.SimpleNamespace(
    client=lambda: types.SimpleNamespace(collection=lambda *a, **k: None)
)
dummy.messaging = types.SimpleNamespace(
    Message=lambda **kw: types.SimpleNamespace(**kw),
    Notification=lambda **kw: types.SimpleNamespace(**kw),
    send=lambda msg: "ok",
)

sys.modules.setdefault("firebase_admin", dummy)
sys.modules.setdefault("firebase_admin.credentials", dummy.credentials)
sys.modules.setdefault("firebase_admin.firestore", dummy.firestore)


# ---------------------------------------------------------------------------
# Async engine lifecycle between tests
#
# pytest-asyncio gives every test its own event loop, and each TestClient
# instance runs requests on its own portal loop. asyncpg connections are
# bound to the loop that created them, so a pool initialized in one test
# breaks DB access in the next ("attached to a different loop"). Dropping
# the engine reference after each test forces a fresh pool per loop.
# ---------------------------------------------------------------------------
import pytest  # noqa: E402

from scripts.dev.project_tests_only import reminder  # noqa: E402

pytest_report_header = reminder


@pytest.fixture(autouse=True)
def _reset_async_engine_between_tests():
    yield
    from app.core import async_session

    engine = async_session.async_engine
    async_session.async_engine = None
    async_session.AsyncSessionLocal = None
    if engine is not None:
        try:
            # Drop pool references without touching loop-bound connections;
            # asyncpg closes the underlying sockets on garbage collection.
            engine.sync_engine.dispose(close=False)
        except Exception:
            pass

    # dispose(close=False) can leave asyncpg sockets alive as
    # "idle in transaction" until GC runs (the loop that owns them is already
    # closed, so we cannot await their close here). Left unchecked they
    # accumulate over a long suite and eventually exhaust the connection pool,
    # making a late test's registration/DB write fail with a 500. Periodically
    # sweep them at the database level to keep the run stable.
    global _ENGINE_RESET_COUNTER
    _ENGINE_RESET_COUNTER += 1
    if _ENGINE_RESET_COUNTER % 40 == 0:
        _sweep_idle_connections()


_ENGINE_RESET_COUNTER = 0


@pytest.fixture(autouse=True)
def _release_redis_client_between_tests():
    """Stop a Redis client from outliving the event loop that created it.

    app.core.security caches one client in a module global. pytest-asyncio
    closes each test's loop, but the global keeps the client (and its open
    connections) alive into the next test. Whenever the garbage collector then
    finalises it, redis's AbstractConnection.__del__ calls writer.close() ->
    loop.call_soon() on the dead loop and raises "RuntimeError: Event loop is
    closed" at an arbitrary, unrelated point in the run. That is the
    intermittent teardown failure this fixture removes.
    """
    yield

    from app.core import security

    client = security.redis_client
    loop = security._redis_client_loop
    owned = security._redis_client_owned
    security.redis_client = None
    security._redis_client_loop = None
    security._redis_client_owned = False

    if client is None or not owned:
        return
    if loop is not None and not loop.is_closed():
        # Preferred path: a real aclose() on the loop that owns the sockets.
        try:
            loop.run_until_complete(client.aclose())
            return
        except Exception:
            pass
    # The loop is already gone, which is the normal case here because
    # pytest-asyncio closes it before fixture teardown runs.
    security.force_release_redis_client(client)


def _sweep_idle_connections():
    """Terminate leaked 'idle in transaction' backends on the test database."""
    import re as _re

    url = os.environ.get("DATABASE_URL", "")
    if "postgres" not in url:
        return
    try:
        import psycopg2  # noqa: E402
    except Exception:
        return
    # Normalize SQLAlchemy/async URL to a psycopg2-compatible DSN.
    dsn = _re.sub(r"\+\w+", "", url).replace("sslmode=disable", "").rstrip("?&")
    try:
        conn = psycopg2.connect(dsn)
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute(
                "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                "WHERE datname = current_database() "
                "AND state = 'idle in transaction' "
                "AND pid <> pg_backend_pid()"
            )
        conn.close()
    except Exception:
        pass
