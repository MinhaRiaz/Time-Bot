# Time Bot

Time Bot is a single-owner Flask app for tasks, schedules, reminders, wellness and conversational planning.

## Deploy

Follow [DEPLOYMENT.md](DEPLOYMENT.md) to upload to GitHub and deploy on Vercel with Gemini and PostgreSQL.

## Run locally on Windows

Install Python 3.12 and open PowerShell in this folder.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe run.py
```

Open http://127.0.0.1:5000/. Local development uses SQLite unless you set DATABASE_URL. Add GEMINI_API_KEY to your local .env if you want Gemini suggestions.

## Project files

- app/ contains the Flask app, templates, logic and static files.
- public/static/ contains assets served by Vercel.
- wsgi.py is the Vercel entry point.
- run.py starts the local development server.
- tests/ contains automated tests.
- tools/ contains stylesheet and static asset helpers.

Run tests with `.\.venv\Scripts\python.exe -m pytest`. After editing app/static, run `python tools/sync_static.py` and commit the updated public/static files.

Keep .env, database files and passwords out of Git.
