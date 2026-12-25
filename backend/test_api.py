from fastapi.testclient import TestClient
from . import api


def test_workspace(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "data", tmp_path)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with TestClient(api.app, headers={"x-studio":"1"}) as client:
        def auth(mode, name):
            return client.post("/api/auth/"+mode, json={"email":"account@example.org","username":name,"password":"local-test-only"})
        def query(sql):
            return client.post("/api/query", json={"text":sql})
        assert client.get("/api/workspace").status_code == 401
        assert auth("register","alice").is_success
        assert client.get("/api/workspace").json()["tables"] == {}
        assert client.post("/api/import/sales",content="Product name,qty\na,2").is_success
        assert query("SELECT Product_name FROM sales").json()["rows"] == [["a"]]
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


def test_multiple_csv_imports(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "data", tmp_path)
    with TestClient(api.app, headers={"x-studio": "1"}) as client:
        assert client.post("/api/auth/register", json={"email":"account@example.org",
            "username": "batch", "password": "local-test-only"
        }).is_success
        files = [
            ("orders", "id,qty\n1,4\n2,3"),
            ("invalid", "id,id\n1,2"),
            ("prices", "id,price\n1,5\n2,10"),
        ]
        responses = [client.post("/api/import/" + name, content=csv) for name, csv in files]
        assert [r.status_code for r in responses] == [200, 400, 200]
        assert [responses[i].json() for i in (0, 2)] == [2, 2]
        tables = client.get("/api/workspace").json()["tables"]
        assert "invalid" not in tables
        result = client.post("/api/query", json={
            "text": "SELECT SUM(qty * price) FROM orders JOIN prices USING(id)"
        })
        assert result.json()["rows"] == [[50]]


def test_old_sample_is_archived(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "data", tmp_path)
    c = api.db("test")
    c.execute("CREATE TABLE IF NOT EXISTS sales(month TEXT, region TEXT, product TEXT, revenue INTEGER)")
    c.executemany("INSERT INTO sales VALUES(?,?,?,?)", [
        (f"2026-{m:02}", region, product, (m*137+i*311+j*167)%950+150+m*35)
        for m in range(1,13) for i,region in enumerate(["North","South","East","West"])
        for j,product in enumerate(["Keyboard","Monitor","Headset"])])
    c.commit()
    c.close()
    session = api.workspace(("test", "test"))
    try:
        conn = next(session)
        assert api.schema(conn) == {}
        assert conn.execute("SELECT COUNT(*) FROM _legacy_sample").fetchone() == (144,)
    finally:
        session.close()


def test_streaming(tmp_path, monkeypatch):
    monkeypatch.setattr(api,"data",tmp_path)
    with TestClient(api.app,headers={"x-studio":"1"}) as client:
        client.post("/api/auth/register",json={"email":"account@example.org","username":"large","password":"test-only-123"})
        body="category,qty,notes\n"+("a,3,"+"x"*100+"\n")*25000
        assert client.post("/api/import/big",content=body).json()==25000
        profile=client.get("/api/profile/big").json()
        assert profile["total"]==25000 and profile["rows"]==10000
        assert client.get("/api/metric/big?field=qty&group=category&method=sum").json()["total"]==75000
        wide=",".join(f"col{i}" for i in range(1000))+"\n"+",".join(["1"]*1000)
        assert client.post("/api/import/wide",content=wide).json()==1
        assert len(list(tmp_path.glob("*.datasets/*.parquet")))==2
        assert client.post("/api/import/oversized",headers={"content-length":"500000001"}).status_code==413


def test_dataset_removal(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "data", tmp_path)
    with TestClient(api.app, headers={"x-studio":"1"}) as client:
        def register(name):
            assert client.post("/api/auth/register", json={"email":"account@example.org","username":name,"password":"temporary-test"}).is_success
        def workspace():
            return client.get("/api/workspace").json()
        def upload(name):
            assert client.post("/api/import/"+name, content="id,qty\n1,3").is_success
        def remove(names, token, confirm=True):
            return client.post("/api/datasets/remove", json={"names":names,"revision":token,"confirm":confirm})

        register("first")
        upload("sales")
        old = workspace()["revision"]
        register("second")
        upload("sales")
        assert remove(["sales"], old).status_code == 409
        token = workspace()["revision"]
        assert remove(["sales"], token, False).status_code == 400
        assert remove(["_studio"], token).status_code == 409
        upload("prices")
        assert remove(["sales"], token).status_code == 409
        assert remove(["sales"], workspace()["revision"]).is_success
        assert list(workspace()["tables"]) == ["prices"]
        upload("sales")
        state = workspace()
        assert remove(list(state["tables"]), state["revision"]).is_success
        assert workspace()["tables"] == {}
        assert len(list(tmp_path.glob("*.datasets/*.parquet"))) == 1
        assert not list(tmp_path.glob("*.datasets/*.pending"))
        assert client.post("/api/auth/login", json={"username":"first","password":"temporary-test"}).is_success
        assert list(workspace()["tables"]) == ["sales"]


def test_catalog(tmp_path, monkeypatch):
    monkeypatch.setattr(api,"data",tmp_path)
    with TestClient(api.app,headers={"x-studio":"1"}) as client:
        client.post("/api/auth/register",json={"email":"account@example.org","username":"catalog","password":"local-testing"})
        content="id,city\n001,Paris\n002,London\n"
        assert client.post("/api/import/raw",content=content).is_success
        assert client.post("/api/prepare/raw",json={"field":"city","op":"lower","output":"clean"}).is_success
        def rename(old,new):
            token=client.get("/api/workspace").json()["revision"]
            return client.post("/api/datasets/rename",json={"source":old,"name":new,"revision":token})
        assert rename("raw","clean").status_code==409
        assert rename("raw","orders").is_success
        assert rename("clean","cities").is_success
        item=next(i for i in client.get("/api/datasets").json()["items"] if i["name"]=="orders")
        assert item["original"]==len(content) and item["rows"]==2 and item["columns"]==2
        assert item["parquet"] and item["stored"]
        assert client.get("/api/profile/orders").json()["total"]==2
        step=client.get("/api/profile/cities").json()["history"][0]
        assert step["source"]=="orders" and step["rule"]["output"]=="cities"
        assert client.get("/api/datasets/orders/csv").text.splitlines()==content.splitlines()
        assert client.post("/api/query",json={"text":"SELECT id FROM orders LIMIT 1"}).json()["rows"]==[["001"]]
        client.post("/api/auth/register",json={"email":"account@example.org","username":"other","password":"local-testing"})
        assert client.get("/api/datasets/orders/csv").status_code==404
        assert client.get("/api/datasets").json()["items"]==[]


def test_sql_numeric_filters(tmp_path,monkeypatch):
    monkeypatch.setattr(api,"data",tmp_path)
    with TestClient(api.app,headers={"x-studio":"1"}) as client:
        client.post("/api/auth/register",json={"email":"account@example.org","username":"numbers","password":"temporary-pass"}).raise_for_status()
        client.post("/api/import/orders",content="id,price\n001,9\n002,100\n003,\n").raise_for_status()
        def rows(text):
            return client.post("/api/query",json={"text":text}).raise_for_status().json()["rows"]
        assert rows("SELECT MAX(price),AVG(price),COUNT(price),COUNT(*) FROM orders")==[[100,54.5,2,3]]
        assert rows("SELECT id FROM orders WHERE price>50")==[["002"]]
        assert rows("SELECT price FROM orders ORDER BY price DESC")==[[100],[9],[None]]
        assert rows("SELECT COUNT(*) FROM orders")==[[3]]
        assert rows("SELECT SUM(price) FROM orders")==[[109]]


def test_olist_questions(tmp_path,monkeypatch):
    monkeypatch.setattr(api,"data",tmp_path)
    monkeypatch.delenv("OPENAI_API_KEY",raising=False)
    with TestClient(api.app,headers={"x-studio":"1"}) as client:
        client.post("/api/auth/register",json={"email":"account@example.org","username":"shop","password":"testing-local"}).raise_for_status()
        def upload(name,body):
            client.post("/api/import/"+name,content=body).raise_for_status()
        upload("olist_order_items_dataset","order_id,price,freight_value\na,10,1\na,20,2\nb,30,3")
        upload("olist_order_reviews_dataset","order_id,review_score\na,5\na,1\nb,2")
        def answer(question):
            sql=client.post("/api/generate",json={"text":question}).raise_for_status().json()
            return client.post("/api/query",json={"text":sql}).raise_for_status().json()["rows"][0][0]
        assert answer("How many unique orders are there?")==2
        assert answer("What is the average order value?")==33
        assert answer("What is the average customer review score?")==4
        assert client.post("/api/generate",json={"text":"How many records are in the processed dataset?"}).status_code==422
        question="How many columns are in the processed dataset?"
        assert client.post("/api/generate",json={"text":question}).status_code==422
        upload("processed","a,b,c,d\n1,2,3,4")
        assert answer(question)==4


def test_processing_gate(tmp_path, monkeypatch):
    from .processing import REQUIRED
    monkeypatch.setattr(api,"data",tmp_path)
    with TestClient(api.app,headers={"x-studio":"1"}) as client:
        client.post("/api/auth/register",json={"email":"account@example.org","username":"process","password":"testing-local"}).raise_for_status()
        values=dict(order_purchase_timestamp="2026-02-05",price="12",freight_value="3",review_score="4")
        for name,fields in REQUIRED.items():
            cols=fields.split()
            body=",".join(cols)+"\n"+",".join(values.get(f,"1") for f in cols)
            client.post("/api/import/"+name,content=body).raise_for_status()
        assert client.post("/api/query",json={"text":"SELECT 1"}).status_code==409
        assert client.post("/api/process").json()["dataset"]=="olist_processed"
        for question,expected in [("How many columns are in the processed dataset?",21),
                                  ("How many records are in the processed dataset?",1),
                                  ("How many unique orders are there?",1),
                                  ("What is the average order value?",15),
                                  ("What is the average customer review score?",4)]:
            sql=client.post("/api/generate",json={"text":question}).raise_for_status().json()
            assert client.post("/api/query",json={"text":sql}).raise_for_status().json()["rows"]==[[expected]]


def test_charts(tmp_path,monkeypatch):
    monkeypatch.setattr(api,"data",tmp_path)
    with TestClient(api.app,headers={"x-studio":"1"}) as client:
        client.post("/api/auth/register",json={"email":"account@example.org","username":"charts","password":"testing-local"}).raise_for_status()
        client.post("/api/import/points",content="city,qty,cost\na,1,2\na,3,5\nb,-1,5\nc,,4").raise_for_status()
        def chart(kind,**kwargs):
            body=dict(kind=kind,x="city",y="qty",method="Sum")
            return client.post("/api/chart/points",json=body|kwargs)
        assert chart("Bar").json()["rows"]==[["a",4],["b",-1]]
        assert chart("Line",method="Average",filter_by="city",value="a").json()["rows"]==[["a",2]]
        assert chart("Pie").status_code==422
        assert chart("Pie",method="Count").json()["used"]==4
        assert sum(r[1] for r in chart("Histogram",x="qty").json()["rows"])==3
        assert chart("Scatter",x="cost").json()["excluded"]==1
        assert len(chart("Heatmap").json()["rows"])==3
        assert chart("Bar",filter_by="city",value="a' OR 1=1").status_code==422
        assert chart("Bar",x="missing").status_code==400
