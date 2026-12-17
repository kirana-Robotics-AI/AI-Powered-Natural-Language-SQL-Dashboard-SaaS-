"""Build a separate item-level dataset from compatible Olist sources."""
import csv
import math
import tempfile
from pathlib import Path

from fastapi import HTTPException

from .storage import ingest

REQUIRED = {
    "olist_orders_dataset": "order_id customer_id order_status order_purchase_timestamp order_approved_at order_delivered_carrier_date order_delivered_customer_date order_estimated_delivery_date",
    "olist_order_items_dataset": "order_id order_item_id product_id seller_id shipping_limit_date price freight_value",
    "olist_customers_dataset": "customer_id customer_unique_id customer_state customer_city",
    "olist_products_dataset": "product_id product_category_name",
    "olist_order_reviews_dataset": "order_id review_score",
}


def needs_processing(tables):
    return (all(set(fields.split())<=set(tables.get(name,[])) for name,fields in REQUIRED.items())
            and not any({"order_id","order_item_id","total_value","review_score"} <= set(cols)
                        for cols in tables.values()))

MASTER = """
WITH chosen AS (
    SELECT order_id, MIN(rowid) AS first_row
    FROM olist_order_reviews_dataset GROUP BY order_id
)
SELECT i.order_id, o.customer_id, o.order_status, o.order_purchase_timestamp,
       o.order_approved_at, o.order_delivered_carrier_date, o.order_delivered_customer_date,
       o.order_estimated_delivery_date, i.order_item_id, i.product_id, i.seller_id,
       i.shipping_limit_date, i.price, i.freight_value,
       strftime('%Y-%m',o.order_purchase_timestamp) AS month,
       ROUND(i.price+i.freight_value,2) AS total_value, p.product_category_name,
       c.customer_unique_id, c.customer_state, c.customer_city, r.review_score
FROM olist_order_items_dataset i
LEFT JOIN olist_orders_dataset o ON i.order_id=o.order_id
LEFT JOIN olist_customers_dataset c ON o.customer_id=c.customer_id
LEFT JOIN olist_products_dataset p ON i.product_id=p.product_id
LEFT JOIN chosen ON chosen.order_id=i.order_id
LEFT JOIN olist_order_reviews_dataset r ON r.rowid=chosen.first_row
"""


def build(c, path):
    for table, keys in [
        ("olist_orders_dataset","order_id"), ("olist_customers_dataset","customer_id"),
        ("olist_products_dataset","product_id"), ("olist_order_items_dataset","order_id,order_item_id")
    ]:
        blank = " OR ".join(f"NULLIF(trim({key}),'') IS NULL" for key in keys.split(","))
        if c.execute(f"SELECT 1 FROM {table} GROUP BY {keys} HAVING COUNT(*)>1 OR {blank} LIMIT 1").fetchone():
            raise HTTPException(422,f"Duplicate or missing keys in {table}. Resolve them before processing.")
    count = c.execute("SELECT COUNT(*) FROM olist_order_items_dataset").fetchone()[0]
    result = c.execute(MASTER)
    with path.open("w", encoding="utf-8",newline="") as stream:
        writer=csv.writer(stream)
        writer.writerow([col[0] for col in result.description])
        written=0
        for row in result:
            if not row[1] or not row[14] or not row[17]:
                raise HTTPException(422,"Missing order, purchase date or customer. Check the source files.")
            try:
                if not all(math.isfinite(float(x)) for x in row[12:14]):
                    raise ValueError
                if row[20] not in (None,"") and float(row[20]) not in (1,2,3,4,5):
                    raise ValueError
            except (TypeError,ValueError):
                raise HTTPException(422,"Check prices, freight and review scores before processing.")
            writer.writerow(row)
            written+=1
    if written!=count or not written:
        raise HTTPException(422,"Item count changed during processing.")


def integrate(c,db,schema,owner):
    tables=schema(c)
    if not all(set(fields.split())<=set(tables.get(name,[])) for name,fields in REQUIRED.items()):
        return None
    with tempfile.TemporaryDirectory() as folder:
        path=Path(folder)/"processed.csv"
        with c:
            c.execute("BEGIN")
            build(c,path)
        target="olist_processed"
        suffix=2
        while target in tables:
            target=f"olist_processed_{suffix}"
            suffix+=1
        ingest(db,schema,owner,target,path)
        return target
