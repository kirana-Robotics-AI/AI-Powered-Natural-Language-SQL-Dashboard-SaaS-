from .outlook import outlook


def test_chronological_forecast():
    series = {f"2025-{m:02}":100 for m in range(1,13)}
    counts = dict.fromkeys(series,2)
    series["2025-10"] = 400
    early = outlook(series,counts,"2025-09")
    assert early["estimate"] == 100 and early["mae"] == 0
    assert early["tests"] == 6 and early["screened"] == 0
    later = outlook(series,counts,"2025-10")
    assert later["flags"][0]["month"] == "2025-10"
    assert later["estimate"] == 200 and later["mae"] == 300/7
    assert outlook(series,counts,"2025-12")["target"] == "2026-01"
    counts["2025-12"] = 1
    assert "reason" in outlook(series,counts,"2025-12")
    del series["2025-06"]
    assert "reason" in outlook(series,counts,"2025-11")
