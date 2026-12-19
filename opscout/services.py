"""Operations shared by the CLI, the MCP server and the agent."""
from __future__ import annotations

from . import db, linkedin_api as li


def publish(post_id: int) -> dict:
    """Publish one queued post. Refuses anything you haven't approved."""
    post = db.get_post(post_id)
    if not post:
        raise ValueError(f"Post {post_id} not found")
    if post["status"] != "approved":
        raise PermissionError(
            f"Post {post_id} is '{post['status']}'. Only approved posts can be published "
            "— approve it with: opscout review")
    try:
        urn = li.create_post(post["text"], image_path=post["image_path"],
                             article_url=post["article_url"])
    except Exception as e:  # noqa: BLE001
        db.update_post(post_id, status="failed", error=str(e)[:1000])
        raise
    db.update_post(post_id, status="published", linkedin_urn=urn,
                   published_at=db.now_iso(), error=None)
    return {"post_id": post_id, "urn": urn, "url": li.post_url(urn) if urn else None}


def publish_due() -> list[dict]:
    results = []
    for p in db.due_posts():
        try:
            results.append(publish(p["id"]))
        except Exception as e:  # noqa: BLE001
            results.append({"post_id": p["id"], "error": str(e)})
    return results
