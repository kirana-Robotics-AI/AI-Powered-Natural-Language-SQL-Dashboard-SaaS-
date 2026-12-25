"""Normalize uploaded files into the existing CSV profiling pipeline."""
import csv
import json
import zipfile
from contextlib import closing
from decimal import Decimal

from fastapi import HTTPException
from .storage import engine, ingest, FILE_BYTES


def records(path, kind):
    if kind == "xlsx":
        import openpyxl
        with zipfile.ZipFile(path) as archive:
            if sum(i.file_size for i in archive.infolist()) > FILE_BYTES:
                raise ValueError
        with path.open("rb") as stream, closing(openpyxl.load_workbook(
                stream, read_only=True, data_only=True, keep_links=False)) as book:
            yield from book.worksheets[0].values
    elif kind == "xls":
        import xlrd
        book = xlrd.open_workbook(str(path), on_demand=True)
        try:
            for row in book.sheet_by_index(0).get_rows():
                yield [xlrd.xldate_as_datetime(c.value,book.datemode)
                       if c.ctype==xlrd.XL_CELL_DATE else c.value for c in row]
        finally:
            book.release_resources()
    else:
        with closing(engine()) as conn:
            if kind=="parquet":
                cur=conn.execute("SELECT * FROM read_parquet(?)",[str(path)])
                yield [d[0] for d in cur.description]
                while chunk:=cur.fetchmany(500):
                    yield from chunk
            else:
                def objects():
                    cur=conn.execute("SELECT json FROM read_json_objects(?, format='auto', compression='none')",[str(path)])
                    while chunk:=cur.fetchmany(500):
                        for raw, in chunk:
                            obj=json.loads(raw,parse_float=Decimal)
                            if not isinstance(obj,dict):
                                raise ValueError
                            yield obj
                keys={}
                for obj in objects():
                    keys.update(dict.fromkeys(obj))
                    if len(keys)>1000:
                        raise ValueError
                yield list(keys)
                for obj in objects():
                    yield [obj.get(k) for k in keys]


def import_file(db,schema,owner,table,path,kind):
    if kind=="csv":
        return ingest(db,schema,owner,table,path)
    if kind not in ("xls","xlsx","json","jsonl","ndjson","parquet"):
        raise HTTPException(400,"Unsupported file type.")
    target=path.with_name("normalized.csv")
    try:
        with target.open("w",encoding="utf8",newline="") as out, closing(records(path,kind)) as rows:
            writer=csv.writer(out)
            header=next(rows)
            if not header or len(header)>1000 or any(v is None or not str(v).strip() for v in header):
                raise ValueError
            writer.writerow(header)
            for row in rows:
                if any(isinstance(v,(bytes,list,tuple,dict)) for v in row):
                    raise ValueError
                writer.writerow(row)
                if out.tell()>FILE_BYTES:
                    raise HTTPException(413,"Converted table exceeds 500 MB.")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(400,f"Cannot read {kind.upper()}. Use a flat table with named columns and scalar values.") from None
    return ingest(db,schema,owner,table,target)
