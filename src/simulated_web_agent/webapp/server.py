"""AgentMarketing local web app.

Run ``uv run agentmarketing`` and the app opens in your browser. It only
listens on this computer (127.0.0.1). API keys are stored in the .env file of the folder you start it from.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import threading
import traceback
import uuid
import webbrowser
from datetime import datetime
from pathlib import Path
from typing import Any

from dotenv import load_dotenv, set_key
from flask import Flask, abort, jsonify, request, send_from_directory

from ..agent import anthropic_provider, gpt
from ..agent.usage import ledger
from ..campaign import Study, run_study
from ..campaign import estimate_cost as estimate_campaign
from ..campaign import image as campaign_image
from ..campaign.sitetest import SiteTest, run_site_test
from ..campaign.sitetest import estimate_cost as estimate_site

STATIC = Path(__file__).parent / "static"
ROOT = Path.cwd()
RUNS = ROOT / "runs"
ENV_FILE = ROOT / ".env"
CSRF_HEADER = "X-AgentMarketing"  # cross-site pages cannot send custom headers
# DNS rebinding: a hostile site can point its own name at 127.0.0.1, and the
# browser then treats it as same-origin. Its requests still carry that name
# in the Host header, so only requests addressed to this computer are served.
ALLOWED_HOSTS = {"127.0.0.1", "localhost"}
MAX_FINISHED_JOBS = 20

app = Flask(__name__, static_folder=None)
# Uploads are at most 5 MB; refuse larger requests before Flask spools them to disk.
app.config["MAX_CONTENT_LENGTH"] = 6 * 1024 * 1024
jobs: dict[str, dict[str, Any]] = {}
job_lock = threading.Lock()


def _host_name(host: str) -> str:
    host = host.strip().lower()
    if host.startswith("["):  # [::1]:8765
        return host[1 : host.find("]")] if "]" in host else host
    return host.rsplit(":", 1)[0] if host.count(":") == 1 else host


def _guard() -> None:
    if _host_name(request.host) not in ALLOWED_HOSTS:
        abort(403)
    if request.method == "POST" and request.headers.get(CSRF_HEADER) != "1":
        abort(403)


@app.before_request
def before() -> None:
    _guard()


# --------------------------------------------------------------------- pages


@app.get("/")
def index():
    return send_from_directory(STATIC, "index.html")


@app.get("/static/<path:name>")
def static_files(name: str):
    return send_from_directory(STATIC, name)


@app.get("/reports/<run>/report.html")
def report(run: str):
    folder = (RUNS / run).resolve()
    if RUNS.resolve() not in folder.parents or not (folder / "report.html").exists():
        abort(404)
    return send_from_directory(folder, "report.html")


# ------------------------------------------------------------------ settings


API_KEYS = {"anthropic": "ANTHROPIC_API_KEY", "openai": "OPENAI_API_KEY"}
PROVIDER_ENV = "AGENTMARKETING_WEB_PROVIDER"


def selected_provider() -> str:
    provider = os.environ.get(PROVIDER_ENV, "anthropic")
    return provider if provider in API_KEYS else "anthropic"


@app.get("/api/settings")
def get_settings():
    with job_lock:
        provider = selected_provider()
        key = os.environ.get(API_KEYS[provider], "")
    return jsonify(provider=provider, has_key=bool(key), key_hint=f"…{key[-4:]}" if key else "")


@app.post("/api/settings")
def set_settings():
    data = request.get_json(force=True)
    if not isinstance(data, dict):
        return jsonify(error="invalid settings"), 400
    provider = data.get("provider", "anthropic")
    if not isinstance(provider, str) or provider not in API_KEYS:
        return jsonify(error="invalid provider"), 400
    key = data.get("api_key", "")
    if not isinstance(key, str):
        return jsonify(error="invalid key"), 400
    key = key.strip()
    if any(c.isspace() for c in key) or len(key) > 300:
        return jsonify(error="invalid key"), 400
    with job_lock:
        if any(job["status"] == "running" for job in jobs.values()):
            return jsonify(error="busy"), 409
        if key:
            set_key(ENV_FILE, API_KEYS[provider], key)
            os.environ[API_KEYS[provider]] = key
            if provider == "anthropic":
                anthropic_provider.reset_client()
        set_key(ENV_FILE, PROVIDER_ENV, provider)
        os.environ[PROVIDER_ENV] = provider
    return jsonify(ok=True)


# ---------------------------------------------------------------------- jobs


def _parse(kind: str, params: dict):
    if kind == "campaign":
        return Study.from_dict(params)
    if kind == "site":
        return SiteTest.from_dict(params)
    raise ValueError("unknown kind")


@app.post("/api/estimate")
def estimate():
    data = request.get_json(force=True) or {}
    try:
        obj = _parse(data.get("kind"), data.get("params") or {})
    except Exception as e:
        return jsonify({"error": str(e)}), 400
    provider = selected_provider()
    if isinstance(obj, Study):
        est = estimate_campaign(obj, provider, with_image=data.get("has_image") is True)
    else:
        est = estimate_site(obj, provider)
    return jsonify({**est, "provider": provider})


def _use_provider(provider: str) -> None:
    gpt.provider = provider
    gpt.embedding_provider = "local"


@app.post("/api/uploads")
def upload():
    """Store one image for a campaign's visual test; returns its id."""
    f = request.files.get("file")
    if f is None:
        return jsonify(error="no file"), 400
    data = f.stream.read(campaign_image.MAX_BYTES + 1)
    if len(data) > campaign_image.MAX_BYTES:
        return jsonify(error="image is larger than 5 MB"), 400
    media_type = campaign_image.sniff(data)
    if media_type is None:
        return jsonify(error="unsupported image: use PNG, JPEG, WebP or GIF"), 400
    upload_id = f"{uuid.uuid4().hex}.{campaign_image.EXTENSIONS[media_type]}"
    folder = RUNS / "uploads"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / upload_id).write_bytes(data)
    return jsonify(id=upload_id)


def _upload_bytes(upload_id: str) -> bytes:
    if not campaign_image.UPLOAD_ID.fullmatch(upload_id):
        raise ValueError("invalid image id")
    path = RUNS / "uploads" / upload_id
    if not path.is_file():
        raise ValueError("image not found; upload it again")
    return path.read_bytes()


def _run_job(job_id: str, obj, budget: float, provider: str, image: bytes | None) -> None:
    job = jobs[job_id]

    def progress(evt: dict) -> None:
        job["progress"] = evt

    try:
        _use_provider(provider)
        ledger.start_job(budget)
        kind = "campaign" if isinstance(obj, Study) else "site"
        out_dir = RUNS / f"{kind}_{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}_{job_id[:4]}"
        if kind == "campaign":
            extra = {"image": image} if image is not None else {}
            res = asyncio.run(run_study(obj, out_dir=out_dir, on_progress=progress, **extra))
        else:
            res = asyncio.run(run_site_test(obj, out_dir=out_dir, on_progress=progress))
        job.update(
            status="done",
            report=f"/reports/{out_dir.name}/report.html",
            cost=res["usage"]["total"].get("cost_usd", 0.0),
            partial=res.get("partial"),
            partial_kind=res.get("partial_kind"),
            answered=res.get("answered"),
            requested=res.get("requested"),
            headline=(res.get("summary") or {}).get("headline"),
        )
    except Exception as e:
        job.update(status="error", error=str(e)[:500], trace=traceback.format_exc()[-2000:])
    finally:
        ledger.budget_override = None


@app.post("/api/jobs")
def start_job():
    data = request.get_json(force=True) or {}
    try:
        obj = _parse(data.get("kind"), data.get("params") or {})
        budget = float(data.get("budget_usd", 2))
        if not 0 < budget <= 500:
            raise ValueError("budget_usd must be more than 0 and at most 500")
        image = _upload_bytes(obj.image) if isinstance(obj, Study) and obj.image else None
    except Exception as e:
        return jsonify({"error": str(e)}), 400
    with job_lock:
        provider = selected_provider()
        if not os.environ.get(API_KEYS[provider]):
            return jsonify(error="no_key"), 400
        if any(j["status"] == "running" for j in jobs.values()):
            return jsonify({"error": "busy"}), 409
        finished = [k for k, j in jobs.items() if j["status"] != "running"]
        for k in finished[: max(0, len(finished) - MAX_FINISHED_JOBS + 1)]:
            del jobs[k]  # dicts keep insertion order: oldest first
        job_id = uuid.uuid4().hex
        jobs[job_id] = {"id": job_id, "kind": data.get("kind"), "status": "running", "progress": {}}
    threading.Thread(target=_run_job, args=(job_id, obj, budget, provider, image), daemon=True).start()
    return jsonify({"id": job_id})


@app.get("/api/jobs/<job_id>")
def job_status(job_id: str):
    job = jobs.get(job_id)
    if not job:
        abort(404)
    return jsonify({k: v for k, v in job.items() if k != "trace"})


@app.get("/api/reports")
def list_reports():
    items = []
    if RUNS.exists():
        for d in sorted(RUNS.iterdir(), reverse=True):
            if not (d / "report.html").exists():
                continue
            kind = "campaign" if d.name.startswith("campaign_") else "site"
            meta_file = d / ("study.json" if kind == "campaign" else "test.json")
            meta = json.loads(meta_file.read_text(encoding="utf-8")) if meta_file.exists() else {}
            cost = None
            if (d / "usage.json").exists():
                cost = json.loads((d / "usage.json").read_text(encoding="utf-8")).get("total", {}).get("cost_usd")
            items.append(
                {
                    "run": d.name,
                    "kind": kind,
                    "title": meta.get("product_name") or meta.get("url") or d.name,
                    "date": datetime.fromtimestamp((d / "report.html").stat().st_mtime).strftime("%Y-%m-%d %H:%M"),
                    "cost": cost,
                    "url": f"/reports/{d.name}/report.html",
                }
            )
    return jsonify(items[:100])


# -------------------------------------------------------------- persona chat

MAX_CHAT_MESSAGES = 20
MAX_CHAT_CHARS = 2000

CHAT_SYSTEM = """You are role-playing one participant of a simulated customer panel. You are not a real person: you are an AI persona with the profile below.

Your profile:
{profile}

Earlier in the study you were shown this product or campaign:
{product}

Your earlier answers in the study (JSON):
{answers}{questions}

Now the researcher asks you follow-up questions. Answer:
- in first person, as this persona, in {language_name};
- briefly (a few sentences) and honestly, including doubts and objections;
- consistently with your earlier answers; if you change your mind, say why;
- without inventing facts about the product beyond the description above. If you do not know something, say so."""


def _campaign_folder(run: str) -> Path:
    """The folder of a finished campaign run, or 404."""
    runs = RUNS.resolve()
    folder = (RUNS / run).resolve()
    if (
        not run.startswith("campaign_")
        or folder.parent != runs
        or not all((folder / f).exists() for f in ("study.json", "personas.json", "answers.json"))
    ):
        abort(404)
    return folder


def _load_campaign(folder: Path) -> tuple[dict, list[dict], dict[Any, dict]]:
    def read(name: str):
        return json.loads((folder / name).read_text(encoding="utf-8"))

    answers = {a.get("persona_id"): a for a in read("answers.json") if isinstance(a, dict)}
    return read("study.json"), read("personas.json"), answers


def _chat_prompt(study: dict, persona: dict, answer: dict) -> str:
    profile = {k: v for k, v in persona.items() if k not in ("id", "slot")}
    earlier = {k: v for k, v in answer.items() if k != "persona_id"}
    extra = {}
    if study.get("concepts"):
        extra["concepts"] = {f"C{i + 1}": c for i, c in enumerate(study["concepts"])}
    if study.get("ask_ideas"):
        extra["ideas"] = {f"I{i + 1}": x for i, x in enumerate(study["ideas"])}
    if study.get("custom_questions"):
        extra["custom"] = {f"q{i + 1}": q for i, q in enumerate(study["custom_questions"])}

    def dump(x: Any) -> str:
        return json.dumps(x, ensure_ascii=False, indent=1)

    return CHAT_SYSTEM.format(
        profile=dump(profile),
        product=dump(
            {
                "name": study.get("product_name"),
                "description": study.get("product_description"),
                "category": study.get("category"),
                "country": study.get("country"),
                "currency": study.get("currency"),
            }
        ),
        answers=dump(earlier),
        questions=f"\n\nKeys used in those answers:\n{dump(extra)}" if extra else "",
        language_name="Turkish" if study.get("language", "tr") == "tr" else "English",
    )


def _valid_history(messages: Any) -> bool:
    return (
        isinstance(messages, list)
        and 0 < len(messages) <= MAX_CHAT_MESSAGES
        and all(
            isinstance(m, dict)
            and m.get("role") in ("user", "assistant")
            and isinstance(m.get("content"), str)
            and m["content"].strip() != ""
            and len(m["content"]) <= MAX_CHAT_CHARS
            for m in messages
        )
        and messages[-1]["role"] == "user"
    )


async def _ask_persona(system: str, messages: list[dict]) -> tuple[str, float]:
    session = ledger.start_session()  # this call's own usage, for its cost
    reply = await gpt.async_chat(
        [{"role": "system", "content": system}, *messages],
        model="small",
        max_tokens=4000,
        purpose="persona_chat",
    )
    return reply.strip(), session.total().cost_usd


@app.get("/api/runs/<run>/personas")
def run_personas(run: str):
    study, personas, answers = _load_campaign(_campaign_folder(run))
    items = []
    for p in personas:
        a = answers.get(p.get("id"))
        if a is None:  # no answers (failed or past the spending limit): not in the report
            continue
        items.append(
            {
                "id": p.get("id"),
                **{k: p.get(k) for k in ("name", "age", "occupation", "city", "segment")},
                "would_buy": a.get("would_buy"),
                "quote": a.get("quote"),
            }
        )
    return jsonify(items)


@app.post("/api/chat")
def persona_chat():
    data = request.get_json(force=True)
    if not isinstance(data, dict) or not isinstance(data.get("run"), str):
        return jsonify(error="invalid request"), 400
    if not _valid_history(data.get("messages")):
        return jsonify(error="invalid messages"), 400
    study, personas, answers = _load_campaign(_campaign_folder(data["run"]))
    persona_id = data.get("persona_id")
    persona = next((p for p in personas if p.get("id") == persona_id), None)
    if persona is None or persona_id not in answers:
        abort(404)
    with job_lock:
        provider = selected_provider()
        if not os.environ.get(API_KEYS[provider]):
            return jsonify(error="no_key"), 400
        if any(j["status"] == "running" for j in jobs.values()):
            return jsonify(error="busy"), 409
        _use_provider(provider)
        # The ledger still holds the last job's spending limit; it must not
        # block chat. The next job sets its own limit again.
        ledger.budget_usd = None
    messages = [{"role": m["role"], "content": m["content"]} for m in data["messages"]]
    try:
        reply, cost = asyncio.run(_ask_persona(_chat_prompt(study, persona, answers[persona_id]), messages))
    except Exception as e:
        return jsonify(error=str(e)[:300]), 502
    return jsonify(reply=reply, cost_usd=cost)


def main() -> None:
    parser = argparse.ArgumentParser(description="AgentMarketing local app")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    load_dotenv(ENV_FILE, override=True)  # the key saved from the Settings page
    url = f"http://127.0.0.1:{args.port}"
    print(f"AgentMarketing is running at {url}  (Ctrl+C to stop)")
    if not args.no_browser:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    app.run(host="127.0.0.1", port=args.port, debug=False, threaded=True)


if __name__ == "__main__":
    main()
