import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient

# We use testcontainers to spin up a real Postgres with pgvector for testing
from testcontainers.postgres import PostgresContainer

from database_models import Base
from app.main import app
from db import get_db

@pytest.fixture(scope="session")
def postgres_container():
    # Use the pgvector image to support the Vector column
    with PostgresContainer("pgvector/pgvector:pg16") as postgres:
        yield postgres

@pytest.fixture(scope="session")
def db_engine(postgres_container):
    engine = create_engine(postgres_container.get_connection_url())
    # Enable vector extension
    with engine.connect() as conn:
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector;")
        conn.commit()
    # Create tables
    Base.metadata.create_all(engine)
    yield engine

@pytest.fixture(scope="function")
def db_session(db_engine):
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=db_engine)
    session = SessionLocal()
    yield session
    session.close()
    # Clean up tables after each test
    Base.metadata.drop_all(db_engine)
    Base.metadata.create_all(db_engine)

@pytest.fixture(scope="function")
def client(db_session):
    def override_get_db():
        try:
            yield db_session
        finally:
            pass
    
    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    del app.dependency_overrides[get_db]
