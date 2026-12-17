import csv
import hashlib
import io
import json
import os
import re
import secrets
import sqlite3
import time
from contextlib import closing
from pathlib import Path

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, SecretStr

root = Path(__file__).resolve().parents[1]
data = root / ".local-data"
app = FastAPI(title="Query Studio")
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


@app.post("/api/auth/{mode}")
def authenticate(mode: str, account: Account, response: Response):
    name = account.username.lower()
    password = account.password.get_secret_value()
    with closing(db()) as c, c:
        c.execute("CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY,name TEXT UNIQUE,hash TEXT)")
        c.execute("CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,owner TEXT,expiry REAL)")
        if mode == "register":
            try:
                c.execute("INSERT INTO users VALUES(?,?,?)", (secrets.token_hex(16), name, hasher.hash(password)))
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
        c.execute("INSERT INTO sessions VALUES(?,?,?)", (digest(token), row[0], time.time()+28800))
        response.set_cookie("studio", token, httponly=True, samesite="strict", max_age=28800)
    return name


def user(request: Request):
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


@app.get("/api/workspace")
def overview(account=Depends(user), c=Depends(workspace)):
    return dict(name=account[1], tables=schema(c), ai=bool(os.getenv("OPENAI_API_KEY")))


@app.post("/api/import/{table}")
async def upload(table: str, request: Request, account=Depends(user)):
    if not re.fullmatch("[a-z][a-z0-9_]{0,31}", table) or table.startswith("sqlite_"):
        raise HTTPException(400, "Use lowercase letters, digits and underscores, starting with a letter.")
    raw = bytearray()
    async for part in request.stream():
        if len(raw)+len(part) > 2_000_000:
            raise HTTPException(413, "Maximum file size is 2 MB.")
        raw.extend(part)
    try:
        reader = csv.reader(io.StringIO(raw.decode("utf-8-sig")), strict=True)
        fields = [re.sub(r"[^A-Za-z0-9_]+", "_", h.strip()) for h in next(reader)]
        if not 1 <= len(fields) <= 40 or len(set(map(str.lower, fields))) != len(fields) or any(
                not re.fullmatch("[A-Za-z_][A-Za-z0-9_]{0,63}", f) for f in fields):
            raise ValueError
        rows = []
        for row in reader:
            if not row:
                continue
            if len(rows) >= 10000 or len(row) != len(fields) or any(len(x)>2000 for x in row):
                raise ValueError
            rows.append(row)
        if not rows:
            raise ValueError
    except (ValueError, StopIteration, csv.Error):
        raise HTTPException(400, "Use UTF-8 CSV with unique simple headers, 1–40 columns and 1–10,000 rows.")
    with closing(db(account[0])) as c, c:
        c.execute("BEGIN IMMEDIATE")
        if table in schema(c) or len(schema(c)) >= 20:
            raise HTTPException(409, "Table already exists or workspace is full.")
        cols = ",".join(f'"{f}"' for f in fields)
        c.execute(f'CREATE TABLE "{table}" ({cols})')
        c.executemany(f'INSERT INTO "{table}" VALUES ({",".join("?" for _ in fields)})', rows)
    return len(rows)


class Query(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


@app.post("/api/generate")
def generate(q: Query, c=Depends(workspace)):
    if not os.getenv("OPENAI_API_KEY"):
        raise HTTPException(503, "AI is disabled.")
    from openai import OpenAI
    try:
        with OpenAI(timeout=20, max_retries=0) as client:
            answer = client.chat.completions.create(model="gpt-4o-mini", messages=[
                {"role":"system","content":"Return only one SQLite SELECT, no markdown. Schema: "+json.dumps(schema(c))},
                {"role":"user","content":q.text}])
            return answer.choices[0].message.content or ""
    except Exception:
        raise HTTPException(502, "SQL generation failed. Try again or edit SQL manually.")


@app.post("/api/query")
def query(q: Query, c=Depends(workspace)):
    tables = schema(c)
    functions = set("sum avg count min max round coalesce nullif lower upper length substr strftime date abs total ifnull".split())

    def authorize(action, target, field, *args):
        ok = (action == sqlite3.SQLITE_SELECT or
              action == sqlite3.SQLITE_READ and target in tables or
              action == sqlite3.SQLITE_FUNCTION and field in functions)
        return sqlite3.SQLITE_OK if ok else sqlite3.SQLITE_DENY

    c.execute("PRAGMA query_only=ON")
    c.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 100000)
    c.setlimit(sqlite3.SQLITE_LIMIT_COLUMN, 50)
    c.setlimit(sqlite3.SQLITE_LIMIT_EXPR_DEPTH, 50)
    c.set_authorizer(authorize)
    deadline = time.monotonic()+2
    c.set_progress_handler(lambda: int(time.monotonic()>deadline), 1000)
    try:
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
        return dict(columns=[x[0] for x in cur.description], rows=rows[:200], truncated=len(rows)>200)
    except (sqlite3.Error, TypeError, ValueError):
        raise HTTPException(400, "Check table and column names. Only small read-only queries are supported.")


from .analytics import install
install(app, workspace, schema)

if (root / "frontend/dist").is_dir():
    app.mount("/", StaticFiles(directory=root / "frontend/dist", html=True))
