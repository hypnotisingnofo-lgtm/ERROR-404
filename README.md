# Hosted X profile updater

A tiny web app you deploy once (free). After that, visiting its URL and
clicking "Update my profile" takes you straight to X's own authorization
screen — click Allow there, and it immediately sets your profile picture,
banner, display name, and bio. No local script to run.

Note: X retired OAuth 1.0a for apps created on or after December 1, 2026
(and is turning it off for every app on January 31, 2027), so this uses
OAuth 2.0 with PKCE and the newer `/2/...` API endpoints instead.

## 1. Prepare the files

1. Replace `profile.jpg` and `banner.jpg` in this folder with your own
   chosen images (keep those exact filenames, or edit `app.py`'s
   `PROFILE_IMAGE_PATH` / `BANNER_IMAGE_PATH`).
2. Your bio text and display name are set as environment variables in
   step 3, not as files.

## 2. Create the X app

1. Go to https://developer.x.com, create a Project + App (free tier is fine).
2. Under **User authentication settings**:
   - App permissions: **Read and write**
   - Type of app: **Web App, Automated App or Bot** (this is required to
     get a Client Secret — "Native App" and other public-client types
     won't show one)
   - OAuth 2.0: make sure it's enabled
   - Callback URI / Redirect URL: you'll fill this in after step 3 below
     (it's `https://<your-app-name>.onrender.com/callback`)
3. Under **Keys and tokens**, find the **OAuth 2.0 Client ID and Client
   Secret** section and copy both. (You do not need the separate API Key/
   Secret or Access Token/Secret fields — those are for the retired OAuth
   1.0a flow.)

## 3. Deploy to Render (free)

1. Create a free account at https://render.com.
2. Put this folder in a GitHub repo (or use Render's "Deploy from a
   public Git repo" with any repo host it supports).
3. In Render: **New +** → **Web Service** → connect your repo.
   - Runtime: Python 3
   - Build command: `pip install -r requirements.txt`
   - Start command: `gunicorn app:app`
   - Instance type: Free
4. Add environment variables (Render dashboard → Environment):
   - `CLIENT_ID`
   - `CLIENT_SECRET`
   - `BIO_TEXT`
   - `DISPLAY_NAME` (optional — leave unset to keep your current name)
   - `APP_BASE_URL` — leave a placeholder for now, e.g.
     `https://placeholder.onrender.com`
5. Deploy. Render will give you your real URL, like
   `https://my-profile-updater.onrender.com`.
6. Go back to the environment variables and set `APP_BASE_URL` to that
   real URL (no trailing slash), then redeploy (Render does this
   automatically when you save an env var change).
7. Go back to developer.x.com and set the Callback URI to
   `https://my-profile-updater.onrender.com/callback` (must match exactly).

## 4. Use it

Visit your app's URL (e.g. `https://my-profile-updater.onrender.com`) any
time, click **Update my profile**, click **Authorize app** on X's page,
and you're done. Bookmark it — it's a permanent link you can reuse.

## Notes

- Free Render web services sleep after inactivity and take ~30–60s to
  wake on the next visit — normal for a free tier, just wait for the page.
- The app only updates whichever X account is logged in when someone
  clicks Authorize. Don't share the link publicly unless you're fine with
  anyone who authorizes it setting their *own* account to these values —
  it can't reach into your account without that explicit Authorize click
  from your own logged-in browser.
- Your `CLIENT_SECRET` lives only in Render's environment variables,
  never in the code or in your browser.
- Access tokens from this flow last 2 hours, but that's irrelevant here —
  the whole flow (authorize → token → update) happens in one request, so
  nothing needs to be kept long-term.
- Railway, Fly.io, or PythonAnywhere work the same way if you'd rather
  use one of those instead of Render.
