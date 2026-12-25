from fastapi.testclient import TestClient
from . import api


def test_analysis(tmp_path,monkeypatch):
    monkeypatch.setattr(api,"data",tmp_path)
    with TestClient(api.app,headers={"x-studio":"1"}) as client:
        def register(name):
            assert client.post("/api/auth/register",json=dict(email="account@example.org",username=name,password="local-testing")).is_success
        register("first")
        brief=dict(name="Shop",industry="Retail",metric="Revenue",target=10,objective="Growth",questions="Where?")
        assert client.post("/api/projects",json=brief).is_success
        assert client.get("/api/projects").json()==[brief]
        assert client.post("/api/import/raw",content="id,price\n001,2\n002,\n003,4\n003,4").is_success
        report=client.get("/api/profile/raw").json()
        assert (report["score"],report["duplicates"],report["missing"])==(81.25,1,1)
        assert report["columns"][0]["type"]=="Identifier"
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


def test_profile_types(tmp_path, monkeypatch):
    from .analytics import describe
    for name,values,expected in [
        ("zip_code",["01234","45678"],"Identifier"),
        ("customer_city",["Delhi","Mumbai"],"Geographic"),
        ("price",["₹1,200.00","₹200"],"Currency"),
        ("price",["$20","€10"],"Text"),
        ("change",["10%","-2%"],"Percentage"),
        ("day",["31/01/2026","02/03/2026"],"Date"),
        ("day",["01/02/2026"],"Text"),
        ("day",["31/02/2026"],"Text"),
        ("time",["2026-12-17T08:15:00"],"DateTime"),
        ("active",["yes","NO"],"Boolean"),
        ("group",["red","blue"]*4,"Category"),
    ]:
        assert describe(name,values)["type"] == expected
    assert describe("rate",["10%","-2%"])["mean"]==4
    assert describe("price",["₹1,200.00","₹200"])["mean"]==700
    assert describe("code",["not numeric"],"Integer")["warning"]
    monkeypatch.setattr(api,"data",tmp_path)
    with TestClient(api.app,headers={"x-studio":"1"}) as client:
        client.post("/api/auth/register",json={"email":"account@example.org","username":"types","password":"local-testing"})
        client.post("/api/import/items",content="qty,id\n4,001\n6,002")
        assert client.post("/api/types/items",json={"column":"qty","kind":"Identifier"}).is_success
        token=client.get("/api/workspace").json()["revision"]
        assert client.post("/api/datasets/rename",json={"source":"items","name":"goods","revision":token}).is_success
        report=client.get("/api/profile/goods").json()
        assert "mean" not in report["columns"][0] and report["sample"][0][1]=="001"
        assert client.post("/api/types/goods",json={"column":"qty","kind":"Auto"}).is_success
        assert client.get("/api/profile/goods").json()["columns"][0]["mean"]==5


def test_profile_cache_isolation(tmp_path,monkeypatch):
    monkeypatch.setattr(api,"data",tmp_path)
    with TestClient(api.app,headers={"x-studio":"1"}) as client:
        def register(name):
            client.post("/api/auth/register",json={"email":"account@example.org","username":name,"password":"local-testing"}).raise_for_status()
        def check(values):
            client.post("/api/import/orders",content="qty\n"+values).raise_for_status()
            first=client.get("/api/profile/orders").json()
            assert first==client.get("/api/profile/orders").json()
            assert first["sample"]==[[x] for x in values.splitlines()]
            for _ in range(2):
                assert client.get("/api/datasets").json()["items"][0]["rows"]==len(values.splitlines())
        register("alpha")
        check("1\n2")
        token=client.get("/api/workspace").json()["revision"]
        client.post("/api/datasets/remove",json={"names":["orders"],"confirm":True,"revision":token}).raise_for_status()
        assert client.get("/api/profile/orders").status_code==404
        check("3")
        register("bravo")
        check("4\n5\n6")


def test_exported_decimal_precision():
    from .query_types import number
    from .analytics import numbers
    value = "28.619999999999997"
    assert number.fullmatch(value)
    assert round(numbers([value])[0], 2) == 28.62
