"""Run with python -m backend.benchmark_profile from the repository root."""
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch

from fastapi.testclient import TestClient
from . import api


def main():
    with TemporaryDirectory() as folder, patch.object(api, "data", Path(folder)):
        with TestClient(api.app, headers={"x-studio":"1"}) as client:
            client.post("/api/auth/register", json={"username":"bench","password":"benchmark-only"}).raise_for_status()
            data = "id,city,day,qty,total,rate,notes\n" + "".join(
                f"{i},Delhi,2026-03-{i%28+1:02},{i%9},{i%650}.50,{i%100}%,{'x'*100}\n"
                for i in range(100000))
            client.post("/api/import/orders",content=data).raise_for_status()
            for path in ("profile/orders","datasets"):
                times=[]
                for i in range(8):
                    start=perf_counter()
                    result=client.get("/api/"+path).raise_for_status().json()
                    times.append(round((perf_counter()-start)*1000,2))
                    result.pop("generated",None)
                    if not i:
                        original=result
                    assert result==original
                print(path, "first ms", times[0], "repeat median ms",median(times[1:]))


if __name__=="__main__":
    main()
