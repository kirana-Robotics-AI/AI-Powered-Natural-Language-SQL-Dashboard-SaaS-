import pytest
from fastapi import HTTPException
from .business import analyze_items

rows = [
    ("a",1,"u","2025-12",10,"p","books","SP"),
    ("a",2,"u","2025-12",20,"p","books","SP"),
    ("b",1,"v","2025-12",15,"q","games","RJ"),
    ("c",1,"u","2026-01",30,"p","books","SP"),
    ("d",1,"w","2026-01",5,"r","tools","SP"),
]


def test_reconciliation():
    result = analyze_items(rows)
    assert result["segments"] == [2,0,0]
    assert result['overall'] == 35
    assert result['orders'] == 2
    assert analyze_items(rows,'all')['orders'] == 4
    assert result["retained"] == 1 and result["base"] == 2
    assert result["delta"] == -10
    for group in result["drivers"]:
        assert sum(r[3] for r in group) == -10
    assert "retained" not in analyze_items(rows,"2025-12")


def test_invalid_items():
    with pytest.raises(HTTPException):
        analyze_items(rows+rows)
    with pytest.raises(HTTPException):
        analyze_items(rows+[("a",3,"v","2025-12",15,"q","games","RJ")])

def test_year_and_month_scope():
    items = rows+[("e",1,"u","2026-02",50,"p","books","SP")]
    annual = analyze_items(items,"2026")
    assert annual["segments"] == [1,1,0]
    assert annual["orders"] == 3 and annual["overall"] == 85
    assert annual["prior"] == 45 and annual["retained"] == 1
    assert annual["products"][0] == ("p",80)
    assert analyze_items(items,"2025")["segments"] == [2,0,0]
    assert analyze_items(items,"2026-02")["orders"] == 1
    assert analyze_items(items,"all")["overall"] == 130
