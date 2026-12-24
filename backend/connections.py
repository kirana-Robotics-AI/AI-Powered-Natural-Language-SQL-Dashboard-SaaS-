"""Account-owned database profiles, secret storage and bounded access history."""
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import socket
import sqlite3
import time
from contextlib import closing, contextmanager
from threading import Lock

from cryptography.fernet import Fernet, InvalidToken
from fastapi import Depends, Form, HTTPException

key_lock = Lock()


def cipher(c):
    key = os.getenv("STUDIO_CONNECTION_KEY")
    if not key:
        path = Path(c.execute("PRAGMA database_list").fetchone()[2]).parent / "connections.key"
        with key_lock:
            if not path.exists():
                with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
                    f.write(Fernet.generate_key())
            key = path.read_bytes()
    return Fernet(key)


def endpoint(kind, server, approved, resolve=True):
    if kind not in ("MySQL", "PostgreSQL"):
        raise HTTPException(400, "Choose MySQL or PostgreSQL.")
    host, _, port = server.rpartition(":")
    if (not re.fullmatch(r"[0-9]{1,5}",port) or not 1 <= int(port) <= 65535
            or len(host)>253 or not all(re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?",p)
                                        for p in host.split("."))):
        raise HTTPException(400, "Enter a hostname or IPv4 address and a valid port.")
    if server in approved:
        return None
    if "." not in host or int(port)<1024 or os.getenv("STUDIO_CUSTOM_DATABASES","1")!="1":
        raise HTTPException(400, "Use an approved server or a public host on port 1024 or above.")
    if not resolve:
        return None
    try:
        records = socket.getaddrinfo(host,int(port),type=socket.SOCK_STREAM)
    except OSError:
        raise HTTPException(400, "Could not resolve the database hostname.") from None
    addresses = [ipaddress.ip_address(r[4][0]) for r in records]
    if not addresses or any(not a.is_global or a.is_multicast or a.is_reserved or
                            (a.version==6 and (a.ipv4_mapped or a.sixtofour or a.teredo))
                            for a in addresses):
        raise HTTPException(400, "Private or special addresses require an administrator-approved server.")
    return str(addresses[0])


@contextmanager
def store(db):
    with closing(db()) as c, c:
        c.execute("""CREATE TABLE IF NOT EXISTS connections(
            owner TEXT, id TEXT PRIMARY KEY, label TEXT COLLATE NOCASE, kind TEXT,
            server TEXT, database_name TEXT, login TEXT, secret BLOB, UNIQUE(owner,label))""")
        c.execute("""CREATE TABLE IF NOT EXISTS connection_events(
            owner TEXT, profile TEXT, stamp INTEGER, action TEXT, outcome TEXT)""")
        yield c


def credentials(db,owner,profile,kind,password):
    with store(db) as c:
        row=c.execute("SELECT server,database_name,login,secret FROM connections WHERE owner=? AND id=? AND kind=?",
                      (owner,profile,kind)).fetchone()
        if not row:
            raise HTTPException(404,"Connection not found.")
        server,database,login,secret=row
        if secret and not password:
            try:
                payload=json.loads(cipher(c).decrypt(secret))
                if payload[:-1]!=[owner,profile,kind,server,database,login]:
                    raise InvalidToken
                password=payload[-1]
            except (InvalidToken,ValueError,OSError):
                raise HTTPException(400,"Cannot unlock this password. Recreate the connection.") from None
        return server,database,login,password


@contextmanager
def log_access(db,owner,profile,action):
    with store(db) as c:
        c.execute("BEGIN IMMEDIATE")
        now=int(time.time())
        if c.execute("SELECT count(*) FROM connection_events WHERE owner=? AND stamp>?",(owner,now-60)).fetchone()[0]>=30:
            raise HTTPException(429,"Too many connection attempts. Wait a minute.")
        event=c.execute("INSERT INTO connection_events VALUES(?,?,?,?,?)",
                        (owner,profile,now,action,"Started")).lastrowid
        c.execute("""DELETE FROM connection_events WHERE owner=? AND rowid NOT IN
                  (SELECT rowid FROM connection_events WHERE owner=? ORDER BY rowid DESC LIMIT 100)""",(owner,owner))
    outcome="Failed"
    try:
        yield
        outcome="Succeeded"
    finally:
        with store(db) as c:
            c.execute("UPDATE connection_events SET outcome=? WHERE owner=? AND rowid=?",(outcome,owner,event))


def install_connections(app,user,db,servers):
    @app.get("/api/connections")
    def profiles(account=Depends(user)):
        with store(db) as c:
            c.row_factory=sqlite3.Row
            items=c.execute("""SELECT id,label,kind,server,database_name AS dbname,login,
                              secret IS NOT NULL AS remembered FROM connections WHERE owner=? ORDER BY label""",(account[0],))
            events=c.execute("""SELECT profile,stamp,action,outcome FROM connection_events
                             WHERE owner=? ORDER BY rowid DESC LIMIT 20""",(account[0],))
            return dict(items=list(map(dict,items)),events=list(map(dict,events)))

    @app.post("/api/connections")
    def save(kind:str=Form(),label:str=Form(""),server:str=Form(""),database:str=Form(""),
             login:str=Form(""),password:str=Form(""),remember:str=Form(""),account=Depends(user)):
        label=label.strip()
        if not label or len(label)>64 or not re.fullmatch(r"[A-Za-z0-9_-]{1,63}",database) or not 1<=len(login.strip())<=128:
            raise HTTPException(400,"Enter a connection name, database name and read-only username.")
        endpoint(kind,server,servers(kind))
        profile=secrets.token_hex(16)
        owner=account[0]
        with store(db) as c:
            secret=None
            if remember=="yes":
                if not password:
                    raise HTTPException(400,"Enter a password to remember it.")
                payload=[owner,profile,kind,server,database,login,password]
                secret=cipher(c).encrypt(json.dumps(payload).encode())
            if not c.execute("INSERT OR IGNORE INTO connections VALUES(?,?,?,?,?,?,?,?)",
                             (owner,profile,label,kind,server,database,login,secret)).rowcount:
                raise HTTPException(409,"Choose another connection name.")
        return dict(id=profile)

    @app.post("/api/connections/{profile}/remove")
    def remove(profile:str,account=Depends(user)):
        with store(db) as c:
            if not c.execute("DELETE FROM connections WHERE id=? AND owner=?",(profile,account[0])).rowcount:
                raise HTTPException(404,"Connection not found.")
            c.execute("UPDATE connection_events SET profile='removed' WHERE profile=? AND owner=?",(profile,account[0]))
        return dict(removed=True)
