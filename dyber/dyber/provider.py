"""Dyber provider: the entry point. dy = Dyber(); dy.backend('local_simulator')."""
from __future__ import annotations
from .backend import LocalSimulatorBackend, RemoteBackend, HCatQPUBackend

_BUILTIN = {"local_simulator", "hcat_qpu"}


class Dyber:
    def __init__(self, token=None):
        self.token = token

    def backends(self):
        sim = LocalSimulatorBackend()
        try:
            qpu = HCatQPUBackend()
            qstatus = "online" if qpu.online else "offline (hardware not yet available)"
        except Exception:
            qstatus = "offline"
        return [{"name": "local_simulator", "status": "online"},
                {"name": "hcat_qpu", "status": qstatus}]

    def backend(self, name="local_simulator", **kw):
        if name == "local_simulator":
            return LocalSimulatorBackend()
        if name == "hcat_qpu":
            return HCatQPUBackend(url=kw.get("url", "https://qpu.dyber.org"))
        if name == "remote":
            return RemoteBackend(url=kw["url"], name=kw.get("label"))
        raise ValueError(f"unknown backend {name!r}; try 'local_simulator' or 'hcat_qpu'")
