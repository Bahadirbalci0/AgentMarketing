"""AgentMarketing local web app.

Run ``uv run agentmarketing`` and the app opens in your browser. It only
listens on this computer (127.0.0.1). Your Claude API key is stored in the
.env file of the folder you start it from and is sent nowhere but the
Claude API.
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

from dotenv import load_dotenv
from flask import Flask, abort, jsonify, request, send_from_directory

from ..agent import anthropic_provider, gpt
from ..agent.usage import ledger
from ..campaign import Study, run_study
from ..campaign import estimate_cost as estimate_campaign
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


def _write_env_key(key: str) -> None:
    lines = ENV_FILE.read_text(encoding="utf-8").splitlines() if ENV_FILE.exists() else []
    lines = [line for line in lines if not line.startswith("ANTHROPIC_API_KEY=")]
    lines.append(f"ANTHROPIC_API_KEY={key}")
    ENV_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")


@app.get("/api/settings")
def get_settings():
    key = os.environ.get("ANTHROPIC_API_KEY", "")
    return jsonify({"has_key": bool(key), "key_hint": f"…{key[-4:]}" if key else ""})


@app.post("/api/settings")
def set_settings():
    data = request.get_json(force=True) or {}
    key = str(data.get("api_key", "")).strip()
    if not key:
        return jsonify({"error": "empty key"}), 400
    if any(c.isspace() for c in key) or len(key) > 300:
        return jsonify({"error": "invalid key"}), 400
    _write_env_key(key)
    os.environ["ANTHROPIC_API_KEY"] = key
    anthropic_provider.reset_client()
    return jsonify({"ok": True})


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
    est = estimate_campaign(obj) if isinstance(obj, Study) else estimate_site(obj)
    return jsonify(est)


def _run_job(job_id: str, obj, budget: float) -> None:
    job = jobs[job_id]

    def progress(evt: dict) -> None:
        job["progress"] = evt

    try:
        gpt.provider = "anthropic"
        gpt.embedding_provider = "local"
        ledger.start_job(budget)
        kind = "campaign" if isinstance(obj, Study) else "site"
        out_dir = RUNS / f"{kind}_{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}_{job_id[:4]}"
        if kind == "campaign":
            res = asyncio.run(run_study(obj, out_dir=out_dir, on_progress=progress))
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
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return jsonify({"error": "no_key"}), 400
    try:
        obj = _parse(data.get("kind"), data.get("params") or {})
        budget = float(data.get("budget_usd", 2))
        if not 0 < budget <= 500:
            raise ValueError("budget_usd must be between 0 and 500")
    except Exception as e:
        return jsonify({"error": str(e)}), 400
    with job_lock:
        if any(j["status"] == "running" for j in jobs.values()):
            return jsonify({"error": "busy"}), 409
        finished = [k for k, j in jobs.items() if j["status"] != "running"]
        for k in finished[: max(0, len(finished) - MAX_FINISHED_JOBS + 1)]:
            del jobs[k]  # dicts keep insertion order: oldest first
        job_id = uuid.uuid4().hex
        jobs[job_id] = {"id": job_id, "kind": data.get("kind"), "status": "running", "progress": {}}
    threading.Thread(target=_run_job, args=(job_id, obj, budget), daemon=True).start()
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
