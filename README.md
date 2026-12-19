# OpScout

**Your AI opportunity scout.** Find problems worth building for, the people to build with, and the
opportunities (customers, funding, jobs) that come from showing your work.

[![CI](https://github.com/AdarshS1612/opscout/actions/workflows/ci.yml/badge.svg)](https://github.com/AdarshS1612/opscout/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)

**[▶ Live demo of the dashboard](https://adarshs1612.github.io/opscout/)** (sample data in your browser; nothing is posted and no AI is called; try the Problems and Career tabs). Rebuild it with `uv run python demo/build.py`.

One local tool for four jobs, with **you approving everything** that goes out:

1. **Find real problems worth building a product for** (Problem Radar): collects public posts from
   Hacker News, Reddit, Stack Exchange and GitHub (plus posts you paste from LinkedIn), and has
   Claude group them into ranked problems, each with quotes, willingness-to-pay evidence and a validation plan.
2. **Connect with the right people**: customers, design partners, investors, mentors, recruiters
   and communities, each with its own scoring and message style. You send every message yourself.
3. **Grow your LinkedIn reach**: posts in your voice, published through LinkedIn's official API.
4. **Get found by recruiters**: a recruiter-ready profile kit (headline, About, experience, skills,
   Open to Work settings) for your target roles.

```
             ┌───────────── you ─────────────┐
             │ opscout review   (approve posts)   │
             │ opscout outreach (send notes)      │
             └──────▲───────────────▲────────┘
                    │ drafts        │ qualified leads + notes
┌──────────────┐  ┌─┴───────────────┴─┐   ┌──────────────────────┐
│ Claude Code /│  │  Growth agent     │   │ LinkedIn official API│
│ Desktop      ├─▶│  (opscout run ...)     │   │  posts, images,      │
│ via MCP      │  │  SQLite store     ├──▶│  profile             │
└──────────────┘  └───────────────────┘   └──────────────────────┘
                     opscout publish-due (cron): publishes APPROVED posts only
```

| Piece | What it does |
|---|---|
| **`opscout web`** | **Web dashboard at http://localhost:8765. Everything below is in one page: review queue, outreach list, leads pipeline, agent runs with live output, stats, settings, LinkedIn connect, and auto-publishing** |
| `opscout-mcp` | MCP server. Lets Claude Code/Desktop queue posts, read stats, manage leads, and publish posts you approved |
| `opscout run content` | Agent plans next week, writes posts in your voice, and schedules them into your posting slots |
| `opscout run leads` | Agent scores imported leads against your ICP and writes personal connection notes and follow-ups |
| `opscout run insights` | Agent studies post stats and saves learnings that steer future content |
| `opscout run discover` | Collects posts from your sources, then finds, groups and ranks real problems, and saves people worth interviewing as leads |
| `opscout collect` | Collects posts only (no AI, free) |
| `opscout run profile` | Writes your recruiter-ready LinkedIn profile kit |
| `opscout review` | You approve, edit, reject (with feedback) or reschedule each draft |
| `opscout publish-due` | Publishes approved posts at their scheduled time (run from cron) |
| `opscout outreach` | Today's contact list: profile link, note and follow-up. You send them yourself |

**On purpose, the agent cannot** send connection requests or DMs, approve its own posts, or scrape
LinkedIn. Automating those breaks LinkedIn's User Agreement and gets accounts restricted.

---

## 1. Install

```bash
# uv installs and manages Python for you:
curl -LsSf https://astral.sh/uv/install.sh | sh
git clone https://github.com/AdarshS1612/opscout.git ~/opscout
cd ~/opscout
uv sync                       # creates .venv, installs Python and dependencies
cp .env.example .env
```

## 2. Create the LinkedIn app (one time, about 10 minutes)

1. Go to https://www.linkedin.com/developers/apps and click **Create app**. It needs a LinkedIn
   Company Page to associate with; any page you admin works, including a small personal-brand page.
2. Open the **Products** tab and request **"Sign In with LinkedIn using OpenID Connect"** and
   **"Share on LinkedIn"** (both are usually approved instantly).
3. Open the **Auth** tab and add the redirect URL `http://localhost:8765/callback`.
4. Copy the **Client ID** and **Client Secret** into `.env`.
5. Connect your account:
   ```bash
   uv run opscout auth          # opens your browser, you approve, done
   uv run opscout status
   ```
   The token lasts about 60 days. `opscout status` shows how many days are left; run `opscout auth` again when it expires.

> Optional: for automatic post analytics, apply for the Community Management API
> (needs LinkedIn review). Until then, record numbers with `opscout stats` or tell Claude through MCP.

## 3. Connect Claude

```bash
ant auth login          # browser sign-in to the Claude Console (or set ANTHROPIC_API_KEY in .env)
```

## 4. Configure your goals and ICP

Edit **`config.yaml`**: your voice, example posts, goals, **ICP** (titles, industries, regions,
pain points, offer), content pillars, posting days and times, and daily outreach limit.
Everything is configurable, and the agent re-reads it on every run.

## 5. Open the dashboard

```bash
uv run opscout web        # opens http://localhost:8765 in your browser
```

| Tab | What you do there |
|---|---|
| Overview | Setup checklist, pipeline numbers, one-click weekly actions |
| Posts | Edit, approve, reject (with feedback), reschedule or publish drafts now |
| Problems | Ranked problems with evidence quotes and validation plans; paste posts you found |
| Outreach | Today's qualified leads by type: open the profile, copy the message, mark it sent |
| Leads | Import CSVs, add leads, move them through the stages |
| Agent | Run content, leads or insights tasks with optional instructions and watch live output |
| Career | Your profile kit with copy buttons; replace [PLACEHOLDERS], then paste into LinkedIn |
| Insights | Enter post stats and see what the agent has learned |
| Settings | Edit `config.yaml`, connect LinkedIn, toggle auto-publish |

While the dashboard is running it publishes approved posts at their scheduled time,
so you don't need the cron job. It listens on 127.0.0.1 only and rejects cross-site
requests, because it holds your LinkedIn token. Don't expose it to the internet.

## 6. Problem Radar sources

Edit `discovery` in Settings: what problems you're looking for (`focus`), search phrases
(`keywords`), subreddits, Stack Exchange sites and GitHub repos. Pair a topic with a pain phrase,
like `"agency invoicing" manual`, for better hits.

| Source | Setup |
|---|---|
| Hacker News | None |
| Stack Exchange | None (optional `STACKEXCHANGE_KEY` raises the quota) |
| GitHub issues | None (optional `GITHUB_TOKEN` with no scopes raises the rate limit) |
| Reddit | Create a "script" app at reddit.com/prefs/apps and add `REDDIT_CLIENT_ID`/`REDDIT_CLIENT_SECRET` to `.env`. Free for personal research; commercial use needs Reddit's approval |
| LinkedIn, X, forums, call notes | Paste them in Problems → "+ Paste a post" (LinkedIn has no search API) |

Respect each community: talk to people about their problem, don't pitch in their threads.

## 7. Weekly routine from the terminal (optional; same as the dashboard)

```bash
uv run opscout run content                 # Monday: draft the week's posts
uv run opscout review                      # approve / edit / reject
uv run opscout leads import ~/Downloads/Connections.csv   # or your own CSV
uv run opscout run leads                   # score leads + write notes
uv run opscout outreach                    # daily: send 10-15 notes yourself
uv run opscout stats 12 --impressions 4100 --reactions 88 --comments 23   # 2-3 days after a post
uv run opscout run insights                # Friday: learn what worked
```

Steer a run with a one-off note:
`uv run opscout run content --note "one post announcing our webinar on Jan 20"`

**Lead sources** (all ToS-safe): LinkedIn's own data export (*Settings → Data privacy →
Get a copy of your data → Connections*), people who comment on or react to your posts (add
them with `lg` or Claude), event attendee lists, your CRM, and Sales Navigator lists you
copy by hand. CSV columns: `name,title,company,location,profile_url,notes`.

## 8. Automate the schedule (cron, if you don't keep the dashboard open)

```bash
crontab -e
# publish approved posts every 15 minutes
*/15 * * * * cd ~/opscout && ~/.local/bin/uv run opscout publish-due >> data/cron.log 2>&1
# draft next week's posts every Sunday at 18:00 (you still approve them)
0 18 * * 0  cd ~/opscout && ~/.local/bin/uv run opscout run content >> data/cron.log 2>&1
```

## 9. Use it from Claude Code (MCP)

```bash
claude mcp add linkedin -- ~/.local/bin/uv --directory ~/opscout run opscout-mcp
```

Then ask: *"Draft 2 posts about X for Thursday and Friday"*, *"Show my lead funnel"*,
*"Publish post 14"* (works only after you approve it in `opscout review`).

For Claude Desktop, add this to `claude_desktop_config.json`:
```json
{ "mcpServers": { "linkedin": {
  "command": "/Users/YOU/.local/bin/uv",
  "args": ["--directory", "/Users/YOU/opscout", "run", "opscout-mcp"] } } }
```

---

### Notes
- **Model**: `claude-opus-5-5` with adaptive thinking (set in `config.yaml`). If Claude
  declines a request, server-side fallback re-runs it on a fallback model automatically.
- **Hosting**: the agent loop runs on your machine through the Claude Messages API, because
  it reads and writes your local SQLite queue and needs your approval step. It could move to
  Anthropic-hosted Managed Agents later if you want it running without your laptop on.
- **Text formatting**: LinkedIn silently truncates posts at unescaped `(`, `)`, `[` and similar characters.
  `linkedin_api.format_commentary` escapes them and turns `#tags` into real hashtags.
- **API version**: if LinkedIn returns "version not active", set `LINKEDIN_API_VERSION` in
  `.env` to a recent `YYYYMM`.
- Data lives in `data/` (SQLite and your OAuth token). It is git-ignored; keep it private.

---

## Contributing

Contributions are welcome: new Problem Radar sources, better prompts, dashboard improvements,
docs. Read [CONTRIBUTING.md](CONTRIBUTING.md) first. The one hard rule is that nothing gets
published, sent or approved without the user. Run the tests with `uv run pytest` (offline, no API keys).

Security issues: see [SECURITY.md](SECURITY.md). Please report them privately.

## License

[MIT](LICENSE) © 2026 Adarsh Suryawanshi

## Disclaimer

This is an independent open-source project, not affiliated with or endorsed by LinkedIn, Reddit,
Stack Exchange, GitHub, Y Combinator or Anthropic. It uses only official or openly documented APIs.
You're responsible for following each platform's terms of use, including their rules on automation,
data use and commercial use. Use it to have real conversations, not to spam.
