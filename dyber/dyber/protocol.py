"""Dyber QPU job protocol: the wire format shared by the SDK and the control plane.

A job is JSON. Today the control server executes it on the simulator; on hardware the
same JSON is consumed by the FPGA control system. Keeping one schema means the SDK does
not change when the backend becomes real silicon.

Job request (POST /jobs):
  {
    "program":  <circuit.to_dict()>,        # gate-model circuit
    "shots":    1024,
    "options":  { "loss_per_cycle": 0.005, "target_logical_err": 1e-9,
                  "alpha": 2.0, "code": "surface", "fault_tolerant": true }
  }

Job response (GET /jobs/{id} and /jobs/{id}/result):
  {
    "job_id": "...", "status": "queued|running|completed|failed",
    "result": { "counts": {...}, "shots": N,
                "resources": {...}, "noise": {...|null} }
  }
"""
from __future__ import annotations

PROTOCOL_VERSION = "1.0"


def make_job_request(circuit, shots, options=None):
    return {"protocol": PROTOCOL_VERSION,
            "program": circuit.to_dict(),
            "shots": int(shots),
            "options": dict(options or {})}


def make_result_payload(result):
    return {"counts": result.counts(), "shots": result.shots,
            "resources": result.metadata.get("resources"),
            "noise": result.metadata.get("noise"),
            "native": result.metadata.get("native")}
