# Current architecture

```text
Browser → Streamlit app.py → auth.py → users.db
               │
               ├─ session state → SQLite user_<username>.db OR MySQL
               ├─ CSV → pandas → selected database ← preview / delete
               └─ ask_db → schema + question → OpenAI
                            ↓ generated SQL
                   clean → validate → limit → selected database
                            ↓
                   pandas → table / Plotly → browser
```

One Python process serves the UI and application logic. No separate REST API. Account IDs have no database foreign key to analytics files. The username determines the SQLite filename. MySQL access follows supplied database privileges.

On a fresh visit app.py imports main.py, initializes users.db and sets session defaults. Registration inserts a user. Successful login sets the flag and username then requests a rerun. The next pass skips the login block. Logout clears state and requests another pass. Widget interactions can repeat table listing and previews even when no new question is asked.

## APP-01 local migration
React → same-origin FastAPI → account store and separate SQLite file per random account ID. Optional OpenAI generation returns editable SQL. Original architecture above applies only to Streamlit.

APP-03 · Analytics.tsx calls backend/analytics.py via authenticated FastAPI routes. Profiles run in memory. Derived table and lineage metadata commit together in the user database.

APP-05 · Temporary upload → bounded worker → Parquet plus SQLite mirror. Server-owned DuckDB queries only. No persistent job queue.

Profile and count caches each hold up to 32 JSON entries of at most 1 MB in server memory. Workspace path, modification time, file size and schema version scope reuse. Profile keys include type choices and Parquet timestamp. Entries expire after five minutes and are evicted on subsequent lookups.
