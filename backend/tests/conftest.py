import os
from collections.abc import Generator

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker


def get_test_database_url() -> str:
    return os.environ.get(
        "DATABASE_URL",
        "postgresql+psycopg://protocol_zero:protocol_zero_dev_password@db:5432/protocol_zero",
    )


@pytest.fixture(scope="session")
def db_engine():
    engine = create_engine(get_test_database_url(), pool_pre_ping=True, future=True)
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    yield engine
    engine.dispose()


@pytest.fixture()
def db_session(db_engine) -> Generator[Session, None, None]:
    TestingSessionLocal = sessionmaker(
        bind=db_engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()
