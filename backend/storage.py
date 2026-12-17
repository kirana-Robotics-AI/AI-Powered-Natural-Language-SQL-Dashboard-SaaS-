import csv
import os
import re
import tempfile
import threading
from contextlib import closing
from pathlib import Path

import duckdb
from fastapi import HTTPException

FILE_BYTES = 500_000_000
MAX_TABLES = max(1, int(os.getenv("STUDIO_MAX_TABLES","100")))
workers = threading.BoundedSemaphore(2)


def engine():
    return duckdb.connect(config={"threads": 2, "memory_limit": "512MB",
                                  "enable_external_access": True, "autoload_known_extensions": False})


def parquet(c, table):
    database = Path(c.execute("PRAGMA database_list").fetchone()[2])
    return database.with_suffix(".datasets") / (table + ".parquet")


def ingest(db, schema, owner, table, path):
    with workers, closing(db(owner)) as c:
        dest = parquet(c, table)
        dest.parent.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=dest.parent) as work:
            stage = Path(work) / "upload.parquet"
            try:
                with path.open(encoding="utf-8-sig", newline="") as source:
                    fields = [re.sub(r"[^A-Za-z0-9_]+", "_", h.strip())
                              for h in next(csv.reader(source, strict=True))]
                if not 1 <= len(fields) <= 1000 or len(set(map(str.lower, fields))) != len(fields) or any(
                        not re.fullmatch("[A-Za-z_][A-Za-z0-9_]{0,63}", f) for f in fields):
                    raise ValueError
                with closing(engine()) as d:
                    types = {f:"VARCHAR" for f in fields}
                    relation = d.read_csv(str(path), header=True, delimiter=",", columns=types,
                                          auto_detect=False, compression="none", parallel=False,
                                          force_not_null=fields, max_line_size=4_000_000)
                    relation.write_parquet(str(stage), compression="zstd", row_group_size=16384)
                    records = d.execute("SELECT * FROM read_parquet(?)", [str(stage)])
                    with c:
                        c.execute("BEGIN IMMEDIATE")
                        tables = schema(c)
                        if table in tables or len(tables)>=MAX_TABLES or dest.exists():
                            raise HTTPException(409,"Table already exists or workspace is full.")
                        cols = ",".join(f'"{f}"' for f in fields)
                        c.execute(f'CREATE TABLE "{table}" ({cols})')
                        insert = f'INSERT INTO "{table}" VALUES ({",".join("?" for _ in fields)})'
                        total = 0
                        largest = 1
                        while chunk := records.fetchmany(max(2, min(1000, 8192//len(fields)))):
                            for row in chunk:
                                largest=max(largest,sum(len(x or "") for x in row))
                            c.executemany(insert, chunk)
                            total += len(chunk)
                        if not total:
                            raise ValueError
                        # Profile the normalized import before committing it for SQL access.
                        from .analytics import profile
                        limit=min(10000,100000//len(fields),max(1,8000000//largest))
                        sample=c.execute(f'SELECT * FROM "{table}" LIMIT ?', (limit,)).fetchall()
                        profile(fields,sample)
                        c.execute("CREATE TABLE IF NOT EXISTS _imports(name TEXT PRIMARY KEY, bytes INTEGER, width INTEGER)")
                        c.execute("INSERT INTO _imports VALUES(?,?,?)",(table,path.stat().st_size,largest))
                        stage.rename(dest)
                    return total
            except (ValueError, StopIteration, csv.Error, duckdb.Error):
                raise HTTPException(400,"Check UTF-8 CSV format, unique headers, row widths and 1–1,000 columns.")
