"""Self-service deletion for the local single-process workspace."""
from collections import Counter
from contextlib import closing
import hashlib
from pathlib import Path
import re
from threading import Lock
import time

from argon2.exceptions import VerifyMismatchError
from fastapi import Depends, HTTPException, Response
from pydantic import BaseModel, SecretStr

from . import mail_recovery
from .cache import Cache

active = Counter()
gate = Lock()


class Confirmation(BaseModel):
    password: SecretStr
    confirmation: str = ""
    code: SecretStr = SecretStr("")


def cleanup(db,owner):
    if not re.fullmatch("[0-9a-f]{32}",owner):
        raise ValueError("Invalid workspace identifier")
    with closing(db()) as c,c:
        if not c.execute("SELECT 1 FROM pending_cleanup WHERE owner=?",(owner,)).fetchone():
            return True
        root=Path(c.execute("PRAGMA database_list").fetchone()[2]).resolve().parent
        Cache.forget(str(root/(owner+".db")))
        folder=root/(owner+".datasets")
        if folder.resolve()!=folder:
            return False
        try:
            if folder.exists():
                for item in folder.glob("*.parquet"):
                    item.unlink()
                folder.rmdir()
            for suffix in (".db",".db-wal",".db-shm",".db-journal"):
                (root/(owner+suffix)).unlink(missing_ok=True)
        except OSError:
            return False
        c.execute("DELETE FROM pending_cleanup WHERE owner=?",(owner,))
        return True


def retry_cleanup(db):
    with closing(db()) as c:
        c.execute("CREATE TABLE IF NOT EXISTS pending_cleanup(owner TEXT PRIMARY KEY)")
        owners=c.execute("SELECT owner FROM pending_cleanup").fetchall()
    for owner, in owners:
        cleanup(db,owner)


def install(app,user,db,hasher):
    def authenticate(owner,body):
        with closing(db()) as c,c:
            c.execute("CREATE TABLE IF NOT EXISTS deletion_attempts(owner TEXT, stamp INTEGER)")
            c.execute("DELETE FROM deletion_attempts WHERE stamp<?",(time.time()-900,))
            if c.execute("SELECT count(*) FROM deletion_attempts WHERE owner=?",(owner,)).fetchone()[0]>=5:
                raise HTTPException(429,"Too many attempts. Try again in 15 minutes.")
            c.execute("INSERT INTO deletion_attempts VALUES(?,?)",(owner,time.time()))
            row=c.execute("SELECT hash FROM users WHERE id=?",(owner,)).fetchone()
        try:
            hasher.verify(row[0],body.password.get_secret_value())
        except VerifyMismatchError:
            raise HTTPException(400,"Incorrect current password.") from None
        return row[0]

    @app.post("/api/account/deletion-code")
    def send(body:Confirmation,account=Depends(user)):
        with closing(db()) as c:
            mail_recovery.setup(c)
            row=c.execute("SELECT address FROM verified_email WHERE owner=?",(account[0],)).fetchone()
        if not row or not mail_recovery.configured():
            raise HTTPException(400,"Verified email delivery is unavailable. Check the mail configuration.")
        authenticate(account[0],body)
        mail_recovery.send_code(db,account[0],row[0],"delete")
        return {"sent":True}

    @app.post("/api/account/delete")
    def delete(body:Confirmation,response:Response,account=Depends(user)):
        owner,name=account
        if body.confirmation!="DELETE "+name:
            raise HTTPException(400,"Type the exact confirmation phrase.")
        saved=authenticate(owner,body)
        with gate,closing(db()) as c,c:
            if active[owner]!=1:
                raise HTTPException(409,"Wait for other workspace operations to finish and retry.")
            mail_recovery.setup(c)
            c.execute("CREATE TABLE IF NOT EXISTS pending_cleanup(owner TEXT PRIMARY KEY)")
            c.execute("BEGIN IMMEDIATE")
            if not c.execute("SELECT 1 FROM users WHERE id=? AND hash=?",(owner,saved)).fetchone():
                raise HTTPException(409,"Sign in again.")
            if c.execute("SELECT 1 FROM verified_email WHERE owner=?",(owner,)).fetchone():
                digest=hashlib.sha256(body.code.get_secret_value().strip().encode()).hexdigest()
                if not c.execute("""SELECT 1 FROM mail_codes JOIN verified_email USING(owner,address)
                                    WHERE owner=? AND purpose='delete' AND digest=? AND issued>?""",
                                 (owner,digest,time.time()-900)).fetchone():
                    raise HTTPException(400,"Invalid or expired account deletion code.")
            tables={row[0] for row in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            for table in ("sessions","connections","connection_events","recovery","verified_email","signup_email","mail_codes","deletion_attempts"):
                if table in tables:
                    c.execute(f"DELETE FROM {table} WHERE owner=?",(owner,))
            c.execute("DELETE FROM users WHERE id=?",(owner,))
            c.execute("INSERT INTO pending_cleanup VALUES(?)",(owner,))
        response.delete_cookie("studio")
        return {"deleted":True,"cleanupPending":not cleanup(db,owner)}
