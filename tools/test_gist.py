"""Test the GitHub-gist progress backend against a local mock API server."""
from __future__ import annotations

import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

STATE = {"content": None, "calls": []}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):  # silence
        pass

    def _send(self, code, payload):
        body = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        STATE["calls"].append(("GET", self.path, self.headers.get("Authorization")))
        if self.headers.get("Authorization") != "Bearer test-token":
            return self._send(401, {"message": "Bad credentials"})
        if self.path.endswith("/gists/testid"):
            return self._send(200, {"id": "testid", "files": {
                "progress.json": {"content": STATE["content"] or "", "truncated": False}}})
        self._send(404, {"message": "Not Found"})

    def do_PATCH(self):
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length) or b"{}")
        STATE["calls"].append(("PATCH", self.path, body))
        if self.headers.get("Authorization") != "Bearer test-token":
            return self._send(401, {"message": "Bad credentials"})
        STATE["content"] = body["files"]["progress.json"]["content"]
        self._send(200, {"id": "testid"})


def main():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    os.environ["GIST_TOKEN"] = "test-token"
    os.environ["GIST_ID"] = "testid"

    from core import store
    store.GIST_API = f"http://127.0.0.1:{port}/gists"
    store._gist_state.update(data=None, ts=0.0, ok=False, error=None)

    # 1. empty gist → default progress
    assert store.storage_mode() == "gist"
    p = store.load_progress()
    assert p["completed"] == [] and p["batch"] is None
    print("1. empty gist loads default progress ✓")

    # 2. save → PATCH sent, content stored
    p["completed"] = ["a::1", "b::2"]
    p["batches_done"] = 1
    store.save_progress(p)
    assert STATE["calls"][-1][0] == "PATCH"
    assert json.loads(STATE["content"])["completed"] == ["a::1", "b::2"]
    print("2. save_progress PATCHes the gist ✓")

    # 3. simulate a fresh process (clear cache) → reads the gist back
    store._gist_state.update(data=None, ts=0.0)
    p2 = store.load_progress()
    assert p2["completed"] == ["a::1", "b::2"], p2
    print("3. fresh process reads the saved progress from the gist ✓")

    # 4. cache: second load within TTL does not hit the network
    n_before = len([c for c in STATE["calls"] if c[0] == "GET"])
    store.load_progress()
    n_after = len([c for c in STATE["calls"] if c[0] == "GET"])
    assert n_before == n_after, "expected cached read"
    print("4. 15s cache avoids a GET per rerun ✓")

    # 5. server goes away → load still returns last known data, error recorded
    srv.shutdown()
    store._gist_state.update(ts=0.0)
    p3 = store.load_progress()
    assert p3["completed"] == ["a::1", "b::2"]
    assert store.storage_error() is not None
    print("5. network failure keeps serving cached data, records error ✓")

    # 6. save during outage does not raise
    store.save_progress(p3)
    print("6. save during outage does not crash ✓")

    print("\nALL GIST TESTS PASSED")


if __name__ == "__main__":
    main()
