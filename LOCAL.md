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

CSV imports accept UTF-8 files up to 2 MB with simple unique headers. Values stay text to preserve IDs. Use CAST for numeric sorting. Query results show up to 200 rows. History lasts until reload or logout.

Optional OPENAI_API_KEY in the server environment enables paid generation using the question and schema. Review SQL before running. Keep this build local.
