"""Short-lived, process-local JSON cache for immutable workspace snapshots."""
from collections import OrderedDict
from pathlib import Path
from threading import Lock
from time import monotonic
import json


def snapshot(c):
    path = Path(c.execute("PRAGMA database_list").fetchone()[2])
    stat = path.stat()
    return (str(path), stat.st_mtime_ns, stat.st_size,
            c.execute("PRAGMA schema_version").fetchone()[0])


class Cache:
    instances = []

    @classmethod
    def forget(cls,path):
        for cache in cls.instances:
            with cache.lock:
                for key in list(cache.entries):
                    if key[0] == path or (isinstance(key[0],tuple) and key[0][0] == path):
                        del cache.entries[key]

    def __init__(self):
        self.entries = OrderedDict()
        self.lock = Lock()
        self.instances.append(self)

    def get(self, key):
        with self.lock:
            now = monotonic()
            for k in list(self.entries):
                if self.entries[k][0] <= now:
                    del self.entries[k]
            if key not in self.entries:
                return None
            self.entries.move_to_end(key)
            payload = self.entries[key][1]
        return json.loads(payload)

    def put(self, key, value):
        payload = json.dumps(value, ensure_ascii=False, allow_nan=False).encode()
        if len(payload) <= 1_000_000:
            with self.lock:
                self.entries[key] = (monotonic()+300, payload)
                self.entries.move_to_end(key)
                while len(self.entries)>32:
                    self.entries.popitem(last=False)
