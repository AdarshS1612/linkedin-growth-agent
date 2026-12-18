"""Local web dashboard: everything the CLI does, in one page.

Runs on http://localhost:8765 (same port as the LinkedIn OAuth redirect, so
"Connect LinkedIn" works straight from the page). Binds to 127.0.0.1 only:
it holds your LinkedIn token, so don't expose it to the internet.
"""
from __future__ import annotations

import os
import secrets
from contextlib import asynccontextmanager
import tempfile
import threading
import time
import traceback
import uuid
from datetime import datetime, timezone
from pathlib import Path

import yaml
from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel

from . import db, linkedin_api as li, services
from .config import CONFIG_PATH, load_config

STATIC = Path(__file__).parent / "static"
HOST, PORT = "127.0.0.1", int(os.environ.get("LG_PORT", "8765"))
AUTOPUBLISH_EVERY = 300  # seconds

@asynccontextmanager
async def lifespan(_app):
    threading.Thread(target=SCHED.loop, daemon=True).start()   # auto-publisher
    yield


app = FastAPI(title="LinkedIn Growth", docs_url=None, redoc_url=None, lifespan=lifespan)


# ── local-only safety ────────────────────────────────────────
@app.middleware("http")
async def local_only(request: Request, call_next):
    host = (request.headers.get("host") or "").split(":")[0]
    if host not in ("localhost", "127.0.0.1"):           # blocks DNS-rebinding
        return JSONResponse({"detail": "forbidden host"}, status_code=403)
    if request.url.path.startswith("/api/") and request.method != "GET" \
            and request.headers.get("x-lg") != "1":        # blocks cross-site POSTs
        return JSONResponse({"detail": "missing X-LG header"}, status_code=403)
    return await call_next(request)


def _err(e: Exception, code: int = 400):
    raise HTTPException(code, str(e))


# ── page ─────────────────────────────────────────────────────
@app.get("/", response_class=HTMLResponse)
def index():
    return FileResponse(STATIC / "index.html")


# ── status / settings ────────────────────────────────────────
@app.get("/api/status")
def status():
    try:
        linkedin = {"connected": True, **li.token_status()}
    except li.LinkedInError as e:
        linkedin = {"connected": False, "message": str(e)}
    linkedin["app_configured"] = bool(os.environ.get("LINKEDIN_CLIENT_ID")
                                      and os.environ.get("LINKEDIN_CLIENT_SECRET"))
    counts: dict = {}
    for p in db.list_posts(limit=100000):
        counts[p["status"]] = counts.get(p["status"], 0) + 1
    cfg = load_config()
    return {
        "linkedin": linkedin,
        "claude_configured": bool(os.environ.get("ANTHROPIC_API_KEY")
                                  or os.environ.get("ANTHROPIC_AUTH_TOKEN")
                                  or Path.home().joinpath(".config/anthropic").exists()),
        "posts": counts,
        "leads": db.lead_funnel(),
        "signals": db.signal_counts(),
        "problems": len(db.list_problems(with_evidence=False)),
        "autopublish": SCHED.state,
        "agent_running": RUNS.current,
        "timezone": cfg.get("content", {}).get("timezone", "UTC"),
        "profile_name": cfg.get("profile", {}).get("name"),
    }


@app.get("/api/config")
def get_config():
    return {"yaml": CONFIG_PATH.read_text(encoding="utf-8")}


class ConfigIn(BaseModel):
    yaml: str


@app.put("/api/config")
def put_config(body: ConfigIn):
    try:
        parsed = yaml.safe_load(body.yaml)
        if not isinstance(parsed, dict):
            raise ValueError("config must be a YAML mapping")
    except Exception as e:  # noqa: BLE001
        _err(e)
    CONFIG_PATH.write_text(body.yaml, encoding="utf-8")
    return {"ok": True}


# ── LinkedIn OAuth ───────────────────────────────────────────
_oauth_states: set[str] = set()


@app.get("/auth/linkedin")
def auth_start():
    state = secrets.token_urlsafe(24)
    _oauth_states.add(state)
    try:
        return RedirectResponse(li.authorize_url(state))
    except RuntimeError as e:
        return HTMLResponse(f"<p>{e}</p><p><a href='/'>Back</a></p>", status_code=400)


@app.get("/callback")
def auth_callback(state: str = "", code: str = "", error: str = "",
                  error_description: str = ""):
    if state not in _oauth_states:
        return HTMLResponse("<p>Login failed: state mismatch. <a href='/'>Back</a></p>", 400)
    _oauth_states.discard(state)
    if error:
        return HTMLResponse(f"<p>Login failed: {error_description or error}. <a href='/'>Back</a></p>", 400)
    try:
        li.exchange_code(code)
    except Exception as e:  # noqa: BLE001
        return HTMLResponse(f"<p>Login failed: {e}. <a href='/'>Back</a></p>", 400)
    return RedirectResponse("/?connected=1")


# ── posts ────────────────────────────────────────────────────
@app.get("/api/posts")
def posts(status: str = "", limit: int = 200):
    return db.list_posts(status or None, limit)


class PostIn(BaseModel):
    text: str
    pillar: str | None = None
    scheduled_for: str | None = None


@app.post("/api/posts")
def new_post(body: PostIn):
    return {"id": db.add_post(body.text, body.pillar, None, body.scheduled_for,
                              "Written manually")}


class PostPatch(BaseModel):
    text: str | None = None
    scheduled_for: str | None = None
    status: str | None = None        # approved | rejected | draft
    feedback: str | None = None


@app.patch("/api/posts/{post_id}")
def patch_post(post_id: int, body: PostPatch):
    post = db.get_post(post_id)
    if not post:
        _err(ValueError("not found"), 404)
    if post["status"] == "published":
        _err(ValueError("already published"))
    fields = body.model_dump(exclude_none=True)
    if fields.get("status") not in (None, "approved", "rejected", "draft"):
        _err(ValueError("bad status"))
    if "text" in fields and "status" not in fields and post["status"] == "approved":
        fields["status"] = "draft"       # edited text needs re-approval
    db.update_post(post_id, **fields)
    return db.get_post(post_id)


@app.post("/api/posts/{post_id}/publish")
def publish_now(post_id: int):
    try:
        return services.publish(post_id)
    except Exception as e:  # noqa: BLE001
        _err(e)


class StatsIn(BaseModel):
    impressions: int = 0
    reactions: int = 0
    comments: int = 0
    reposts: int = 0
    profile_views: int = 0
    new_followers: int = 0


@app.post("/api/posts/{post_id}/stats")
def post_stats(post_id: int, body: StatsIn):
    db.add_stats(post_id, **body.model_dump())
    return {"ok": True}


@app.get("/api/performance")
def performance():
    return {"posts": db.published_with_stats(100), "learnings": db.list_learnings(50)}


# ── leads ────────────────────────────────────────────────────
@app.get("/api/leads")
def leads(status: str = "", min_score: int = -1, limit: int = 500, type: str = ""):
    return db.list_leads(status or None, limit, None if min_score < 0 else min_score, type or None)


class LeadIn(BaseModel):
    name: str
    title: str | None = None
    company: str | None = None
    location: str | None = None
    profile_url: str | None = None
    notes: str | None = None
    type: str = "customer"


@app.post("/api/leads")
def new_lead(body: LeadIn):
    lid = db.add_lead(**body.model_dump(), source="manual")
    if lid is None:
        _err(ValueError("a lead with that profile URL already exists"))
    return {"id": lid}


@app.post("/api/leads/import")
async def import_leads(file: UploadFile = File(...)):
    with tempfile.NamedTemporaryFile("wb", suffix=".csv", delete=False) as f:
        f.write(await file.read())
        path = f.name
    try:
        added, skipped = db.import_leads_csv(path, source=f"csv:{file.filename}")
    finally:
        os.unlink(path)
    return {"added": added, "skipped": skipped}


class LeadPatch(BaseModel):
    status: str | None = None
    type: str | None = None
    notes: str | None = None
    outreach_note: str | None = None
    followup_msg: str | None = None


@app.patch("/api/leads/{lead_id}")
def patch_lead(lead_id: int, body: LeadPatch):
    fields = body.model_dump(exclude_none=True)
    if fields.get("type") and fields["type"] not in db.LEAD_TYPES:
        _err(ValueError("bad lead type"))
    if fields:
        db.update_lead(lead_id, **fields)
    return {"ok": True}


# ── problem radar ────────────────────────────────────────────
@app.get("/api/problems")
def problems(status: str = ""):
    return db.list_problems(status or None)


class ProblemPatch(BaseModel):
    status: str


@app.patch("/api/problems/{problem_id}")
def patch_problem(problem_id: int, body: ProblemPatch):
    if body.status not in ("new", "validating", "pursuing", "dropped"):
        _err(ValueError("bad status"))
    db.update_problem(problem_id, status=body.status)
    return {"ok": True}


@app.get("/api/signals")
def signals(status: str = "new", limit: int = 100):
    return db.list_signals(status or None, limit)


class SignalIn(BaseModel):
    text: str
    url: str | None = None
    author: str | None = None
    author_url: str | None = None
    where: str | None = "LinkedIn"


@app.post("/api/signals")
def add_signal(body: SignalIn):
    """Manually paste a post (LinkedIn, X, a forum...) for the agent to analyse."""
    if not body.text.strip():
        _err(ValueError("text is required"))
    sid = db.add_signal("manual", body.url or None, body.text.strip().split("\n")[0][:140], body.text,
                        author=body.author, author_url=body.author_url, community=body.where)
    if sid is None:
        _err(ValueError("that URL was already added"))
    return {"id": sid}


# ── career / profile kit ─────────────────────────────────────
@app.get("/api/profile-kit")
def profile_kit():
    return db.get_profile_kit()


class SectionIn(BaseModel):
    content: str


@app.put("/api/profile-kit/{section}")
def put_section(section: str, body: SectionIn):
    if section not in db.PROFILE_SECTIONS:
        _err(ValueError("unknown section"))
    db.save_profile_section(section, body.content)
    return {"ok": True}


# ── agent runs (one at a time, in a background thread) ───────
class Runs:
    def __init__(self):
        self.runs: dict[str, dict] = {}
        self.current: str | None = None
        self.lock = threading.Lock()

    def start(self, task: str, note: str) -> str:
        with self.lock:
            if self.current:
                raise RuntimeError("The agent is already running a task.")
            rid = uuid.uuid4().hex[:8]
            self.runs[rid] = {"id": rid, "task": task, "note": note, "status": "running",
                              "log": [], "started": time.time(), "finished": None}
            self.current = rid
        threading.Thread(target=self._work, args=(rid,), daemon=True).start()
        return rid

    def _work(self, rid: str):
        from . import agent
        run = self.runs[rid]
        try:
            if run["task"] == "collect":       # fetch posts only, no AI
                from . import collectors
                collectors.collect(log=run["log"].append)
            else:
                agent.run(run["task"], run["note"], log=run["log"].append)
            run["status"] = "done"
        except Exception as e:  # noqa: BLE001
            run["log"].append(f"ERROR: {e}")
            run["log"].append(traceback.format_exc(limit=3))
            run["status"] = "error"
        finally:
            run["finished"] = time.time()
            self.current = None


RUNS = Runs()


class RunIn(BaseModel):
    task: str
    note: str = ""


@app.post("/api/agent/run")
def agent_run(body: RunIn):
    if body.task not in ("content", "leads", "insights", "discover", "profile", "collect"):
        _err(ValueError("unknown task"))
    try:
        return {"id": RUNS.start(body.task, body.note)}
    except RuntimeError as e:
        _err(e, 409)


@app.get("/api/agent/runs")
def agent_runs():
    return sorted(RUNS.runs.values(), key=lambda r: r["started"], reverse=True)[:20]


@app.get("/api/agent/runs/{rid}")
def agent_run_get(rid: str):
    if rid not in RUNS.runs:
        _err(ValueError("not found"), 404)
    return RUNS.runs[rid]


# ── auto-publisher: publishes APPROVED posts when their time comes ──
class Scheduler:
    def __init__(self):
        self.state = {"enabled": os.environ.get("LG_AUTOPUBLISH", "1") == "1",
                      "last_check": None, "last_results": []}

    def loop(self):
        while True:
            if self.state["enabled"]:
                try:
                    li.token_status()
                    results = services.publish_due()
                except li.LinkedInError as e:
                    results = [{"error": str(e)}] if db.due_posts() else []
                except Exception as e:  # noqa: BLE001
                    results = [{"error": str(e)}]
                self.state["last_check"] = datetime.now(timezone.utc).isoformat()
                if results:
                    self.state["last_results"] = results
            time.sleep(AUTOPUBLISH_EVERY)


SCHED = Scheduler()


class AutoIn(BaseModel):
    enabled: bool


@app.post("/api/autopublish")
def autopublish(body: AutoIn):
    SCHED.state["enabled"] = body.enabled
    return SCHED.state


def main() -> None:
    import uvicorn
    import webbrowser
    url = f"http://localhost:{PORT}"
    print(f"LinkedIn Growth dashboard → {url}  (Ctrl+C to stop)")
    if os.environ.get("LG_NO_BROWSER") != "1":
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    uvicorn.run(app, host=HOST, port=PORT, log_level="warning")


if __name__ == "__main__":
    main()
