"""Dashboard API: safety checks and main flows."""
from conftest import H


def test_page_and_status(client):
    assert client.get("/").status_code == 200
    s = client.get("/api/status").json()
    assert s["linkedin"]["connected"] is False


def test_blocks_cross_site_writes_and_foreign_hosts(client):
    assert client.post("/api/posts", json={"text": "x"}).status_code == 403          # no X-LG header
    assert client.get("/api/status", headers={"Host": "evil.example"}).status_code == 403


def test_post_lifecycle(client):
    pid = client.post("/api/posts", json={"text": "Hello"}, headers=H).json()["id"]
    assert client.post(f"/api/posts/{pid}/publish", headers=H).status_code == 400     # not approved
    assert client.patch(f"/api/posts/{pid}", json={"status": "approved"}, headers=H).json()["status"] == "approved"
    # editing an approved post sends it back for re-approval
    assert client.patch(f"/api/posts/{pid}", json={"text": "Edited"}, headers=H).json()["status"] == "draft"
    assert client.patch(f"/api/posts/{pid}", json={"status": "published"}, headers=H).status_code == 400


def test_leads_and_signals(client):
    csv = b"name,title,company,profile_url\nRavi,Founder,Acme,https://linkedin.com/in/ravi\n"
    r = client.post("/api/leads/import", files={"file": ("l.csv", csv, "text/csv")}, headers=H).json()
    assert r == {"added": 1, "skipped": 0}
    assert client.patch("/api/leads/1", json={"type": "boss"}, headers=H).status_code == 400
    assert client.patch("/api/leads/1", json={"type": "design-partner"}, headers=H).status_code == 200
    assert client.post("/api/signals", json={"text": "We do X by hand", "url": "https://a"}, headers=H).status_code == 200
    assert client.post("/api/signals", json={"text": "again", "url": "https://a"}, headers=H).status_code == 400


def test_profile_kit_and_config(client):
    assert client.put("/api/profile-kit/headline", json={"content": "Full Stack"}, headers=H).status_code == 200
    assert client.put("/api/profile-kit/hobbies", json={"content": "x"}, headers=H).status_code == 400
    assert client.get("/api/profile-kit").json()["headline"]["content"] == "Full Stack"
    assert client.put("/api/config", json={"yaml": "a: [broken"}, headers=H).status_code == 400


def test_unknown_agent_task_rejected(client):
    assert client.post("/api/agent/run", json={"task": "spam"}, headers=H).status_code == 400


def test_oauth_callback_rejects_bad_state(client):
    assert client.get("/callback?state=forged&code=x").status_code == 400
