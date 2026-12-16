"""Live HTTP workflow for Docker Compose."""

import os
from uuid import uuid4

import httpx


def test_live_workflow():
    with httpx.Client(
        base_url=os.getenv("BASE_URL", "http://localhost:8000"), timeout=15
    ) as client:
        p = "/api/v1"
        login = {"username": uuid4().hex, "password": uuid4().hex}
        assert (
            client.post(
                p + "/auth/register",
                json={**login, "first_name": "Demo", "last_name": "User"},
            ).status_code
            == 201
        )
        response = client.post(p + "/auth/login", json=login)
        assert response.status_code == 200
        client.headers["Authorization"] = (
            "Bearer " + response.json()["access_token"]
        )
        category = client.post(p + "/categories", json={"name": "Study"})
        assert category.status_code == 201
        cid = category.json()["id"]
        task = client.post(
            p + "/tasks", json={"title": "Learn FastAPI", "category_id": cid}
        )
        assert task.status_code == 201
        url = p + "/tasks/" + str(task.json()["id"])
        assert (
            client.patch(
                url + "/status",
                json={"completed": True, "duration_minutes": 60},
            ).status_code
            == 200
        )
        assert (
            client.get(p + "/tasks/prediction").json()["predicted_minutes"]
            == 60
        )
        assert client.get(p + "/tasks?completed=true").json()["total"] == 1
        assert client.delete(url).status_code == 204
        assert client.delete(p + "/categories/" + str(cid)).status_code == 204


def test_live_redis():
    """Run inside Compose to reach the private Redis network."""
    import json

    import pytest
    from redis import Redis

    if not os.getenv("REDIS_URL"):
        pytest.skip("Requires REDIS_URL")
    with (
        Redis.from_url(os.environ["REDIS_URL"]) as redis,
        redis.pubsub() as sub,
    ):
        assert redis.ping()
        sub.subscribe("task.status")
        assert sub.get_message(timeout=3)["type"] == "subscribe"
        with httpx.Client(
            base_url=os.getenv("BASE_URL", "http://localhost:8000")
            + "/api/v1/",
            timeout=15,
        ) as client:
            credentials = dict(username=uuid4().hex, password=uuid4().hex)
            client.post(
                "auth/register",
                json=dict(**credentials, first_name="Redis", last_name="Test"),
            ).raise_for_status()
            login = client.post(
                "auth/login", json=credentials
            ).raise_for_status()
            client.headers["Authorization"] = (
                "Bearer " + login.json()["access_token"]
            )
            task = client.post(
                "tasks", json={"title": "Event"}
            ).raise_for_status()
            tid = task.json()["id"]
            url = f"tasks/{tid}"
            client.patch(
                url + "/status",
                json={"completed": True, "duration_minutes": 5},
            ).raise_for_status()
            expected = {"task_id": tid, "completed": True}
            assert json.loads(sub.get_message(timeout=3)["data"]) == expected
            key = f"task:event:{tid}"
            assert json.loads(redis.get(key)) == expected
            assert 0 < redis.ttl(key) <= 60
            assert client.delete(url).status_code == 204
