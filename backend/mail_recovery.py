"""Verified email enrollment and short-lived password recovery."""
import hashlib
import os
import re
import secrets
import smtplib
import ssl
import time
from contextlib import closing
from email.message import EmailMessage

from argon2.exceptions import VerifyMismatchError
from fastapi import BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, SecretStr


class Enrollment(BaseModel):
    email: str
    password: SecretStr


class Verification(BaseModel):
    code: SecretStr


class RequestCode(BaseModel):
    username: str


def validate_address(value):
    address=value.strip()
    if (len(address)>254 or ".." in address or address.startswith(".") or ".@" in address
            or not re.fullmatch(r"[A-Za-z0-9._%+-]{1,64}@(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}",address)):
        raise HTTPException(400,"Enter a valid email address.")
    return address


def setup(c):
    c.execute("CREATE TABLE IF NOT EXISTS signup_email(owner TEXT PRIMARY KEY, address TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS verified_email(owner TEXT PRIMARY KEY, address TEXT)")
    c.execute("""CREATE TABLE IF NOT EXISTS mail_codes(
        owner TEXT, purpose TEXT, address TEXT, digest TEXT, issued INTEGER, PRIMARY KEY(owner,purpose))""")


def configured():
    return all(os.getenv("STUDIO_SMTP_"+k) for k in ("HOST","USER","PASSWORD","FROM"))


def deliver(address,purpose,code):
    message=EmailMessage()
    message["From"]=os.environ["STUDIO_SMTP_FROM"]
    message["To"]=address
    action={"verify":"verify your recovery email","reset":"reset your password","delete":"permanently delete your account"}[purpose]
    message["Subject"]="Query Studio - "+action
    message.set_content(f"Use this code to {action} within 15 minutes:\n\n{code}\n\nDo not share this code. If you did not request it, ignore this message.")
    host=os.environ["STUDIO_SMTP_HOST"]
    port=int(os.getenv("STUDIO_SMTP_PORT","587"))
    context=ssl.create_default_context()
    with (smtplib.SMTP_SSL(host,port,timeout=12,context=context) if port==465
          else smtplib.SMTP(host,port,timeout=12)) as client:
        if port!=465:
            client.starttls(context=context)
        client.login(os.environ["STUDIO_SMTP_USER"],os.environ["STUDIO_SMTP_PASSWORD"])
        client.send_message(message)


def send_code(db,owner,address,purpose):
    now=int(time.time())
    code=secrets.token_hex(16)
    digest=hashlib.sha256(code.encode()).hexdigest()
    with closing(db()) as c,c:
        setup(c)
        c.execute("BEGIN IMMEDIATE")
        if purpose=="reset" and not c.execute("SELECT 1 FROM verified_email WHERE owner=? AND address=?",(owner,address)).fetchone():
            return
        if c.execute("SELECT 1 FROM mail_codes WHERE owner=? AND purpose=? AND issued>?",(owner,purpose,now-60)).fetchone():
            if purpose!="reset":
                raise HTTPException(429,"Wait one minute before requesting another code.")
            return
        c.execute("INSERT OR REPLACE INTO mail_codes VALUES(?,?,?,?,?)",(owner,purpose,address,digest,now))
    try:
        deliver(address,purpose,code)
    except Exception:
        with closing(db()) as c,c:
            c.execute("DELETE FROM mail_codes WHERE digest=?",(digest,))
        if purpose!="reset":
            raise HTTPException(503,"Email delivery failed. Check the server mail configuration.") from None


def install_email(app,user,db,hasher):
    @app.get("/api/recovery/email")
    def status(account=Depends(user)):
        with closing(db()) as c:
            setup(c)
            row=c.execute("SELECT address FROM verified_email WHERE owner=?",(account[0],)).fetchone()
            pending=c.execute("SELECT address FROM signup_email WHERE owner=?",(account[0],)).fetchone()
            return dict(pending=pending[0] if pending else "",email=row[0] if row else "",configured=configured())

    @app.post("/api/recovery/enroll")
    def enroll(body:Enrollment,account=Depends(user)):
        address=validate_address(body.email)
        if not configured():
            raise HTTPException(503,"Email delivery is not configured. See LOCAL.md.")
        with closing(db()) as c:
            saved=c.execute("SELECT hash FROM users WHERE id=?",(account[0],)).fetchone()[0]
            try:
                hasher.verify(saved,body.password.get_secret_value())
            except VerifyMismatchError:
                raise HTTPException(400,"Check your current password.") from None
        send_code(db,account[0],address,"verify")
        return {"sent":True}

    @app.post("/api/recovery/verify")
    def verify(body:Verification,account=Depends(user)):
        digest=hashlib.sha256(body.code.get_secret_value().strip().encode()).hexdigest()
        with closing(db()) as c,c:
            setup(c)
            c.execute("BEGIN IMMEDIATE")
            row=c.execute("SELECT address FROM mail_codes WHERE owner=? AND purpose='verify' AND digest=? AND issued>?",
                          (account[0],digest,time.time()-900)).fetchone()
            if not row:
                raise HTTPException(400,"Invalid or expired verification code.")
            c.execute("INSERT OR REPLACE INTO verified_email VALUES(?,?)",(account[0],row[0]))
            c.execute("DELETE FROM signup_email WHERE owner=?",(account[0],))
            c.execute("DELETE FROM mail_codes WHERE owner=?",(account[0],))
            return {"email":row[0]}

    @app.post("/api/recovery/request")
    def request(body:RequestCode,tasks:BackgroundTasks):
        if not configured():
            raise HTTPException(503,"Email delivery is not configured. Use your saved recovery code.")
        with closing(db()) as c:
            setup(c)
            row=c.execute("SELECT owner,address FROM verified_email JOIN users ON users.id=owner WHERE users.name=?",
                          (body.username.strip().lower(),)).fetchone()
        if row:
            tasks.add_task(send_code,db,row[0],row[1],"reset")
        return {"requested":True}
