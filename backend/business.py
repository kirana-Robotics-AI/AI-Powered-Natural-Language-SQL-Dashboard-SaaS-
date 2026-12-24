"""Customer frequency and monthly item-value reconciliation."""
from collections import Counter, defaultdict
from decimal import Decimal
from datetime import date

from fastapi import Depends, HTTPException
from pydantic import BaseModel
from .query_types import number
from .outlook import outlook

FIELDS = "order_id order_item_id customer_unique_id month total_value product_id product_category_name customer_state".split()


class Comparison(BaseModel):
    month: str = ""


def analyze_items(rows, selected=""):
    months = set()
    def period(stamp):
        if selected == "all":
            return "all"
        return stamp[:4] if len(selected)==4 else stamp

    seen, orders = set(), {}
    buyers = defaultdict(set)
    totals = Counter()
    monthly = Counter()
    groups = [defaultdict(Counter) for _ in range(3)]
    for i, row in enumerate(rows):
        if i >= 250000:
            raise HTTPException(422, "Business analysis supports up to 250,000 items.")
        order, item, buyer, month, value, *dims = [str(v).strip() if v is not None else "" for v in row]
        if not all((order,item,buyer)) or (order,item) in seen:
            raise HTTPException(422, "Check missing customer or order keys and duplicate order items.")
        seen.add((order,item))
        if orders.setdefault(order,(buyer,month)) != (buyer,month):
            raise HTTPException(422, "An order has conflicting customers or months.")
        if not number.fullmatch(value):
            raise HTTPException(422, "Check missing or nonnumeric total_value entries.")
        if month not in months:
            try:
                if len(month)!=7 or month[4]!='-':
                    raise ValueError
                date.fromisoformat(month+"-01")
            except ValueError:
                raise HTTPException(422, "Expected a YYYY-MM month on every item.")
        months.add(month)
        monthly[month] += Decimal(value)
        month = period(month)
        amount = Decimal(value)
        totals[month] += amount
        buyers[month].add(buyer)
        for group, key in zip(groups,dims):
            group[month][key or "(missing)"] += amount
    if not totals:
        raise HTTPException(422, "No items to analyze.")
    month = selected or max(totals)
    if month not in totals:
        raise HTTPException(422, "Choose an available month.")
    if month == "all":
        previous = ""
    elif len(month)==4:
        previous = f"{int(month)-1:04}"
    else:
        year, m = map(int, month.split("-"))
        previous = f"{year-int(m==1):04}-{m-1 or 12:02}"
    frequency = Counter(b for b,stamp in orders.values() if period(stamp)==month)
    counts = Counter(period(stamp) for _,stamp in orders.values())
    segments = [sum(n==1 for n in frequency.values()),sum(n==2 for n in frequency.values()),
                sum(n>=3 for n in frequency.values())]
    result = dict(months=sorted(months,reverse=True),month=month,previous=previous,
                  overall=totals[month],segments=segments,customers=len(frequency),orders=counts[month],
                  active=len(buyers[month]),amount=totals[month],volume=counts[month],
                  products=groups[0][month].most_common(10))
    if previous in totals:
        drivers = []
        for group in groups[1:]:
            now, prior = group[month], group[previous]
            changes = [(key,prior[key],now[key],now[key]-prior[key]) for key in sorted(now.keys() | prior.keys())]
            changes.sort(key=lambda row:abs(row[3]),reverse=True)
            if len(changes)>10:
                changes = changes[:10]+[("Remaining groups", *[sum(row[i] for row in changes[10:]) for i in (1,2,3)])]
            drivers.append(changes)
        result.update(retained=len(buyers[previous] & buyers[month]),base=len(buyers[previous]),
                      prior=totals[previous],priorVolume=counts[previous],
                      delta=totals[month]-totals[previous],drivers=drivers)
    cutoff = max(months) if month=="all" else month+"-12" if len(month)==4 else month
    result["outlook"] = outlook(monthly, Counter(stamp for _,stamp in orders.values()), cutoff)
    return result


def install_business(app, workspace, schema):
    @app.post("/api/business/{table}")
    def business(table:str, request:Comparison, c=Depends(workspace)):
        missing = set(FIELDS)-set(schema(c).get(table,[]))
        if missing:
            raise HTTPException(422,"Missing fields: "+", ".join(sorted(missing)))
        source = table.replace('"','""')
        return analyze_items(c.execute(f'SELECT {", ".join(FIELDS)} FROM "{source}" LIMIT 250001'),request.month)
