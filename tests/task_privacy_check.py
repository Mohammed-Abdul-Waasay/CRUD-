"""Run inside the disposable Compose stack, before and after a restart."""

import sys
from types import SimpleNamespace

from fastapi.testclient import TestClient

from auth import auth_client
from crud import app

USERS = {
    "alice": "3dd6232b-71e2-4408-aeae-fe28dde37c21",
    "bob": "c31ecb56-c561-4642-b2f8-b87151293b0d",
}


def get_user(token):
    owner_id = USERS.get(token)
    return SimpleNamespace(user=SimpleNamespace(id=owner_id) if owner_id else None)


# Only replace the remote provider. The real bearer guard, routes, and SQL still run.
provider = SimpleNamespace(auth=SimpleNamespace(get_user=get_user))
app.dependency_overrides[auth_client] = lambda: provider
client = TestClient(app)
alice = {"Authorization": "Bearer alice"}
bob = {"Authorization": "Bearer bob"}

if len(sys.argv) == 1:
    for method, path, body in [
        ("GET", "/tasks", None),
        ("GET", "/tasks/1", None),
        ("POST", "/tasks", {"title": "No token"}),
        ("PUT", "/tasks/1", {"done": True}),
        ("DELETE", "/tasks/1", None),
    ]:
        assert client.request(method, path, json=body).status_code == 401
    assert client.get("/tasks", headers={"Authorization": "Bearer invalid"}).status_code == 401
    for account in (alice, bob):
        assert client.get("/tasks", headers=account).json() == []
        assert client.get("/tasks/1", headers=account).status_code == 404

    assert client.post("/tasks", headers=alice, json={}).status_code == 400
    assert client.post("/tasks", headers=alice, json={
        "title": "Forged owner", "owner_id": USERS["bob"]
    }).status_code == 400
    created = client.post("/tasks", headers=alice, json={"title": "Private task"})
    assert created.status_code == 201
    task = created.json()
    assert task == {"id": task["id"], "title": "Private task", "done": False}
    path = f"/tasks/{task['id']}"
    assert client.get("/tasks", headers=bob).json() == []
    for method, body in [("GET", None), ("PUT", {"done": True}), ("DELETE", None)]:
        response = client.request(method, path, headers=bob, json=body)
        assert response.status_code == 404
        assert response.json() == {"error": "Task not found"}
    assert client.get(path, headers=alice).json() == task
    updated = client.put(path, headers=alice, json={"done": True})
    assert updated.status_code == 200 and updated.json() == {**task, "done": True}
    print(task["id"])
else:
    path = f"/tasks/{int(sys.argv[1])}"
    assert client.get(path, headers=alice).json()["done"] is True
    assert client.get(path, headers=bob).status_code == 404
    deleted = client.delete(path, headers=alice)
    assert deleted.status_code == 204 and deleted.content == b""
    assert client.get(path, headers=alice).status_code == 404
