import sqlite3
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from . import api
from .sources import source


def test_snapshot(tmp_path, monkeypatch):
    monkeypatch.setattr(api,"data",tmp_path/"work")
    monkeypatch.delenv("STUDIO_DB_SERVERS",raising=False)
    fixture = tmp_path/"test.sqlite"
    conn = sqlite3.connect(fixture)
    conn.execute('CREATE TABLE "item list"(code TEXT,qty INTEGER)')
    conn.executemany('INSERT INTO "item list" VALUES (?,?)',[(f"00{i}",i) for i in range(7)])
    conn.execute('CREATE VIEW hidden AS SELECT * FROM "item list"')
    conn.commit()
    conn.close()
    raw = fixture.read_bytes()
    with TestClient(api.app,headers={"X-Studio":"1"}) as client:
        def send(file=raw,**fields):
            return client.post("/api/source",data=dict(kind="SQLite",**fields),
                               files={"upload":("snapshot.db",file)})
        def register(name):
            assert client.post("/api/auth/register",json=dict(email="account@example.org",username=name,password="test-only-pass")).is_success
        assert send().status_code == 401
        register("first")
        assert send(b"bad").status_code == 400
        assert send().json()["tables"] == ["item list"]
        assert len(send(table="item list").json()["rows"]) == 5
        assert send(table="hidden").status_code == 400
        assert send(table="item list",destination="inventory").json()["rows"] == 7
        assert send(table="item list",destination="inventory").status_code == 409
        assert fixture.read_bytes()==raw
        assert client.get("/api/workspace").json()["tables"]["inventory"]==["code","qty"]
        client.post("/api/logout")
        register("second")
        assert client.get("/api/workspace").json()["tables"]=={}
        denied = client.post("/api/source",data=dict(kind="MySQL",server="localhost:3306",password="never-log-me"))
        assert denied.status_code==400 and "never-log-me" not in denied.text


@pytest.mark.parametrize("kind",["PostgreSQL","MySQL"])
def test_remote_setup(kind,tmp_path,monkeypatch):
    driver = __import__("psycopg" if kind=="PostgreSQL" else "pymysql")
    connect = MagicMock()
    monkeypatch.setattr(driver,"connect",connect)
    monkeypatch.setenv("STUDIO_DB_SERVERS","db.example:1234")
    conn = connect.return_value.__enter__.return_value
    with source(kind,None,tmp_path,"db.example:1234","sales","reader","test") as (_,_,quote,prefix):
        kwargs = connect.call_args.kwargs
        if kind=="PostgreSQL":
            assert kwargs["sslmode"]=="verify-full" and prefix=="public."
            conn.execute.assert_any_call("SET TRANSACTION READ ONLY")
        else:
            assert kwargs["ssl_verify_identity"] and kwargs["ssl_verify_cert"]
            conn.cursor.return_value.__enter__.return_value.execute.assert_any_call("START TRANSACTION READ ONLY")
