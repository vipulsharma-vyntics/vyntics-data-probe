# Set up this project with Claude Code

This is the quickest way to get the project running. Open VS Code in any folder where you want the project to live, start Claude Code there, and paste the one prompt in section 3. It downloads the project and sets everything up. You need `git` and Claude Code installed first.

## 1. Before you start

- `git` and Claude Code must already be installed. Check with `git --version` and `claude --version`.
- Windows users: do everything inside a WSL2 terminal, in the Linux filesystem such as `~`, not under `/mnt/c`.
- Open VS Code in a folder where the project should be created (for example `~/projects`) and start Claude Code there.

(Manual alternative: `git clone https://github.com/vipulsharma-vyntics/vyntics-data-probe.git`, `cd vyntics-data-probe`, `claude`, then paste the prompt and skip its step 0.)

## 2. Global requirements (installed on your machine, not in the project)

Claude Code will check for these and tell you what is missing. Some need `sudo`, so it will ask before running them.

| Requirement | Why | Check |
|---|---|---|
| Python 3.11 or newer | Runs the app | `python3 --version` |
| `python3-venv` (Debian/Ubuntu only) | Creates `.venv` | `python3 -m venv --help` |
| `make` (optional) | Lets you use `make run`. `./run.sh` works without it | `make --version` |
| Docker, installed **and running** | The app runs the gosom/google-maps-scraper image through Docker | `docker info` |
| Your user allowed to use Docker (Linux) | Otherwise Docker needs sudo | `docker ps` works without sudo |
| Internet access and about 2 GB free RAM | First run pulls the image and browser files, which takes several minutes | n/a |

Docker install:
- **Linux:** `curl -fsSL https://get.docker.com | sudo sh`, then `sudo usermod -aG docker $USER` and log out and in, then `sudo systemctl enable --now docker`
- **macOS:** install Docker Desktop and start it
- **Windows:** WSL2 plus Docker Desktop with WSL integration turned on

Everything else (FastAPI, uvicorn, pytest, httpx) is project-local. It is installed into `.venv` from `requirements.txt` and needs nothing global.

## 3. Prompt to paste into Claude Code

```text
Download, set up and run a project on my machine.

0. Download it. If the current folder is not already this project (no run.sh and README.md for "Maps Scraper Probe"), run `git clone https://github.com/vipulsharma-vyntics/vyntics-data-probe.git` and `cd vyntics-data-probe`. If that folder already exists, use it and run `git pull` instead. Do all further work inside the project folder.
1. Read README.md, run.sh, Makefile and requirements.txt so you know what the project needs.
2. Check the global prerequisites and report each one as OK or MISSING:
   - python3 version (must be 3.11 or newer) and that `python3 -m venv` works
   - docker is installed, the daemon is running (`docker info`), and my user can run it without sudo
   - make (optional)
3. For anything MISSING, tell me the exact install command for my OS and ask me before running anything that needs sudo or changes system settings. Do not install global things silently. If a step needs me to log out and back in (for example the docker group), stop and tell me.
4. Once the prerequisites are fine, run `./run.sh` in the background. It creates .venv, installs requirements.txt, copies .env.example to .env if there is no .env, and starts the app on http://127.0.0.1:8000. Do not edit .env unless I ask.
5. Run the tests with `.venv/bin/python -m pytest -q` and show me the result.
6. Confirm the app responds at http://127.0.0.1:8000 and that the "Docker OK" badge shows (check the health or status endpoint with curl).
7. Pull the scraper image ahead of time so the first run is faster: `docker pull gosom/google-maps-scraper` (read DOCKER_IMAGE from .env in case it differs).
8. Finish with a short summary: what was already installed, what you installed, anything I still need to do, and the URL to open.

Rules: only stop processes you started. Do not use sudo without asking. Do not commit or push anything.
```

## 4. After setup

- Open http://127.0.0.1:8000 and do the first test run described in `README.md` (`gyms in Jaipur`, depth 1).
- Start it later with `make run` or `./run.sh`. Run the tests with `make test`.
- This is a test tool. Google's terms restrict scraping Maps content, so do not use the output for outreach or store it long term (see the note at the top of `README.md`).

## Troubleshooting

See the Troubleshooting section in `README.md`. The usual causes are:
- Docker not running or not accessible. Start it, or add your user to the `docker` group and log in again.
- Python older than 3.11. Install a newer one.
- Port 8000 already in use. Change `PORT` in `.env`.
