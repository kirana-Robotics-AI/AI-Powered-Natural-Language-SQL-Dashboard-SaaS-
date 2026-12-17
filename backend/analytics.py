from .storage import MAX_TABLES, parquet, engine
from .cache import Cache, snapshot
from contextlib import closing
from collections import Counter
from datetime import datetime, timezone
from statistics import mean, median, stdev, variance, quantiles
import json
import re
from typing import Literal

from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field


def blank(x):
    return x is None or not str(x).strip()


def numbers(values):
    if not values or not all(re.fullmatch(r"[+-]?(?:0|[1-9]\d{0,13})(?:\.\d{1,12})?", str(x).strip()) for x in values):
        return []
    return list(map(float, values))


class TypeChoice(BaseModel):
    column: str
    kind: Literal["Auto","Text","Identifier","Geographic","Category","Boolean","Date","DateTime",
                  "Integer","Decimal","Currency","Percentage"]


def classify(name, values, choice):
    text=[str(x).strip() for x in values]
    if not text:
        return "Empty", [], {}
    key=name.lower()
    if choice in ("Text","Identifier","Geographic","Category"):
        return choice, [], {}
    if choice=="Auto":
        if re.search(r"(^|_)(id|sku|uuid|code|zip|postcode|postal|phone|barcode)(_|$)",key):
            return "Identifier", [], {}
        if re.search(r"(^|_)(city|country|state|region|latitude|longitude|lat|lng|province)$",key):
            return "Geographic", [], {}
    if choice in ("Auto","Boolean") and set(x.lower() for x in text)<= {"true","false","yes","no"}:
        return "Boolean", [], {}
    if choice in ("Auto","Date","DateTime"):
        for pattern in ("%Y-%m-%d","%Y/%m/%d","%d-%m-%Y","%d/%m/%Y","%m/%d/%Y"):
            if choice=="DateTime" or len(text[0])>10:
                break
            if choice=="Auto" and pattern.startswith(("%d","%m")) and all(
                    re.fullmatch(r"\d{1,2}[-/]\d{1,2}[-/]\d{4}",x) and
                    max(map(int,re.split("[-/]",x)[:2]))<=12 for x in text):
                break
            try:
                dates=[datetime.strptime(x,pattern).date() for x in text]
                return "Date", [], dict(minimum=min(dates).isoformat(),maximum=max(dates).isoformat(),format=pattern)
            except ValueError:
                continue
        if choice!="Date" and all(re.match(r"^\d{4}-\d\d-\d\d[T ]",x) for x in text):
            try:
                dates=[datetime.fromisoformat(x) for x in text]
                return "DateTime", [], dict(minimum=min(dates).isoformat(),maximum=max(dates).isoformat())
            except (ValueError,TypeError):
                pass
    if choice in ("Auto","Percentage") and all(x.endswith("%") for x in text):
        nums=numbers([x[:-1] for x in text])
        if nums:
            return "Percentage", nums, {"unit":"percentage points"}
    if choice in ("Auto","Currency"):
        matches=[re.fullmatch(r"(₹|€|£|\$|INR|USD|GBP|EUR)\s*([+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)",x,re.I) for x in text]
        if all(matches) and len({m[1].upper() for m in matches})==1:
            nums=numbers([m[2].replace(",","") for m in matches])
            if nums:
                return "Currency", nums, {"unit":matches[0][1].upper()}
    nums=numbers(text)
    if nums and choice in ("Auto","Decimal","Integer"):
        kind="Decimal" if any("." in x for x in text) else "Integer"
        if choice!="Integer" or all(x.is_integer() for x in nums):
            return kind if choice=="Auto" else choice,nums,{}
    if choice!="Auto":
        return choice,[],{"warning":"Values do not match this format. Numeric statistics withheld."}
    if len(text)>=4 and len(set(text))<=min(30,len(text)//2) and all(x.isalpha() for x in text):
        return "Category",[],{}
    return "Text",[],{}


def describe(name, values, choice="Auto"):
    present = [v for v in values if not blank(v)]
    counts = Counter(present)
    kind,nums,extra = classify(name,present,choice)
    missing = len(values)-len(present)
    result = dict(name=name, missing=missing, distinct=len(counts),
                  complete=round(100*len(present)/len(values), 2),
                  candidate_key=bool(values and len(counts)==len(values)),
                  frequent=counts.most_common(5), type=kind, choice=choice, **extra)
    if nums:
        q1, _, q3 = quantiles(nums, method="inclusive") if len(nums)>1 else nums*3
        fence = 1.5*(q3-q1)
        result.update(minimum=min(nums), maximum=max(nums), mean=mean(nums), median=median(nums),
                      q1=q1, q3=q3, zeros=nums.count(0), negatives=sum(x<0 for x in nums),
                      deviation=stdev(nums) if len(nums)>1 else None,
                      variance=variance(nums) if len(nums)>1 else None,
                      outliers=sum(x<q1-fence or x>q3+fence for x in nums))
    elif present:
        result.update(shortest=min(len(str(x)) for x in present), longest=max(len(str(x)) for x in present))
    return result


def profile(cols, rows, overrides=None):
    if not rows:
        raise HTTPException(422, "No rows remain. Change the cleaning rule.")
    fields=[describe(k, v, (overrides or {}).get(k,"Auto")) for k,v in zip(cols,zip(*rows))]
    missing=sum(f["missing"] for f in fields)
    duplicates=len(rows)-len(set(rows))
    completeness=100*(1-missing/(len(rows)*len(cols)))
    uniqueness=100*(1-duplicates/len(rows))
    return dict(rows=len(rows), columns=fields, missing=missing, duplicates=duplicates,
                completeness=round(completeness,2), uniqueness=round(uniqueness,2),
                score=round((completeness+uniqueness)/2,2), sample=rows[:8])


class Rule(BaseModel):
    op: Literal["trim","lower","upper","remove blanks","fill","mean","median","mode","forward","backward","deduplicate"]
    field: str
    value: str = Field(default="", max_length=256)
    output: str | None = Field(default=None, pattern="^[a-z][a-z0-9_]{0,62}$")


def transform(cols, rows, rule):
    if rule.field not in cols:
        raise HTTPException(400,"Select a column.")
    idx=cols.index(rule.field)
    if rule.op=="deduplicate":
        return list(dict.fromkeys(rows))
    if rule.op=="remove blanks":
        return [r for r in rows if not blank(r[idx])]
    fill=rule.value
    values=[r[idx] for r in rows if not blank(r[idx])]
    if rule.op=="fill" and blank(fill):
        raise HTTPException(400,"Supply a replacement value.")
    if rule.op in ("mean","median"):
        nums=numbers(values)
        if not nums:
            raise HTTPException(400,"Use a numeric column with at least one value.")
        fill=(mean if rule.op=="mean" else median)(nums)
    if rule.op=="mode":
        common=Counter(values).most_common(2)
        if not common or len(common)>1 and common[0][1]==common[1][1]:
            raise HTTPException(400,"No unique mode. Choose a replacement.")
        fill=common[0][0]
    out=[]
    previous=None
    for row in reversed(rows) if rule.op=="backward" else rows:
        x=row[idx]
        if rule.op in ("trim","upper","lower") and isinstance(x,str):
            x={"trim":str.strip,"upper":str.upper,"lower":str.lower}[rule.op](x)
        elif blank(x):
            if rule.op in ("forward","backward") and previous is not None:
                x=previous
            elif rule.op in ("fill","mean","median","mode"):
                x=fill
        if not blank(x):
            previous=x
        out.append(row[:idx]+(x,)+row[idx+1:])
    return out[::-1] if rule.op=="backward" else out


class Brief(BaseModel):
    name: str = Field(min_length=1,max_length=80)
    industry: str = Field(max_length=120)
    objective: str = Field(max_length=1000)
    questions: str = Field(max_length=1000)
    metric: str = Field(max_length=120)
    target: float | None = Field(default=None,allow_inf_nan=False)


def install(app, workspace, schema):
    profiles = Cache()
    def read(c, table):
        cols=schema(c).get(table)
        if not cols or table.startswith("_"):
            raise HTTPException(404,"Unknown dataset.")
        file=parquet(c,table)
        if file.exists() and (c.execute("SELECT bytes FROM _imports WHERE name=?",(table,)).fetchone()[0]>8_000_000 or
                c.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0]*len(cols)>250000):
            raise HTTPException(422,"For large datasets use the SQL editor for transformations and joins.")
        return cols,c.execute(f'SELECT * FROM "{table}"').fetchall()

    def metadata(c):
        c.execute("CREATE TABLE IF NOT EXISTS _studio(kind TEXT,name TEXT,body TEXT,PRIMARY KEY(kind,name))")

    @app.get("/api/projects")
    def projects(c=Depends(workspace)):
        metadata(c)
        return [json.loads(body) for body, in c.execute("SELECT body FROM _studio WHERE kind='brief' ORDER BY name")]

    @app.post("/api/projects")
    def save(brief:Brief,c=Depends(workspace)):
        with c:
            metadata(c)
            c.execute("INSERT OR REPLACE INTO _studio VALUES('brief',?,?)",(brief.name,brief.model_dump_json()))
        return brief

    def overrides(c,table):
        metadata(c)
        row=c.execute("SELECT body FROM _studio WHERE kind='types' AND name=?",(table,)).fetchone()
        return json.loads(row[0]) if row else {}

    @app.post("/api/types/{table}")
    def correct(table:str, change:TypeChoice, c=Depends(workspace)):
        with c:
            c.execute("BEGIN IMMEDIATE")
            if change.column not in schema(c).get(table,[]):
                raise HTTPException(404,"Unknown dataset or column.")
            choices=overrides(c,table)
            if change.kind=="Auto":
                choices.pop(change.column,None)
            else:
                choices[change.column]=change.kind
            c.execute("INSERT OR REPLACE INTO _studio VALUES('types',?,?)",(table,json.dumps(choices)))
        return choices

    @app.get("/api/profile/{table}")
    def report(table:str,c=Depends(workspace)):
        cols=schema(c).get(table)
        if not cols:
            raise HTTPException(404,"Unknown dataset.")
        path=parquet(c,table)
        choices=overrides(c,table)
        key=(snapshot(c), table, tuple(sorted(choices.items())),
             path.stat().st_mtime_ns if path.exists() else None)
        cached=profiles.get(key)
        if cached is not None:
            return cached
        if path.exists():
            with closing(engine()) as d:
                total=d.execute("SELECT count(*) FROM read_parquet(?)",[str(path)]).fetchone()[0]
                width=c.execute("SELECT width FROM _imports WHERE name=?",(table,)).fetchone()[0]
                limit=min(10000,100000//len(cols),max(1,8000000//width))
                rows=d.execute("SELECT * FROM read_parquet(?) LIMIT ?",[str(path),limit]).fetchall()
        else:
            cols,rows=read(c,table)
            total=len(rows)
        metadata(c)
        history=[]
        source=table
        while True:
            record=c.execute("SELECT body FROM _studio WHERE kind='version' AND name=?",(source,)).fetchone()
            if not record:
                break
            step=json.loads(record[0])
            history.append(step)
            source=step["source"]
        result=dict(**profile(cols,rows,choices), total=total, history=history,
                    source=table, generated=datetime.now(timezone.utc).isoformat())
        profiles.put(key,result)
        return result

    @app.post("/api/prepare/{table}")
    def prepare(table:str,rule:Rule,c=Depends(workspace)):
        cols,rows=read(c,table)
        new=transform(cols,rows,rule)
        affected=len(rows)-len(new) or sum(a!=b for a,b in zip(rows,new))
        result=dict(**profile(cols,new),affected=affected)
        if rule.output:
            with c:
                c.execute("BEGIN IMMEDIATE")
                metadata(c)
                tables=schema(c)
                if not affected or rule.output in tables or rule.output.startswith("sqlite_") or len(tables)>=MAX_TABLES:
                    raise HTTPException(409,"Use a fresh table name, ensure changes exist and check capacity.")
                fields=",".join(f'"{x}"' for x in cols)
                c.execute(f'CREATE TABLE "{rule.output}" ({fields})')
                c.executemany(f'INSERT INTO "{rule.output}" VALUES ({",".join("?" for _ in cols)})',new)
                entry=dict(source=table,rule=rule.model_dump(),affected=affected,created=datetime.now(timezone.utc).isoformat())
                c.execute("INSERT INTO _studio VALUES('version',?,?)",(rule.output,json.dumps(entry)))
        return result


    @app.get("/api/metric/{table}")
    def metric(table:str, field:str, group:str, method:Literal["sum","average","count","distinct"],
               c=Depends(workspace)):
        cols=schema(c).get(table,[])
        if field not in cols or group not in cols:
            raise HTTPException(400,"Unknown field.")
        path=parquet(c,table)
        if path.exists():
            from duckdb import Error
            expression={"sum":"sum(try_cast(v as double))","average":"avg(try_cast(v as double))",
                        "count":"count(*)","distinct":"count(distinct v)"}[method]
            try:
                with closing(engine()) as d:
                    total=d.execute("SELECT count(*) FROM read_parquet(?)",[str(path)]).fetchone()[0]
                    result=d.execute(f"""
                        WITH src AS (
                          SELECT CASE WHEN trim("{group}")='' THEN NULL ELSE "{group}" END AS k,
                                 "{field}" AS v FROM read_parquet(?)
                        )
                        SELECT grouping(k), k, {expression}, count(*),
                          count(*) FILTER (WHERE NOT regexp_full_match(trim(v),
                            '[+-]?(0|[1-9][0-9]{{0,13}})([.][0-9]{{1,12}})?'))
                        FROM src WHERE trim(v)<>''
                        GROUP BY GROUPING SETS ((k),()) ORDER BY 1 DESC,2 LIMIT 102
                    """,[str(path)]).fetchall()
            except Error:
                raise HTTPException(422,"Metric exceeds processing limits. Choose another field.")
            _,_,value,n,bad=result[0]
            if not n or len(result)>101:
                raise HTTPException(400,"Choose a populated measure and up to 100 groups.")
            if method in ("sum","average") and bad:
                raise HTTPException(400,"Measure contains non-numeric values or unsupported precision.")
            return dict(total=value,groups=[[r[1],r[2]] for r in result[1:]],excluded=total-n)
        cols,rows=read(c,table)
        if field not in cols or group not in cols:
            raise HTTPException(400,"Unknown field.")
        buckets={}
        absent=0
        for row in rows:
            key=row[cols.index(group)]
            x=row[cols.index(field)]
            if blank(x):
                absent+=1
                continue
            buckets.setdefault(str(key) if not blank(key) else None,[]).append(x)
        if not buckets or len(buckets)>100:
            raise HTTPException(400,"Choose a populated measure and a dimension with up to 100 groups.")
        def calc(items):
            if method=="count":
                return len(items)
            if method=="distinct":
                return len(set(items))
            nums=numbers(items)
            if not nums:
                raise HTTPException(400,"Measure contains non-numeric values or unsupported precision.")
            return sum(nums) if method=="sum" else mean(nums)
        return dict(total=calc([x for items in buckets.values() for x in items]),
                    groups=[[k,calc(v)] for k,v in buckets.items()],excluded=absent)

    @app.get("/api/relationship/{table}")
    def relationship(table:str, field:str, other:str, key:str, c=Depends(workspace)):
        def keys(source, column):
            cols, rows=read(c,source)
            if column not in cols:
                raise HTTPException(400,"Unknown join key.")
            counts=Counter(str(row[cols.index(column)]) for row in rows if not blank(row[cols.index(column)]))
            return counts,len(rows)
        left,n=keys(table,field)
        right,m=keys(other,key)
        inner=sum(freq*right[k] for k,freq in left.items())
        missed=n-sum(freq for k,freq in left.items() if k in right)
        extra=inner-(n-missed)
        return dict(left=n,right=m,inner=inner,unmatched=missed,extra=extra,
                    cardinality=("many" if max(left.values(),default=0)>1 else "one")+" to "+
                                ("many" if max(right.values(),default=0)>1 else "one"))
