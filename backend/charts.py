from typing import Literal
import json
import time
import sqlite3

from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field
from .query_types import number


class Chart(BaseModel):
    kind: Literal["Bar","Line","Pie","Histogram","Scatter","Heatmap"]
    x: str
    y: str
    method: Literal["Count","Sum","Average"]="Count"
    filter_by: str=""
    value: str=Field(default="",max_length=500)


class Panel(Chart):
    color: str = Field(pattern=r"^#[a-fA-F0-9]{6}$")
    wide: bool


class Layout(BaseModel):
    panels: list[Panel] = Field(max_length=12)
    filter_by: str = ""
    value: str = Field(default="",max_length=500)


class Brief(BaseModel):
    prompt: str = Field(min_length=1,max_length=600)
    ai: bool = False


def dashboard_plan(fields,brief):
    import os
    import re
    text=brief.prompt.lower()
    lookup={f.lower():f for f in fields}
    def first(names):
        return next((lookup[n] for n in names.split() if n in lookup),None)
    amount=first("revenue total_value sales sales_amount")
    dimensions=[
        ("month", "month year_month"),
        ("region|state", "region customer_state state"),
        ("product|categor", "product_category_name_english product_category_name category product"),
        ("city", "customer_city city"),
        ("status", "order_status status")]
    plans=[]
    notes=[]
    def add(x,y,method):
        if x and y and len(plans)<4:
            plans.append(Panel(x=x,y=y,method=method,kind="Line" if x.lower() in ("month","year_month") else "Bar",
                color="#108572",wide=False))
    if brief.ai:
        if not os.getenv("OPENAI_API_KEY"):
            raise HTTPException(503,"AI is disabled. Uncheck AI to use local suggestions.")
        from openai import OpenAI
        try:
            with OpenAI(timeout=20,max_retries=0) as client:
                result=client.chat.completions.create(model="gpt-4o-mini",response_format={"type":"json_object"},messages=[
                    {"role":"system","content":'Return JSON {"charts":[{"x":"group column","y":"measure column","method":"Sum"}]}. Up to four charts using only supplied columns. Methods Sum, Average or Count (row count only, y=x). Skip unsupported calculations, distinct counts, filters and ratios. Never aggregate identifiers as amounts.'},
                    {"role":"user","content":json.dumps(dict(fields=fields,request=brief.prompt))}])
            for row in json.loads(result.choices[0].message.content)["charts"][:4]:
                if row["x"] in fields and row["y"] in fields and row["method"] in ("Count","Sum","Average"):
                    add(row["x"],row["y"],row["method"])
            notes.append("AI proposed these groupings. Check each formula against your request.")
        except Exception:
            raise HTTPException(502,"AI planning failed. Try local suggestions.")
    else:
        requested=[names for pattern,names in dimensions if re.search(pattern,text)]
        sales=bool(re.search("sales|revenue",text))
        if sales and not amount:
            notes.append("No recognized sales amount column.")
        for names in requested or [n for _,n in dimensions]:
            x=first(names)
            if not x and requested:
                notes.append("Missing grouping field: "+names.split()[0])
            if sales:
                add(x,amount,"Sum")
            elif "review" in text:
                add(x,first("review_score rating"),"Average")
            elif "row" in text or "record" in text:
                add(x,x,"Count")
        notes.append("Local templates cover sales sums, average reviews or row counts only. Other metrics, rankings and prompt filters are skipped.")
    return dict(panels=plans,notes=notes)


def install_charts(app,workspace,schema):
    @app.post("/api/plan/{table}")
    def plan(table:str,brief:Brief,c=Depends(workspace)):
        fields=schema(c).get(table)
        if not fields:
            raise HTTPException(404,"Unknown dataset.")
        return dashboard_plan(list(fields),brief)

    @app.get("/api/layout/{table}")
    def load(table:str,c=Depends(workspace)):
        if table not in schema(c):
            raise HTTPException(404,"Unknown dataset.")
        row=c.execute("SELECT body FROM _studio WHERE kind='layout' AND name=?",(table,)).fetchone()
        return json.loads(row[0]) if row else Layout(panels=[])

    @app.post("/api/layout/{table}")
    def save(table:str, layout:Layout,c=Depends(workspace)):
        with c:
            c.execute("BEGIN IMMEDIATE")
            fields=schema(c).get(table,[])
            if not fields or (layout.filter_by and layout.filter_by not in fields) or any(
                    p.x not in fields or p.y not in fields or (p.filter_by and p.filter_by not in fields)
                    for p in layout.panels):
                raise HTTPException(422,"Check your dataset and chart fields.")
            c.execute("INSERT OR REPLACE INTO _studio VALUES('layout',?,?)",(table,layout.model_dump_json()))
        return layout

    @app.post("/api/chart/{table}")
    def chart(table:str, q:Chart, c=Depends(workspace)):
        fields=schema(c).get(table,[])
        if q.x not in fields or q.y not in fields or (q.filter_by and q.filter_by not in fields):
            raise HTTPException(400,"Unknown dataset or column.")
        c.execute("PRAGMA query_only=ON")
        deadline=time.monotonic()+12
        c.set_progress_handler(lambda:int(time.monotonic()>deadline),10000)
        c.create_function("isnum",1,lambda v:int(bool(number.fullmatch(str(v).strip()))))
        args=(q.value,) if q.filter_by else ()
        condition=f'WHERE "{q.filter_by}" = ?' if q.filter_by else ""
        base=f'WITH src AS (SELECT NULLIF(trim("{q.x}"),\'\') AS a,NULLIF(trim("{q.y}"),\'\') AS b FROM "{table}" {condition}) '
        def fetch(sql, extra=()):
            try:
                return c.execute(base+sql,args+extra).fetchall()
            except sqlite3.Error:
                raise HTTPException(422,"Chart exceeded processing limits. Narrow the filter.")

        pair=q.kind in ("Heatmap","Scatter")
        need_y=pair or (q.kind!="Histogram" and q.method!="Count")
        where=" WHERE a IS NOT NULL"+(" AND b IS NOT NULL" if need_y else "")
        total=fetch("SELECT count(*) FROM src")[0][0]
        n=fetch("SELECT count(*) FROM src"+where)[0][0]
        if not n:
            raise HTTPException(422,"No matching rows with values on the selected axes.")
        numeric=[]
        if q.kind in ("Scatter","Histogram"):
            numeric.append("a")
        if need_y and q.kind!="Heatmap":
            numeric.append("b")
        for col in numeric:
            if fetch("SELECT 1 FROM src"+where+f" AND NOT isnum({col}) LIMIT 1"):
                raise HTTPException(422,"Choose plain numeric values for "+(q.x if col=="a" else q.y)+".")
        if q.kind=="Scatter":
            rows=fetch("SELECT CAST(a AS REAL),CAST(b AS REAL) FROM src"+where+" LIMIT 2000")
        elif q.kind=="Histogram":
            lo,hi=fetch("SELECT min(CAST(a AS REAL)),max(CAST(a AS REAL)) FROM src"+where)[0]
            width=(hi-lo)/10 if hi!=lo else 1
            bins=fetch("SELECT min(9,CAST((CAST(a AS REAL)-?)/? AS INTEGER)), count(*) FROM src"+where+" GROUP BY 1",(lo,width))
            counts=dict(bins)
            rows=[(f"[{lo+i*width:.10g}, {hi if i==9 else lo+(i+1)*width:.10g}"+("]" if i==9 else ")"),counts.get(i,0)) for i in range(10)] if hi!=lo else [(str(lo),n)]
        elif q.kind=="Heatmap":
            rows=fetch("SELECT a,b,count(*) FROM src"+where+" GROUP BY a,b ORDER BY a,b LIMIT 901")
            if max(len({r[i] for r in rows}) for i in (0,1))>30:
                raise HTTPException(422,"Choose up to 30 categories per heatmap axis.")
        else:
            fn={"Count":"count(*)","Sum":"sum(CAST(b AS REAL))","Average":"avg(CAST(b AS REAL))"}[q.method]
            rows=fetch(f"SELECT a,{fn} FROM src"+where+" GROUP BY a ORDER BY a LIMIT 101")
            if len(rows)>100:
                raise HTTPException(422,"Choose a group with at most 100 categories.")
            if all(number.fullmatch(k) for k,_ in rows):
                rows.sort(key=lambda r:float(r[0]))
            if q.kind=="Pie" and (min(v for _,v in rows)<0 or not sum(v for _,v in rows)):
                raise HTTPException(422,"Pie charts need nonnegative values and a positive total.")
        return dict(rows=rows,used=n,excluded=total-n)
