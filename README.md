# BugRewind

Store coding errors with their fixes and remember them through spaced repetition (Leitner system).

## Setup

React (JavaScript) frontend, FastAPI backend, MySQL database.

Needs Python 3.10+ and MySQL 8. Node.js (20.19+ or 22.12+) is only needed if you change the frontend:
the built files are included in `frontend/dist`.

1. Create the database. In the `mysql` shell, as an admin, using your own password:

   ```sql
   CREATE DATABASE bugrewind CHARACTER SET utf8mb4;
   CREATE USER 'bugrewind'@'localhost' IDENTIFIED BY 'change-me';
   GRANT ALL PRIVILEGES ON bugrewind.* TO 'bugrewind'@'localhost';
   ```

2. Install:

   ```bash
   python -m venv .venv
   source .venv/bin/activate          # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   ```

3. Configure: copy `.env.example` to `.env`, set the database password and a `SECRET_KEY`.
   Characters such as `@ : / #` in the password must be URL-encoded (`@` becomes `%40`).

4. Run, then open http://127.0.0.1:8000 and register:

   ```bash
   uvicorn app.main:app --reload
   ```

Tables are created on first start. Later changes to `models.py` are not applied to existing
tables; add Alembic if the schema starts to change.

## Changing the frontend

Run the backend as above, then in a second terminal:

```bash
cd frontend
npm install
npm run dev      # http://localhost:5173, forwards /api to the backend
npm run build    # updates frontend/dist, which the backend serves
```

Theme colours are at the top of `frontend/src/style.css`.

## Tests

```bash
pip install -r requirements-dev.txt      # with uv: uv add -r requirements-dev.txt
python -m playwright install chromium    # once, for the browser tests
python -m pytest                         # backend and browser tests
cd frontend && npm install && npm test   # screen tests
```

| Tests | What they cover |
|---|---|
| `tests/test_*.py` | API, security, review schedule, reminders, password reset |
| `tests/e2e/` | The built app in a real browser |
| `frontend/tests/` | Screens, components, cache and unsaved text |

Backend tests use a temporary SQLite file. To run them on MySQL, set `TEST_DATABASE_URL` to a separate
database whose name ends in `_test`. **All its tables are dropped.**

`.github/workflows/ci.yml` runs all of this on every push and pull request, on both SQLite and MySQL.

## Review schedule

| Box | Days |
|-----|------|
| 1 | 1 |
| 2 | 3 |
| 3 | 7 |
| 4 | 14 |
| 5 | 30 |

Remembered moves a bug up one box (maximum 5). Forgot returns it to box 1.
A new bug starts in box 1, so its first review is the next day.
"Today" follows `APP_TIMEZONE` (default `Asia/Kolkata`).

## Before putting it on the internet

Serve over HTTPS, set `HTTPS_ONLY=true` and run without `--reload`.

Behind a reverse proxy or hosting platform, tell uvicorn which proxy to trust, or every visitor shares one
rate limit. Set the environment variable `FORWARDED_ALLOW_IPS` (in the host's settings, not in `.env`) to the
proxy's address. Do not use `*`: the server then believes whatever address a visitor claims, which lets
someone slip past the login limits. If you do not know the proxy's address, leave it unset.

## Deploy with Docker

**With your own database (TiDB Cloud).** Fill in `.env` (`DATABASE_URL`, `DB_SSL=true`, `SECRET_KEY`), then:

```bash
docker build -t bugrewind .
docker run -d --name bugrewind --restart unless-stopped --env-file .env -p 127.0.0.1:8000:8000 bugrewind
```

**With MySQL in Docker too.** Set `SECRET_KEY` and `DB_PASSWORD` in `.env`, then:

```bash
docker compose up -d --build
```

Open http://127.0.0.1:8000. Logs: `docker compose logs -f app`. Data stays in the `db-data` volume;
`docker compose down -v` deletes it. Send reminders with
`docker compose run --rm app python -m app.reminders` (or `docker exec bugrewind python -m app.reminders`).

On a server, put an HTTPS proxy in front, then set `HTTPS_ONLY=true`, `APP_URL` to your `https://` address and
`FORWARDED_ALLOW_IPS` to the proxy's address (here it can go in `.env`). Hosting platforms that build from a
`Dockerfile` need the same values in their settings instead of `.env`.

## Deploy to Vercel

Vercel builds `Dockerfile.vercel`. Its container support is in beta.
[Docs](https://vercel.com/docs/functions/container-images)

1. Push the project to GitHub, without `.env`.
2. In Vercel choose **Add New > Project** and import the repository. The framework should show **Container**.
3. Add these environment variables before deploying:

   | Name | Value |
   |---|---|
   | `PORT` | `8000` |
   | `DATABASE_URL` | As in your `.env`, without quotes |
   | `DB_SSL` | `true` |
   | `SECRET_KEY` | A new long random value |
   | `HTTPS_ONLY` | `true` |
   | `APP_URL` | `https://your-project.vercel.app` |
   | `RESEND_API_KEY`, `MAIL_FROM` | As in your `.env` |

4. Deploy. `vercel.json` runs the app in Singapore (`sin1`); change it if your database is elsewhere.
5. If the real address differs from `APP_URL`, correct it and redeploy.
6. In GitHub, set the `APP_URL` secret to the same address so reminder emails link to the site.

Do not set `FORWARDED_ALLOW_IPS` here yourself: `Dockerfile.vercel` already does, which is safe only because
Vercel overwrites the visitor's address header.

## Password reset

**Forgot password?** on the login page emails a link that works once, for 30 minutes. It needs
`RESEND_API_KEY` and a correct `APP_URL`.

## Daily reminders with GitHub Actions

`.github/workflows/reminders.yml` sends reminders every day at about 8:00 India time, without your computer.
Push the project to GitHub (keep `.env` out; `.gitignore` already excludes it). Then in the repository open
**Settings > Secrets and variables > Actions** and add `DATABASE_URL`, `SECRET_KEY`, `RESEND_API_KEY`,
`APP_URL` and optionally `MAIL_FROM`. Use the same values as your `.env`. To test, open **Actions >
Daily reminders > Run workflow**. The database must be reachable from the internet, as TiDB Cloud is.

## Security

- bcrypt password hashes; CSRF token on every change; per-user access checks.
- Sessions are stored in MySQL, last 7 days, and end on logout or password change.
- 5 wrong passwords per account from one address, or 30 attempts from one address, means a 15 minute wait.
  Guessing spread across many addresses is not stopped.
- Request bodies are limited to 256 KB.

## Changes from the original plan

React replaces Jinja2, so the backend is a JSON API under `/api`.
Added password change, `app/security.py`, `app/limits.py` and more tests.

## Troubleshooting

| Message | Fix |
|---|---|
| `python` or `mysql` is not recognised | Install it and add it to PATH (on Windows, `py` may work instead of `python`) |
| `DATABASE_URL is not set` | Create `.env` in the `bug-rewind` folder (not `.env.txt`) |
| `SECRET_KEY must be at least 32 characters` | Put a generated key after `SECRET_KEY=` |
| `Access denied for user` | The password in `.env` must match the one in `CREATE USER` |
| `Can't connect to MySQL server` | Start the MySQL service |
| `No module named 'app'` | Run the command inside the `bug-rewind` folder |
| `address already in use` | Add `--port 8001` to the run command |

## Using TiDB Cloud Starter

1. In the TiDB Cloud console, create a Starter instance, click **Connect** and generate a password.
2. In the SQL editor run `CREATE DATABASE bugrewind;`
3. In `.env`, using the host and user shown by **Connect** (keep the prefix before `.root`):

   ```
   DATABASE_URL=mysql+pymysql://PREFIX.root:PASSWORD@HOST:4000/bugrewind?charset=utf8mb4
   DB_SSL=true
   ```

4. Start the app. It creates the tables itself.

To check compatibility, also create `bugrewind_test`, set `TEST_DATABASE_URL` to the same address with that
database name, and run `python -m pytest`. **All tables in the test database are dropped.**

## Features

- **Search and filter** by text, language, tag or favourite.
- **Review streak** and last 14 days on the dashboard.
- **History** of each bug's reviews.
- **Review now** for any bug. It follows the normal box rules; an early review counts once a day per bug.
- **Code highlighting** in fixes. Put code between ``` lines to colour only the code.
- **Favourites**, stored in a new `favourites` table that is created automatically.
- **Several tags** per bug (up to 8), plus optional **notes and links**. Stored in new `bug_tags` and
  `bug_details` tables that are created automatically.
- **Sort** the journal, **copy** fixes and code, and read the **Help** page.

## Email reminders

1. Create an API key at https://resend.com/api-keys and set `RESEND_API_KEY` in `.env`. Restart the app.
2. On the **Account** page, turn on reminders and confirm from the email you receive.
3. Send today's reminders: `uv run python -m app.reminders`
4. To send daily at 8 AM on Windows, run this once with your own folder path:

   ```bat
   schtasks /create /tn "BugRewind reminders" /tr "\"C:\path\to\bug-rewind\send_reminders.bat\"" /sc daily /st 08:00
   ```

   The computer must be on at that time. Output goes to `reminders.log`.

Without a verified domain, Resend only delivers to your Resend account's address. To reach other people,
verify a domain in Resend and set `MAIL_FROM` to an address on it. The buttons in emails open `APP_URL`,
so a `127.0.0.1` address only works on the computer running the app.
