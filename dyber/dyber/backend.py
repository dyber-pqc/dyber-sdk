"""Dyber SDK backends. Same interface for the local simulator and the remote QPU."""
from __future__ import annotations
import json
import time
import urllib.request
import urllib.error

from . import simulator, native, protocol
from .circuit import Circuit
from .result import Result, Job


class Backend:
    name = "backend"
    online = True
    def run(self, circuit, shots=1024, **options) -> Job:
        raise NotImplementedError
    def __repr__(self):
        return f"<Backend {self.name!r} online={self.online}>"


class LocalSimulatorBackend(Backend):
    name = "local_simulator"
    online = True

    def run(self, circuit, shots=1024, seed=None, **options):
        rep = native.resource_report(
            circuit,
            loss_per_cycle=options.get("loss_per_cycle", 0.005),
            target_logical_err=options.get("target_logical_err", 1e-9),
            alpha=options.get("alpha", 2.0),
            p_herald=options.get("p_herald"),
            spatial=options.get("spatial", 16),
            wavelength=options.get("wavelength", 32),
            code=options.get("code", "surface"),
            fault_tolerant=options.get("fault_tolerant", True),
            corrected_threshold=options.get("corrected_threshold", True),
        )
        sim = simulator.run(
            circuit, shots=shots, seed=seed,
            loss_per_cycle=options.get("loss_per_cycle") if options.get("noise", True) else None,
            resources=rep,
        )
        meta = {"resources": rep, "noise": sim["noise"],
                "native": native.transpile(circuit)["summary"]}
        res = Result(sim["counts"], shots, self.name, metadata=meta)
        return Job(job_id="local-" + format(abs(hash((circuit.name, shots))) % 10**8, "08d"),
                   backend_name=self.name, result=res, status="completed")


class RemoteBackend(Backend):
    """Talks the job protocol over HTTP. Works against the reference control server
    today and the real control plane later, unchanged."""
    name = "remote"

    def __init__(self, url, name=None, timeout=30):
        self.url = url.rstrip("/")
        self.timeout = timeout
        if name:
            self.name = name
        self.online = self._ping()

    def _ping(self):
        try:
            urllib.request.urlopen(self.url + "/health", timeout=3).read()
            return True
        except Exception:
            return False

    def _post(self, path, payload):
        data = json.dumps(payload).encode()
        req = urllib.request.Request(self.url + path, data=data,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            return json.loads(r.read())

    def _get(self, path):
        with urllib.request.urlopen(self.url + path, timeout=self.timeout) as r:
            return json.loads(r.read())

    def run(self, circuit, shots=1024, poll=0.3, **options):
        if not self.online:
            raise ConnectionError(
                f"{self.name} is not reachable at {self.url}. The H-cat QPU is not yet "
                "online. Use the 'local_simulator' backend, or start the reference control "
                "server (python -m dyber.server) and point a backend at it.")
        req = protocol.make_job_request(circuit, shots, options)
        resp = self._post("/jobs", req)
        job_id = resp["job_id"]
        while resp.get("status") in ("queued", "running"):
            time.sleep(poll)
            resp = self._get(f"/jobs/{job_id}")
        if resp.get("status") != "completed":
            return Job(job_id, self.name, result=None, status=resp.get("status", "failed"))
        payload = self._get(f"/jobs/{job_id}/result")["result"]
        res = Result(payload["counts"], payload["shots"], self.name,
                     metadata={"resources": payload.get("resources"),
                               "noise": payload.get("noise"),
                               "native": payload.get("native")})
        return Job(job_id, self.name, result=res, status="completed")


class HCatQPUBackend(RemoteBackend):
    """The real H-cat machine, reached through the control plane. Offline until the
    hardware exists; defaults to the production control-plane URL."""
    name = "hcat_qpu"
    def __init__(self, url="https://qpu.dyber.org", timeout=30):
        super().__init__(url, name="hcat_qpu", timeout=timeout)
