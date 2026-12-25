# Smart Money Analyzer

A personal finance web app built from the original command line project. Record income and expenses, set budgets, and see where your money goes.

**Stack:** Flask · MySQL · Flask-SQLAlchemy · Flask-Login · Flask-WTF (CSRF) · Bootstrap 5 · Chart.js · Gunicorn

## What it does

| Area | Features |
|---|---|
| Accounts | Register, sign in/out, hashed passwords (Werkzeug), per-user data, duplicate-email prevention |
| Expenses | Add, edit, delete, search, filter by category / date range / payment method, pagination |
| Income | Add, edit, delete, categories, date filtering |
| Dashboard | Total income, expenses, balance, this month's spending and change vs last month, top category, recent transactions, budget usage, doughnut / bar / line charts (all from the database) |
| Budgets | Overall monthly budget and per-category budgets (from the original app), usage %, warning at 80%, exceeded alert |
| Reports | Date range report, category-wise and date-wise tables, unusual-spending check (same 30% rule as the original), CSV export |

Carried over from the original CLI: transactions with income/expense types, category budgets, monthly report, category spending analysis with percentages, highest-spending category and unusual-spending detection. The original script is kept in `legacy/main.py`.

## Project layout

```
app/            Flask package (models, forms, services, routes/, templates/, static/)
config.py       Environment-based configuration
run.py          Local entry point        wsgi.py   Production entry point
sql/schema.sql  MySQL schema (generated from the models)
tests/          pytest suite             legacy/   Original command line app
```

## Run locally

Requires Python 3.10+ and MySQL 8 (or MariaDB 10.5+).

1. **Create the database and a dedicated user** (in the MySQL shell):
   ```sql
   CREATE DATABASE expense_tracker CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   CREATE USER 'expense_user'@'localhost' IDENTIFIED BY 'choose-a-strong-password';
   GRANT ALL PRIVILEGES ON expense_tracker.* TO 'expense_user'@'localhost';
   FLUSH PRIVILEGES;
   ```
2. **Install dependencies**
   ```bash
   python -m venv .venv
   source .venv/bin/activate          # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   ```
3. **Configure** – copy `.env.example` to `.env` and fill it in (`SECRET_KEY`, `DB_*`). Generate a key with
   `python -c "import secrets; print(secrets.token_hex(32))"`. `.env` is git-ignored.
4. **Create the tables**
   ```bash
   flask --app run init-db
   ```
   (Alternatively run `sql/schema.sql` in MySQL.)
5. **Start the app**
   ```bash
   python run.py          # http://127.0.0.1:5000
   ```
   Register an account and you are in.

### Import data from the old CLI app (optional)
Register in the web app first, then:
```bash
flask --app run import-legacy --email you@example.com \
  --transactions legacy-data/transactions.json --budgets legacy-data/budgets.json
```
Invalid rows are skipped and counted. Your uploaded files were empty, so there was nothing to import.

### Tests
```bash
pip install -r requirements-dev.txt
python -m pytest
```
The suite runs against in-memory SQLite, so it needs no MySQL.

## Deploy

The app is deployment-ready but **has not been deployed**. You need a hosted MySQL database and a host for the web process.

### 1. Get a hosted MySQL database
Any MySQL 8 / MariaDB host works (Aiven, Railway, PlanetScale-compatible MySQL, your host's MySQL, etc.). Note the host, port, user, password and database name, then build a URL:
```
DATABASE_URL=mysql://USER:PASSWORD@HOST:PORT/DBNAME
```
(special characters in the password must be URL-encoded). If the provider requires TLS, download its CA certificate and set `DB_SSL_CA` to its path.

### 2. Environment variables (production)
| Variable | Value |
|---|---|
| `APP_ENV` | `production` (secure cookies on, `SECRET_KEY` mandatory) |
| `SECRET_KEY` | long random string |
| `DATABASE_URL` | URL from step 1 (or `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`) |
| `DB_SSL_CA` | only if your MySQL host needs TLS |

Production cookies are marked `Secure`, so the site must be served over HTTPS (all platforms below do this).

### 3a. Render
1. Push the project to GitHub (`.env` is ignored).
2. In Render choose **New → Blueprint** and select the repo (it reads `render.yaml`), or create a Web Service manually with
   - Build: `pip install -r requirements.txt && flask --app wsgi init-db`
   - Start: `gunicorn -c gunicorn.conf.py wsgi:app`
3. Set `DATABASE_URL` (and `DB_SSL_CA` if needed). `SECRET_KEY` is generated for you.
4. Deploy. The build step creates the tables on the first run.

Render does not host MySQL itself, so use an external MySQL provider.

### 3b. PythonAnywhere (MySQL included)
1. Upload or `git clone` the project, create a virtualenv and `pip install -r requirements.txt`.
2. On the **Databases** tab create a MySQL database; note host (`USERNAME.mysql.pythonanywhere-services.com`), user and database name (`USERNAME$dbname`).
3. In the **Web** tab add a Flask app and point the WSGI file at `from app import create_app; application = create_app()` after setting the environment variables at the top of that file.
4. In a Bash console with the same variables exported run `flask --app wsgi init-db`, then reload the web app.

### 3c. Any VPS / Railway / Heroku-style host
The `Procfile` runs `gunicorn -c gunicorn.conf.py wsgi:app`. Gunicorn binds to `$PORT` (default 8000); worker count follows `WEB_CONCURRENCY`. On a VPS put Nginx (with HTTPS) in front of Gunicorn. Run `flask --app wsgi init-db` once after setting the variables.

## Security notes
- All database access goes through SQLAlchemy (parameterised queries); search text is escaped for `LIKE`.
- CSRF tokens on every form and on logout/delete (POST only).
- Every record query filters on the signed-in user's id; other users' records return 404.
- Passwords are hashed; `SECRET_KEY` and database credentials only come from the environment.
- Login redirects only to same-site paths; CSV export neutralises spreadsheet formulas.
- Amounts are stored as `DECIMAL(12,2)` and validated (positive, finite, max two decimals).

## Notes
- Currency is shown as ₹ with Indian digit grouping (change `CURRENCY_SYMBOL` in `app/constants.py` and the `money` filter in `app/utils.py` for other formats).
- Budgets apply to every month; usage is calculated for the current calendar month.
- Fonts, Bootstrap, icons and Chart.js load from public CDNs, so the pages need internet access in the browser.
