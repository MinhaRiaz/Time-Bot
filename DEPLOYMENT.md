# Deploy Time Bot on Vercel

## 1. Upload to GitHub

Create a private GitHub repository. Upload the **contents** of this folder so that wsgi.py, requirements.txt and app/ appear at the repository root. Do not upload a ZIP as the application source. The included .gitignore excludes local secrets and databases.

## 2. Create a Vercel project

In Vercel, choose **Add New → Project**, import the GitHub repository and select the repository root. Vercel should detect Flask. Leave the build and output settings at their defaults. Python 3.12 is specified in .python-version, and pyproject.toml points to wsgi:app.

## 3. Add a database

Provision PostgreSQL, for example through Vercel Marketplace with Neon. Copy its pooled PostgreSQL connection string into the Vercel environment variable DATABASE_URL. Include the provider's SSL settings. SQLite is intended for local use only because Vercel function storage is temporary.

Use a separate database for preview deployments, or configure the variables for Production only and deploy production from the main branch. Do not share a production database with untrusted previews.

## 4. Add environment variables

In **Project Settings → Environment Variables**, add these values for Production.

| Name | Value |
| --- | --- |
| DATABASE_URL | Your hosted PostgreSQL connection string |
| SECRET_KEY | A random secret of at least 32 characters |
| TIMEBOT_SIGNUP_TOKEN | A different random secret of at least 32 characters |
| GEMINI_API_KEY | Your Google AI Studio Gemini API key |
| GEMINI_MODEL | Optional, defaults to gemini-3.5-flash-lite |
| TIMEBOT_TIMEZONE | Your IANA time zone, for example Asia/Karachi |

Get a Gemini key at https://aistudio.google.com/apikey. Keep it in Vercel's environment variables and never commit it to GitHub. Generate each random secret locally with `python -c "import secrets; print(secrets.token_hex(32))"`. Save the signup token privately. The app enables production security automatically on Vercel.

## 5. Deploy and sign in

Deploy or redeploy after saving the variables. Open the HTTPS project URL, select account creation and enter the signup token. Then log in with your chosen email and password. Keep SECRET_KEY stable across deployments.

Gemini is optional. Without a key the assistant uses local guidance. When enabled, relevant chat messages and recent context may be sent to Google. Review your provider's usage limits and billing settings.

## Notes

- This package starts with a new hosted database. It does not include or migrate your existing local data.
- Browser alarms require an open Time Bot tab, browser permission and audio permission. Sleeping devices or closed tabs can prevent delivery. The app cannot guarantee background alarms on Vercel.
- Time Bot supports one owner and one workspace. Keep the setup token private.
- If deployment fails, inspect the Vercel function logs and check DATABASE_URL, SECRET_KEY and TIMEBOT_SIGNUP_TOKEN first.

References

- https://vercel.com/docs/frameworks/backend/flask
- https://vercel.com/docs/environment-variables
- https://ai.google.dev/gemini-api/docs/openai
