"""Runs the official scraper Docker image, one job at a time."""
import json
import re
import shutil
import subprocess
import threading
import time
import uuid
from collections import deque
from datetime import datetime, timezone

from . import db
from .config import DOCKER_IMAGE, RUNS_DIR
from .health import compute_health
from .parser import parse_csv

_lock = threading.Lock()
_current = {"run_id": None}
INACTIVITY_RE = re.compile(r"^(\d{1,3})(s|m)$")


class RunError(Exception):
    def __init__(self, msg, code=400):
        super().__init__(msg)
        self.code = code


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def docker_ok():
    try:
        r = subprocess.run(["docker", "info"], capture_output=True, timeout=20)
        return r.returncode == 0, (r.stderr or b"").decode(errors="replace").strip()[:300]
    except FileNotFoundError:
        return False, "docker not found on PATH"
    except subprocess.TimeoutExpired:
        return False, "docker info timed out"


def validate(query, depth, email, inactivity):
    query = (query or "").strip()
    if not query or "\n" in query or len(query) > 200:
        raise RunError("Query must be a single non-empty line (max 200 chars).")
    if depth not in (1, 2):
        raise RunError("Depth must be 1 or 2.")
    m = INACTIVITY_RE.match(inactivity or "")
    if not m:
        raise RunError("Exit-on-inactivity must look like 90s or 3m.")
    secs = int(m.group(1)) * (60 if m.group(2) == "m" else 1)
    if not 30 <= secs <= 600:
        raise RunError("Exit-on-inactivity must be between 30s and 10m.")
    return query


def start_run(query, depth, email, inactivity):
    query = validate(query, depth, email, inactivity)
    with _lock:
        if _current["run_id"]:
            raise RunError("A run is already in progress. Wait for it to finish.", 409)
        ok, msg = docker_ok()
        if not ok:
            raise RunError(f"Docker is not available: {msg}. Install/start Docker and retry.", 503)
        run_id = uuid.uuid4().hex[:10]
        _current["run_id"] = run_id
    settings = {"depth": depth, "email": bool(email), "exit_on_inactivity": inactivity,
                "concurrency": 1, "image": DOCKER_IMAGE}
    with db.conn() as c:
        c.execute("INSERT INTO runs(id,query,settings,status,created_at) VALUES(?,?,?,?,?)",
                  (run_id, query, json.dumps(settings), "queued", now()))
    threading.Thread(target=_execute, args=(run_id, query, settings), daemon=True).start()
    return run_id


def build_cmd(run_id, run_dir, settings):
    cmd = ["docker", "run", "--rm", "--name", f"gmaps-probe-{run_id}",
           "-v", "gmaps-playwright-cache:/opt",
           "-v", f"{run_dir / 'queries.txt'}:/queries.txt:ro",
           "-v", f"{run_dir}:/out",
           settings["image"],
           "-input", "/queries.txt", "-results", "/out/results.csv",
           "-depth", str(settings["depth"]), "-c", "1",
           "-exit-on-inactivity", settings["exit_on_inactivity"]]
    if settings["email"]:
        cmd.append("-email")
    return cmd


def _execute(run_id, query, settings):
    run_dir = RUNS_DIR / run_id
    logs = deque(maxlen=200)
    t0 = time.time()
    status, error = "failed", None
    try:
        run_dir.mkdir(parents=True, exist_ok=True)
        run_dir.chmod(0o777)  # container may run as root/other uid
        (run_dir / "queries.txt").write_text(query + "\n")
        db.update_run(run_id, status="running", started_at=now())
        proc = subprocess.Popen(build_cmd(run_id, run_dir, settings), stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, errors="replace")
        last_save = 0
        for line in proc.stdout:
            logs.append(line.rstrip())
            if time.time() - last_save > 2:
                db.update_run(run_id, log="\n".join(logs))
                last_save = time.time()
        rc = proc.wait()
        csv_path = run_dir / "results.csv"
        if rc != 0:
            error = f"scraper container exited with code {rc}"
        elif not csv_path.exists():
            error = "scraper finished but produced no results.csv"
        else:
            status = "done"
    except Exception as e:  # noqa: BLE001
        error = f"{type(e).__name__}: {e}"
    duration = round(time.time() - t0, 1)
    rows, missing = [], []
    if status == "done":
        try:
            res = parse_csv(run_dir / "results.csv")
            rows, missing = res.rows, res.missing_columns
            exp_missing = [m for m in missing if not (m == "emails" and not settings["email"])]
            if exp_missing:
                logs.append(f"[probe] expected columns missing from CSV: {', '.join(exp_missing)}")
            with db.conn() as c:
                c.executemany(
                    "INSERT INTO places(run_id,title,category,address,phone,phone_norm,phone_valid,"
                    "website,review_count,rating,open_hours,email,link) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    [(run_id, r["title"], r["category"], r["address"], r["phone"], r["phone_norm"],
                      r["phone_valid"], r["website"], r["review_count"], r["rating"],
                      r["open_hours"], r["email"], r["link"]) for r in rows])
        except Exception as e:  # noqa: BLE001
            status, error = "failed", f"CSV import failed: {type(e).__name__}: {e}"
    health = compute_health(rows, status, error, duration, missing)
    db.update_run(run_id, status=status, finished_at=now(), error=error, row_count=len(rows),
                  log="\n".join(logs), verdict=health["verdict"], health=health)
    with _lock:
        _current["run_id"] = None


def current_run():
    return _current["run_id"]


def mark_stale_runs():
    with db.conn() as c:
        c.execute("UPDATE runs SET status='failed', error='server restarted during run', "
                  "finished_at=?, verdict='Scraper problem: run interrupted' "
                  "WHERE status IN ('queued','running')", (now(),))


def delete_run(run_id):
    if _current["run_id"] == run_id:
        raise RunError("Run is in progress; wait for it to finish.", 409)
    with db.conn() as c:
        c.execute("DELETE FROM places WHERE run_id=?", (run_id,))
        c.execute("DELETE FROM runs WHERE id=?", (run_id,))
    shutil.rmtree(RUNS_DIR / run_id, ignore_errors=True)
