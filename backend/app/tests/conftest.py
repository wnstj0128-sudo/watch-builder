import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.seed import seed_data
from app.db.session import get_db
from app.core.config import get_settings
from app.main import app


@pytest.fixture(autouse=True)
def enable_sample_fixtures(monkeypatch):
    """Keep SAMPLE data confined to tests while runtime defaults stay real-only."""
    monkeypatch.setenv("INCLUDE_SAMPLE_DATA", "true")
    monkeypatch.setenv("ADMIN_API_KEY", "fixture-admin-key")
    monkeypatch.setenv("ADMIN_USERNAME", "fixture-admin")
    monkeypatch.setenv("ADMIN_PASSWORD", "fixture-admin-password")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    TestingSession = sessionmaker(bind=engine, expire_on_commit=False)
    Base.metadata.create_all(engine)
    with TestingSession() as session:
        seed_data(session)
        yield session
    Base.metadata.drop_all(engine)


@pytest.fixture()
def client(db_session):
    def override_db():
        yield db_session
    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
