from contextlib import closing
from fastapi.testclient import TestClient
from . import api,mail_recovery,deletion


def test_delete_scope(tmp_path,monkeypatch):
    monkeypatch.setattr(api,"data",tmp_path)
    headers={"X-Studio":"1"}
    with TestClient(api.app,headers=headers) as a, TestClient(api.app,headers=headers) as b:
        creds=dict(username="one",password="temporary-test-password")
        for client,name in ((a,"one"),(b,"two")):
            assert client.post("/api/auth/register",json={"email":"account@example.org",**creds,"username":name}).is_success
            assert client.post("/api/import/orders",content="id,qty\n1,2").is_success
            assert client.post("/api/recovery/code").is_success
        with closing(api.db()) as c:
            owner=c.execute("SELECT id FROM users WHERE name='one'").fetchone()[0]
        body=dict(password=creds["password"],confirmation="DELETE one")
        def attempt(**overrides):
            return a.post("/api/account/delete",json={**body,**overrides})
        assert attempt(password="wrong").status_code==400
        assert attempt(confirmation="DELETE two").status_code==400
        assert a.get("/api/workspace").json()["tables"]["orders"]
        assert attempt().json()==dict(deleted=True,cleanupPending=False)
        assert not list(tmp_path.glob(owner+"*"))
        assert a.post("/api/auth/login",json=creds).status_code==401
        assert b.get("/api/workspace").json()["tables"]["orders"]
        with closing(api.db()) as c:
            for table in ("sessions","recovery","deletion_attempts"):
                assert not c.execute(f"SELECT 1 FROM {table} WHERE owner=?",(owner,)).fetchone()
        assert a.post("/api/auth/register",json={**creds,"email":"account@example.org"}).is_success
        assert not a.get("/api/workspace").json()["tables"]


def test_verified_deletion(tmp_path,monkeypatch):
    monkeypatch.setattr(api,"data",tmp_path)
    monkeypatch.setattr(mail_recovery,"configured",lambda:True)
    mail=[]
    monkeypatch.setattr(mail_recovery,"deliver",lambda *args:mail.append(args))
    headers={"X-Studio":"1"}
    with TestClient(api.app,headers=headers) as a, TestClient(api.app,headers=headers) as b:
        creds=dict(username="demo",password="temporary-test-password")
        assert a.post("/api/auth/register",json={**creds,"email":"account@example.org"}).is_success
        assert b.post("/api/auth/login",json=creds).is_success
        body=dict(password=creds["password"],confirmation="DELETE demo")
        assert a.post("/api/recovery/enroll",json={**body,"email":"example@example.com"}).is_success
        assert a.post("/api/recovery/verify",json={"code":mail[-1][2]}).is_success
        assert a.post("/api/account/delete",json=body).status_code==400
        assert a.post("/api/account/deletion-code",json=body).is_success
        assert mail[-1][1]=="delete"
        assert a.post("/api/recovery/reset",json={**creds,"code":mail[-1][2]}).status_code==400
        assert a.post("/api/account/delete",json={**body,"code":mail[-1][2]}).is_success
        assert b.get("/api/workspace").status_code==401


def test_attempt_limit(tmp_path,monkeypatch):
    monkeypatch.setattr(api,"data",tmp_path)
    with TestClient(api.app,headers={"X-Studio":"1"}) as client:
        assert client.post("/api/auth/register",json=dict(email="account@example.org",username="demo",password="temporary-test-password")).is_success
        for expected in [400]*5+[429]:
            assert client.post("/api/account/delete",json=dict(password="wrong",confirmation="DELETE demo")).status_code==expected
        assert client.get("/api/workspace").is_success


def test_pending_cleanup(tmp_path,monkeypatch):
    monkeypatch.setattr(api,"data",tmp_path)
    with TestClient(api.app,headers={"X-Studio":"1"}) as client:
        creds=dict(username="case",password="temporary-test-password")
        client.post("/api/auth/register",json={**creds,"email":"account@example.org"})
        client.get("/api/workspace")
        with closing(api.db()) as c:
            owner=c.execute("SELECT id FROM users").fetchone()[0]
        target=tmp_path/(owner+".db")
        with monkeypatch.context() as patch:
            patch.setattr(deletion,"cleanup",lambda db,owner:False)
            assert client.post("/api/account/delete",json=dict(password=creds["password"],confirmation="DELETE case")).json()["cleanupPending"]
        assert target.exists()
        deletion.retry_cleanup(api.db)
        assert not target.exists()
