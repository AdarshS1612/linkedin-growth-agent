# LinkedIn Growth: MCP server + Claude agent

**[▶ Live demo of the dashboard](https://adarshs1612.github.io/linkedin-growth-agent/)** (sample data in your browser; nothing is posted and no AI is called). Rebuild it with `uv run python demo/build.py`.

Grows your LinkedIn reach and brings you leads, using **only LinkedIn's official API**,
with **you approving everything** before it goes out. Your account stays safe.

```
             ┌───────────── you ─────────────┐
             │ lg review   (approve posts)   │
             │ lg outreach (send notes)      │
             └──────▲───────────────▲────────┘
                    │ drafts        │ qualified leads + notes
┌──────────────┐  ┌─┴───────────────┴─┐   ┌──────────────────────┐
│ Claude Code /│  │  Growth agent     │   │ LinkedIn official API│
│ Desktop      ├─▶│  (lg run ...)     │   │  posts, images,      │
│ via MCP      │  │  SQLite store     ├──▶│  profile             │
└──────────────┘  └───────────────────┘   └──────────────────────┘
                     lg publish-due (cron): publishes APPROVED posts only
```

| Piece | What it does |
|---|---|
| **`lg web`** | **Web dashboard at http://localhost:8765. Everything below is in one page: review queue, outreach list, leads pipeline, agent runs with live output, stats, settings, LinkedIn connect, and auto-publishing** |
| `linkedin-mcp` | MCP server. Lets Claude Code/Desktop queue posts, read stats, manage leads, and publish posts you approved |
| `lg run content` | Agent plans next week, writes posts in your voice, and schedules them into your posting slots |
| `lg run leads` | Agent scores imported leads against your ICP and writes personal connection notes and follow-ups |
| `lg run insights` | Agent studies post stats and saves learnings that steer future content |
| `lg review` | You approve, edit, reject (with feedback) or reschedule each draft |
| `lg publish-due` | Publishes approved posts at their scheduled time (run from cron) |
| `lg outreach` | Today's contact list: profile link, note and follow-up. You send them yourself |

**On purpose, the agent cannot** send connection requests or DMs, approve its own posts, or scrape
LinkedIn. Automating those breaks LinkedIn's User Agreement and gets accounts restricted.

---

## 1. Install

```bash
# uv installs and manages Python for you:
curl -LsSf https://astral.sh/uv/install.sh | sh
git clone https://github.com/AdarshS1612/linkedin-growth-agent.git ~/linkedin-growth
cd ~/linkedin-growth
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
   uv run lg auth          # opens your browser, you approve, done
   uv run lg status
   ```
   The token lasts about 60 days. `lg status` shows how many days are left; run `lg auth` again when it expires.

> Optional: for automatic post analytics, apply for the Community Management API
> (needs LinkedIn review). Until then, record numbers with `lg stats` or tell Claude through MCP.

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
uv run lg web        # opens http://localhost:8765 in your browser
```

| Tab | What you do there |
|---|---|
| Overview | Setup checklist, pipeline numbers, one-click weekly actions |
| Posts | Edit, approve, reject (with feedback), reschedule or publish drafts now |
| Outreach | Today's qualified leads: open the profile, copy the note, mark it sent |
| Leads | Import CSVs, add leads, move them through the stages |
| Agent | Run content, leads or insights tasks with optional instructions and watch live output |
| Insights | Enter post stats and see what the agent has learned |
| Settings | Edit `config.yaml`, connect LinkedIn, toggle auto-publish |

While the dashboard is running it publishes approved posts at their scheduled time,
so you don't need the cron job. It listens on 127.0.0.1 only and rejects cross-site
requests, because it holds your LinkedIn token. Don't expose it to the internet.

## 6. Weekly routine from the terminal (optional; same as the dashboard)

```bash
uv run lg run content                 # Monday: draft the week's posts
uv run lg review                      # approve / edit / reject
uv run lg leads import ~/Downloads/Connections.csv   # or your own CSV
uv run lg run leads                   # score leads + write notes
uv run lg outreach                    # daily: send 10-15 notes yourself
uv run lg stats 12 --impressions 4100 --reactions 88 --comments 23   # 2-3 days after a post
uv run lg run insights                # Friday: learn what worked
```

Steer a run with a one-off note:
`uv run lg run content --note "one post announcing our webinar on Jan 20"`

**Lead sources** (all ToS-safe): LinkedIn's own data export (*Settings → Data privacy →
Get a copy of your data → Connections*), people who comment on or react to your posts (add
them with `lg` or Claude), event attendee lists, your CRM, and Sales Navigator lists you
copy by hand. CSV columns: `name,title,company,location,profile_url,notes`.

## 7. Automate the schedule (cron, if you don't keep the dashboard open)

```bash
crontab -e
# publish approved posts every 15 minutes
*/15 * * * * cd ~/linkedin-growth && ~/.local/bin/uv run lg publish-due >> data/cron.log 2>&1
# draft next week's posts every Sunday at 18:00 (you still approve them)
0 18 * * 0  cd ~/linkedin-growth && ~/.local/bin/uv run lg run content >> data/cron.log 2>&1
```

## 8. Use it from Claude Code (MCP)

```bash
claude mcp add linkedin -- ~/.local/bin/uv --directory ~/linkedin-growth run linkedin-mcp
```

Then ask: *"Draft 2 posts about X for Thursday and Friday"*, *"Show my lead funnel"*,
*"Publish post 14"* (works only after you approve it in `lg review`).

For Claude Desktop, add this to `claude_desktop_config.json`:
```json
{ "mcpServers": { "linkedin": {
  "command": "/Users/YOU/.local/bin/uv",
  "args": ["--directory", "/Users/YOU/linkedin-growth", "run", "linkedin-mcp"] } } }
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
