# Query Studio

A local analytics workspace built with React, TypeScript, FastAPI, SQLite and DuckDB. Import data, inspect quality, run read-only SQL and save dashboards.

## Run locally

Follow [Windows setup and configuration](LOCAL.md) for Python 3.11 and Node.js. Build the frontend before starting Uvicorn. The backend serves the web app and API together. The default example uses port 18746.

## Explore the application

1. Create a local account. Email verification requires SMTP. Save a recovery code if mail is unavailable.
2. Import CSV, Excel, JSON or Parquet files. Each account has its own workspace. The app profiles uploads and writes compressed Parquet copies.
3. Review missing values and duplicates, then explore the data with SQL or charts. Optional OpenAI features require an API key and can incur charges.
4. Compare customer and product metrics on compatible Olist data. Download statistics reports as HTML or JSON.

## Repository guide

| Path | Purpose |
| --- | --- |
| [backend](backend/) | FastAPI routes, data processing, security and pytest tests |
| [frontend](frontend/) | React interface, ECharts dashboards and Playwright workflow |
| [LOCAL.md](LOCAL.md) | Installation, database connections and account recovery |
| [TEST_REPORT.md](TEST_REPORT.md) | Historical test results |
| [ROADMAP.md](ROADMAP.md) | Planned improvements and AWS deployment |

The root Streamlit files, Procfile and Railway configuration belong to the original application. Use the backend and frontend directories for Query Studio. This branch is for local development. AWS deployment is pending.

## Verification

After setup, run these commands from the repository root in PowerShell. The browser workflow needs Microsoft Edge.

```powershell
.api-env\Scripts\python.exe -m pytest backend -q
node --test frontend/imports.test.mjs
.api-env\Scripts\python.exe -m backend.browser_check
```

The optional 500 MB benchmark runs with STUDIO_LARGE_TEST=1. It uses synthetic data and temporary storage. Keep credentials, account databases and uploaded datasets outside version control.
