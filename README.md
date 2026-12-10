# Hosted X profile updater

A tiny web app you deploy once (free). After that, visiting its URL and
clicking "Update my profile" takes you straight to X's own authorization
screen — click Allow there, and it immediately sets your profile picture,
banner, and bio. No local script to run.

## 1. Prepare the files

1. Replace `profile.jpg` and `banner.jpg` in this folder with your own
   chosen images (keep those exact filenames, or edit `app.py`'s
   `PROFILE_IMAGE_PATH` / `BANNER_IMAGE_PATH`).
2. You'll set your bio text as an environment variable in step 3, not a file.

## 2. Create the X app

1. Go to https://developer.x.com, create a Project + App (free tier is fine).
2. Under **User authentication settings**:
   - App permissions: **Read and write**
   - Type of app: Web App, Automated App or Bot
   - Callback URI / Redirect URL: you'll fill this in after step 3 below
     (it's `https://<your-app-name>.onrender.com/callback`)
3. Under **Keys and tokens**, copy the **API Key and Secret** — you don't
   need an access token, the app gets one itself each time it runs.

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
   - `CONSUMER_KEY`
   - `CONSUMER_SECRET`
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
- Your `CONSUMER_SECRET` lives only in Render's environment variables,
  never in the code or in your browser.
- Railway, Fly.io, or PythonAnywhere work the same way if you'd rather
  use one of those instead of Render.
