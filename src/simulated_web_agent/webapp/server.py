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
        gpt.provider = provider
        gpt.embedding_provider = "local"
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
            raise ValueError("budget_usd must be between 0 and 500")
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
