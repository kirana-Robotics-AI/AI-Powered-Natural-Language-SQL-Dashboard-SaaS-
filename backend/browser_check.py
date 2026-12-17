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
    with tempfile.TemporaryDirectory() as tmp, socket.socket() as sock:
        api.data = Path(tmp)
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
            subprocess.run(["node","browser-check.mjs",str(sock.getsockname()[1])],
                           cwd=api.root/"frontend", check=True, timeout=90)
        finally:
            server.should_exit=True
            thread.join(10)


if __name__=="__main__":
    main()
