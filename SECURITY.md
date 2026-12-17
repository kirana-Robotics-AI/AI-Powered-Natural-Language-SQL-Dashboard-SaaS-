# Local security review · keep private pending triage

Commit 21915f88 added users.db with two account rows and an empty data.db. Commit 1af5baf0 removed both. Only the account count was queried. Whether these are real accounts and how passwords were stored then remain unknown. Treat any real credentials as exposed. Reset affected and reused passwords, invalidate associated sessions, review access and coordinate any history cleanup with collaborators. Do not publish this report before triage.

## Risks from source inspection

- auth.py uses fast unsalted SHA-256. Plan salted Argon2id and a reset or migration flow. Bound SQL values are a positive control. Add input checks and login throttling. No explicit session expiry or role checks found.
- app.py builds filenames from usernames. Case differences on Windows may map separate accounts to one file. Use server-generated IDs and a constrained storage directory.
- SQLite initializes only when engine is empty. Switching back from MySQL can leave MySQL active under a SQLite success label. A failed connection can retain an old target. Clear results and close the old engine on changes. Block actions until the target is verified.
- CSV replacement and DROP share the query engine. No second confirmation. Table names are interpolated into SQL. Use verified identifiers and dialect-aware quoting. Restrict writes by owner and role. Bound upload bytes, rows, columns and file count before processing.
- MySQL host input permits arbitrary connection attempts from the server. Restrict destinations and outbound network access. Construct URLs with structured fields and close probe connections. Hide raw database exceptions.
- SELECT prefix checks and prompt instructions cannot enforce read-only access. No mandatory read-only credentials, statement timeout or hard maximum found. Existing limits can exceed ten. Enforce permission boundaries independently of model output.
- Schema metadata and user questions leave the app for OpenAI. Limit metadata and explain data sharing. No explicit result-row transfer in the prompt. Local database durability depends on hosting storage and backups.

APP-01 uses Argon2id, hashed session tokens, eight-hour HTTP-only cookies and SQLite query controls. Local HTTP only. Add HTTPS secure cookies, abuse controls and resource isolation before hosting. Keep .local-data private and review OneDrive sync before using sensitive data.

APP-03 · _studio stores private briefs and lineage outside the SQL allowlist. Use synthetic data during local testing. JSON reports include raw samples. Join checks are advisory.
