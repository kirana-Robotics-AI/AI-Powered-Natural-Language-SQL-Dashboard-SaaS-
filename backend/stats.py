"""Read-only, full-dataset statistics for selected measures."""
import statistics as st
from collections import defaultdict
from datetime import date, datetime
from math import fsum

from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field

from .query_types import number

LIMIT = 250000


class Analysis(BaseModel):
    measures: list[str] = Field(min_length=1, max_length=5)
    period: str = ""


def month_of(value):
    if len(value) == 7:
        return date.fromisoformat(value + "-01").strftime("%Y-%m")
    return datetime.fromisoformat(value).strftime("%Y-%m")


def describe(values):
    data = sorted(v for v in values if v is not None)
    if not data:
        raise HTTPException(422, "A selected measure has no numeric observations.")
    result = dict(n=len(data), missing=len(values)-len(data), minimum=data[0],
                  maximum=data[-1], mean=st.mean(data), median=st.median(data))
    if len(data) > 1:
        result.update(sd=st.stdev(data), variance=st.variance(data))
    if len(data) >= 4:
        q1, _, q3 = st.quantiles(data, n=4, method="inclusive")
        spread = q3-q1
        low, high = q1-1.5*spread, q3+1.5*spread
        flags = [v for v in data if v < low or v > high]
        result.update(q1=q1, q3=q3, iqr=spread, low=low, high=high,
                      flagged=len(flags), examples=flags[:5])
    return result


def analyze(rows, request):
    columns = [[] for _ in request.measures]
    months = defaultdict(list)
    omitted = 0
    for index, row in enumerate(rows):
        if index >= LIMIT:
            raise HTTPException(422, "Statistics supports up to 250,000 rows. No sample was used.")
        for i, name in enumerate(request.measures):
            value = "" if row[i] is None else str(row[i]).strip()
            if value and not number.fullmatch(value):
                raise HTTPException(422, f"{name} contains unsupported numeric values. Check the column.")
            columns[i].append(float(value) if value else None)
        if request.period:
            stamp = str(row[-1] or "").strip()
            if not stamp or columns[0][-1] is None:
                omitted += 1
                continue
            try:
                months[month_of(stamp)].append(columns[0][-1])
            except ValueError:
                raise HTTPException(422, "Choose YYYY-MM or ISO dates for monthly trends.")
    summaries = [describe(col) for col in columns]
    cells = []
    for i, left in enumerate(columns):
        for j in range(i+1):
            pairs = [(a,b) for a,b in zip(left,columns[j]) if a is not None and b is not None]
            r = None
            if len(pairs) >= 3:
                try:
                    r = st.correlation(*zip(*pairs))
                except st.StatisticsError:
                    pass
            cells.append(dict(i=i,j=j,n=len(pairs),r=r))
    trend = []
    previous = prior_month = None
    for month, values in sorted(months.items()):
        total = fsum(values)
        serial = int(month[:4])*12+int(month[-2:])
        change = None
        if previous is not None and previous > 0 and serial == prior_month+1:
            change = (total-previous)/previous*100
        trend.append(dict(month=month,total=total,n=len(values),change=change))
        previous, prior_month = total, serial
    return dict(summaries=summaries,cells=cells,trend=trend,omitted=omitted)


def install_stats(app, workspace, schema):
    @app.post("/api/statistics/{table}")
    def statistics(table: str, request: Analysis, c=Depends(workspace)):
        fields = schema(c).get(table, [])
        selected = request.measures + ([request.period] if request.period else [])
        if len(set(selected)) != len(selected) or not set(selected).issubset(fields):
            raise HTTPException(422, "Choose distinct fields from the current dataset.")
        projection = ", ".join('"'+s.replace('"','""')+'"' for s in selected)
        source = table.replace('"','""')
        return analyze(c.execute(f'SELECT {projection} FROM "{source}" LIMIT {LIMIT+1}'), request)
