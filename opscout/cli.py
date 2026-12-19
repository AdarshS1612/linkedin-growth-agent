"""`lg` command line: connect LinkedIn, run the agent, review & approve, outreach."""
from __future__ import annotations

import argparse
import os
import subprocess
import tempfile
import textwrap
from datetime import datetime
from zoneinfo import ZoneInfo

from . import db, linkedin_api as li, services
from .config import load_config


def _local(iso: str | None) -> str:
    if not iso:
        return "unscheduled"
    tz = ZoneInfo(load_config().get("content", {}).get("timezone", "UTC"))
    return datetime.fromisoformat(iso).astimezone(tz).strftime("%a %d %b %H:%M")


def _edit(text: str) -> str:
    editor = os.environ.get("EDITOR", "nano")
    with tempfile.NamedTemporaryFile("w+", suffix=".txt", delete=False) as f:
        f.write(text)
        path = f.name
    subprocess.call([editor, path])
    with open(path, encoding="utf-8") as f:
        new = f.read().strip()
    os.unlink(path)
    return new


def _rule(title: str = "") -> None:
    print(f"\n── {title} " + "─" * max(0, 60 - len(title)))


# ── commands ─────────────────────────────────────────────────
def cmd_web(_):
    from . import web
    web.main()


def cmd_collect(_):
    from . import collectors
    collectors.collect()


def cmd_problems(_):
    for p in db.list_problems(with_evidence=False):
        print(f"#{p['id']:<4} {str(p['opportunity_score'] or '-'):>3}  pain {p['pain'] or '?'}/5  "
              f"{p['mentions']:>2} mentions  {p['status']:<10} {p['title']}")


def cmd_auth(_):
    tok = li.login()
    print(f"Connected as {tok.get('name')} ({tok['person_urn']}).")


def cmd_status(_):
    try:
        s = li.token_status()
        print(f"LinkedIn: {s['name']} — token valid for {s['days_left']} more days")
    except li.LinkedInError as e:
        print(f"LinkedIn: {e}")
    counts = {}
    for p in db.list_posts(limit=10000):
        counts[p["status"]] = counts.get(p["status"], 0) + 1
    print(f"Posts:    {counts or 'none'}")
    print(f"Leads:    {db.lead_funnel() or 'none'}")


def cmd_run(a):
    from . import agent  # imported lazily so other commands work without the API set up
    agent.run(a.task, a.note or "")
    if a.task == "content":
        print("\nNext: review drafts with  opscout review")
    elif a.task == "leads":
        print("\nNext: work through outreach with  opscout outreach")


def cmd_review(_):
    drafts = db.list_posts("draft")
    if not drafts:
        print("No drafts waiting. Generate some with: opscout run content")
        return
    for p in drafts:
        while True:
            _rule(f"Post #{p['id']} · {p['pillar'] or ''} · {p['hook_type'] or ''} · {_local(p['scheduled_for'])}")
            print(p["text"])
            if p["rationale"]:
                print(f"\n  Why: {p['rationale']}")
            if "[" in p["text"] and "]" in p["text"]:
                print("  ⚠ contains [PLACEHOLDERS] — edit before approving")
            choice = input("\n[a]pprove  [e]dit  [r]eject  [t]ime  [s]kip  [q]uit > ").strip().lower()
            if choice == "a":
                db.update_post(p["id"], status="approved")
                print(f"✓ Approved — will publish {_local(p['scheduled_for'])} (via opscout publish-due)")
                break
            if choice == "e":
                p["text"] = _edit(p["text"])
                db.update_post(p["id"], text=p["text"])
                continue
            if choice == "r":
                fb = input("Why? (helps the agent learn) > ").strip()
                db.update_post(p["id"], status="rejected", feedback=fb or None)
                break
            if choice == "t":
                tz = load_config().get("content", {}).get("timezone", "UTC")
                raw = input(f"New time in {tz} (YYYY-MM-DD HH:MM, or 'now') > ").strip()
                when = datetime.now(ZoneInfo("UTC")) if raw == "now" else \
                    datetime.strptime(raw, "%Y-%m-%d %H:%M").replace(tzinfo=ZoneInfo(tz))
                p["scheduled_for"] = when.astimezone(ZoneInfo("UTC")).replace(microsecond=0).isoformat()
                db.update_post(p["id"], scheduled_for=p["scheduled_for"])
                continue
            if choice == "s":
                break
            if choice == "q":
                return


def cmd_publish_due(_):
    results = services.publish_due()
    if not results:
        print("Nothing due.")
    for r in results:
        print(f"#{r['post_id']}: " + (f"published {r.get('url') or ''}" if "urn" in r else f"FAILED {r['error']}"))


def cmd_posts(a):
    for p in db.list_posts(a.status or None, limit=a.limit):
        first = p["text"].splitlines()[0][:70] if p["text"] else ""
        when = p["published_at"] or p["scheduled_for"]
        print(f"#{p['id']:<4} {p['status']:<10} {_local(when):<18} {first}")


def cmd_stats(a):
    db.add_stats(a.post_id, impressions=a.impressions, reactions=a.reactions,
                 comments=a.comments, reposts=a.reposts, profile_views=a.profile_views,
                 new_followers=a.new_followers)
    print(f"Saved stats for post #{a.post_id}.")


def cmd_import(a):
    added, skipped = db.import_leads_csv(a.csv, a.source)
    print(f"Imported {added} leads ({skipped} skipped/duplicates). Next: opscout run leads")


def cmd_outreach(a):
    """Today's manual outreach list: you send each one yourself on LinkedIn."""
    limit = a.limit or load_config().get("outreach", {}).get("daily_connection_limit", 15)
    leads = db.list_leads("scored", limit=limit, min_score=a.min_score)
    if not leads:
        print("No qualified leads waiting. Import some (opscout leads import) and run: opscout run leads")
        return
    print(f"{len(leads)} leads to contact today. Open each profile, send the note, then mark it.")
    for l in leads:
        _rule(f"Lead #{l['id']} · score {l['score']} · {l['name']}")
        print(f"{l['title'] or ''} @ {l['company'] or ''}  {l['location'] or ''}")
        print(f"Profile: {l['profile_url'] or '(no URL)'}")
        print(f"Why:     {l['score_reason']}")
        print("\nConnection note:\n" + textwrap.indent(l["outreach_note"] or "(none)", "  "))
        print("\nFollow-up after they accept:\n" + textwrap.indent(l["followup_msg"] or "(none)", "  "))
        c = input("\n[s]ent  [k]ip  [n]ext  [q]uit > ").strip().lower()
        if c == "s":
            db.update_lead(l["id"], status="sent")
        elif c == "k":
            db.update_lead(l["id"], status="skipped")
        elif c == "q":
            return


def cmd_lead_set(a):
    db.update_lead(a.lead_id, status=a.status)
    print(f"Lead #{a.lead_id} → {a.status}")


def cmd_leads(a):
    for l in db.list_leads(a.status or None, limit=a.limit):
        print(f"#{l['id']:<4} {l['status']:<9} {str(l['score'] or '-'):>3}  {l['name']} — "
              f"{l['title'] or ''} @ {l['company'] or ''}")


def main() -> None:
    p = argparse.ArgumentParser(prog="opscout", description="OpScout: find problems worth building for, the people to build with, and opportunities")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("web", help="open the web dashboard (localhost:8765)").set_defaults(f=cmd_web)
    sub.add_parser("auth", help="connect your LinkedIn account (OAuth)").set_defaults(f=cmd_auth)
    sub.add_parser("status", help="connection + pipeline overview").set_defaults(f=cmd_status)

    r = sub.add_parser("run", help="run the agent")
    r.add_argument("task", choices=["content", "leads", "insights", "discover", "profile"])
    r.add_argument("--note", help="extra instructions, e.g. 'one post about our new launch'")
    r.set_defaults(f=cmd_run)

    sub.add_parser("collect", help="fetch posts for Problem Radar (no AI)").set_defaults(f=cmd_collect)
    sub.add_parser("problems", help="list ranked problems").set_defaults(f=cmd_problems)
    sub.add_parser("review", help="approve / edit / reject drafted posts").set_defaults(f=cmd_review)
    sub.add_parser("publish-due", help="publish approved posts whose time has come (cron this)") \
        .set_defaults(f=cmd_publish_due)

    ps = sub.add_parser("posts", help="list posts")
    ps.add_argument("--status"); ps.add_argument("--limit", type=int, default=30)
    ps.set_defaults(f=cmd_posts)

    st = sub.add_parser("stats", help="record a published post's analytics")
    st.add_argument("post_id", type=int)
    for k in ["impressions", "reactions", "comments", "reposts", "profile_views", "new_followers"]:
        st.add_argument(f"--{k.replace('_', '-')}", dest=k, type=int, default=0)
    st.set_defaults(f=cmd_stats)

    ld = sub.add_parser("leads", help="lead pipeline")
    lsub = ld.add_subparsers(dest="leads_cmd", required=True)
    li_ = lsub.add_parser("import", help="import leads from CSV")
    li_.add_argument("csv"); li_.add_argument("--source", default="csv")
    li_.set_defaults(f=cmd_import)
    ll = lsub.add_parser("list"); ll.add_argument("--status"); ll.add_argument("--limit", type=int, default=50)
    ll.set_defaults(f=cmd_leads)
    ls = lsub.add_parser("set", help="move a lead to a stage")
    ls.add_argument("lead_id", type=int)
    ls.add_argument("status", choices=["new", "scored", "sent", "accepted", "replied",
                                       "meeting", "won", "skipped"])
    ls.set_defaults(f=cmd_lead_set)

    o = sub.add_parser("outreach", help="today's manual outreach list with drafted notes")
    o.add_argument("--limit", type=int); o.add_argument("--min-score", type=int, default=60)
    o.set_defaults(f=cmd_outreach)

    a = p.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
