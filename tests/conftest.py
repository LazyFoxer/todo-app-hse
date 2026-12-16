import os
import tempfile

import pytest
from fastapi.testclient import TestClient

# Set the test database before importing the application.
_temp = tempfile.TemporaryDirectory()
os.environ["DATABASE_URL"] = f"sqlite:///{_temp.name}/test.db"
os.environ.pop("REDIS_URL", None)


@pytest.fixture(scope="session")
def client():
    from app.main import app

    expected, seen = track_routes(app)
    with TestClient(app) as value:
        yield value
    if os.getenv("CHECK_ROUTES") == "1":
        print(f"Routes: {len(seen)} of {len(expected)}")
        assert expected == seen


def track_routes(app):
    """Compare successful requests with the OpenAPI contract."""
    expected = {
        (method.upper(), path)
        for path, methods in app.openapi()["paths"].items()
        for method in methods
    }
    seen = set()

    @app.middleware("http")
    async def record(request, call_next):
        response = await call_next(request)
        if 200 <= response.status_code < 300:
            path = request.url.path
            for key, value in request.path_params.items():
                path = path.replace(f"/{value}", "/{" + key + "}")
            seen.add((request.method, path))
        return response

    return expected, seen
