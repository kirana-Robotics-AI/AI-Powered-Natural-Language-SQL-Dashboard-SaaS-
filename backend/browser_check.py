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
        from . import mail_recovery
        mailbox = api.data / "mailbox.txt"
        mail_recovery.configured = lambda: True
        mail_recovery.deliver = lambda address,purpose,code: mailbox.write_text(code)
        import sqlite3
        import openpyxl
        import duckdb
        book=openpyxl.Workbook()
        book.active.append(["sku","qty"])
        book.active.append(["001",7])
        book.save(api.data/"stock.xlsx")
        with duckdb.connect() as d:
            d.execute("COPY (SELECT 42 AS amount) TO ? (FORMAT PARQUET)",[str(api.data/"payments.parquet")])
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
            subprocess.run(["node","browser-check.mjs",str(sock.getsockname()[1]), str(fixture),str(api.data/"stock.xlsx"),str(api.data/"payments.parquet"),str(mailbox)],
                           cwd=api.root/"frontend", check=True, timeout=90)
        finally:
            server.should_exit=True
            thread.join(10)


if __name__=="__main__":
    main()
