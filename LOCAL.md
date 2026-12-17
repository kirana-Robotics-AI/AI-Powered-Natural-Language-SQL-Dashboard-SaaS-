# Query Studio local setup

From the repository root on Windows with Python 3.11 and Node 26, run the following in PowerShell.

```powershell
python -m venv .api-env
.api-env\Scripts\python.exe -m pip install -r backend/requirements.txt
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
.api-env\Scripts\python.exe -m pytest backend -q
.api-env\Scripts\python.exe -m uvicorn backend.api:app --host 127.0.0.1 --port 18746
```

Visit http://127.0.0.1:18746 and create a new local account. Existing Streamlit accounts are separate. API reference is at /docs. Rebuild after React edits. Stop with Ctrl+C.

CSV imports accept UTF-8 files up to 500 MB with simple unique headers. Values stay text to preserve IDs. Use CAST for numeric sorting. Query results show up to 200 rows. History lasts until reload or logout.

Optional OPENAI_API_KEY in the server environment enables paid generation using the question and schema. Review SQL before running. Keep this build local.

## APP-03 · Analytics workbench

Start the server as above with port 18747. Open Analytics from the editor. Projects store briefs in your account. A brief is planning context, not a separate access boundary. Saving with the same name updates the brief. Reopen saved briefs after changing views.

Select an imported dataset. The profile runs on demand over all rows within local upload limits. Blank means null, empty or whitespace. Duplicate counts exclude the first occurrence. The score averages the percentage of populated cells and the percentage of distinct entire rows. It cannot establish correctness. Unique columns are candidate keys only. Outliers use inclusive quartiles and 1.5 times IQR. Standard deviation and variance use the sample formula. Numeric detection is conservative and summaries use floating point. Leading zero identifiers stay text.

Choose a column and preview one operation. Review the affected count and first eight rows. Approve a fresh table name to save a copy. Select any prior dataset to revisit it. Copies count toward the workspace limit. Column statistics and version history expand in place.

Metric explorer uses all rows, excludes blank measures and permits up to 100 groups. Distinct counts are computed separately per group and overall. Join checks are manual estimates before writing SQL. They do not intercept arbitrary SQL. JSON downloads include sample rows, frequent values and project text. Keep them private. Print uses browser print or Save as PDF.

Use Add CSV folder in Chrome or Edge to include nested CSV files. Check names before Import & analyze. Spaces in headers become underscores. Default 100 workspace tables including saved versions. Existing personal datasets persist across login.

APP-05 · Browser batches up to 2 GB, one request per CSV. Server enforces 500 MB per file, 1,000 columns, 4 MB CSV line setting. Set STUDIO_MAX_TABLES before launch to override 100. Keep disk space for upload staging, Parquet and SQLite. Back up the entire .local-data directory together. New profiles use up to the first 10,000 rows, 100,000 cells and a width-dependent cap. New KPI queries scan Parquet. Visual cleaning and join checks are limited to 8 MB and 250,000 cells. Use SQL for larger tables. Keep browser open during processing.

Remove deletes one saved dataset. Clear all permanently removes all listed datasets for this account across project briefs. Both reset tab history and queued files. Clear list only cancels pending selections.

Manage datasets lists stored tables and sizes. Select a name for analytics. Renaming updates version links but requires manual SQL edits. Export CSV streams current headers and data. Stored uses the Parquet modification time.

P1-04 · Analytics → Dataset profile → Profile type. Select Auto to reset. Profile overrides are per dataset. Ambiguous slash dates remain text automatically. Manual Date tries day first. Geographic labels use column names and do not verify locations. Percentages are percentage points.

Import and process validates and profiles CSVs before commit. For the standard Olist orders, order items, customers, products and reviews filenames, the browser requests a separate item-level master. For existing raw workspaces click Process data. First imported review per order matches the Power BI reference. Use a fresh workspace for unrelated batches. Custom joins remain manual.

Use Import data, Manage datasets, Analytics and SQL editor in the sidebar. Drag individual CSVs into Import data or use the folder picker. Run .api-env\Scripts\python.exe -m backend.browser_check with Edge installed after npm ci and build.
