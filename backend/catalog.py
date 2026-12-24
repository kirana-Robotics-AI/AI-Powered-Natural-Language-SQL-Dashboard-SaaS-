import csv
import io
import json
from datetime import datetime, timezone

from fastapi import Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from .cache import Cache, snapshot


class Rename(BaseModel):
    source: str
    name: str = Field(pattern=r"^[a-z][a-z0-9_]{0,62}$")
    revision: str


def register_catalog(app, workspace, user, schema, revision, parquet):
    counts = Cache()
    def imports(c):
        return c.execute("SELECT 1 FROM sqlite_master WHERE name='_imports'").fetchone()

    @app.get("/api/datasets")
    def catalog(c=Depends(workspace)):
        c.execute("BEGIN")
        tables=schema(c)
        sizes = dict(c.execute("SELECT name,bytes FROM _imports")) if imports(c) else {}
        key=snapshot(c)
        totals=counts.get(key)
        if totals is None:
            totals={name:c.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0]
                    for name in tables}
            counts.put(key,totals)
        items = []
        for name, fields in tables.items():
            path = parquet(c,name)
            stat = path.stat() if path.is_file() else None
            items.append(dict(name=name, columns=len(fields), original=sizes.get(name),
                              rows=totals[name],
                              parquet=stat.st_size if stat else None,
                              stored=datetime.fromtimestamp(stat.st_mtime, timezone.utc) if stat else None))
        db_bytes = c.execute("PRAGMA page_size").fetchone()[0]*c.execute("PRAGMA page_count").fetchone()[0]
        return dict(items=items, storage=db_bytes+sum(x["parquet"] or 0 for x in items))

    @app.post("/api/datasets/rename")
    def rename(body: Rename, account=Depends(user), c=Depends(workspace)):
        old,new = body.source,body.name
        moved = False
        try:
            with c:
                c.execute("BEGIN IMMEDIATE")
                tables = schema(c)
                if revision(c,account[0]) != body.revision or old not in tables:
                    raise HTTPException(409,"Workspace changed. Refresh before renaming.")
                src,dst = parquet(c,old),parquet(c,new)
                if new.startswith("sqlite_") or new in tables or dst.exists():
                    raise HTTPException(409,"Choose an unused, non-reserved name.")
                c.execute(f'ALTER TABLE "{old}" RENAME TO "{new}"')
                if imports(c):
                    c.execute("UPDATE _imports SET name=? WHERE name=?", (new,old))
                c.execute("UPDATE _studio SET name=? WHERE kind IN ('types','layout') AND name=?", (new,old))
                for key,raw in c.execute("SELECT name,body FROM _studio WHERE kind='version'").fetchall():
                    entry = json.loads(raw)
                    if entry["source"] == old:
                        entry["source"] = new
                    if key == old:
                        entry["rule"]["output"] = new
                    c.execute("UPDATE _studio SET name=?,body=? WHERE kind='version' AND name=?",
                              (new if key==old else key,json.dumps(entry),key))
                if src.exists():
                    src.rename(dst)
                    moved = True
        except Exception:
            if moved:
                dst.rename(src)
            raise
        return {"name":new}

    @app.get("/api/datasets/{name}/csv")
    def export(name:str,c=Depends(workspace)):
        fields = schema(c).get(name)
        if not fields:
            raise HTTPException(404,"Unknown dataset.")
        cursor = c.execute(f'SELECT * FROM "{name}"')

        def chunks():
            buf = io.StringIO(newline="")
            writer = csv.writer(buf)
            writer.writerow(fields)
            for row in cursor:
                writer.writerow(row)
                if buf.tell() >= 65536:
                    yield buf.getvalue()
                    buf.seek(0)
                    buf.truncate()
            yield buf.getvalue()

        return StreamingResponse(chunks(),media_type="text/csv",headers={
            "Content-Disposition":f'attachment; filename="{name}.csv"'})
