r"""SQLite store: post queue, published posts + stats, leads, learnings.

Post status flow:  draft -> approved -> published
                         \-> rejected          (or failed on publish error)
Lead status flow:  new -> scored -> sent -> accepted -> replied -> meeting / won
                                \-> skipped
"""
from __future__ import annotations

import csv
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

from .config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS posts (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    text          TEXT NOT NULL,
    pillar        TEXT,
    hook_type     TEXT,
    image_path    TEXT,
    article_url   TEXT,
    scheduled_for TEXT,              -- ISO-8601 UTC
    status        TEXT NOT NULL DEFAULT 'draft',
    rationale     TEXT,              -- why the agent wrote it
    feedback      TEXT,              -- your notes when rejecting/editing
    linkedin_urn  TEXT,
    published_at  TEXT,
    error         TEXT,
    created_at    TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS post_stats (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    post_id       INTEGER NOT NULL REFERENCES posts(id),
    impressions   INTEGER, reactions INTEGER, comments INTEGER,
    reposts       INTEGER, profile_views INTEGER, new_followers INTEGER,
    recorded_at   TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS leads (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL,
    title         TEXT, company TEXT, location TEXT,
    profile_url   TEXT UNIQUE,
    source        TEXT,              -- csv import, commented on post, manual...
    notes         TEXT,              -- anything you know (their recent post etc.)
    score         INTEGER,           -- 0-100 ICP fit
    score_reason  TEXT,
    outreach_note TEXT,              -- connection note drafted by agent
    followup_msg  TEXT,              -- first DM after acceptance
    status        TEXT NOT NULL DEFAULT 'new',
    updated_at    TEXT NOT NULL,
    created_at    TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS learnings (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    text          TEXT NOT NULL,
    created_at    TEXT NOT NULL
);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def rows(cur) -> list[dict]:
    return [dict(r) for r in cur.fetchall()]


# ── posts ────────────────────────────────────────────────────
def add_post(text: str, pillar: str | None = None, hook_type: str | None = None,
             scheduled_for: str | None = None, rationale: str | None = None,
             image_path: str | None = None, article_url: str | None = None) -> int:
    with connect() as c:
        cur = c.execute(
            "INSERT INTO posts (text, pillar, hook_type, scheduled_for, rationale,"
            " image_path, article_url, created_at) VALUES (?,?,?,?,?,?,?,?)",
            (text, pillar, hook_type, scheduled_for, rationale, image_path,
             article_url, now_iso()),
        )
        return cur.lastrowid


def get_post(post_id: int) -> dict | None:
    with connect() as c:
        r = c.execute("SELECT * FROM posts WHERE id=?", (post_id,)).fetchone()
        return dict(r) if r else None


def list_posts(status: str | None = None, limit: int = 50) -> list[dict]:
    with connect() as c:
        if status:
            return rows(c.execute(
                "SELECT * FROM posts WHERE status=? ORDER BY COALESCE(scheduled_for, created_at) LIMIT ?",
                (status, limit)))
        return rows(c.execute("SELECT * FROM posts ORDER BY id DESC LIMIT ?", (limit,)))


def update_post(post_id: int, **fields) -> None:
    if not fields:
        return
    cols = ", ".join(f"{k}=?" for k in fields)
    with connect() as c:
        c.execute(f"UPDATE posts SET {cols} WHERE id=?", (*fields.values(), post_id))


def due_posts() -> list[dict]:
    with connect() as c:
        return rows(c.execute(
            "SELECT * FROM posts WHERE status='approved' AND "
            "(scheduled_for IS NULL OR scheduled_for <= ?) ORDER BY scheduled_for",
            (now_iso(),)))


def add_stats(post_id: int, **metrics) -> None:
    keys = ["impressions", "reactions", "comments", "reposts", "profile_views", "new_followers"]
    with connect() as c:
        c.execute(
            f"INSERT INTO post_stats (post_id, {', '.join(keys)}, recorded_at) "
            f"VALUES (?, {', '.join('?' for _ in keys)}, ?)",
            (post_id, *[metrics.get(k) for k in keys], now_iso()),
        )


def published_with_stats(limit: int = 30) -> list[dict]:
    """Published posts joined with their most recent stats snapshot."""
    with connect() as c:
        return rows(c.execute(
            """SELECT p.id, p.text, p.pillar, p.hook_type, p.published_at,
                      s.impressions, s.reactions, s.comments, s.reposts,
                      s.profile_views, s.new_followers
               FROM posts p
               LEFT JOIN post_stats s ON s.id = (
                   SELECT id FROM post_stats WHERE post_id = p.id ORDER BY id DESC LIMIT 1)
               WHERE p.status = 'published'
               ORDER BY p.published_at DESC LIMIT ?""", (limit,)))


# ── leads ────────────────────────────────────────────────────
def add_lead(name: str, title: str | None = None, company: str | None = None,
             location: str | None = None, profile_url: str | None = None,
             source: str | None = None, notes: str | None = None) -> int | None:
    with connect() as c:
        try:
            cur = c.execute(
                "INSERT INTO leads (name, title, company, location, profile_url, source,"
                " notes, updated_at, created_at) VALUES (?,?,?,?,?,?,?,?,?)",
                (name, title, company, location, profile_url or None, source, notes,
                 now_iso(), now_iso()),
            )
            return cur.lastrowid
        except sqlite3.IntegrityError:
            return None  # duplicate profile_url


def import_leads_csv(path: str | Path, source: str = "csv") -> tuple[int, int]:
    """Import a CSV. Understands LinkedIn's own 'Connections.csv' data export
    (First Name, Last Name, URL, Company, Position) and simple custom CSVs
    (name, title, company, location, profile_url, notes)."""
    added = skipped = 0
    with open(path, encoding="utf-8-sig") as f:
        # LinkedIn's export has a few "Notes:" lines before the real header.
        lines = f.readlines()
    start = next((i for i, l in enumerate(lines)
                  if "First Name" in l or l.lower().startswith("name")), 0)
    for r in csv.DictReader(lines[start:]):
        r = {(k or "").strip().lower(): (v or "").strip() for k, v in r.items()}
        name = r.get("name") or f"{r.get('first name', '')} {r.get('last name', '')}".strip()
        if not name:
            skipped += 1
            continue
        lead_id = add_lead(
            name=name,
            title=r.get("title") or r.get("position"),
            company=r.get("company"),
            location=r.get("location"),
            profile_url=r.get("profile_url") or r.get("url"),
            source=source,
            notes=r.get("notes"),
        )
        added += lead_id is not None
        skipped += lead_id is None
    return added, skipped


def list_leads(status: str | None = None, limit: int = 50, min_score: int | None = None) -> list[dict]:
    q, args = "SELECT * FROM leads WHERE 1=1", []
    if status:
        q += " AND status=?"; args.append(status)
    if min_score is not None:
        q += " AND score>=?"; args.append(min_score)
    q += " ORDER BY COALESCE(score, -1) DESC, id LIMIT ?"; args.append(limit)
    with connect() as c:
        return rows(c.execute(q, args))


def update_lead(lead_id: int, **fields) -> None:
    fields["updated_at"] = now_iso()
    cols = ", ".join(f"{k}=?" for k in fields)
    with connect() as c:
        c.execute(f"UPDATE leads SET {cols} WHERE id=?", (*fields.values(), lead_id))


def lead_funnel() -> dict:
    with connect() as c:
        return {r["status"]: r["n"] for r in c.execute(
            "SELECT status, COUNT(*) n FROM leads GROUP BY status")}


# ── learnings ────────────────────────────────────────────────
def add_learning(text: str) -> None:
    with connect() as c:
        c.execute("INSERT INTO learnings (text, created_at) VALUES (?,?)", (text, now_iso()))


def list_learnings(limit: int = 30) -> list[dict]:
    with connect() as c:
        return rows(c.execute("SELECT * FROM learnings ORDER BY id DESC LIMIT ?", (limit,)))
