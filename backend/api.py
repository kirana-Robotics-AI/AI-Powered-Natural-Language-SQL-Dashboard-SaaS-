import tempfile
from starlette.concurrency import run_in_threadpool
from .storage import ingest, FILE_BYTES, MAX_TABLES, parquet
from .query_types import prepare
from .questions import local_sql
from .processing import integrate, needs_processing
import hashlib
import json
import os
import re
import secrets
import sqlite3
import time
from contextlib import closing, asynccontextmanager
from . import deletion
from pathlib import Path

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, SecretStr

root = Path(__file__).resolve().parents[1]
data = root / ".local-data"

@asynccontextmanager
async def lifespan(app):
    deletion.retry_cleanup(db)
    yield

app = FastAPI(title="Query Studio",lifespan=lifespan)
hasher = PasswordHasher()


def db(name="accounts"):
    data.mkdir(exist_ok=True)
    return sqlite3.connect(data / f"{name}.db", check_same_thread=False)


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method == "POST" and request.headers.get("x-studio") != "1":
        return Response(status_code=403)
    result = await call_next(request)
    result.headers["Cache-Control"] = "no-store"
    return result


class Account(BaseModel):
    username: str = Field(pattern=r"^[a-zA-Z0-9_-]{3,32}$")
    password: SecretStr = Field(min_length=10, max_length=128)


class LoginDetails(Account):
    email: str = ""


@app.post("/api/auth/{mode}")
def authenticate(mode: str, account: LoginDetails, response: Response):
    name = account.username.lower()
    password = account.password.get_secret_value()
    with closing(db()) as c, c:
        c.execute("CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY,name TEXT UNIQUE,hash TEXT)")
        c.execute("CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,owner TEXT,expiry REAL)")
        if mode == "register":
            from .mail_recovery import validate_address, setup
            address=validate_address(account.email)
            setup(c)
            owner=secrets.token_hex(16)
            try:
                c.execute("INSERT INTO users VALUES(?,?,?)", (owner, name, hasher.hash(password)))
                c.execute("INSERT INTO signup_email VALUES(?,?)",(owner,address))
            except sqlite3.IntegrityError:
                raise HTTPException(409, "Choose another username.")
        elif mode != "login":
            raise HTTPException(404)
        row = c.execute("SELECT id,hash FROM users WHERE name=?", (name,)).fetchone()
        try:
            if not row or not hasher.verify(row[1], password):
                raise HTTPException(401, "Invalid credentials.")
        except VerifyMismatchError:
            raise HTTPException(401, "Invalid credentials.")
        token = secrets.token_urlsafe(32)
        c.execute("DELETE FROM sessions WHERE expiry <= ?", (time.time(),))
        if not c.execute("SELECT 1 FROM users WHERE id=? AND hash=?",row).fetchone():
            raise HTTPException(401,"Sign in again.")
        c.execute("INSERT INTO sessions VALUES(?,?,?)", (digest(token), row[0], time.time()+28800))
        response.set_cookie("studio", token, httponly=True, samesite="strict", max_age=28800)
    return name


def user(request: Request):
    with deletion.gate:
        account = session_account(request)
        deletion.active[account[0]] += 1
    try:
        yield account
    finally:
        with deletion.gate:
            deletion.active[account[0]] -= 1
            if not deletion.active[account[0]]:
                del deletion.active[account[0]]


def session_account(request: Request):
    token = request.cookies.get("studio")
    if token:
        with closing(db()) as c:
            row = c.execute("SELECT owner,name FROM sessions JOIN users ON owner=id WHERE token=? AND expiry>?",
                            (digest(token), time.time())).fetchone()
            if row:
                return row
    raise HTTPException(401, "Please sign in.")


@app.post("/api/logout")
def logout(request: Request, response: Response, account=Depends(user)):
    with closing(db()) as c, c:
        c.execute("DELETE FROM sessions WHERE token=?", (digest(request.cookies["studio"]),))
    response.delete_cookie("studio")


def workspace(account=Depends(user)):
    with closing(db(account[0])) as c:
        # Archive only the original seeded table. Never remove uploaded sales data.
        ddl = c.execute("SELECT sql FROM sqlite_master WHERE name='sales'").fetchone()
        if ddl and ddl[0] == "CREATE TABLE sales(month TEXT, region TEXT, product TEXT, revenue INTEGER)":
            expected = [
                (f"2026-{m:02}", region, product, (m*137+i*311+j*167)%950+150+m*35)
                for m in range(1,13) for i,region in enumerate(["North","South","East","West"])
                for j,product in enumerate(["Keyboard","Monitor","Headset"])]
            with c:
                c.execute("BEGIN IMMEDIATE")
                if (not c.execute("SELECT 1 FROM sqlite_master WHERE name='_legacy_sample'").fetchone()
                        and c.execute("SELECT * FROM sales ORDER BY rowid LIMIT 145").fetchall()==expected):
                    c.execute("ALTER TABLE sales RENAME TO _legacy_sample")
        yield c


def schema(c):
    return {name: [r[1] for r in c.execute(f'PRAGMA table_info("{name}")')]
            for name, in c.execute("SELECT name FROM sqlite_master WHERE type='table'") if not name.startswith("_")}


def revision(c, owner):
    # Reject confirmations from an older schema or a different account.
    version = c.execute("PRAGMA schema_version").fetchone()[0]
    return digest(f"{owner}:{version}")


@app.get("/api/workspace")
def overview(account=Depends(user), c=Depends(workspace)):
    c.execute("CREATE TABLE IF NOT EXISTS _studio(kind TEXT,name TEXT,body TEXT,PRIMARY KEY(kind,name))")
    with c:
        c.execute("BEGIN")
        tables=schema(c)
        can_build=needs_processing(tables)
        return dict(name=account[1], tables=tables, canBuild=can_build, revision=revision(c, account[0]),
                    capacity=MAX_TABLES, ai=bool(os.getenv("OPENAI_API_KEY")))


class Removal(BaseModel):
    names: list[str] = Field(min_length=1)
    revision: str
    confirm: bool


@app.post("/api/datasets/remove")
def remove_datasets(request: Removal, account=Depends(user), c=Depends(workspace)):
    staged = []
    names = set(request.names)
    if not request.confirm:
        raise HTTPException(400, "Confirm removal first.")
    try:
        with c:
            c.execute("BEGIN IMMEDIATE")
            tables = schema(c)
            if request.revision != revision(c, account[0]) or not names.issubset(tables):
                raise HTTPException(409, "Workspace changed. Refresh and review the datasets again.")
            private = {name for name, in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if "_studio" in private:
                c.executemany("DELETE FROM _studio WHERE kind IN ('types','layout') AND name=?",[(n,) for n in names])
                for name, body in c.execute("SELECT name,body FROM _studio WHERE kind='version'").fetchall():
                    entry = json.loads(body)
                    if name in names:
                        c.execute("DELETE FROM _studio WHERE kind='version' AND name=?", (name,))
                    elif entry["source"] in names:
                        entry["removed_source"] = entry.pop("source")
                        entry["source"] = None
                        c.execute("UPDATE _studio SET body=? WHERE kind='version' AND name=?",
                                  (json.dumps(entry), name))
            for name in names:
                if not re.fullmatch("[a-z][a-z0-9_]{0,62}", name):
                    raise HTTPException(400, "Invalid dataset name.")
                path = parquet(c, name)
                if path.exists():
                    temp = path.with_name(secrets.token_hex(20)+".pending")
                    path.rename(temp)
                    staged.append((path,temp))
                if "_imports" in private:
                    c.execute("DELETE FROM _imports WHERE name=?", (name,))
                c.execute(f'DROP TABLE "{name}"')
    except Exception:
        for path,temp in reversed(staged):
            temp.rename(path)
        raise
    for _,temp in staged:
        temp.unlink(missing_ok=True)
    return {"removed": sorted(names)}


@app.post("/api/import/{table}")
async def upload(table: str, request: Request, account=Depends(user)):
    if not re.fullmatch("[a-z][a-z0-9_]{0,62}", table) or table.startswith("sqlite_"):
        raise HTTPException(400, "Use lowercase letters, digits and underscores, starting with a letter.")
    length=request.headers.get("content-length","0")
    if not length.isdecimal() or len(length)>16 or int(length)>FILE_BYTES:
        raise HTTPException(413,"Maximum file size is 500 MB.")
    with tempfile.TemporaryDirectory() as directory:
        path=Path(directory)/"incoming.csv"
        size=0
        with path.open("wb") as output:
            async for part in request.stream():
                size+=len(part)
                if size>FILE_BYTES:
                    raise HTTPException(413,"Maximum file size is 500 MB.")
                await run_in_threadpool(output.write,part)
        from .formats import import_file
        return await run_in_threadpool(import_file,db,schema,account[0],table,path,request.query_params.get("format","csv"))


@app.post("/api/process")
def process(account=Depends(user),c=Depends(workspace)):
    return {"dataset":integrate(c,db,schema,account[0])}


class Query(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    selected: str | None = None


@app.post("/api/generate")
def generate(q: Query, c=Depends(workspace)):
    tables=schema(c)
    if needs_processing(tables):
        raise HTTPException(409,"Process the Olist dataset before generating SQL.")
    local = local_sql(q.text, tables, q.selected)
    if local:
        return local
    if not os.getenv("OPENAI_API_KEY"):
        raise HTTPException(503, "No local match. AI is disabled.")
    if q.selected in tables and {"order_id","total_value","review_score"} <= set(tables[q.selected]):
        tables={q.selected:tables[q.selected]}
    from openai import OpenAI
    try:
        with OpenAI(timeout=20, max_retries=0) as client:
            answer = client.chat.completions.create(model="gpt-4o-mini", messages=[
                {"role":"system","content":"Return only one SQLite SELECT, no markdown. Use unqualified table names. Plain numeric measures are numeric, identifiers are text, blanks are NULL. Use real division for ratios. Avoid double counting by aggregating each many-side to the required grain before joining. Schema: "+json.dumps(tables)},
                {"role":"user","content":f"Selected dataset: {q.selected}. Question: {q.text}"}])
            return answer.choices[0].message.content or ""
    except Exception:
        raise HTTPException(502, "SQL generation failed. Try again or edit SQL manually.")


@app.post("/api/query")
def query(q: Query, c=Depends(workspace)):
    tables = schema(c)
    if needs_processing(tables):
        raise HTTPException(409,"Process the Olist dataset before querying.")
    functions = set("sum avg count min max round coalesce nullif lower upper length substr strftime date abs total ifnull trim".split())

    def authorize(action, target, field, database, source):
        if action == sqlite3.SQLITE_FUNCTION and field=="typeof":
            return sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_FUNCTION and source in tables and field == "char":
            return sqlite3.SQLITE_OK
        ok = (action == sqlite3.SQLITE_SELECT or
              action == sqlite3.SQLITE_READ and target in tables or
              action == sqlite3.SQLITE_FUNCTION and field in functions)
        return sqlite3.SQLITE_OK if ok else sqlite3.SQLITE_DENY

    c.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 100000)
    c.setlimit(sqlite3.SQLITE_LIMIT_COLUMN, 1000)
    c.setlimit(sqlite3.SQLITE_LIMIT_EXPR_DEPTH, 50)
    deadline = time.monotonic()+10
    c.set_progress_handler(lambda: int(time.monotonic()>deadline), 1000)
    try:
        c.execute("BEGIN")
        numeric = prepare(c,q.text,tables,authorize)
        c.execute("PRAGMA query_only=ON")
        c.set_authorizer(authorize)
        deadline = time.monotonic()+2
        cur = c.execute(q.text)
        if not cur.description:
            raise ValueError
        rows = []
        size = 0
        for row in cur:
            size += len(json.dumps(row, allow_nan=False))
            if size > 2_000_000:
                raise ValueError
            rows.append(row)
            if len(rows) == 201:
                break
        return dict(columns=[x[0] for x in cur.description], rows=rows[:200], truncated=len(rows)>200,numeric=numeric)
    except (sqlite3.Error, TypeError, ValueError):
        raise HTTPException(400, "Check table and column names. Only small read-only queries are supported.")


from .catalog import register_catalog
deletion.install(app,user,db,hasher)
from .recovery import install as install_recovery
install_recovery(app,user,db,hasher,Account)
from .sources import install_sources
install_sources(app,user,db,schema)
from .business import install_business
install_business(app, workspace, schema)
from .stats import install_stats
install_stats(app, workspace, schema)
from .charts import install_charts
install_charts(app,workspace,schema)
register_catalog(app, workspace, user, schema, revision, parquet)
from .analytics import install
install(app, workspace, schema)

if (root / "frontend/dist").is_dir():
    app.mount("/", StaticFiles(directory=root / "frontend/dist", html=True))
