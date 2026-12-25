from contextlib import contextmanager, closing
import socket

from fastapi.testclient import TestClient
from fastapi import HTTPException
import pytest

from . import api, sources
from .connections import endpoint


def test_profile_access(tmp_path, monkeypatch):
    monkeypatch.setattr(api,"data",tmp_path)
    monkeypatch.setenv("STUDIO_DB_SERVERS","localhost:3306")
    monkeypatch.delenv("STUDIO_CONNECTION_KEY",raising=False)
    opened=[]
    @contextmanager
    def fake(kind, upload, work, server, database, login, password):
        opened.append((server,database,login,password))
        yield ["sales"],None,"",""
    monkeypatch.setattr(sources,"source",fake)
    with TestClient(api.app,headers={"X-Studio":"1"}) as client:
        def auth(mode,username):
            assert client.post("/api/auth/"+mode,json={"email":"account@example.org","username":username,"password":"test-login-only"}).is_success
        assert client.get("/api/connections").status_code==401
        auth("register","first")
        form=dict(kind="MySQL",server="localhost:3306",label="Shop",database="shop",login="reader",
                  password="private-test-password",remember="yes")
        saved=client.post("/api/connections",data=form).json()["id"]
        assert client.post("/api/connections",data=form).status_code==409
        with closing(api.db()) as c:
            token=c.execute("SELECT secret FROM connections").fetchone()[0]
            assert token and form["password"].encode() not in token
        request=dict(kind="MySQL",profile=saved,server="changed.example:3306")
        assert client.post("/api/source",data=request).json()["tables"]==["sales"]
        assert opened==[("localhost:3306","shop","reader",form["password"])]
        result=client.get("/api/connections")
        assert form["password"] not in result.text and token.decode() not in result.text
        assert result.json()["events"][0]["outcome"]=="Succeeded"
        client.post("/api/logout")
        auth("register","second")
        assert client.get("/api/connections").json()==dict(items=[],events=[])
        assert client.post("/api/source",data=request).status_code==404
        remove=f"/api/connections/{saved}/remove"
        assert client.post(remove).status_code==404
        assert len(opened)==1
        client.post("/api/logout")
        auth("login","first")
        assert client.post(remove).is_success
        assert client.post("/api/source",data=request).status_code==404
        form.update(remember="",label="Transient")
        assert client.post("/api/connections",data=form).is_success
        with closing(api.db()) as c:
            assert c.execute("SELECT secret FROM connections").fetchone()[0] is None


def test_address_validation(monkeypatch):
    monkeypatch.setenv("STUDIO_CUSTOM_DATABASES","1")
    ips=["93.184.216.34"]
    monkeypatch.setattr(socket,"getaddrinfo",lambda *a,**k:[(None,None,None,None,(i,3306)) for i in ips])
    assert endpoint("MySQL","db.example:3306",[])==ips[0]
    for ip in ["127.0.0.1","10.0.0.1","169.254.169.254","::1"]:
        ips.append(ip)
        with pytest.raises(HTTPException):
            endpoint("MySQL","db.example:3306",[])
        ips.pop()
    assert endpoint("MySQL","localhost:3306",["localhost:3306"]) is None
    with pytest.raises(HTTPException):
        endpoint("MySQL","localhost:3306",[])

@pytest.mark.parametrize("kind",["MySQL","PostgreSQL"])
def test_public_connection_pins_address(kind,monkeypatch,tmp_path):
    from unittest.mock import MagicMock
    driver=__import__("psycopg" if kind=="PostgreSQL" else "pymysql")
    connection=MagicMock()
    sock=MagicMock()
    monkeypatch.setattr(driver,"connect",connection)
    monkeypatch.setattr(socket,"create_connection",sock)
    monkeypatch.setattr(sources,"endpoint",lambda *a:"93.184.216.34")
    with sources.source(kind,None,tmp_path,"db.example:3306","shop","reader","test"):
        settings=connection.call_args.kwargs
        assert settings["host"]=="db.example"
        if kind=="MySQL":
            sock.assert_called_once_with(("93.184.216.34",3306),timeout=6)
            connection.return_value.connect.assert_called_once_with(sock=sock.return_value)
            assert settings["defer_connect"] and settings["ssl_verify_identity"]
        else:
            assert settings["hostaddr"]=="93.184.216.34" and settings["sslmode"]=="verify-full"
