"""Build read-only query projections without changing the imported values."""
import re
import sqlite3

from .cache import Cache, snapshot

types = Cache()
number = re.compile(r"[+-]?(?:0|[1-9][0-9]{0,13})(?:\.[0-9]{1,12})?")
identifier = re.compile(r"(^|_)(id|sku|uuid|code|zip|postcode|postal|phone|barcode)(_|$)", re.I)


def prepare(c, sql, tables, authorize):
    reads = {}

    def collect(action, target, field, *args):
        if action == sqlite3.SQLITE_READ and target in tables:
            reads.setdefault(target, set()).add(field)
        return authorize(action, target, field, *args)

    # Compile under the same restrictions as execution. Never run user SQL here.
    c.set_authorizer(collect)
    try:
        c.execute("EXPLAIN " + sql)
    finally:
        c.set_authorizer(None)
    version = snapshot(c)
    c.create_function("valid_number", 1, lambda x: int(bool(number.fullmatch(str(x).strip()))))
    numeric = []
    for table, fields in reads.items():
        projection = []
        for col in tables[table]:
            key = f'"{col}"'
            if col not in fields:
                projection.append(key)
                continue
            expr = f"CASE WHEN trim({key},char(9,10,13,32))='' THEN NULL ELSE {key} END"
            if not identifier.search(col):
                cache_key = (version, table, col)
                valid = types.get(cache_key)
                if valid is None:
                    invalid = c.execute(
                        f'SELECT 1 FROM main."{table}" WHERE ({expr}) IS NOT NULL '
                        f'AND NOT valid_number({key}) LIMIT 1'
                    ).fetchone()
                    valid = invalid is None
                    types.put(cache_key, valid)
                if valid:
                    expr = f"CAST(({expr}) AS NUMERIC)"
                    numeric.append(f"{table}.{col}")
            projection.append(f"{expr} AS {key}")
        c.execute(f'CREATE TEMP VIEW "{table}" AS SELECT {",".join(projection)} FROM main."{table}"')
    return numeric
