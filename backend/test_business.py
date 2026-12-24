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
    assert result["segments"] == [2,1,0]
    assert result['overall'] == 80
    assert result['orders'] == 4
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
