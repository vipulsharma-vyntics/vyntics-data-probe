"""Local-only test tool for gosom/google-maps-scraper. No outreach features."""
import csv
import io
import re
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel

from . import db, runner
from .config import DOCKER_IMAGE, PORT, RUNS_DIR

app = FastAPI(title="Maps scraper probe")
STATIC = Path(__file__).parent / "static"


@app.on_event("startup")
def _startup():
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    db.init()
    runner.mark_stale_runs()


class NewRun(BaseModel):
    query: str
    depth: int = 1
    email: bool = False
    exit_on_inactivity: str = "3m"


@app.exception_handler(runner.RunError)
def _run_error(_, e: runner.RunError):
    return JSONResponse({"detail": str(e)}, status_code=e.code)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/favicon.svg")
def favicon():
    return FileResponse(STATIC / "favicon.svg", media_type="image/svg+xml")


@app.get("/favicon.ico", include_in_schema=False)
def favicon_ico():
    return FileResponse(STATIC / "favicon.svg", media_type="image/svg+xml")


@app.get("/app.js")
def appjs():
    return FileResponse(STATIC / "app.js", media_type="application/javascript")


@app.get("/api/config")
def config():
    ok, msg = runner.docker_ok()
    return {"image": DOCKER_IMAGE, "docker_ok": ok, "docker_msg": msg, "current_run": runner.current_run()}


@app.post("/api/runs")
def create_run(body: NewRun):
    return {"id": runner.start_run(body.query, body.depth, body.email, body.exit_on_inactivity)}


def _slim(d):
    d.pop("log", None)
    d.pop("health", None)
    return d


@app.get("/api/runs")
def list_runs():
    with db.conn() as c:
        rows = c.execute("SELECT * FROM runs ORDER BY created_at DESC").fetchall()
    return [_slim(db.run_to_dict(r)) for r in rows]


def _get_run(run_id):
    with db.conn() as c:
        r = c.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
    if not r:
        raise HTTPException(404, "Run not found")
    return db.run_to_dict(r)


@app.get("/api/runs/{run_id}")
def get_run(run_id: str):
    return _get_run(run_id)


@app.delete("/api/runs/{run_id}")
def delete_run(run_id: str):
    _get_run(run_id)
    runner.delete_run(run_id)
    return {"ok": True}


SORTS = {"title": "title", "category": "category", "address": "address", "phone": "phone",
         "website": "website", "rating": "rating", "review_count": "review_count", "email": "email"}


def query_places(run_id, q="", has_phone=False, has_website=False, no_website=False,
                 min_reviews=0, category="", sort="title", order="asc"):
    where, args = ["run_id=?"], [run_id]
    if q:
        where.append("(title LIKE ? OR address LIKE ? OR category LIKE ? OR phone LIKE ? OR website LIKE ?)")
        args += [f"%{q}%"] * 5
    if has_phone:
        where.append("phone != ''")
    if has_website:
        where.append("website != ''")
    if no_website:
        where.append("website = ''")
    if min_reviews:
        where.append("COALESCE(review_count,0) >= ?")
        args.append(min_reviews)
    if category:
        where.append("category LIKE ?")
        args.append(f"%{category}%")
    col = SORTS.get(sort, "title")
    direction = "DESC" if order == "desc" else "ASC"
    sql = (f"SELECT title,category,address,phone,phone_norm,website,rating,review_count,email,open_hours,link "
           f"FROM places WHERE {' AND '.join(where)} ORDER BY ({col} IS NULL OR {col} = '') , {col} {direction}")
    with db.conn() as c:
        return [dict(r) for r in c.execute(sql, args).fetchall()]


@app.get("/api/runs/{run_id}/places")
def places(run_id: str, q: str = "", has_phone: bool = False, has_website: bool = False,
           no_website: bool = False, min_reviews: int = 0, category: str = "",
           sort: str = "title", order: str = "asc"):
    _get_run(run_id)
    return query_places(run_id, q, has_phone, has_website, no_website, min_reviews, category, sort, order)


@app.get("/api/runs/{run_id}/places.csv")
def places_csv(run_id: str, q: str = "", has_phone: bool = False, has_website: bool = False,
               no_website: bool = False, min_reviews: int = 0, category: str = "",
               sort: str = "title", order: str = "asc"):
    _get_run(run_id)
    rows = query_places(run_id, q, has_phone, has_website, no_website, min_reviews, category, sort, order)
    buf = io.StringIO()
    cols = ["title", "category", "address", "phone", "phone_norm", "website", "rating",
            "review_count", "email", "open_hours", "link"]
    w = csv.DictWriter(buf, fieldnames=cols, extrasaction="ignore")
    w.writeheader()
    w.writerows(rows)
    return Response(buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="places_{re.sub(r"[^a-z0-9]", "", run_id)}.csv"'})


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=PORT)
