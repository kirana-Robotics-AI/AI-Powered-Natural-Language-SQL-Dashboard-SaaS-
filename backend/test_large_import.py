"""Opt-in loopback upload test. Uses temporary storage and no external services."""
import os
import socket
import threading
import time

import httpx
import pytest
import uvicorn

from . import api


@pytest.mark.skipif(os.getenv("STUDIO_LARGE_TEST") != "1", reason="500 MB local upload")
def test_500mb(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "data", tmp_path)
    header = b"category,qty,notes\n"
    block = (b"a,3," + b"x"*995 + b"\n") * 1000

    def stream():
        yield header
        for _ in range(499):
            yield block
        yield block[:-1000]
        yield b"a,3," + b"x"*(995-len(header)) + b"\n"

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(api.app, log_level="error"))
        thread = threading.Thread(target=server.run, kwargs={"sockets":[sock]}, daemon=True)
        thread.start()
        try:
            for _ in range(200):
                if server.started:
                    break
                time.sleep(.05)
            assert server.started
            url = f"http://127.0.0.1:{sock.getsockname()[1]}"
            with httpx.Client(base_url=url, headers={"x-studio":"1"}, timeout=240, trust_env=False) as client:
                client.post("/api/auth/register", json={"email":"account@example.org","username":"benchmark","password":"local-only-test"}).raise_for_status()
                start = time.monotonic()
                response = client.post("/api/import/big", content=stream(), headers={"content-length":"500000000"})
                assert response.json() == 500000, response.text
                print(f"Upload and ingest: {time.monotonic()-start:.2f}s")
                report = client.get("/api/profile/big").json()
                assert report["total"] == 500000 and report["rows"] < report["total"]
                metric = client.get("/api/metric/big?group=category&field=qty&method=sum").json()
                assert metric["total"] == 1500000
                assert client.post("/api/query",json={"text":"SELECT COUNT(*) FROM big"}).json()["rows"] == [[500000]]
        finally:
            server.should_exit = True
            thread.join(10)
