from fastapi.testclient import TestClient
from . import api


def test_recovery(tmp_path,monkeypatch):
    monkeypatch.setattr(api,"data",tmp_path)
    headers={"X-Studio":"1"}
    with TestClient(api.app,headers=headers) as first, TestClient(api.app,headers=headers) as other:
        old=dict(username="alice",password="initial-test-password")
        assert first.post("/api/recovery/code").status_code==401
        assert first.post("/api/auth/register",json={**old,"email":"account@example.org"}).is_success
        assert other.post("/api/auth/login",json=old).is_success
        issue=lambda:first.post("/api/recovery/code").json()["code"]
        expired=issue()
        code=issue()
        new=dict(username="alice",password="updated-test-password")
        def reset(value):
            return first.post("/api/recovery/reset",json=dict(**new,code=value))
        assert reset(expired).status_code==400
        assert reset(code).is_success
        assert other.get("/api/workspace").status_code==401
        assert reset(code).status_code==400
        assert first.post("/api/auth/login",json=old).status_code==401
        assert first.post("/api/auth/login",json=new).is_success


def test_email_flow(tmp_path,monkeypatch):
    from . import mail_recovery
    monkeypatch.setattr(api,"data",tmp_path)
    monkeypatch.setattr(mail_recovery,"configured",lambda:True)
    mail=[]
    monkeypatch.setattr(mail_recovery,"deliver",lambda *args:mail.append(args))
    with TestClient(api.app,headers={"X-Studio":"1"}) as client:
        old=dict(username="alice",password="initial-test-password")
        assert client.post("/api/auth/register",json={**old,"email":"account@example.org"}).is_success
        def post(path,**data):
            return client.post("/api/recovery/"+path,json=data)
        address="user@example.org"
        assert post("enroll",email=address,password="wrong").status_code==400
        assert post("enroll",email=address,password=old["password"]).is_success
        assert post("request",username="alice").json()==post("request",username="unknown").json()
        assert len(mail)==1
        new=dict(username="alice",password="another-password")
        assert post("reset",code=mail[0][2],**new).status_code==400
        assert post("verify",code=mail[0][2]).json()["email"]==address
        client.post("/api/logout")
        assert post("request",username="alice").is_success
        assert post("request",username="alice").is_success
        assert len(mail)==2 and mail[1][:2]==(address,"reset")
        assert post("reset",code=mail[1][2],**new).is_success
        assert post("reset",code=mail[1][2],**new).status_code==400
        assert client.post("/api/auth/login",json=new).is_success


def test_signup_email(tmp_path,monkeypatch):
    monkeypatch.setattr(api,"data",tmp_path)
    monkeypatch.delenv("STUDIO_SMTP_HOST",raising=False)
    with TestClient(api.app,headers={"X-Studio":"1"}) as client:
        credentials=dict(username="signup",password="temporary-testing")
        for address in ["","invalid","test@.com","a@bad..com"]:
            assert client.post("/api/auth/register",json=dict(**credentials,email=address)).status_code==400
        address="new@example.org"
        assert client.post("/api/auth/register",json=dict(**credentials,email=address)).is_success
        assert client.get("/api/recovery/email").json()==dict(email="",pending=address,configured=False)
        client.post("/api/logout")
        assert client.post("/api/auth/login",json=credentials).is_success
