import pytest
from fastapi.testclient import TestClient

from sdlc.llm import FakeLLM, LLMError
from sdlc.storage import ProjectStore
from sdlc.web import HEADER, create_app


def make_client(tmp_path, llm=None, headers={HEADER: "1"}):
    app = create_app(ProjectStore(tmp_path / "t.db"), llm or FakeLLM(), tmp_path)
    return TestClient(app, base_url="http://127.0.0.1", headers=headers)


@pytest.fixture
def client(tmp_path):
    client = make_client(tmp_path)
    client.post("/api/projects", json={"name": "shop", "idea": "Stock system"})
    return client


def post(client, action, **body):
    return client.post(f"/api/projects/shop/{action}", json=body)


def approve_next(client):
    post(client, "propose")
    return post(client, "approve", reason="ok")


def test_all_nine_stages_through_the_api(client):
    for _ in range(4):
        assert approve_next(client).status_code == 200
    post(client, "propose")
    assert post(client, "approve", reason="ok").status_code == 400  # not yet tested
    assert post(client, "run-tests", confirm=True).json()["testsPassed"]
    assert post(client, "approve", reason="ok").status_code == 200
    for _ in range(4):
        response = approve_next(client)

    assert response.json()["current"] is None
    assert client.get("/api/projects").json() == ["shop"]


def test_revise_and_reopen(client):
    post(client, "propose")
    revised = post(client, "revise", reason="more roles").json()
    assert revised["draft"] is None and revised["log"][0]["reason"] == "more roles"

    approve_next(client)
    reopened = post(client, "reopen", stage=1, reason="missed one").json()
    assert reopened["current"] == 1


def test_tests_do_not_run_without_confirmation(client):
    assert post(client, "run-tests", confirm=False).status_code == 400


def test_other_websites_cannot_make_changes(tmp_path):
    client = make_client(tmp_path, headers={})
    body = {"name": "x", "idea": "y"}

    assert client.post("/api/projects", json=body).status_code == 403
    assert client.get("http://evil.example/api/projects").status_code == 400


@pytest.mark.parametrize("name", ["", "   ", "../up", "a/b"])
def test_bad_project_names_are_refused(client, name):
    response = client.post("/api/projects", json={"name": name, "idea": "y"})

    assert response.status_code in (400, 422)


def test_duplicate_and_missing_projects(client):
    body = {"name": "shop", "idea": "again"}

    assert client.post("/api/projects", json=body).status_code == 400
    assert client.get("/api/projects/nothing").status_code == 404


def test_model_errors_are_reported(tmp_path):
    class Down(FakeLLM):
        def complete(self, system, prompt):
            raise LLMError("Cannot reach the API.")

    client = make_client(tmp_path, Down())
    client.post("/api/projects", json={"name": "shop", "idea": "y"})

    response = post(client, "propose")

    assert (response.status_code, response.json()["detail"]) == (502, "Cannot reach the API.")
