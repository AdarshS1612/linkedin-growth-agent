"""LinkedIn MCP server (stdio).

Use it from Claude Code / Claude Desktop to manage LinkedIn conversationally:
  "draft 3 posts about X for next week", "show my lead pipeline",
  "publish post 12" (only works after you approved it with `opscout review`).

Safety model: Claude can draft, queue, score and analyse freely, but can only
publish posts that YOU approved. There is no tool to approve, DM or connect.
"""
from __future__ import annotations

import json

from mcp.server.mcpserver import MCPServer

from . import db, linkedin_api as li, services
from .config import load_config

mcp = MCPServer("opscout")


def _j(x) -> str:
    return json.dumps(x, indent=2, default=str, ensure_ascii=False)


# ── account ──────────────────────────────────────────────────
@mcp.tool()
def linkedin_status() -> str:
    """Check the LinkedIn connection: who is signed in and days until the token expires."""
    try:
        return _j(li.token_status())
    except li.LinkedInError as e:
        return str(e)


@mcp.tool()
def get_growth_config() -> str:
    """Return the user's growth config: profile, voice, goals, ICP, content pillars, cadence."""
    return _j(load_config())


# ── content queue ────────────────────────────────────────────
@mcp.tool()
def queue_post(text: str, pillar: str = "", hook_type: str = "",
               scheduled_for: str = "", rationale: str = "",
               image_path: str = "", article_url: str = "") -> str:
    """Add a draft LinkedIn post to the approval queue. It is NOT published until the
    user approves it.

    Args:
        text: Full post text, exactly as it should appear (line breaks included).
        pillar: Which content pillar from the config this post belongs to.
        hook_type: Opening style, e.g. contrarian, story, number, question, how-to.
        scheduled_for: ISO-8601 UTC datetime to publish at, e.g. 2027-01-05T03:30:00+00:00.
        rationale: One or two sentences on why this post should perform / attract the ICP.
        image_path: Optional local path to an image to attach.
        article_url: Optional link to attach as an article card.
    """
    pid = db.add_post(text, pillar or None, hook_type or None, scheduled_for or None,
                      rationale or None, image_path or None, article_url or None)
    return f"Queued draft post #{pid} for approval."


@mcp.tool()
def list_posts(status: str = "") -> str:
    """List posts. status: draft | approved | published | rejected | failed (empty = all recent)."""
    return _j(db.list_posts(status or None))


@mcp.tool()
def revise_post(post_id: int, text: str) -> str:
    """Replace the text of a draft or approved post. Approved posts go back to draft
    so the user re-approves the new wording."""
    post = db.get_post(post_id)
    if not post or post["status"] not in ("draft", "approved", "rejected"):
        return f"Post {post_id} can't be revised (missing or already published)."
    db.update_post(post_id, text=text, status="draft")
    return f"Post #{post_id} updated and back in the approval queue."


@mcp.tool()
def publish_post(post_id: int) -> str:
    """Publish an APPROVED post to LinkedIn right now. Fails for unapproved posts."""
    try:
        return _j(services.publish(post_id))
    except Exception as e:  # noqa: BLE001
        return f"Not published: {e}"


# ── performance ──────────────────────────────────────────────
@mcp.tool()
def record_post_stats(post_id: int, impressions: int = 0, reactions: int = 0,
                      comments: int = 0, reposts: int = 0, profile_views: int = 0,
                      new_followers: int = 0) -> str:
    """Record performance numbers for a published post (from LinkedIn's post analytics)."""
    db.add_stats(post_id, impressions=impressions, reactions=reactions, comments=comments,
                 reposts=reposts, profile_views=profile_views, new_followers=new_followers)
    return f"Stats saved for post #{post_id}."


@mcp.tool()
def get_performance() -> str:
    """Published posts with their latest stats, to learn what works."""
    return _j(db.published_with_stats())


@mcp.tool()
def save_learning(text: str) -> str:
    """Save an insight about what works for this audience (used in future content planning)."""
    db.add_learning(text)
    return "Saved."


@mcp.tool()
def get_learnings() -> str:
    """Return saved insights about what content works."""
    return _j(db.list_learnings())


# ── leads ────────────────────────────────────────────────────
@mcp.tool()
def add_lead(name: str, title: str = "", company: str = "", location: str = "",
             profile_url: str = "", source: str = "manual", notes: str = "",
             type: str = "customer") -> str:
    """Add a lead. type: customer | design-partner | investor | mentor | recruiter | community."""
    lid = db.add_lead(name, title or None, company or None, location or None,
                      profile_url or None, source, notes or None, type=type)
    return f"Lead #{lid} added." if lid else "Lead already exists (same profile URL)."


@mcp.tool()
def import_leads(csv_path: str, source: str = "csv") -> str:
    """Import leads from a CSV (LinkedIn's Connections.csv export or name,title,company,... columns)."""
    added, skipped = db.import_leads_csv(csv_path, source)
    return f"Imported {added} leads, skipped {skipped}."


@mcp.tool()
def list_leads(status: str = "", min_score: int = -1, limit: int = 50) -> str:
    """List leads. status: new | scored | sent | accepted | replied | meeting | won | skipped."""
    return _j(db.list_leads(status or None, limit, None if min_score < 0 else min_score))


@mcp.tool()
def update_lead(lead_id: int, score: int = -1, score_reason: str = "",
                outreach_note: str = "", followup_msg: str = "", status: str = "",
                notes: str = "") -> str:
    """Update a lead: ICP score (0-100) + reason, drafted connection note / follow-up DM,
    status, notes. Only non-empty fields are changed."""
    fields = {k: v for k, v in dict(score_reason=score_reason, outreach_note=outreach_note,
                                     followup_msg=followup_msg, status=status,
                                     notes=notes).items() if v}
    if score >= 0:
        fields["score"] = score
    if not fields:
        return "Nothing to update."
    db.update_lead(lead_id, **fields)
    return f"Lead #{lead_id} updated."


@mcp.tool()
def lead_funnel() -> str:
    """Counts of leads per stage."""
    return _j(db.lead_funnel())


# ── problem radar ────────────────────────────────────────────
@mcp.tool()
def list_problems(status: str = "") -> str:
    """Ranked problems found by Problem Radar, with evidence quotes and links.
    status: new | validating | pursuing | dropped (empty = all)."""
    return _j(db.list_problems(status or None))


@mcp.tool()
def add_signal(text: str, url: str = "", author: str = "", where: str = "LinkedIn") -> str:
    """Save a post someone wrote about a problem (e.g. pasted from LinkedIn) for the discover task."""
    sid = db.add_signal("manual", url or None, text.strip().split("\n")[0][:140], text,
                        author=author or None, community=where)
    return f"Saved signal #{sid}." if sid else "Already saved (same URL)."


@mcp.tool()
def set_problem_status(problem_id: int, status: str) -> str:
    """Move a problem to new | validating | pursuing | dropped."""
    db.update_problem(problem_id, status=status)
    return "Updated."


# ── career ───────────────────────────────────────────────────
@mcp.tool()
def get_profile_kit() -> str:
    """The recruiter-ready LinkedIn profile copy (headline, about, experience, skills...)."""
    return _j(db.get_profile_kit())


@mcp.tool()
def save_profile_section(section: str, content: str) -> str:
    """Save a profile kit section: headline | about | experience | skills | featured | settings | outreach."""
    if section not in db.PROFILE_SECTIONS:
        return f"Unknown section; use one of {db.PROFILE_SECTIONS}"
    db.save_profile_section(section, content)
    return "Saved."


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
