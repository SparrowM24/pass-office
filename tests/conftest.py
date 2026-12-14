import pytest
from fastapi.testclient import TestClient

from app.main import app
from scripts.create_schema import create_schema


@pytest.fixture(scope="session", autouse=True)
def schema():
    create_schema()


@pytest.fixture()
def client():
    return TestClient(app)
