#!/usr/bin/env python3
"""
Hosted version: deploy this once to a free web host, then just click your
app's URL any time — it shows Twitter's own "Authorize app" screen, and on
Accept it immediately sets your profile picture, banner, and bio.

The picture/banner files live next to this script (profile.jpg, banner.jpg —
replace them with your own before deploying). The bio text and your app's
secret keys come from environment variables you set on the host.
"""

import os
import mimetypes
from pathlib import Path

from flask import Flask, redirect, request, Response
from requests_oauthlib import OAuth1Session

app = Flask(__name__)

CONSUMER_KEY = os.environ["CONSUMER_KEY"]
CONSUMER_SECRET = os.environ["CONSUMER_SECRET"]
BIO_TEXT = os.environ.get("BIO_TEXT", "")
DISPLAY_NAME = os.environ.get("DISPLAY_NAME", "")

# Your deployed app's own base URL, e.g. https://my-profile-updater.onrender.com
# (no trailing slash). Must match the callback URL set in developer.x.com.
APP_BASE_URL = os.environ["APP_BASE_URL"].rstrip("/")

BASE_DIR = Path(__file__).parent
PROFILE_IMAGE_PATH = BASE_DIR / "profile.jpg"
BANNER_IMAGE_PATH = BASE_DIR / "banner.jpg"

REQUEST_TOKEN_URL = "https://api.twitter.com/oauth/request_token"
AUTHORIZE_URL = "https://api.twitter.com/oauth/authorize"
ACCESS_TOKEN_URL = "https://api.twitter.com/oauth/access_token"

UPDATE_PROFILE_IMAGE_URL = "https://api.twitter.com/1.1/account/update_profile_image.json"
UPDATE_PROFILE_BANNER_URL = "https://api.twitter.com/1.1/account/update_profile_banner.json"
UPDATE_PROFILE_URL = "https://api.twitter.com/1.1/account/update_profile.json"
VERIFY_CREDENTIALS_URL = "https://api.twitter.com/1.1/account/verify_credentials.json"

# In-memory store of in-flight request-token secrets, keyed by oauth_token.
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


@app.route("/")
def index():
    return page(
        "<h2>Update my X profile</h2>"
        "<p>Clicking below takes you to X's own authorization screen. "
        "Click <strong>Authorize app</strong> there and this will immediately "
        "set your profile picture, banner, and bio to the configured values.</p>"
        f'<p><a class="button" href="{APP_BASE_URL}/start">Update my profile</a></p>'
    )


@app.route("/start")
def start():
    oauth = OAuth1Session(
        CONSUMER_KEY,
        client_secret=CONSUMER_SECRET,
        callback_uri=f"{APP_BASE_URL}/callback",
    )
    fetch_response = oauth.fetch_request_token(REQUEST_TOKEN_URL)
    oauth_token = fetch_response.get("oauth_token")
    oauth_token_secret = fetch_response.get("oauth_token_secret")

    _pending[oauth_token] = oauth_token_secret

    authorization_url = oauth.authorization_url(AUTHORIZE_URL)
    return redirect(authorization_url)


@app.route("/callback")
def callback():
    if request.args.get("denied"):
        return page("<h2>Authorization denied.</h2><p>Nothing was changed.</p>")

    oauth_token = request.args.get("oauth_token")
    oauth_verifier = request.args.get("oauth_verifier")

    oauth_token_secret = _pending.pop(oauth_token, None)
    if not oauth_token_secret or not oauth_verifier:
        return page("<h2>Something went wrong.</h2><p>Missing or expired token. Try again from the start.</p>", 400)

    oauth = OAuth1Session(
        CONSUMER_KEY,
        client_secret=CONSUMER_SECRET,
        resource_owner_key=oauth_token,
        resource_owner_secret=oauth_token_secret,
        verifier=oauth_verifier,
    )
    access_response = oauth.fetch_access_token(ACCESS_TOKEN_URL)

    session = OAuth1Session(
        CONSUMER_KEY,
        client_secret=CONSUMER_SECRET,
        resource_owner_key=access_response.get("oauth_token"),
        resource_owner_secret=access_response.get("oauth_token_secret"),
    )

    verify = session.get(VERIFY_CREDENTIALS_URL)
    if verify.status_code != 200:
        return page(f"<h2>Could not verify credentials.</h2><pre>{verify.text}</pre>", 400)
    handle = verify.json().get("screen_name")

    results = []

    if PROFILE_IMAGE_PATH.is_file():
        mime_type = mimetypes.guess_type(PROFILE_IMAGE_PATH.name)[0] or "application/octet-stream"
        with open(PROFILE_IMAGE_PATH, "rb") as f:
            resp = session.post(
                UPDATE_PROFILE_IMAGE_URL,
                files={"image": (PROFILE_IMAGE_PATH.name, f, mime_type)},
            )
        results.append(("Profile picture", resp.status_code in (200,), resp.text))

    if BANNER_IMAGE_PATH.is_file():
        mime_type = mimetypes.guess_type(BANNER_IMAGE_PATH.name)[0] or "application/octet-stream"
        with open(BANNER_IMAGE_PATH, "rb") as f:
            resp = session.post(
                UPDATE_PROFILE_BANNER_URL,
                files={"banner": (BANNER_IMAGE_PATH.name, f, mime_type)},
            )
        results.append(("Banner", resp.status_code in (200, 201), resp.text))

    if BIO_TEXT or DISPLAY_NAME:
        data = {}
        if BIO_TEXT:
            data["description"] = BIO_TEXT[:160]
        if DISPLAY_NAME:
            data["name"] = DISPLAY_NAME[:50]
        resp = session.post(UPDATE_PROFILE_URL, data=data)
        label = " & ".join(
            filter(None, ["Display name" if DISPLAY_NAME else None, "Bio" if BIO_TEXT else None])
        )
        results.append((label, resp.status_code == 200, resp.text))

    rows = "".join(
        f"<li>{name}: {'done' if ok else 'failed — ' + err[:200]}</li>"
        for name, ok, err in results
    ) or "<li>Nothing configured to update.</li>"

    return page(f"<h2>Done, @{handle}</h2><ul>{rows}</ul>")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
