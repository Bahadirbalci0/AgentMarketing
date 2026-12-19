import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from simulated_web_agent.campaign.sitetest import (
    SiteTest,
    estimate_cost,
    persona_text,
    render_site_report,
    run_site_test,
)


def test_site_test_with_fake_sessions(tmp_path):
    test = SiteTest.from_dict(
        {"url": "https://example.com", "task": "Bültene kayıt ol", "audience": "Genç girişimciler", "personas": 2, "max_steps": 5}
    )

    async def chat(messages, **kw):
        req = json.loads(messages[1]["content"])
        if kw["purpose"] == "persona":
            return json.dumps({"personas": [{"slot": s["slot"], "name": f"P{s['slot']}", "age": s.get("age", 30)} for s in req["slots"]]})
        if kw["purpose"] == "survey":
            return json.dumps({"completed": "partly", "ease": 3, "confusing": ["Kayıt butonu görünmüyordu"], "liked": ["Sade"], "would_continue": "maybe", "quote": "Butonu zor buldum."})
        return json.dumps({"headline": "Kayıt butonu gizli", "problems": ["Buton alt kısımda"], "fixes": ["Butonu yukarı taşı"], "positives": ["Sade tasarım"]})

    async def fake_sessions(agents, start_url, max_steps, on_progress):
        dirs = []
        for i, a in enumerate(agents):
            assert "Name: P" in a["persona"] and a["intent"] == "Bültene kayıt ol"
            d = tmp_path / "runs" / f"s{i}"
            d.mkdir(parents=True)
            (d / "action_trace.json").write_text(json.dumps(["a", "b", "c"]))
            (d / f"s{i}.txt").write_text("observation: page has a form", encoding="utf-8")
            (d / "usage.json").write_text(json.dumps({"total": {"calls": 10, "cost_usd": 0.2}}))
            dirs.append(d)
        return dirs

    res = asyncio.run(run_site_test(test, out_dir=tmp_path / "out", chat=chat, run_sessions=fake_sessions))
    assert res["stats"]["completed"]["partly"] == 2 and res["stats"]["steps_mean"] == 3
    assert res["usage"]["total"]["cost_usd"] == pytest.approx(0.4)  # browsing sessions counted
    html = Path(res["report"]).read_text(encoding="utf-8")
    assert "Kayıt butonu gizli" in html and "Butonu zor buldum." in html
    assert "onclick='window.print()'>PDF olarak kaydet</button>" in html and "@media print" in html


def test_site_report_in_english_escapes_text():
    test = SiteTest.from_dict({"url": "https://a.b", "task": "<b>x</b>", "audience": "y", "language": "en"})
    stats = {"sessions": 0, "errors": 0, "completed": {"yes": 0, "partly": 0, "no": 0}}
    html = render_site_report(test, stats, {}, [], {}, None)
    assert ">Save as PDF</button>" in html and "lang='en'" in html
    assert "<b>x</b>" not in html and "&lt;b&gt;x&lt;/b&gt;" in html


def test_site_test_validation_and_limits():
    with pytest.raises(ValueError):
        SiteTest.from_dict({"url": "example.com", "task": "x", "audience": "y"})
    t = SiteTest.from_dict({"url": "https://a.b", "task": "x", "audience": "y", "personas": 99, "max_steps": 1})
    assert t.personas == 10 and t.max_steps == 3
    assert estimate_cost(t)["expected"] > 0


def test_persona_text_skips_empty_fields():
    assert persona_text({"name": "Ayşe", "age": 30, "city": ""}) == "Name: Ayşe\nAge: 30"


def test_session_files_keep_characters_outside_the_windows_code_page(tmp_path, monkeypatch):
    """A page with a lira sign used to crash the session on Windows."""
    from simulated_web_agent.main import experiment

    page = "<p>749 ₺</p>"

    class FakePage:
        async def content(self):
            return page

    class FakeEnv:
        def __init__(self, *args, **kwargs):
            self.page = FakePage()

        async def setup(self, *args, **kwargs):
            pass

        async def observation(self):
            return {"html": page, "tabs": []}

        async def step(self, action):
            return {"html": page, "tabs": [], "terminated": True}

        async def close(self):
            pass

    class FakePolicy:
        def __init__(self, *args):
            self.agent = SimpleNamespace(observation=page, memory=SimpleNamespace(memories=[]))

        async def forward(self, env):
            return "{}"

        async def close(self):
            pass

        def get_formatted_memories(self):
            return page

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(experiment, "WebAgentEnv", FakeEnv)
    monkeypatch.setattr(experiment, "AgentPolicy", FakePolicy)
    agents = [{"persona": "p", "intent": "i"}]
    [trace_dir] = asyncio.run(
        experiment.experiment_async(agents, "https://example.com", 1, apply_llm_config=False)
    )
    assert not (trace_dir / "error.txt").exists()
    for name in ("simp_html/simp_html_0.html", "raw_html/raw_html_0.html", "observation_trace/observation_trace_0.txt"):
        assert (trace_dir / name).read_text(encoding="utf-8") == page
