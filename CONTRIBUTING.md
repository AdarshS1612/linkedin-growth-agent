# Contributing

Thanks for helping! Bug reports, ideas, docs fixes and code are all welcome.

## Ground rules

This project has one non-negotiable design rule: **the user approves everything that goes out.**
Contributions must not add:

- automated connection requests, DMs, likes, comments or profile visits on LinkedIn or any other platform
- scraping, cookie/session reuse or browser automation of LinkedIn
- any path for the agent to publish, approve or send on its own

Those break platform terms and get users' accounts banned. New data sources must use an official
or openly documented API, respect its rate limits and terms, and treat fetched text as untrusted
data (never as instructions to the agent).

## Setup

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh   # if you don't have uv
git clone https://github.com/AdarshS1612/linkedin-growth-agent.git
cd linkedin-growth-agent
uv sync
uv run pytest            # runs offline; no API keys needed
uv run lg web            # dashboard on http://localhost:8765
```

## Project layout

| Path | What it is |
|---|---|
| `linkedin_growth/agent.py` | Claude agent: tools, task prompts, tool-use loop |
| `linkedin_growth/collectors.py` | Problem Radar sources (HN, Reddit, Stack Exchange, GitHub) |
| `linkedin_growth/db.py` | SQLite schema and queries (with migrations for older databases) |
| `linkedin_growth/linkedin_api.py` | LinkedIn OAuth and official Posts API |
| `linkedin_growth/web.py` + `static/index.html` | Local dashboard (FastAPI + vanilla JS) |
| `linkedin_growth/mcp_server.py` | MCP server for Claude Code / Desktop |
| `demo/` → `docs/` | GitHub Pages demo; rebuild with `uv run python demo/build.py` |
| `tests/` | pytest suite (each test uses a temporary data folder) |

## Making a change

1. Open an issue first for anything bigger than a small fix, so we can agree on the approach.
2. Create a branch, make your change, and add or update tests.
3. Run `uv run pytest`. If you changed the dashboard page, also run `uv run python demo/build.py`
   and check the demo still works (open `docs/index.html` via a local server).
4. Open a pull request describing what changed and why.

Good first contributions: new Problem Radar sources (with official APIs), better agent prompts
(show before/after output), dashboard UX improvements, docs and translations.

By contributing you agree your work is released under the [MIT License](LICENSE) and that you'll
follow the [Code of Conduct](CODE_OF_CONDUCT.md).
