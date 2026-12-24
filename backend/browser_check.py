"""Run python -m backend.browser_check after building the React app."""
import os
import socket
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import uvicorn

from . import api


def main():
    os.environ.pop("OPENAI_API_KEY", None)
    os.environ["STUDIO_DB_SERVERS"] = "localhost:3306"
    with tempfile.TemporaryDirectory() as tmp, socket.socket() as sock:
        api.data = Path(tmp)
        import sqlite3
        fixture = api.data / "fixture.sqlite"
        conn = sqlite3.connect(fixture)
        conn.execute("CREATE TABLE inventory(sku TEXT, units INTEGER)")
        conn.execute("INSERT INTO inventory VALUES ('book-a',7)")
        conn.commit()
        conn.close()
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
            subprocess.run(["node","browser-check.mjs",str(sock.getsockname()[1]), str(fixture)],
                           cwd=api.root/"frontend", check=True, timeout=90)
        finally:
            server.should_exit=True
            thread.join(10)


if __name__=="__main__":
    main()
