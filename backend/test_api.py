from fastapi.testclient import TestClient
from . import api


def test_workspace(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "data", tmp_path)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with TestClient(api.app, headers={"x-studio":"1"}) as client:
        def auth(mode, name):
            return client.post("/api/auth/"+mode, json={"username":name,"password":"local-test-only"})
        def query(sql):
            return client.post("/api/query", json={"text":sql})
        assert client.get("/api/workspace").status_code == 401
        assert auth("register","alice").is_success
        assert query("SELECT COUNT(*) FROM sales").json()["rows"] == [[144]]
        payload = "id,qty\n" + "001,4\n"*250
        assert client.post("/api/import/items", content=payload).json() == 250
        assert client.post("/api/import/items", content=payload).status_code == 409
        assert query("SELECT * FROM items").json()["truncated"]
        assert query("SELECT SUM(qty) FROM items").json()["rows"] == [[1000]]
        for sql in ["DROP TABLE items","DELETE FROM items","ATTACH ':memory:' AS other",
                    "PRAGMA database_list","SELECT * FROM sqlite_master","SELECT 1; SELECT 2"]:
            assert query(sql).status_code == 400
        assert client.post("/api/generate",json={"text":"sales"}).status_code == 503
        assert client.post("/api/logout").is_success
        assert query("SELECT 1").status_code == 401
        assert auth("register","bob").is_success
        assert query("SELECT * FROM items").status_code == 400
        assert auth("login","alice").is_success
        assert query("SELECT id FROM items LIMIT 1").json()["rows"] == [["001"]]
