from fastapi.testclient import TestClient
from . import api


def test_analysis(tmp_path,monkeypatch):
    monkeypatch.setattr(api,"data",tmp_path)
    with TestClient(api.app,headers={"x-studio":"1"}) as client:
        def register(name):
            assert client.post("/api/auth/register",json=dict(username=name,password="local-testing")).is_success
        register("first")
        brief=dict(name="Shop",industry="Retail",metric="Revenue",target=10,objective="Growth",questions="Where?")
        assert client.post("/api/projects",json=brief).is_success
        assert client.get("/api/projects").json()==[brief]
        assert client.post("/api/import/raw",content="id,price\n001,2\n002,\n003,4\n003,4").is_success
        report=client.get("/api/profile/raw").json()
        assert (report["score"],report["duplicates"],report["missing"])==(81.25,1,1)
        assert report["columns"][0]["type"]=="Text"
        rule=dict(op="median",field="price")
        preview=client.post("/api/prepare/raw",json=rule).json()
        assert preview["affected"]==1 and preview["missing"]==0
        assert client.get("/api/profile/clean").status_code==404
        rule["output"]="clean"
        assert client.post("/api/prepare/raw",json=rule).is_success
        assert client.post("/api/prepare/raw",json=rule).status_code==409
        assert client.get("/api/profile/raw").json()["missing"]==1
        assert client.get("/api/profile/clean").json()["history"][0]["source"]=="raw"
        assert client.post("/api/query",json={"text":"SELECT * FROM _studio"}).status_code==400
        register("second")
        assert client.get("/api/projects").json()==[]
        assert client.get("/api/profile/clean").status_code==404


        assert client.post("/api/import/sales",content="month,product,revenue\nJan,ABC,7\nFeb,DEF,9").is_success
        assert client.get("/api/metric/sales?field=revenue&group=month&method=sum").json()["total"] == client.post("/api/query",json={"text":"SELECT SUM(revenue) FROM sales"}).json()["rows"][0][0]
        assert client.get("/api/metric/sales?field=product&group=month&method=sum").status_code==400
        for name,body in [("a","k\nx\ny"),("b","k\nx\nx")]:
            assert client.post("/api/import/"+name,content=body).is_success
        join=client.get("/api/relationship/a?field=k&other=b&key=k").json()
        assert join["unmatched"]==join["extra"]==1 and join["inner"]==2
