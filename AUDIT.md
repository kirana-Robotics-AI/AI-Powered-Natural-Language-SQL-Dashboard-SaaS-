# Phase 1 · Lesson 1 · Static audit

Baseline origin/main ebdaa6a274cd0718274da6671dc4c24e1088d682, 36 commits, 17 December 2026. All eight tracked files sit at the root. No tracked subdirectories, tests, CI or migration scripts. Hidden .git holds local history and branch references. The parent OneDrive folder is a separate project copy with tests/test_app.py, three environment folders, Python cache, data.db and a different pinned dependency list. Its main.py failed to hydrate. No merge attempted.

## File and function guide

- app.py runs the Streamlit page from top to bottom. Lines 1–50 import the query and account helpers, initialize storage, set defaults and gate access. Lines 52–84 choose an SQLAlchemy engine (database connection manager) and handle logout. load_csv at 87 rewinds each file and tries UTF-8, Latin-1 then CP1252. Latin-1 accepts any byte, so it may silently misread CP1252. A broad catch can mislabel parsing errors. Upload previews five rows and replaces the destination at 118. The table loop lists, deletes at 145 and previews at 157. Run Query at 172 saves the latest result, SQL and error. Plotly uses the first numeric column and, for bar and pie, first object column. Missing compatible columns can leave a chart blank.
- auth.py owns the account store. get_conn (7) opens users.db in the working directory. init_db (10) creates users with integer ID, unique username and password text. hash_pass (22) computes SHA-256. register_user (25) inserts with bound values and commits. All exceptions become a duplicate-name message. login_user (34) binds both values and returns a whole matching row or failure. Neither account action explicitly closes its connection.
- main.py reads OPENAI_API_KEY at import. get_schema (12) collects table names, columns, types and foreign keys. clean_sql (30) strips code fences and extracts SELECT through a semicolon or end. It can truncate quoted text. validate_sql (40) checks a prefix. ensure_limit (47) appends LIMIT 10 only if the substring is absent. generate_sql (54) prompts gpt-4o-mini with the question and schema without specifying SQL dialect, then cleans the reply. execute_sql (84) fetches every returned row into pandas or returns an exception string. ask_db (95) coordinates these steps and returns a three-item tuple. Schema and provider exceptions can escape. No custom classes.
- requirements.txt lists Streamlit for UI, pandas for data, SQLAlchemy for connections and metadata, PyMySQL for MySQL, Plotly for charts, OpenAI for generation and cryptography for possible driver support. No versions specified. Python version and resolved packages remain unknown.
- Procfile defines the web process. railway.json repeats its Streamlit command using PORT and all interfaces. Keep both consistent. Neither establishes persistent storage. Actual Railway settings unknown.
- .gitignore excludes two named environments, Python cache, DB files, .env and editor/OS files. Plain venv/ is missing. Ignore rules leave historical commits intact.
- README.md describes login, both engines, OpenAI and charts accurately at source level. Automatic correction has no error-driven retry. Setup, storage, configuration and safety guidance are missing. The original brief mentions query history but session state holds one result.

## Prioritized work and acceptance checks

1. P0 Address historical account exposure and establish whether any credentials were real. See SECURITY.md.
2. P0 Before connecting valuable data, separate read and management privileges, bind the active connection to its owner and target, require explicit confirmation for replacement and deletion. Verify switching databases cannot affect the previous one.
3. P1 Add dialect-aware SQL parsing, scoped table access, hard row and time limits. Test oversized reads, disallowed statements and cancellation using disposable data.
4. P1 Fix authentication, paths, network restrictions, upload limits and error handling described in SECURITY.md. Verify two isolated test accounts and invalid input handling.
5. P1 Reproduce a clean local launch, record versions, pin tested dependencies and add automated login, upload, switching and query tests with a fake AI client.
6. P2 Load previews on demand, avoid parsing unchanged uploads and inspecting every table repeatedly. Measure query counts before and after. Separate UI, database operations and provider calls. Document setup and verify persistence across restarts before hosting.

These priorities reflect potential impact. No latency, exploitability or production behavior was measured.
