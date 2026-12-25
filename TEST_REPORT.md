# P1-L1 verification

Verified eight tracked files and 36 commits in the clone. Python AST parsing succeeded for app.py, auth.py and main.py without importing them. Reviewed the tracked source and configuration. Historical users.db was read into memory for COUNT only.

A limited pattern check of historical Python changes outside venv found no matches for selected OpenAI and AWS key formats, private key headers, literal password assignments or literal credential URLs. This excludes binaries and is insufficient to certify a clean history. Old environment and bytecode files were tracked.

No application launch, dependency installation, automated runtime tests, external database calls, AI calls or Railway checks. No production security claims.

APP-01 · TypeScript and Vite passed. One FastAPI integration test passed outside sandbox with temporary data covering account boundaries, CSV, SQL controls, logout and disabled AI. Browser verified login and registration forms only. No live provider test.

APP-02 · Two API tests passed. Two valid CSVs around a rejected file joined successfully. TypeScript and Vite passed. File picker not browser-tested.

APP-03 · Three API tests passed including score, missing data, preview, lineage, isolation, metric SQL comparison and offsetting join losses. Vite and TypeScript passed. No browser workflow or load tests.

APP-04 · Build and four tests passed including legacy sample migration, blank workspace, user sales table and profile checks.

APP-05 · Five API tests passed including 25,000 rows, full sum 75,000, 1,000 columns and 500,000,001-byte declared length rejection. No 500 MB upload benchmark.

P1-01 · Six backend tests passed with STUDIO_LARGE_TEST=1. Synthetic 500,000,000 bytes over loopback took 4.33 s to upload and ingest. 500,000 rows and KPI sum 1,500,000 verified. Repetitive input, single run. Node 26 test via node --test frontend/imports.test.mjs passed with synthetic nested paths, same filenames, ignored text and invalid sizes. Browser picker remains unverified.

P1-02 · Build and six API tests passed, opt-in benchmark skipped. Temporary data only. Verified stale requests, reimport, cancellation guard and cross-account isolation.

P1-03 · Seven API tests passed, opt-in benchmark skipped. Verified rename conflict, lineage, profile, SQL, CSV and separate account access. React build passed.

P1-03a · Browser reproduced blocked mixed-case filename. Verified a synthetic 36-character table name after reload. Seven API tests and import selection passed. Large benchmark skipped.

P1-04 · Eight tests passed and Vite build passed. Opt-in benchmark skipped. Covered date ambiguity, mixed currencies, identifiers, profile overrides, renames and reset.

P1-05 · python -m backend.benchmark_profile. Local TestClient, synthetic 100k rows, seven repeat median ms before/after. Profile 139.07/3.98, catalog 11.35/3.63. First profile 146.74/152.23, catalog 12.55/13.12. Nine tests passed including account separation and name reuse. Large upload test skipped.

SQL-01 · Ten tests passed, opt-in benchmark skipped. Verified MAX 100, AVG 54.5, one price above 50 for 9, 100 and blank. User query and live AI unverified.

SQL-02 · 11 tests passed, benchmark skipped. Four expected Olist aggregates matched read-only execution. Processed schema unavailable. Review rule inferred from expected result.

ETL-01 · 13 tests passed. Opt-in benchmark skipped. Verified 21 headers and 112650 keys against supplied CSV with no mismatches after rounding numeric fields to six decimal places. Temporary reference import returned 98666 orders, 160.58 AOV, 4.0335 item-weighted review. Browser workflow pending.

P2-01 · Headless Edge passed registration, two CSVs, SQL join 118, rename, reload, five Olist inputs into 21 columns, mobile import layout and logout. No live provider. Native folder dialog and drag gestures untested.

P2-02 · Edge passed empty dashboard, numeric quality checks, dataset switching, Olist sales by state and 390px width. Temporary reference CSV totals 15843553.24, 98666 orders and 160.58 average.

P2-03 · 14 tests passed, opt-in large upload skipped. Edge rendered six filtered charts and passed mobile overflow check. PNG download untested.

Dashboard builder - frontend build passed, backend 14 passed and 1 skipped. Browser workflow passed with two pins, arrow and width controls, shared filter, save, reload and mobile overflow check.

Planner - 16 backend tests passed, one skipped. AI mocked. Browser tested monthly and regional previews. Frontend build passed.

Statistics - 18 passed, one skipped. Production build and Edge workflow passed including monthly sum and insufficient pair count.

Report export - production build and Edge passed. Checked downloaded HTML summary and three tables, JSON source, monthly sum and undefined correlation.

Business analysis - 20 passed, one skipped. Edge and production build passed. Tested multi-item orders, calendar-year transition, absent comparison, duplicate keys and reconciliation.

Forecast - 22 backend tests passed and one skipped. Edge and production build passed. Checked historical cutoff, insufficient coverage, anomaly flag and year rollover.

Database imports - build and Edge SQLite workflow passed. 25 backend tests passed, one skipped. PostgreSQL and MySQL setup tested with mocks only.

Connection manager - 29 backend tests passed, 1 skipped. Production build and Edge workflow passed. Tested profile access, encryption, deletion, history, host checks and mocked drivers. No live external database login.
File formats - 30 passed, one skipped. Edge imported XLSX, JSON and Parquet together. API covered JSON Lines, value checks and malformed files. Legacy XLS valid workbook not tested.
