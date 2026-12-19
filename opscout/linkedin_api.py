"""Thin client for LinkedIn's *official* REST API.

Only uses endpoints a normal developer app gets with the
"Sign In with LinkedIn using OpenID Connect" + "Share on LinkedIn" products:
  scopes: openid profile email w_member_social
No scraping, no cookies, no browser automation.
"""
from __future__ import annotations

import json
import re
import secrets
import threading
import time
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import httpx

from .config import TOKEN_PATH, env

AUTH_URL = "https://www.linkedin.com/oauth/v2/authorization"
TOKEN_URL = "https://www.linkedin.com/oauth/v2/accessToken"
API = "https://api.linkedin.com"
SCOPES = "openid profile email w_member_social"


class LinkedInError(RuntimeError):
    pass


# ── OAuth (one-time, browser-based, you approve on linkedin.com) ──
def login() -> dict:
    """CLI login: runs a one-shot local callback server. (The web app has its own.)"""
    env("LINKEDIN_CLIENT_ID"); env("LINKEDIN_CLIENT_SECRET")
    redirect_uri = env("LINKEDIN_REDIRECT_URI", "http://localhost:8765/callback")
    state = secrets.token_urlsafe(24)
    parsed = urllib.parse.urlparse(redirect_uri)
    result: dict = {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if qs.get("state", [""])[0] != state:
                result["error"] = "state mismatch"
            elif "error" in qs:
                result["error"] = qs.get("error_description", qs["error"])[0]
            else:
                result["code"] = qs.get("code", [""])[0]
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            msg = "LinkedIn connected. You can close this tab." if "code" in result \
                else f"Login failed: {result.get('error')}"
            self.wfile.write(f"<h2>{msg}</h2>".encode())

        def log_message(self, *a):
            pass

    server = HTTPServer((parsed.hostname or "localhost", parsed.port or 8765), Handler)
    t = threading.Thread(target=server.handle_request, daemon=True)
    t.start()

    url = authorize_url(state)
    print(f"Opening browser to authorize LinkedIn...\nIf it doesn't open, visit:\n{url}\n")
    webbrowser.open(url)
    t.join(timeout=300)
    server.server_close()
    if "code" not in result:
        raise LinkedInError(f"OAuth failed: {result.get('error', 'timed out')}")
    return exchange_code(result["code"])


def authorize_url(state: str) -> str:
    return AUTH_URL + "?" + urllib.parse.urlencode({
        "response_type": "code", "client_id": env("LINKEDIN_CLIENT_ID"),
        "redirect_uri": env("LINKEDIN_REDIRECT_URI", "http://localhost:8765/callback"),
        "state": state, "scope": SCOPES,
    })


def exchange_code(code: str) -> dict:
    """Swap an OAuth code for a token, save it, return it."""
    r = httpx.post(TOKEN_URL, data={
        "grant_type": "authorization_code", "code": code,
        "redirect_uri": env("LINKEDIN_REDIRECT_URI", "http://localhost:8765/callback"),
        "client_id": env("LINKEDIN_CLIENT_ID"),
        "client_secret": env("LINKEDIN_CLIENT_SECRET"),
    }, timeout=30)
    if r.status_code != 200:
        raise LinkedInError(f"Token exchange failed: {r.status_code} {r.text}")
    tok = r.json()
    tok["obtained_at"] = int(time.time())

    me = _userinfo(tok["access_token"])
    tok["person_urn"] = f"urn:li:person:{me['sub']}"
    tok["name"] = me.get("name")
    TOKEN_PATH.write_text(json.dumps(tok, indent=2))
    TOKEN_PATH.chmod(0o600)
    return tok


def _load_token() -> dict:
    if not TOKEN_PATH.exists():
        raise LinkedInError("Not connected to LinkedIn. Run: opscout auth")
    tok = json.loads(TOKEN_PATH.read_text())
    expires = tok["obtained_at"] + int(tok.get("expires_in", 0))
    if time.time() > expires - 300:
        raise LinkedInError("LinkedIn token expired (they last ~60 days). Run: opscout auth")
    return tok


def token_status() -> dict:
    tok = _load_token()
    left = tok["obtained_at"] + int(tok.get("expires_in", 0)) - time.time()
    return {"name": tok.get("name"), "person_urn": tok["person_urn"],
            "days_left": round(left / 86400, 1)}


# ── HTTP helpers ─────────────────────────────────────────────
def _headers(token: str, rest: bool = True) -> dict:
    h = {"Authorization": f"Bearer {token}"}
    if rest:
        h["LinkedIn-Version"] = env("LINKEDIN_API_VERSION", "202611")
        h["X-Restli-Protocol-Version"] = "2.0.0"
    return h


def _check(r: httpx.Response) -> httpx.Response:
    if r.status_code >= 400:
        raise LinkedInError(f"LinkedIn API {r.status_code}: {r.text[:500]}")
    return r


def _userinfo(token: str) -> dict:
    return _check(httpx.get(f"{API}/v2/userinfo", headers=_headers(token, rest=False),
                            timeout=30)).json()


def get_profile() -> dict:
    return _userinfo(_load_token()["access_token"])


# ── Post text formatting ─────────────────────────────────────
# The Posts API "commentary" field uses "little text" format: some characters are
# reserved and silently truncate your post if not escaped — "(" is the classic bug.
_RESERVED = re.compile(r"([\\|{}@\[\]()<>*_~])")
_HASHTAG = re.compile(r"(?<![\w#])#(\w+)")


def format_commentary(text: str) -> str:
    out, last = [], 0
    for m in _HASHTAG.finditer(text):
        out.append(_RESERVED.sub(r"\\\1", text[last:m.start()]))
        out.append("{hashtag|\\#|" + m.group(1) + "}")
        last = m.end()
    out.append(_RESERVED.sub(r"\\\1", text[last:]))
    return "".join(out)


# ── Publishing ───────────────────────────────────────────────
def upload_image(path: str | Path) -> str:
    """Upload an image, returns its image URN for use in a post."""
    tok = _load_token()
    h = _headers(tok["access_token"])
    init = _check(httpx.post(
        f"{API}/rest/images?action=initializeUpload", headers=h, timeout=30,
        json={"initializeUploadRequest": {"owner": tok["person_urn"]}},
    )).json()["value"]
    data = Path(path).read_bytes()
    _check(httpx.put(init["uploadUrl"], content=data,
                     headers={"Authorization": f"Bearer {tok['access_token']}"}, timeout=120))
    return init["image"]


def create_post(text: str, image_path: str | None = None, image_alt: str = "",
                article_url: str | None = None, article_title: str | None = None) -> str:
    """Publish a post on your personal profile. Returns the post URN."""
    tok = _load_token()
    body: dict = {
        "author": tok["person_urn"],
        "commentary": format_commentary(text),
        "visibility": "PUBLIC",
        "distribution": {"feedDistribution": "MAIN_FEED", "targetEntities": [],
                         "thirdPartyDistributionChannels": []},
        "lifecycleState": "PUBLISHED",
        "isReshareDisabledByAuthor": False,
    }
    if image_path:
        body["content"] = {"media": {"id": upload_image(image_path), "altText": image_alt[:4000]}}
    elif article_url:
        body["content"] = {"article": {"source": article_url,
                                       "title": article_title or article_url}}
    r = _check(httpx.post(f"{API}/rest/posts", headers=_headers(tok["access_token"]),
                          json=body, timeout=60))
    return r.headers.get("x-restli-id", "")


def delete_post(post_urn: str) -> None:
    tok = _load_token()
    _check(httpx.delete(f"{API}/rest/posts/{urllib.parse.quote(post_urn, safe='')}",
                        headers=_headers(tok["access_token"]), timeout=30))


def post_url(post_urn: str) -> str:
    return f"https://www.linkedin.com/feed/update/{post_urn}/"
