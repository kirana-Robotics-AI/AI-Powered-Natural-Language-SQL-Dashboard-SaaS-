from fastapi.testclient import TestClient
from . import api


def test_recovery(tmp_path,monkeypatch):
    monkeypatch.setattr(api,"data",tmp_path)
    headers={"X-Studio":"1"}
    with TestClient(api.app,headers=headers) as first, TestClient(api.app,headers=headers) as other:
        old=dict(username="alice",password="initial-test-password")
        assert first.post("/api/recovery/code").status_code==401
        assert first.post("/api/auth/register",json=old).is_success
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
