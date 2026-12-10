#!/usr/bin/env python3
"""
Hosted version: deploy this once to a free web host, then just click your
app's URL any time — it shows X's own "Authorize app" screen, and on Accept
it immediately sets your profile picture, banner, display name, and bio.

Uses OAuth 2.0 Authorization Code Flow with PKCE and the X API v2 endpoints
(/2/media/upload, /2/users/me/profile_image, /2/users/me/profile_banner,
/2/users/me) — X retired OAuth 1.0a for apps created on/after Dec 1, 2026,
so the old v1.1 endpoints are no longer usable for new apps.

The picture/banner files live next to this script (profile.jpg, banner.jpg —
replace them with your own before deploying). Display name, bio, and your
app's secret keys come from environment variables you set on the host.
"""

import os
import base64
import hashlib
import secrets
import mimetypes
from pathlib import Path
from urllib.parse import urlencode

import requests
from flask import Flask, redirect, request, Response

app = Flask(__name__)

CLIENT_ID = os.environ["CLIENT_ID"]
CLIENT_SECRET = os.environ["CLIENT_SECRET"]
BIO_TEXT = os.environ.get("BIO_TEXT", "")
DISPLAY_NAME = os.environ.get("DISPLAY_NAME", "")

# Your deployed app's own base URL, e.g. https://my-profile-updater.onrender.com
# (no trailing slash). Must match the callback URL set in developer.x.com.
APP_BASE_URL = os.environ["APP_BASE_URL"].rstrip("/")
REDIRECT_URI = f"{APP_BASE_URL}/callback"

BASE_DIR = Path(__file__).parent
PROFILE_IMAGE_PATH = BASE_DIR / "profile.jpg"
BANNER_IMAGE_PATH = BASE_DIR / "banner.jpg"

SCOPES = "users.read users.write media.write tweet.read"

AUTHORIZE_URL = "https://x.com/i/oauth2/authorize"
TOKEN_URL = "https://api.x.com/2/oauth2/token"
MEDIA_UPLOAD_URL = "https://api.x.com/2/media/upload"
PROFILE_IMAGE_URL = "https://api.x.com/2/users/me/profile_image"
PROFILE_BANNER_URL = "https://api.x.com/2/users/me/profile_banner"
UPDATE_ME_URL = "https://api.x.com/2/users/me"
VERIFY_URL = "https://api.x.com/2/users/me"

# In-memory store of in-flight PKCE verifiers, keyed by state.
# Fine for a single-instance, low-traffic personal tool; not meant to scale.
_pending = {}


def page(body: str, status: int = 200) -> Response:
    html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>X profile updater</title>
<style>body{{font-family:system-ui,sans-serif;max-width:560px;margin:60px auto;padding:0 20px;line-height:1.5}}
a.button{{display:inline-block;padding:12px 20px;background:#1d9bf0;color:#fff;text-decoration:none;border-radius:999px;font-weight:600}}
code{{background:#f2f2f2;padding:2px 6px;border-radius:4px}}</style>
</head><body>{body}</body></html>"""
    return Response(html, status=status, mimetype="text/html")


def _basic_auth_header() -> dict:
    token = base64.b64encode(f"{CLIENT_ID}:{CLIENT_SECRET}".encode()).decode()
    return {"Authorization": f"Basic {token}"}


def _upload_media(session: requests.Session, path: Path) -> str:
    mime_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    with open(path, "rb") as f:
        resp = session.post(
            MEDIA_UPLOAD_URL,
            data={"media_category": "tweet_image", "media_type": mime_type},
            files={"media": (path.name, f, mime_type)},
        )
    if resp.status_code != 200:
        raise RuntimeError(f"{resp.status_code}: {resp.text}")
    return resp.json()["data"]["id"]


@app.route("/")
def index():
    return redirect(f"{APP_BASE_URL}/start")


@app.route("/start")
def start():
    code_verifier = secrets.token_urlsafe(64)[:128]
    code_challenge = base64.urlsafe_b64encode(
        hashlib.sha256(code_verifier.encode()).digest()
    ).decode().rstrip("=")
    state = secrets.token_urlsafe(16)

    _pending[state] = code_verifier

    params = {
        "response_type": "code",
        "client_id": CLIENT_ID,
        "redirect_uri": REDIRECT_URI,
        "scope": SCOPES,
        "state": state,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
    }
    return redirect(f"{AUTHORIZE_URL}?{urlencode(params)}")


@app.route("/callback")
def callback():
    if request.args.get("error"):
        return page(f"<h2>Authorization denied.</h2><p>{request.args.get('error')}</p>")

    code = request.args.get("code")
    state = request.args.get("state")
    code_verifier = _pending.pop(state, None)

    if not code or not code_verifier:
        return page("<h2>Something went wrong.</h2><p>Missing or expired state. Try again from the start.</p>", 400)

    token_resp = requests.post(
        TOKEN_URL,
        headers={
            **_basic_auth_header(),
            "Content-Type": "application/x-www-form-urlencoded",
        },
        data={
            "code": code,
            "grant_type": "authorization_code",
            "client_id": CLIENT_ID,
            "redirect_uri": REDIRECT_URI,
            "code_verifier": code_verifier,
        },
    )
    if token_resp.status_code != 200:
        return page(f"<h2>Could not get an access token.</h2><pre>{token_resp.text}</pre>", 400)

    access_token = token_resp.json()["access_token"]

    session = requests.Session()
    session.headers["Authorization"] = f"Bearer {access_token}"

    verify = session.get(VERIFY_URL)
    if verify.status_code != 200:
        return page(f"<h2>Could not verify credentials.</h2><pre>{verify.text}</pre>", 400)
    handle = verify.json().get("data", {}).get("username")

    results = []

    if PROFILE_IMAGE_PATH.is_file():
        try:
            media_id = _upload_media(session, PROFILE_IMAGE_PATH)
            resp = session.put(PROFILE_IMAGE_URL, json={"media_id": media_id})
            results.append(("Profile picture", resp.status_code == 200, resp.text))
        except Exception as e:
            results.append(("Profile picture", False, str(e)))

    if BANNER_IMAGE_PATH.is_file():
        try:
            media_id = _upload_media(session, BANNER_IMAGE_PATH)
            resp = session.put(PROFILE_BANNER_URL, json={"media_id": media_id})
            results.append(("Banner", resp.status_code == 200, resp.text))
        except Exception as e:
            results.append(("Banner", False, str(e)))

    if BIO_TEXT or DISPLAY_NAME:
        data = {}
        if BIO_TEXT:
            data["description"] = BIO_TEXT[:160]
        if DISPLAY_NAME:
            data["name"] = DISPLAY_NAME[:50]
        resp = session.put(UPDATE_ME_URL, json=data)
        label = " & ".join(
            filter(None, ["Display name" if DISPLAY_NAME else None, "Bio" if BIO_TEXT else None])
        )
        results.append((label, resp.status_code == 200, resp.text))

    failures = [name for name, ok, err in results if not ok]
    if failures:
        rows = "".join(
            f"<li>{name}: {'done' if ok else 'failed — ' + str(err)[:200]}</li>"
            for name, ok, err in results
        )
        return page(f"<h2>Some updates failed, @{handle}</h2><ul>{rows}</ul>", 500)

    html = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Done</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Orbitron:wght@700;900&display=swap">
<style>
  html,body{height:100%;margin:0;background:#000 url('/static/background.gif') center/cover no-repeat;}
  body{display:flex;align-items:center;justify-content:center;}
  .msg{color:#ff2b2b;font-family:"Orbitron","Courier New",monospace;font-size:clamp(20px,5vw,48px);
       font-weight:900;text-align:center;letter-spacing:3px;padding:0 20px;
       text-shadow:0 0 10px rgba(255,0,0,0.8);}
  .msg a{color:#ff2b2b;text-decoration:underline;}
  .msg a:hover{color:#fff;}
</style></head>
<body><div class="msg">$END TO <a href="https://throne.com/celeb" target="_blank" rel="noopener">THRONE.COM/CELEB</a> DRONE</div></body></html>"""
    return Response(html, status=200, mimetype="text/html")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
