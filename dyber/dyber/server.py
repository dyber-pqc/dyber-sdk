"""Dyber reference control server.

A minimal control plane that speaks the job protocol over HTTP and executes jobs on the
local simulator. This is the stand-in for the real H-cat control system: when the FPGA
control plane exists, it implements these same endpoints and the SDK does not change.

Run:  python -m dyber.server         (listens on 127.0.0.1:8787)
Then: dy.backend("remote", url="http://127.0.0.1:8787").run(circuit)

Stdlib only, no external dependencies.
"""
from __future__ import annotations
import json
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .circuit import Circuit
from .backend import LocalSimulatorBackend
from .protocol import make_result_payload

_JOBS = {}            # job_id -> {"status":..., "result": payload}
_BACKEND = LocalSimulatorBackend()


def _execute(req):
    circ = Circuit.from_dict(req["program"])
    job = _BACKEND.run(circ, shots=req.get("shots", 1024), **(req.get("options") or {}))
    return make_result_payload(job.result())


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            return self._send(200, {"status": "ok", "engine": "local_simulator",
                                    "note": "reference control plane; simulator backend"})
        if self.path.startswith("/jobs/"):
            parts = self.path.strip("/").split("/")
            jid = parts[1]
            job = _JOBS.get(jid)
            if not job:
                return self._send(404, {"error": "no such job"})
            if len(parts) == 3 and parts[2] == "result":
                return self._send(200, {"job_id": jid, "status": job["status"],
                                        "result": job["result"]})
            return self._send(200, {"job_id": jid, "status": job["status"]})
        return self._send(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/jobs":
            return self._send(404, {"error": "not found"})
        n = int(self.headers.get("Content-Length", 0))
        req = json.loads(self.rfile.read(n) or b"{}")
        jid = uuid.uuid4().hex[:12]
        try:
            payload = _execute(req)                  # synchronous execution
            _JOBS[jid] = {"status": "completed", "result": payload}
            return self._send(200, {"job_id": jid, "status": "completed"})
        except Exception as e:
            _JOBS[jid] = {"status": "failed", "result": None}
            return self._send(200, {"job_id": jid, "status": "failed", "error": str(e)})

    def log_message(self, *a):
        pass


def serve(host="127.0.0.1", port=8787):
    srv = ThreadingHTTPServer((host, port), Handler)
    print(f"Dyber control plane (reference) on http://{host}:{port}  [simulator engine]")
    print("Endpoints: GET /health, POST /jobs, GET /jobs/{id}, GET /jobs/{id}/result")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        srv.shutdown()


if __name__ == "__main__":
    serve()
