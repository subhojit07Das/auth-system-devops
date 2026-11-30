import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import models #noqa: F401
from app.db.base import Base
from app.db.session import get_db
from app.main import app as fastapi_app

@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine, autoflush=False, autocommit=False)()

    try:
        yield session
    finally:
        session.close()
        engine.dispose()

@pytest.fixture()
def sent_emails(monkeypatch):
    call = []

    def fake_send(to_email, full_name, user_id):
        call.append({"to": to_email, "name": full_name, "user_id": user_id})

    monkeypatch.setattr("app.api.auth.send_verification_email", fake_send)
    monkeypatch.setattr("app.web.pages.send_verification_email", fake_send)

    return call

@pytest.fixture()
def sent_resets(monkeypatch):
    calls = []

    def fake_send(to_email, full_name, token):
        calls.append({"to": to_email, "name": full_name, "token": token})

    monkeypatch.setattr("app.web.pages.send_reset_email", fake_send)
    return calls


@pytest.fixture()
def client(db_session, sent_emails, sent_resets):
    def override_get_db():
        yield db_session

    fastapi_app.dependency_overrides[get_db] = override_get_db
    yield TestClient(fastapi_app)
    fastapi_app.dependency_overrides.clear()