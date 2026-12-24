from fastapi import HTTPException
import pytest

from .stats import Analysis, analyze


def test_stats():
    rows = [(v, 2*v, "2025-01") for v in [1,2,3,4,100]]
    rows.extend([(110,None,"2025-02-02"), (0,None,"2025-04"), (None,None,None)])
    data = analyze(rows, Analysis(measures=["a","b"],period="date"))
    assert data["summaries"][1]["flagged"] == 1
    assert data["summaries"][1]["examples"] == [200]
    assert data["cells"][1]["r"] == pytest.approx(1)
    assert data["cells"][1]["n"] == 5
    assert data["trend"][1]["change"] == 0
    assert data["trend"][2]["change"] is None
    assert data["omitted"] == 1


def test_undefined():
    q = Analysis(measures=["x"], period="date")
    assert analyze([(1,"2025-01")]*4,q)["cells"][0]["r"] is None
    for row in [("bad","2025-01"),(1,"2025-13"),(None,None)]:
        with pytest.raises(HTTPException):
            analyze([row],q)
