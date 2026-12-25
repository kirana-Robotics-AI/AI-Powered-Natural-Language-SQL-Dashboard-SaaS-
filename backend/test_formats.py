from fastapi.testclient import TestClient
from . import api


def test_formats(tmp_path,monkeypatch):
    import openpyxl
    import duckdb
    monkeypatch.setattr(api,'data',tmp_path)
    book=openpyxl.Workbook()
    book.active.append(["sku","qty"])
    book.active.append(["001",7])
    book.save(tmp_path/"demo.xlsx")
    with duckdb.connect() as d:
        d.execute("COPY (SELECT '001' AS sku,7 AS qty) TO ? (FORMAT PARQUET)",[str(tmp_path/"demo.parquet")])
    with TestClient(api.app,headers={"X-Studio":"1"}) as client:
        assert client.post("/api/auth/register",json=dict(email="account@example.org",username="tester",password="test-only-pass")).is_success
        for kind,body in [("xlsx",(tmp_path/"demo.xlsx").read_bytes()),("parquet",(tmp_path/"demo.parquet").read_bytes()),
                          ("json",b'[{"sku":"001","qty":7},{"sku":"002","extra":"abc"}]'),
                          ("jsonl",b'{"sku":"001","qty":7}\n{"qty":4}')]:
            result=client.post("/api/import/demo_"+kind+"?format="+kind,content=body)
            assert result.is_success,result.text
            assert client.get("/api/profile/demo_"+kind).json()["total"]==result.json()
            assert client.post("/api/query",json={"text":"SELECT qty FROM demo_"+kind+" WHERE sku='001'"}).json()["rows"]==[[7]]
        for kind in ["json","xlsx","parquet","xls"]:
            assert client.post("/api/import/broken?format="+kind,content=b"bad").status_code==400
        assert "broken" not in client.get("/api/workspace").json()["tables"]
