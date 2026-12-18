"""Database, formatting, publishing guard and agent wiring (no network, no API keys)."""
import pytest


def test_post_text_is_escaped_for_linkedin():
    from linkedin_growth.linkedin_api import format_commentary
    out = format_commentary("Lessons (part 1) #DevOps, mail me@x.com")
    assert r"\(part 1\)" in out                 # unescaped "(" silently truncates posts
    assert "{hashtag|\\#|DevOps}" in out        # hashtags become real hashtags
    assert r"me\@x.com" in out


def test_only_approved_posts_can_be_published():
    from linkedin_growth import db, services
    pid = db.add_post("hello")
    with pytest.raises(PermissionError):
        services.publish(pid)


def test_lead_import_handles_linkedin_export_and_dedupes(tmp_path):
    from linkedin_growth import db
    csv = tmp_path / "Connections.csv"
    csv.write_text("Notes:\n\"export notes\"\n\nFirst Name,Last Name,URL,Company,Position\n"
                   "Asha,Rao,https://linkedin.com/in/asha,Acme,CTO\n"
                   "Asha,Rao,https://linkedin.com/in/asha,Acme,CTO\n")
    assert db.import_leads_csv(csv) == (1, 1)
    lead = db.list_leads()[0]
    assert (lead["name"], lead["title"], lead["type"]) == ("Asha Rao", "CTO", "customer")


def test_lead_types():
    from linkedin_growth import db
    db.add_lead("Investor", type="investor")
    db.add_lead("Unknown type falls back", type="nonsense")
    assert [l["name"] for l in db.list_leads(type="investor")] == ["Investor"]
    assert db.list_leads(type="customer")[0]["name"] == "Unknown type falls back"


def test_problem_with_evidence():
    from linkedin_growth import db
    sid = db.add_signal("hackernews", "https://news.ycombinator.com/item?id=1", "t", "we do this by hand")
    assert db.add_signal("hackernews", "https://news.ycombinator.com/item?id=1", "t", "dup") is None
    pid = db.add_problem("Manual work", pain=4, opportunity_score=70)
    db.link_signal(pid, sid, "we do this by hand")
    p = db.list_problems()[0]
    assert p["mentions"] == 1 and p["evidence"][0]["quote"] == "we do this by hand"
    assert db.get_signal(sid)["status"] == "linked"


def test_old_database_is_migrated(isolated_data):
    import sqlite3
    conn = sqlite3.connect(isolated_data / "linkedin.db")
    conn.execute("CREATE TABLE leads (id INTEGER PRIMARY KEY, name TEXT NOT NULL, title TEXT, company TEXT,"
                 " location TEXT, profile_url TEXT UNIQUE, source TEXT, notes TEXT, score INTEGER,"
                 " score_reason TEXT, outreach_note TEXT, followup_msg TEXT,"
                 " status TEXT NOT NULL DEFAULT 'new', updated_at TEXT NOT NULL, created_at TEXT NOT NULL)")
    conn.commit(); conn.close()
    from linkedin_growth import db
    db.add_lead("After migration", type="mentor", source_url="https://x")
    assert db.list_leads()[0]["type"] == "mentor"


def test_agent_tools_and_prompts_build():
    from linkedin_growth import agent
    from linkedin_growth.config import load_config
    cfg = load_config()
    for task in agent.TASKS:
        assert agent.TASKS[task](cfg)
        assert agent.TASK_TOOLS[task]
    # the agent must never get a way to publish, approve or message
    names = {t.name for t in agent.TOOLS}
    assert not names & {"publish_post", "approve_post", "send_message", "connect"}
    schema = agent.save_problem.to_dict()["input_schema"]["properties"]["signal_ids"]
    assert schema["type"] == "array"


def test_posting_slots_respect_config():
    from datetime import datetime
    from linkedin_growth import agent
    cfg = {"content": {"timezone": "UTC", "posting_time": "09:00", "posting_days": ["Mon"], "posts_per_week": 2}}
    slots = agent.posting_slots(cfg)
    assert len(slots) == 2
    assert all(datetime.fromisoformat(s).weekday() == 0 for s in slots)
