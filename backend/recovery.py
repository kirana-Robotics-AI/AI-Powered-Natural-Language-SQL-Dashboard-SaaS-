"""One-time recovery codes for username-only local accounts."""
import hashlib
import secrets
import time
from contextlib import closing

from fastapi import Depends, HTTPException, Response
from pydantic import SecretStr



def issue(db,owner):
    code=secrets.token_urlsafe(24)
    with closing(db()) as c,c:
        c.execute("CREATE TABLE IF NOT EXISTS recovery(owner TEXT PRIMARY KEY, digest TEXT, expires INTEGER)")
        c.execute("INSERT OR REPLACE INTO recovery VALUES(?,?,?)",
                  (owner,hashlib.sha256(code.encode()).hexdigest(),int(time.time())+86400*90))
    return code


def install(app,user,db,hasher,Account):
    from .mail_recovery import install_email, setup
    install_email(app,user,db,hasher)

    class Reset(Account):
        code: SecretStr

    @app.post("/api/recovery/code")
    def generate(account=Depends(user)):
        return {"code":issue(db,account[0])}

    @app.post("/api/recovery/reset")
    def reset(body:Reset,response:Response):
        digest=hashlib.sha256(body.code.get_secret_value().strip().encode()).hexdigest()
        with closing(db()) as c,c:
            c.execute("CREATE TABLE IF NOT EXISTS recovery(owner TEXT PRIMARY KEY, digest TEXT, expires INTEGER)")
            setup(c)
            c.execute("BEGIN IMMEDIATE")
            row=c.execute("""SELECT owner FROM recovery JOIN users ON users.id=recovery.owner
                WHERE users.name=? AND digest=? AND expires>?""",
                (body.username.lower(),digest,time.time())).fetchone()
            if not row:
                row=c.execute("""SELECT owner FROM mail_codes JOIN users ON users.id=mail_codes.owner
                    WHERE users.name=? AND digest=? AND purpose='reset' AND issued>?""",
                    (body.username.lower(),digest,time.time()-900)).fetchone()
            if not row:
                raise HTTPException(400,"Invalid username or recovery code, or the code expired.")
            owner=row[0]
            c.execute("UPDATE users SET hash=? WHERE id=?",(hasher.hash(body.password.get_secret_value()),owner))
            c.execute("DELETE FROM recovery WHERE owner=?",(owner,))
            c.execute("DELETE FROM mail_codes WHERE owner=?",(owner,))
            c.execute("DELETE FROM sessions WHERE owner=?",(owner,))
        response.delete_cookie("studio")
        return {"reset":True}


if __name__=="__main__":
    from .api import db
    with closing(db()) as c:
        row=c.execute("SELECT id FROM users WHERE name=?",(input("Local username: ").strip().lower(),)).fetchone()
    if not row:
        raise SystemExit("Unknown local account.")
    print("One-time recovery code:",issue(db,row[0]))
