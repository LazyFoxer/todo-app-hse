from uuid import uuid4

P = "/api/v1"


def account(client):
    data = {
        "username": uuid4().hex,
        "password": "password123",
        "first_name": "Test",
        "last_name": "User",
    }
    assert client.post(P + "/auth/register", json=data).status_code == 201
    tokens = client.post(
        P + "/auth/login", json={k: data[k] for k in ("username", "password")}
    ).json()
    return data, tokens, {"Authorization": "Bearer " + tokens["access_token"]}


def test_auth(client):
    data, tokens, headers = account(client)
    assert client.post(P + "/auth/register", json=data).status_code == 409
    assert (
        client.post(
            P + "/auth/login",
            json={"username": data["username"], "password": "wrongpass"},
        ).status_code
        == 401
    )
    assert client.get(P + "/tasks").status_code == 401
    new = client.post(
        P + "/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
    )
    assert new.status_code == 200
    assert (
        client.post(
            P + "/auth/refresh",
            json={"refresh_token": tokens["refresh_token"]},
        ).status_code
        == 401
    )
    assert (
        client.post(
            P + "/auth/change-password",
            headers=headers,
            json={
                "old_password": "password123",
                "new_password": "newpassword123",
            },
        ).status_code
        == 204
    )
    assert client.get(P + "/tasks", headers=headers).status_code == 401
    assert (
        client.post(
            P + "/auth/refresh",
            json={"refresh_token": new.json()["refresh_token"]},
        ).status_code
        == 401
    )


def test_task_flow(client):
    _, _, h = account(client)
    _, _, other = account(client)
    c = client.post(P + "/categories", headers=h, json={"name": "Study"})
    assert c.status_code == 201
    cid = c.json()["id"]
    assert client.get(P + "/categories", headers=h).json()[0]["id"] == cid
    assert (
        client.patch(
            P + f"/categories/{cid}", headers=h, json={"name": "Python"}
        ).status_code
        == 200
    )
    assert (
        client.post(
            P + "/categories", headers=h, json={"name": "Python"}
        ).status_code
        == 409
    )
    assert (
        client.post(
            P + "/tasks",
            headers=other,
            json={"title": "Bad", "category_id": cid},
        ).status_code
        == 404
    )
    assert (
        client.post(
            P + "/tasks", headers=h, json={"title": "", "priority": 4}
        ).status_code
        == 422
    )
    r = client.post(
        P + "/tasks",
        headers=h,
        json={"title": "Read", "category_id": cid, "priority": 3},
    )
    assert r.status_code == 201
    tid = r.json()["id"]
    url = P + f"/tasks/{tid}"
    assert client.get(url, headers=other).status_code == 404
    assert client.get(url, headers=h).status_code == 200
    assert (
        client.patch(url, headers=h, json={"title": "Read book"}).status_code
        == 200
    )
    assert (
        client.patch(url, headers=h, json={"title": None}).status_code == 422
    )
    assert (
        client.get(
            P + "/tasks?completed=false&page_size=1"
            "&sort=priority&direction=desc",
            headers=h,
        ).json()["total"]
        == 1
    )
    assert client.get(P + "/tasks?page=0", headers=h).status_code == 422
    assert (
        client.get(P + "/tasks/prediction", headers=h).json()[
            "predicted_minutes"
        ]
        is None
    )
    assert (
        client.patch(
            url + "/status", headers=h, json={"completed": True}
        ).status_code
        == 422
    )
    assert (
        client.patch(
            url + "/status",
            headers=h,
            json={"completed": True, "duration_minutes": 45},
        ).status_code
        == 200
    )
    assert (
        client.get(
            P + f"/tasks/prediction?category_id={cid}", headers=h
        ).json()["predicted_minutes"]
        == 45
    )
    assert (
        client.get(P + "/tasks?completed=true", headers=h).json()["total"] == 1
    )
    assert (
        client.delete(P + f"/categories/{cid}", headers=h).status_code == 204
    )
    assert client.get(url, headers=h).json()["category_id"] is None
    assert client.delete(url, headers=other).status_code == 404
    assert client.delete(url, headers=h).status_code == 204
    assert client.get(url, headers=h).status_code == 404
    assert client.get("/health").status_code == 200


def test_validation(client):
    _, _, h = account(client)
    url = P + "/tasks"
    for bad in [
        {"title": "   "},
        {"title": "a" * 201},
        {"priority": True},
        {"priority": 0},
        {"category_id": 2**63},
        {"user_id": 1},
        {"due_at": "2027-01-01T14:00:00"},
        {"due_at": "0001-01-01T00:00:00+05:00"},
    ]:
        payload = {"title": "Test", **bad}
        assert client.post(url, headers=h, json=payload).status_code == 422
    for query in [
        "page_size=101",
        "page=0",
        "page=99999999999999999999",
        "category_id=-1",
        "sort=unknown",
        "direction=bad",
    ]:
        assert client.get(url + "?" + query, headers=h).status_code == 422
    assert client.get(url + f"/{2**63}", headers=h).status_code == 422
    assert client.get(url, headers=h).json()["total"] == 0
    response = client.post(
        P + "/auth/login", json={"username": "abc", "password": "p4ss!"}
    )
    assert response.status_code == 422
    assert "p4ss!" not in response.text
    bad_token = {"Authorization": "Bearer invalid"}
    assert client.get(url, headers=bad_token).status_code == 401
    wrong = {"old_password": "wrongpass", "new_password": "anotherpass"}
    assert (
        client.post(
            P + "/auth/change-password", headers=h, json=wrong
        ).status_code
        == 401
    )


def test_sort_filter_and_history(client):
    _, _, h = account(client)
    _, _, other = account(client)
    url = P + "/tasks"
    cats = P + "/categories"
    cid = client.post(cats, headers=h, json={"name": "A"}).json()["id"]
    for title, priority, due in [
        ("A", 1, None),
        ("B", 3, "2027-01-01T10:30:00+02:00"),
        ("C", 2, "2027-01-01T08:30:00.001Z"),
    ]:
        data = dict(title=title, priority=priority, due_at=due)
        response = client.post(url, headers=h, json=data)
        assert response.status_code == 201

    def titles(query):
        result = client.get(url + "?" + query, headers=h).json()
        return [item["title"] for item in result["items"]]

    assert titles("sort=due_at") == ["B", "C", "A"]
    assert titles("sort=priority&direction=desc") == ["B", "C", "A"]
    assert titles("page=2&page_size=2") == ["C"]
    assert titles("page=3&page_size=2") == []
    items = client.get(url, headers=h).json()["items"]
    first = url + "/" + str(items[0]["id"])
    assert client.patch(first, headers=h, json={}).status_code == 422
    assert (
        client.patch(first, headers=other, json={"title": "X"}).status_code
        == 404
    )
    assert client.delete(f"{cats}/{cid}", headers=other).status_code == 404
    assert (
        client.patch(first, headers=h, json={"category_id": cid}).status_code
        == 200
    )
    assert titles(f"category_id={cid}&completed=false") == ["A"]
    for item, minutes in zip(items, [10, 30, 50]):
        status = url + "/" + str(item["id"]) + "/status"
        body = {"completed": True, "duration_minutes": minutes}
        assert client.patch(status, headers=h, json=body).json()["completed"]
    prediction = url + "/prediction"
    assert client.get(prediction, headers=h).json()["predicted_minutes"] == 30
    by_category = prediction + f"?category_id={cid}"
    assert client.get(by_category, headers=h).json()["predicted_minutes"] == 10
    assert client.get(prediction, headers=other).json()["sample_size"] == 0
    assert client.get(by_category, headers=other).status_code == 404
    for bad in [
        {"completed": "yes"},
        {"completed": False, "duration_minutes": 1},
        {"completed": True, "duration_minutes": 0},
    ]:
        assert (
            client.patch(first + "/status", headers=h, json=bad).status_code
            == 422
        )
    reopened = client.patch(
        first + "/status", headers=h, json={"completed": False}
    )
    assert reopened.json()["duration_minutes"] is None
    assert client.get(by_category, headers=h).json()["predicted_minutes"] == 40
    assert (
        client.patch(first, headers=h, json={"category_id": None}).status_code
        == 200
    )
    assert titles(f"category_id={cid}") == []
