"""Visual test: personas react to an uploaded image. Fake model only."""

import asyncio
import base64
import io
import json

import pytest
from test_campaign import fake_chat_factory, make_study

from simulated_web_agent.agent import anthropic_provider as ap
from simulated_web_agent.campaign import Study, estimate_cost, run_study
from simulated_web_agent.campaign.image import MAX_BYTES, sniff
from simulated_web_agent.campaign.interview import clean_answer
from simulated_web_agent.webapp import server

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
IMAGE_ID = "0" * 32 + ".png"
H = {"X-AgentMarketing": "1"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "RUNS", tmp_path / "runs")
    monkeypatch.setattr(server, "ENV_FILE", tmp_path / ".env")
    monkeypatch.delenv(server.PROVIDER_ENV, raising=False)
    server.jobs.clear()
    return server.app.test_client()


def upload(client, data, name="ad.png"):
    return client.post("/api/uploads", data={"file": (io.BytesIO(data), name)}, headers=H)


def visual_chat(study):
    """The campaign fake, plus an image reaction; reads text from content parts."""
    chat, calls = fake_chat_factory(study)
    seen = []

    async def wrapped(messages, **kw):
        user = messages[1]["content"]
        seen.append((kw.get("purpose"), user))
        if isinstance(user, list):
            text = next(p["text"] for p in user if p["type"] == "text")
            messages = [messages[0], {"role": "user", "content": text}]
        raw = await chat(messages, **kw)
        if kw.get("purpose") == "campaign_answer" and "image_reaction" in messages[0]["content"]:
            answer = json.loads(raw)
            answer["image_reaction"] = {"appeal": 4, "comment": "Renkler <güzel>"}
            raw = json.dumps(answer)
        return raw

    return wrapped, seen


# ------------------------------------------------------------------- upload


def test_upload_accepts_a_real_png_and_stores_it(client, tmp_path):
    r = upload(client, PNG, "whatever.txt")  # the name does not matter, the bytes do
    assert r.status_code == 200
    upload_id = r.json["id"]
    assert upload_id.endswith(".png") and Study.from_dict({**BASE, "image": upload_id}).image == upload_id
    assert (tmp_path / "runs" / "uploads" / upload_id).read_bytes() == PNG


@pytest.mark.parametrize(
    "data",
    [b"GIF8", b"<svg xmlns='http://www.w3.org/2000/svg'/>", b"MZ\x90\x00" + b"\x00" * 64],
)
def test_upload_rejects_non_images(client, data):
    r = upload(client, data, "fake.png")
    assert r.status_code == 400 and "PNG" in r.json["error"]


def test_upload_rejects_large_files_and_needs_the_app_header(client):
    assert upload(client, PNG + b"\x00" * MAX_BYTES).status_code == 400
    r = client.post("/api/uploads", data={"file": (io.BytesIO(PNG), "a.png")})
    assert r.status_code == 403
    assert client.post("/api/uploads", data={}, headers=H).status_code == 400


def test_magic_bytes():
    assert sniff(PNG) == "image/png"
    assert sniff(b"\xff\xd8\xff\xe0rest") == "image/jpeg"
    assert sniff(b"GIF89a....") == "image/gif"
    assert sniff(b"RIFF\x00\x00\x00\x00WEBPVP8 ") == "image/webp"
    assert sniff(b"RIFF\x00\x00\x00\x00WAVEfmt ") is None


BASE = {"product_name": "Kahve", "product_description": "Taze kahve", "audience": "Evden çalışanlar", "personas": 5}


@pytest.mark.parametrize(
    "bad",
    ["../../.env", "..\\x.png", IMAGE_ID + "/../x", "0" * 32 + ".svg", "A" * 32 + ".png", "x.png", 5],
)
def test_bad_image_ids_are_refused(client, monkeypatch, bad):
    with pytest.raises(ValueError):
        Study.from_dict({**BASE, "image": bad})
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    r = client.post("/api/jobs", json={"kind": "campaign", "params": {**BASE, "image": bad}}, headers=H)
    assert r.status_code == 400


def test_job_with_missing_upload_is_refused(client, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    r = client.post("/api/jobs", json={"kind": "campaign", "params": {**BASE, "image": IMAGE_ID}}, headers=H)
    assert r.status_code == 400 and "upload" in r.json["error"]


def test_job_passes_the_uploaded_bytes_to_the_study(client, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    upload_id = upload(client, PNG).json["id"]
    got = {}

    def fake_run_job(job_id, obj, budget, provider, image):
        got.update(study=obj, image=image)

    monkeypatch.setattr(server, "_run_job", fake_run_job)
    monkeypatch.setattr(server.threading, "Thread", lambda target, args, daemon: type("T", (), {"start": lambda self: target(*args)})())
    r = client.post("/api/jobs", json={"kind": "campaign", "params": {**BASE, "image": upload_id}}, headers=H)
    assert r.status_code == 200
    assert got["study"].image == upload_id and got["image"] == PNG


def test_estimate_counts_the_image(client):
    plain = client.post("/api/estimate", json={"kind": "campaign", "params": BASE}, headers=H).json
    chosen = client.post("/api/estimate", json={"kind": "campaign", "params": BASE, "has_image": True}, headers=H).json
    assert chosen["expected"] > plain["expected"]
    study = Study.from_dict({**BASE, "personas": 100})
    with_image = Study.from_dict({**BASE, "personas": 100, "image": IMAGE_ID})
    assert estimate_cost(with_image)["expected"] == estimate_cost(study, with_image=True)["expected"]
    assert estimate_cost(with_image)["expected"] > estimate_cost(study)["expected"]


# ---------------------------------------------------------------- interview


def test_image_goes_only_into_the_main_interview_call(tmp_path):
    study = make_study(personas=4, ask_concepts=False, concepts=[], image=IMAGE_ID)
    chat, seen = visual_chat(study)
    res = asyncio.run(run_study(study, out_dir=tmp_path, chat=chat, image=PNG))
    assert res["answered"] == 4

    with_image = [(p, c) for p, c in seen if isinstance(c, list)]
    assert len(with_image) == 4 and all(p == "campaign_answer" for p, _ in with_image)
    image_part, text_part = with_image[0][1]
    assert image_part == {
        "type": "image_url",
        "image_url": {"url": "data:image/png;base64," + base64.b64encode(PNG).decode()},
    }
    assert "attached_image" in json.loads(text_part["text"])
    # personas, the price-intent question and the summary get text only
    assert sum(p == "campaign_answer" for p, c in seen if isinstance(c, str)) == 4
    assert all(isinstance(c, str) for p, c in seen if p != "campaign_answer")

    stats = res["stats"]["image"]
    assert stats["n"] == 4 and stats["appeal_mean"] == 4 and stats["appeal"][4] == 1.0
    html = (tmp_path / "report.html").read_text(encoding="utf-8")
    assert "Görsel testi" in html and "<img src='data:image/png;base64," in html
    assert "4.0" in html and "Renkler &lt;güzel&gt;" in html and "<güzel>" not in html


def test_english_report_names_the_visual_test(tmp_path):
    study = make_study(language="en", personas=3, ask_concepts=False, concepts=[], image=IMAGE_ID)
    chat, _ = visual_chat(study)
    asyncio.run(run_study(study, out_dir=tmp_path, chat=chat, image=PNG))
    assert "Visual test" in (tmp_path / "report.html").read_text(encoding="utf-8")


def test_no_image_section_without_an_image(tmp_path):
    study = make_study(personas=3, ask_concepts=False, concepts=[])
    chat, seen = visual_chat(study)
    res = asyncio.run(run_study(study, out_dir=tmp_path, chat=chat))
    assert "image" not in res["stats"] and all(isinstance(c, str) for _, c in seen)
    assert "Görsel testi" not in (tmp_path / "report.html").read_text(encoding="utf-8")


def test_study_image_and_bytes_must_come_together(tmp_path):
    with pytest.raises(ValueError):
        asyncio.run(run_study(make_study(image=IMAGE_ID), out_dir=tmp_path, chat=None))
    with pytest.raises(ValueError):
        asyncio.run(run_study(make_study(), out_dir=tmp_path, chat=None, image=PNG))


def test_clean_answer_validates_image_reaction():
    study = make_study(image=IMAGE_ID)
    ok = clean_answer({"image_reaction": {"appeal": "4", "comment": "x" * 500}}, study)
    assert ok["image_reaction"] == {"appeal": 4.0, "comment": "x" * 300}
    assert clean_answer({"image_reaction": {"appeal": 9}}, study)["image_reaction"]["appeal"] is None
    assert clean_answer({"image_reaction": "great"}, study)["image_reaction"] == {"appeal": None, "comment": ""}
    assert "image_reaction" not in clean_answer({"image_reaction": {"appeal": 4}}, make_study())


# ------------------------------------------------------------------ claude


def test_anthropic_converts_image_parts_and_keeps_strings():
    data = base64.b64encode(PNG).decode()
    messages = [
        {"role": "system", "content": "rules"},
        {"role": "user", "content": [
            {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{data}"}},
            {"type": "text", "text": "what do you think?"},
        ]},
        {"role": "assistant", "content": "ok"},
    ]  # fmt: skip
    req = ap.build_request(messages, "small", "campaign_answer", 1000)
    assert req["messages"] == [
        {"role": "user", "content": [
            {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": data}},
            {"type": "text", "text": "what do you think?"},
        ]},
        {"role": "assistant", "content": "ok"},
    ]  # fmt: skip
    url = ap.build_request(
        [{"role": "user", "content": [{"type": "image_url", "image_url": {"url": "https://x/a.png"}}]}],
        "small", None, 1000,
    )  # fmt: skip
    assert url["messages"][0]["content"][0] == {"type": "image", "source": {"type": "url", "url": "https://x/a.png"}}


def test_oversized_request_is_refused_before_reading(tmp_path, monkeypatch):
    import io

    from simulated_web_agent.webapp import server

    monkeypatch.setattr(server, "RUNS", tmp_path / "runs")
    client = server.app.test_client()
    big = io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"0" * (7 * 1024 * 1024))
    r = client.post("/api/uploads", data={"file": (big, "a.png")}, headers={"X-AgentMarketing": "1"},
                    content_type="multipart/form-data")
    assert r.status_code == 413
    assert not (tmp_path / "runs" / "uploads").exists()
