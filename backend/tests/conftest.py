"""Pytest configuration and fixtures for backend testing."""
import pytest
from typing import Generator
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.base import Base
from app.database.session import get_db
from app.main import app

# Create in-memory SQLite database for fast, isolated test runs
SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)


@event.listens_for(engine, "connect")
def _disable_sqlite_legacy_transaction_control(dbapi_connection, _connection_record):
    """Let SQLAlchemy, rather than sqlite3 legacy mode, control transactions."""
    dbapi_connection.isolation_level = None


@event.listens_for(engine, "begin")
def _begin_sqlite_transaction(connection):
    """Emit BEGIN before nested savepoints so outer test rollback is reliable."""
    connection.exec_driver_sql("BEGIN")


# Each session joins the test's outer connection through its own savepoint.
# Application services may commit or roll back without ending the test transaction.
TestingSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
    join_transaction_mode="create_savepoint",
)


@pytest.fixture(scope="session", autouse=True)
def setup_test_database():
    """Create tables once for the test session."""
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def db_session() -> Generator:
    """Provide a transactional database session for each test."""
    connection = engine.connect()
    transaction = connection.begin()
    session = TestingSessionLocal(bind=connection)
    session.info["test_connection"] = connection

    yield session

    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture
def client(db_session) -> Generator[TestClient, None, None]:
    """Provide a TestClient whose requests each receive an isolated DB Session."""
    def override_get_db():
        request_session = TestingSessionLocal(
            bind=db_session.info["test_connection"]
        )
        try:
            yield request_session
        finally:
            request_session.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
