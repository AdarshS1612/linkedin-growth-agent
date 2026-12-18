"""Problem Radar collectors: pull public posts where people describe problems.

Every source uses an official/open API:
  Hacker News    -> Algolia HN Search API (no key)
  Reddit         -> Reddit OAuth API, application-only (free app: reddit.com/prefs/apps)
  Stack Exchange -> api.stackexchange.com (no key needed; STACKEXCHANGE_KEY raises quota)
  GitHub         -> REST search API (GITHUB_TOKEN optional, raises rate limit)
LinkedIn and anything else: paste posts in manually (dashboard → Problems → Add signal).
"""
from __future__ import annotations

import html
import os
import re
import time
from datetime import datetime, timedelta, timezone
from typing import Callable

import httpx

from . import db
from .config import load_config

UA = "linkedin-growth-problem-radar/0.1 (personal research)"
Log = Callable[[str], None]


def _since(days: int) -> datetime:
    return datetime.now(timezone.utc) - timedelta(days=days)


def _text(s: str | None) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()


def _iso(ts: float | int | str | None) -> str | None:
    if ts is None:
        return None
    if isinstance(ts, str):
        return ts
    return datetime.fromtimestamp(ts, timezone.utc).replace(microsecond=0).isoformat()


# ── Hacker News ──────────────────────────────────────────────
def hackernews(query: str, days: int, limit: int) -> int:
    r = httpx.get("https://hn.algolia.com/api/v1/search_by_date", timeout=30, headers={"User-Agent": UA},
                  params={"query": query, "tags": "(story,comment,ask_hn)", "hitsPerPage": limit,
                          "numericFilters": f"created_at_i>{int(_since(days).timestamp())}"})
    r.raise_for_status()
    n = 0
    for h in r.json().get("hits", []):
        body = _text(h.get("comment_text") or h.get("story_text"))
        title = h.get("title") or h.get("story_title") or body[:100]
        n += db.add_signal(
            "hackernews", f"https://news.ycombinator.com/item?id={h['objectID']}", title, body,
            author=h.get("author"), author_url=f"https://news.ycombinator.com/user?id={h.get('author')}",
            community="Hacker News", engagement=(h.get("points") or 0) + (h.get("num_comments") or 0),
            posted_at=h.get("created_at"), query=query) is not None
    return n


# ── Reddit ───────────────────────────────────────────────────
_reddit_token: dict = {}


def _reddit_auth() -> str:
    if _reddit_token.get("exp", 0) > time.time() + 60:
        return _reddit_token["token"]
    cid, secret = os.environ.get("REDDIT_CLIENT_ID"), os.environ.get("REDDIT_CLIENT_SECRET")
    if not (cid and secret):
        raise RuntimeError("Reddit skipped: add REDDIT_CLIENT_ID and REDDIT_CLIENT_SECRET to .env "
                           "(create a 'script' app at https://www.reddit.com/prefs/apps)")
    r = httpx.post("https://www.reddit.com/api/v1/access_token", auth=(cid, secret), timeout=30,
                   data={"grant_type": "client_credentials"}, headers={"User-Agent": UA})
    r.raise_for_status()
    _reddit_token.update(token=r.json()["access_token"], exp=time.time() + r.json().get("expires_in", 3600))
    return _reddit_token["token"]


def reddit(query: str, days: int, limit: int, subreddits: list[str]) -> int:
    token = _reddit_auth()
    t = "week" if days <= 7 else "month" if days <= 31 else "year"
    n = 0
    for sub in subreddits or ["all"]:
        r = httpx.get(f"https://oauth.reddit.com/r/{sub}/search", timeout=30,
                      headers={"Authorization": f"Bearer {token}", "User-Agent": UA},
                      params={"q": query, "restrict_sr": 1, "sort": "new", "t": t, "limit": min(limit, 100)})
        if r.status_code == 429:
            time.sleep(5)
            continue
        r.raise_for_status()
        cutoff = _since(days).timestamp()
        for child in r.json().get("data", {}).get("children", []):
            d = child["data"]
            if d.get("created_utc", 0) < cutoff:
                continue
            n += db.add_signal(
                "reddit", "https://www.reddit.com" + d["permalink"], d.get("title"), d.get("selftext"),
                author=d.get("author"), author_url=f"https://www.reddit.com/user/{d.get('author')}",
                community=f"r/{d.get('subreddit')}", engagement=(d.get("score") or 0) + (d.get("num_comments") or 0),
                posted_at=_iso(d.get("created_utc")), query=query) is not None
        time.sleep(1)  # stay well under the free-tier rate limit
    return n


# ── Stack Exchange ───────────────────────────────────────────
def stackexchange(query: str, days: int, limit: int, sites: list[str]) -> int:
    n = 0
    for site in sites:
        params = {"order": "desc", "sort": "creation", "q": query, "site": site, "pagesize": limit,
                  "fromdate": int(_since(days).timestamp()), "filter": "withbody"}
        if os.environ.get("STACKEXCHANGE_KEY"):
            params["key"] = os.environ["STACKEXCHANGE_KEY"]
        r = httpx.get("https://api.stackexchange.com/2.3/search/advanced", params=params, timeout=30,
                      headers={"User-Agent": UA})
        r.raise_for_status()
        data = r.json()
        for q in data.get("items", []):
            owner = q.get("owner", {})
            n += db.add_signal(
                "stackexchange", q.get("link"), _text(q.get("title")), _text(q.get("body")),
                author=owner.get("display_name"), author_url=owner.get("link"), community=site,
                engagement=(q.get("score") or 0) + (q.get("answer_count") or 0) + (q.get("view_count") or 0) // 100,
                posted_at=_iso(q.get("creation_date")), query=query) is not None
        if data.get("backoff"):
            time.sleep(int(data["backoff"]))
    return n


# ── GitHub issues (feature requests / complaints) ────────────
def github(query: str, days: int, limit: int, repos: list[str]) -> int:
    headers = {"Accept": "application/vnd.github+json", "User-Agent": UA}
    if os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    since = _since(days).date().isoformat()
    scopes = [f"repo:{r}" for r in repos] or [""]
    n = 0
    for scope in scopes:
        q = f'"{query}" is:issue created:>{since} {scope}'.strip()
        r = httpx.get("https://api.github.com/search/issues", headers=headers, timeout=30,
                      params={"q": q, "sort": "reactions", "order": "desc", "per_page": min(limit, 100)})
        if r.status_code == 403:
            raise RuntimeError("GitHub rate limit hit; add GITHUB_TOKEN to .env or try later")
        r.raise_for_status()
        for it in r.json().get("items", []):
            repo = it["repository_url"].split("/repos/")[-1]
            n += db.add_signal(
                "github", it["html_url"], it.get("title"), (it.get("body") or "")[:4000],
                author=it["user"]["login"], author_url=it["user"]["html_url"], community=repo,
                engagement=(it.get("reactions", {}).get("total_count") or 0) + (it.get("comments") or 0),
                posted_at=it.get("created_at"), query=query) is not None
        time.sleep(2 if "Authorization" in headers else 7)  # search API: 30/min with token, 10/min without
    return n


def collect(log: Log = print) -> int:
    """Run every enabled collector for every keyword. Returns new signals saved."""
    cfg = load_config().get("discovery", {})
    src, days, limit = cfg.get("sources", {}), int(cfg.get("lookback_days", 30)), int(cfg.get("max_per_query", 25))
    jobs: list[tuple[str, Callable[[str], int]]] = []
    if src.get("hackernews", True):
        jobs.append(("Hacker News", lambda q: hackernews(q, days, limit)))
    if src.get("reddit"):
        jobs.append(("Reddit", lambda q: reddit(q, days, limit, cfg.get("subreddits", []))))
    if src.get("stackexchange"):
        jobs.append(("Stack Exchange", lambda q: stackexchange(q, days, limit, cfg.get("stackexchange_sites", ["softwareengineering"]))))
    if src.get("github"):
        jobs.append(("GitHub", lambda q: github(q, days, limit, cfg.get("github_repos", []))))
    total = 0
    for name, fn in jobs:
        got = 0
        for kw in cfg.get("keywords", []):
            try:
                got += fn(kw)
            except Exception as e:  # noqa: BLE001
                log(f"  {name}: {e}")
                break  # same error will repeat for every keyword
        log(f"  {name}: {got} new posts")
        total += got
    log(f"Collected {total} new posts. {db.signal_counts().get('new', 0)} waiting for analysis.")
    return total
