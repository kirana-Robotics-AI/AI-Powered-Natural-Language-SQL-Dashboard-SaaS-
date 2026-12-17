"""Resolve common questions from workspace metadata and explicit Olist definitions."""
import re

from fastapi import HTTPException


def local_sql(question, tables, selected=None):
    text = " ".join(question.lower().strip(" ?.\n").split())
    items = "olist_order_items_dataset"
    reviews = "olist_order_reviews_dataset"
    has_items = "order_id" in tables.get(items, [])
    shape = re.fullmatch(r"(?:how many|number of|count) (columns|rows|records)(?: are (?:there )?in| in| does)?(?: the)?( processed)?(?: dataset| table)?(?: have)?", text)
    if shape:
        table = selected
        if shape[2]:
            candidates = [name for name in tables if "processed" in name.split("_")]
            table = selected if selected in candidates else candidates[0] if len(candidates)==1 else None
        if not table and len(tables)==1 and not shape[2]:
            table = next(iter(tables))
        if table in tables:
            if shape[1]=="columns":
                return f'-- Schema count for "{table}" at generation time\nSELECT {len(tables[table])} AS column_count'
            return f'SELECT COUNT(*) AS record_count FROM "{table}"'
        if shape[2] and has_items and shape[1]!="columns":
            return f'-- Item-level proxy. No processed table selected.\nSELECT COUNT(*) AS item_rows FROM "{items}"'
        raise HTTPException(422,"No unambiguous dataset. Import the processed table or select the intended dataset and ask ‘How many columns?’ or ‘How many rows?’")
    if has_items and re.fullmatch(r"(?:how many|number of|count) (?:unique|distinct) orders(?: are there)?", text):
        return f'SELECT COUNT(DISTINCT order_id) AS orders_with_items FROM "{items}"'
    if has_items and re.fullmatch(r"(?:what is the |what is |show )?(?:average order value|aov)", text):
        if not {"price","freight_value"}.issubset(tables[items]):
            raise HTTPException(422,"Order value requires price and freight_value.")
        return f"""-- Includes freight. Reject incomplete or nonnumeric amounts.
SELECT CASE WHEN COUNT(*) = SUM(CASE WHEN typeof(price) IN ('integer','real')
  AND typeof(freight_value) IN ('integer','real') AND order_id IS NOT NULL
  THEN 1 ELSE 0 END)
  THEN ROUND(TOTAL(price + freight_value) / NULLIF(COUNT(DISTINCT order_id),0), 2)
  END AS average_order_value
FROM "{items}" """
    if has_items and re.fullmatch(r"(?:what is the |what is |show )?average (?:customer )?review score", text):
        if not {"order_id","review_score"}.issubset(tables.get(reviews,[])):
            raise HTTPException(422,"Missing Olist review data.")
        return f"""-- First imported review per order, weighted by item count.
-- Excludes items with no matching scored review.
WITH weights AS (
 SELECT order_id, COUNT(*) AS n FROM main."{items}" GROUP BY order_id
), first_review AS (
 SELECT MIN(rowid) AS first_id FROM main."{reviews}" GROUP BY order_id
)
SELECT ROUND(TOTAL(r.review_score * w.n) / SUM(w.n), 4) AS item_weighted_score
FROM first_review AS f
JOIN main."{reviews}" AS r ON r.rowid = f.first_id
JOIN weights AS w ON r.order_id = w.order_id
WHERE TRIM(r.review_score) IN ('1','2','3','4','5')"""
    return None
