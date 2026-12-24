"""Read-only source snapshots. Only workspace copies are queried by the editor."""
import csv
import os
import re
import sqlite3
import socket
import tempfile
import time
from contextlib import closing, contextmanager
from pathlib import Path

from fastapi import Depends, File, Form, HTTPException, UploadFile

from .connections import credentials, endpoint, install_connections, log_access
from .storage import FILE_BYTES, ingest


def servers(kind=""):
    configured = os.getenv("STUDIO_DB_SERVERS")
    if configured is None and kind == "MySQL":
        local = Path(__file__).resolve().parents[1] / ".local-data" / "mysql-server.txt"
        if local.is_file() and local.read_text(encoding="utf-8").strip() == "localhost:3306":
            return ["localhost:3306"]
    return [s for s in (configured or "").replace(" ", "").split(",")
            if re.fullmatch(r"[a-zA-Z0-9.-]+:[0-9]{1,5}", s)]


@contextmanager
def source(kind, upload, work, server, database, login, password):
    if kind == "SQLite":
        if not upload or upload.size is None or upload.size > FILE_BYTES:
            raise HTTPException(400, "Select a SQLite snapshot up to 500 MB.")
        path = work / "snapshot.db"
        with path.open("wb") as out:
            while block := upload.file.read(1048576):
                out.write(block)
        with closing(sqlite3.connect(path.as_uri()+"?mode=ro&immutable=1", uri=True)) as conn:
            conn.execute("PRAGMA trusted_schema=OFF")
            conn.execute("PRAGMA query_only=ON")
            conn.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 4000000)
            end = time.monotonic()+30
            conn.set_progress_handler(lambda: int(time.monotonic()>end), 10000)
            tables = [r[1] for r in conn.execute("PRAGMA main.table_list")
                      if r[2]=="table" and not r[1].lower().startswith("sqlite_")]
            yield tables, conn.cursor(), '"', ""
        return
    address = endpoint(kind, server, servers(kind))
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,63}",database) or not login or not password:
        raise HTTPException(400, "Enter a database name, read-only user and password.")
    host, port = server.split(":")
    settings = dict(host=host,port=int(port),user=login,password=password,connect_timeout=6)
    if kind == "PostgreSQL":
        import psycopg
        if address:
            settings["hostaddr"] = address
        with psycopg.connect(**settings,dbname=database,sslmode="verify-full",
                             sslrootcert=os.getenv("STUDIO_DB_CA","system"),
                             options="-c default_transaction_read_only=on -c statement_timeout=30000") as conn:
            conn.execute("SET TRANSACTION READ ONLY")
            tables = conn.execute("SELECT table_name FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE'")
            yield [r[0] for r in tables], conn.cursor(name="snapshot"), '"', 'public.'
    else:
        import pymysql
        mysql = pymysql.connect(**settings,defer_connect=bool(address),database=database,read_timeout=30,local_infile=False,
                             ssl_ca=os.getenv("STUDIO_DB_CA"),ssl_verify_cert=True,ssl_verify_identity=True)
        if address:
            sock = socket.create_connection((address,int(port)),timeout=6)
            try:
                mysql.connect(sock=sock)
            except Exception:
                sock.close()
                raise
        with mysql as conn:
            with conn.cursor() as cur:
                cur.execute("SHOW SESSION STATUS LIKE 'Ssl_cipher'")
                if not (cur.fetchone() or ("",""))[1]:
                    raise HTTPException(400, "MySQL requires TLS.")
                cur.execute("START TRANSACTION READ ONLY")
                cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema=DATABASE() AND table_type='BASE TABLE'")
                tables = [r[0] for r in cur]
            yield tables, conn.cursor(pymysql.cursors.SSCursor), '`', ""


def install_sources(app, user, db, schema):
    install_connections(app,user,db,servers)

    @app.get("/api/servers")
    def configured(kind:str="", account=Depends(user)):
        return servers(kind)

    @app.post("/api/source")
    def snapshot(kind:str=Form(), upload:UploadFile|None=File(None), server:str=Form(""),
                 database:str=Form(""), login:str=Form(""), password:str=Form(""),
                 table:str=Form(""), destination:str=Form(""), profile:str=Form(""), account=Depends(user)):
        if kind=="SQLite":
            return execute(kind,upload,server,database,login,password,table,destination,account)
        if profile:
            server,database,login,password=credentials(db,account[0],profile,kind,password)
        action="Import" if destination else "Preview" if table else "Test"
        with log_access(db,account[0],profile,action):
            return execute(kind,upload,server,database,login,password,table,destination,account)

    def execute(kind,upload,server,database,login,password,table,destination,account):
        if destination and (not re.fullmatch("[a-z][a-z0-9_]{0,62}",destination)
                            or destination.startswith("sqlite_")):
            raise HTTPException(400,"Choose a lowercase dataset name starting with a letter.")
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            path = work / "data.csv"
            try:
                with source(kind,upload,work,server,database,login,password) as (tables,cur,q,prefix):
                    if not table and not destination:
                        return dict(tables=sorted(tables))
                    if not table or table not in tables:
                        raise HTTPException(400,"Select an available table.")
                    ident = q+table.replace(q,q+q)+q
                    cur.execute(f"SELECT * FROM {prefix}{ident}"+("" if destination else " LIMIT 5"))
                    fields = [d[0] for d in cur.description]
                    with path.open("w",encoding="utf-8",newline="") as out:
                        writer = csv.writer(out)
                        writer.writerow(fields)
                        preview = []
                        for row in cur:
                            if any(isinstance(v,(bytes,bytearray,memoryview,dict,list)) for v in row):
                                raise HTTPException(400,"Only scalar text, dates and numbers are supported.")
                            if not destination:
                                preview.append([str(v)[:200] if v is not None else None for v in row])
                                continue
                            writer.writerow(row)
                            if out.tell()>FILE_BYTES:
                                raise HTTPException(413,"Snapshot exceeds 500 MB.")
                        if not destination:
                            return dict(fields=fields,rows=preview)
            except HTTPException:
                raise
            except Exception:
                raise HTTPException(400,"Cannot read source. Check the snapshot, TLS, credentials and permissions.") from None
            return dict(rows=ingest(db,schema,account[0],destination,path))
