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

## Database imports

Open Import data, choose the database type and select Test & discover tables.
Select a base table, preview it and choose a new dataset name. Import & process
table creates a workspace snapshot. Queries run against the copy. Changes in the
source require a new import. Existing datasets are never overwritten.

For SQLite choose a consistent standalone backup, including committed changes
from any write-ahead log. The browser sends it for each step. The server reads
a temporary copy and discards it at the end of each request.

For PostgreSQL or MySQL, choose Custom host and enter a public DNS name or
IPv4 address and a port from 1024 through 65535. The app server must be able
to reach the database. The selected hostname must match the TLS certificate.
For a database on a laptop, localhost refers to the app host. Running this
app remotely does not create a tunnel into the laptop.

Use a dedicated account with SELECT access only on the required tables.
Choose Test & discover tables to validate access. Save connection stores a
named profile for your account without testing the login. To change a saved
profile create a replacement and delete the old profile. Imported snapshots
remain after deletion. Recent database activity shows the last 20 operations.
The service retains up to 100 events per account and permits 30 attempts per
minute per account.

Remember encrypted password is optional. Without it, enter the password each
time you select a profile. Profile names, hostnames, usernames and database
names are stored as metadata. Only saved passwords are encrypted. Development
uses a generated Fernet key in .local-data/connections.key. Keep the key and
data private. An attacker with both can decrypt the passwords. For hosted use
supply STUDIO_CONNECTION_KEY from a separate secrets manager before saving
passwords. Use a persistent Fernet key. Changing it requires re-entering saved
passwords. Use HTTPS before remote access.

For administrator-approved servers, including private databases, configure
trusted endpoints before launching the app. Do not allow untrusted users to
configure the server environment. The list is shared by all accounts.
Set STUDIO_CUSTOM_DATABASES=0 to restrict connections to the approved list.
Use network egress controls for shared deployments.

These examples are placeholders. Use names matching the server certificates.

```powershell
$env:STUDIO_DB_SERVERS = "postgres.example.org:5432,mysql.example.org:3306"
# Optional PEM CA bundle for private certificates
$env:STUDIO_DB_CA = "C:\certs\database-ca.pem"
.api-env\Scripts\python.exe -m uvicorn backend.api:app --host 127.0.0.1 --port 18747
```

Both drivers require verified TLS. PostgreSQL discovery covers public only.
MySQL uses the selected database. No views or arbitrary source SQL are accepted.

SQLite uploads and each exported CSV snapshot are limited to 500 MB. Select
nonempty tables with scalar fields. NULL becomes blank. Imported values use
the existing CSV normalization and profiling workflow. Preview shows up to
five rows and 200 characters per value. Discovery and preview are separate
connections, so content can change before import.

For local MySQL only, when STUDIO_DB_SERVERS is unset, the app accepts localhost:3306 if .local-data/mysql-server.txt contains that exact address. Remove that file to disable the local fallback. Keep this machine-specific file out of deployment packages.

## Password recovery

While signed in, choose Recovery code in the sidebar and store the displayed
code privately. Creating a code invalidates the previous code. Each code
expires after 90 days and works once. Use Forgot password? on the sign-in
screen. Resetting revokes existing sessions and keeps workspace data.

If already locked out without a code, the trusted machine owner can run this
from the repository root against the local installation after verifying
account ownership. Enter the username when prompted. Keep the printed code
private and use it immediately in the reset form.

```powershell
.api-env\Scripts\python.exe -m backend.recovery
```

## Email recovery

Set these environment variables for the FastAPI process before starting it.
The app reads process environment variables directly. Keep credentials out of Git.

- STUDIO_SMTP_HOST is the SMTP hostname.
- STUDIO_SMTP_PORT defaults to 587 with STARTTLS. Use 465 for implicit TLS.
- STUDIO_SMTP_USER and STUDIO_SMTP_PASSWORD are the mail provider SMTP credentials.
- STUDIO_SMTP_FROM is the authorized sender email address.

Restart the backend after configuration. Sign in, select Recovery email, enter
the address and current password, then verify the code received by email.
On Forgot password, enter the username and choose Email me a reset code.
Paste it into Recovery code. Codes expire in 15 minutes. Requests for the
same account and purpose are limited to one per minute. A successful reset
revokes all sessions and also invalidates saved recovery codes.

## Account deletion

Select Delete account in the sidebar. Enter the current password and type
DELETE followed by a space and your exact displayed username. A verified
email also requires a separate deletion code valid for 15 minutes. Working
SMTP is required for these accounts. Code requests and deletion checks share
a limit of five password checks in 15 minutes.

Deletion ends all sessions and removes account metadata, recovery secrets,
connection profiles and local workspace files. It leaves external sources,
exports and independent backups alone. This local implementation uses a
single backend process. If file cleanup is pending, close applications
holding the workspace files and restart the backend to retry cleanup.
New accounts require an email and matching passwords in the registration form. Email verification can be completed at signup or later under Recovery email. Pending addresses cannot be used for recovery. Existing accounts can still sign in using their username and password.
