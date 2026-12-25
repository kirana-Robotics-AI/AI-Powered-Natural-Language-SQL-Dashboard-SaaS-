# Progress

P1-L1 · Phase 1 · High priority · Audit the original GitHub application.

Static review documented. Practice and understanding pending. Concepts covered include entry points, reruns and database boundaries. Files added are the nine Markdown documents listed by git show --name-only docs/phase1-audit. Baseline ebdaa6a. Audit commit reference is the local docs/phase1-audit branch tip at lesson completion.

Syntax and history checks recorded in TEST_REPORT.md. Historical account exposure needs triage. Runtime and persistence unverified. No app edits. Wait for learner feedback before local deployment.

APP-01 · Phases 5–7 · High priority · Local migration on feature/react-fastapi from ebdaa6a. Implemented frontend/, backend/ and .gitignore updates. Learned API boundaries and SQLite authorizers. Build and integration test passed. Local use only. External database adapters and production controls pending. Commit via git log -1 -- backend/api.py.

APP-02 · Phase 6 · High priority · Multi-file CSV selection, review and independent upload results in frontend/src.tsx and style.css. No overwrite. Backend tests and build passed. Browser upload pending. See git log -1 -- frontend/src.tsx.

APP-03 · High · Local preparation and exploration. backend/analytics.py and frontend/Analytics.tsx integrated. Reviewed tenant boundaries and immutable outputs. Build and API tests passed. Remaining scope in ROADMAP.md. Commit via git log -1 -- backend/analytics.py.

APP-04 · High · Folder input and automatic dataset profiling. Removed startup demo. See git log -1 -- frontend/src.tsx. Native folder picker test pending.

APP-05 · High · Streaming import, Parquet, DuckDB, sampled profiling and progress UI. Build and five API tests passed. No full-size stress or browser test. Local only. See git log -1 -- backend/storage.py.

P1-01 · High · Upload reliability. Reviewed partial failure handling. Valid selections proceed independently. Synthetic tests passed. See git log -1 -- backend/test_large_import.py. Next dataset management.

P1-02 · High · Confirmed single and bulk removal, account isolation and stale revision checks. See git log -1 -- backend/api.py. Browser confirmation untested.

P1-03 · High · Catalog, storage, rename and export. Session isolation tested. See git log -1 -- backend/catalog.py. Browser check pending.

P1-04 · High · Profile type inference and account-scoped metadata corrections. Tests passed. See git log -1 -- backend/analytics.py. Browser check pending.

P1-05 · Performance · Implemented bounded workspace profile and catalog count caches. Local benchmarks and isolation tests passed. Browser workflow pending. See git log -1 -- backend/cache.py.

SQL-01 · High · Numeric regression fixed. Need actual failing question to confirm remaining symptoms. See git log -1 -- backend/query_types.py.

ETL-01 · High · Processing gate and Olist integration. Original files preserved. See git log -1 -- backend/processing.py.

P2-01 · High · Navigation and processing gate verified using temporary data. Scope includes frontend and backend/browser_check.py. See git log -1 -- frontend/browser-check.mjs.

P2-02 · Dashboard implemented and tested. Uses account API results, local session history and sampled quality indicators. See git log -1 -- frontend/Dashboard.tsx.

P2-03 · Dashboard visualization. Verified calculations and browser rendering. Chart-local filters, scatter capped at 2000. See git log -1 -- backend/charts.py.

Dashboard builder supports up to 12 pinned charts and one manually saved layout per dataset.

Dashboard suggestions - preview up to four charts, review observed extremes, then pin and save individually. Local templates or optional AI with prompt and column names.

Statistics and monthly trends - one to five measures, full dataset up to 250,000 rows independent of pin filters. Inclusive quartiles, IQR flags, pairwise Pearson correlations and monthly sums of the first measure.

Statistics reports - Run statistics for an executive summary and standalone HTML or JSON. Use the browser print dialog on HTML to save PDF. Reports use all rows, independent of pin filters.

Business analysis - processed item datasets up to 250,000 rows. Counts distinct orders per unique customer, compares consecutive months, ranks products and reconciles category and state changes. All statuses included.

Forecasts use trailing three-month averages and rolling evaluation through the selected cutoff. Nine consecutive months with two or more distinct orders each are required. Anomaly screening starts at ten months. Confirm data coverage separately.

Database snapshots - SQLite file and allowlisted PostgreSQL and MySQL endpoints. See LOCAL.md for configuration.

Connection manager - account-specific MySQL and PostgreSQL profiles, optional encrypted password storage, custom public endpoints, approved private endpoints and recent activity. See LOCAL.md.
Multi-file and folder import supports CSV, XLSX, XLS, JSON arrays, JSON Lines and Parquet. First worksheet only with cached formula values. Flat records, 500 MB uploaded and normalized, XLSX expanded archive up to 500 MB.
