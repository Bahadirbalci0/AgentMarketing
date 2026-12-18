import time

import pytest

from simulated_web_agent.webapp import server

H = {"X-AgentMarketing": "1"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "RUNS", tmp_path / "runs")
    monkeypatch.setattr(server, "ENV_FILE", tmp_path / ".env")
    server.jobs.clear()
    return server.app.test_client()


CAMPAIGN = {
    "product_name": "Kahve", "product_description": "Taze kahve aboneliği", "audience": "Evden çalışanlar",
    "personas": 10, "candidate_prices": [100, 200],
}


def test_post_without_app_header_is_refused(client):
    assert client.post("/api/settings", json={"api_key": "sk-ant-x"}).status_code == 403


def test_saving_key_writes_env_and_masks_it(client, tmp_path, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert client.get("/api/settings").json["has_key"] is False
    r = client.post("/api/settings", json={"api_key": "sk-ant-test-1234"}, headers=H)
    assert r.status_code == 200
    assert "ANTHROPIC_API_KEY=sk-ant-test-1234" in (tmp_path / ".env").read_text()
    s = client.get("/api/settings").json
    assert s == {"has_key": True, "key_hint": "…1234"}
    assert client.post("/api/settings", json={"api_key": "has space"}, headers=H).status_code == 400


def test_estimate_and_validation(client):
    r = client.post("/api/estimate", json={"kind": "campaign", "params": CAMPAIGN}, headers=H)
    assert r.status_code == 200 and r.json["expected"] > 0
    r = client.post("/api/estimate", json={"kind": "campaign", "params": {**CAMPAIGN, "audience": ""}}, headers=H)
    assert r.status_code == 400


def test_job_runs_and_report_is_listed(client, monkeypatch, tmp_path):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test")

    async def fake_run_study(study, out_dir, on_progress):
        out_dir.mkdir(parents=True)
        (out_dir / "report.html").write_text("<html>ok</html>")
        on_progress({"phase": "done", "done": 1, "total": 1})
        return {"usage": {"total": {"cost_usd": 0.0123}}, "summary": {"headline": "H"}, "partial": None}

    monkeypatch.setattr(server, "run_study", fake_run_study)
    r = client.post("/api/jobs", json={"kind": "campaign", "params": CAMPAIGN, "budget_usd": 1}, headers=H)
    assert r.status_code == 200
    job_id = r.json["id"]
    for _ in range(50):
        j = client.get(f"/api/jobs/{job_id}").json
        if j["status"] != "running":
            break
        time.sleep(0.05)
    assert j["status"] == "done" and j["cost"] == 0.0123 and j["headline"] == "H"
    assert client.get(j["report"]).data == b"<html>ok</html>"
    reports = client.get("/api/reports").json
    assert reports[0]["kind"] == "campaign" and reports[0]["url"] == j["report"]


def test_job_needs_key_and_valid_budget(client, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    r = client.post("/api/jobs", json={"kind": "campaign", "params": CAMPAIGN, "budget_usd": 1}, headers=H)
    assert r.json["error"] == "no_key"
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    r = client.post("/api/jobs", json={"kind": "campaign", "params": CAMPAIGN, "budget_usd": 0}, headers=H)
    assert r.status_code == 400


def test_report_path_cannot_escape_runs(client):
    assert client.get("/reports/..%2F..%2Fetc/report.html").status_code == 404


@pytest.mark.parametrize("host", ["evil.example", "evil.example:8765", "127.0.0.1.evil.example", "192.168.1.5:8765"])
def test_requests_for_other_host_names_are_refused(client, host):
    # DNS rebinding: the browser sends the attacker's name in Host
    assert client.get("/api/settings", headers={"Host": host}).status_code == 403
    r = client.post("/api/settings", json={"api_key": "sk-ant-evil"}, headers={**H, "Host": host})
    assert r.status_code == 403


@pytest.mark.parametrize("host", ["127.0.0.1:8765", "localhost:8765", "localhost", "LOCALHOST:1"])
def test_local_host_names_are_served(client, host):
    assert client.get("/api/settings", headers={"Host": host}).status_code == 200


def test_finished_jobs_are_pruned(client, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    monkeypatch.setattr(server.threading, "Thread", lambda **kw: type("T", (), {"start": lambda self: None})())
    for i in range(server.MAX_FINISHED_JOBS + 5):
        server.jobs[f"old{i}"] = {"id": f"old{i}", "status": "done"}
    r = client.post("/api/jobs", json={"kind": "campaign", "params": CAMPAIGN, "budget_usd": 1}, headers=H)
    assert r.status_code == 200
    assert len(server.jobs) == server.MAX_FINISHED_JOBS
    assert "old0" not in server.jobs and f"old{server.MAX_FINISHED_JOBS + 4}" in server.jobs
