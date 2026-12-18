# Maps Scraper Probe

> **Test tool only. Google's terms restrict scraping Maps content; do not use this output for outreach or store it long term.**

A small local tool that runs the open-source [gosom/google-maps-scraper](https://github.com/gosom/google-maps-scraper)
(official Docker image) and reports how good its data is for Indian local businesses (e.g. "gyms in Jaipur").
It is **not** a lead system. There is no messaging, calling, email-sending or outreach feature, and none will be added.

Hard limits: one query per run, depth 1 or 2, scraper concurrency 1, one run at a time, no proxies, no grid/area mode,
no scheduling, no queue. The server binds to `127.0.0.1` only.

## Prerequisites
- Python 3.11+
- Docker, installed **and running** (`docker info` must succeed)
  - Linux: `curl -fsSL https://get.docker.com | sudo sh`, then `sudo usermod -aG docker $USER` (log out/in) and `sudo systemctl enable --now docker`
  - macOS: install Docker Desktop and start it (see the scraper repo's "MacOS instructions.md" for Apple-silicon notes)
  - Windows: WSL2 + Docker Desktop (WSL integration on); run everything below inside the WSL shell

## Setup and start
```bash
make run        # or ./run.sh
```
This creates `.venv`, installs `requirements.txt`, copies `.env.example` to `.env` on first run, and starts
the app at http://127.0.0.1:8000. Config (`.env`): `DATA_DIR`, `PORT`, `DOCKER_IMAGE`.
Tests: `make test`.

**Windows:** open a WSL2 terminal, `cd` to the project (keep it inside the Linux filesystem, e.g. `~/probe`, not `/mnt/c`), then `./run.sh`.

## First test run
1. Open http://127.0.0.1:8000. The top-right badge should say "Docker OK".
2. Leave the query as `gyms in Jaipur`, depth `1`, emails off, inactivity `3m`. Click **Start run**.
3. The first run downloads the image and Playwright browser files into the `gmaps-playwright-cache` volume; allow several minutes.
4. When it finishes you get the health panel, a filterable/sortable table, and a CSV download of the filtered rows.

Files per run: `data/runs/<run_id>/results.csv` (raw scraper output) and `queries.txt`. **Delete run and its data** removes the DB rows and that folder.

## What the health metrics mean
| Metric | Meaning |
|---|---|
| Total rows | Places imported from `results.csv` |
| Duplicates | Rows whose phone, or name + address, already appeared in an earlier row |
| Phone / Website / Email / Rating / Opening hours | % of rows where that field is non-empty (email only fills with "Extract emails") |
| Review count present / Reviews 0 or empty | The scraper has a known open issue where `review_count` comes back 0/empty; if ≥50% are 0/empty the verdict says counts look broken |
| Valid Indian phones | % of non-empty phones that normalise to `+91` + 10 digits (mobile 6-9…, or landline with STD code, or 1800 toll-free) |
| Duration / Error | Wall-clock time of the Docker run; scraper/import error if any |
| Verdict | One-line summary: *working*, *partly working* (phone <30% or reviews broken) or *problem* (0 rows / failed) |

Missing or renamed CSV columns are tolerated; the ones not found are listed in the panel and appended to the run log.

## Troubleshooting
- **"Docker is not available"**: Docker isn't installed, the daemon isn't running (`sudo systemctl start docker`, or start Docker Desktop), or your user can't access it (`sudo usermod -aG docker $USER`, re-login).
- **Playwright "target closed" / browser crashes**: see the run log in the UI. Try depth 1, make sure there's enough RAM (~2 GB free), re-run once (first run installs the browser), and `docker pull gosom/google-maps-scraper` for the latest image. Remove a corrupt cache with `docker volume rm gmaps-playwright-cache`. Check the scraper's GitHub issues for the same message.
- **Zero results**: the verdict says "0 rows, see log". Check the log for consent pages/blocks, try a simpler query ("gyms in Jaipur, Rajasthan"), raise inactivity to `5m`, or retry later; Google may be throttling your IP.
