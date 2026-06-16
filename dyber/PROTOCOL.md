# Dyber QPU Job Protocol v1.0

The contract between the SDK and the control plane. Today the reference server executes
jobs on the simulator. When the FPGA control system exists, it implements these same
endpoints and the SDK does not change. JSON over HTTP.

## Endpoints

### GET /health
Returns control-plane status.
```json
{ "status": "ok", "engine": "local_simulator", "note": "..." }
```

### POST /jobs
Submit a job. Body:
```json
{
  "protocol": "1.0",
  "program": {
    "num_qubits": 2, "name": "bell",
    "ops": [
      {"gate": "h",  "qubits": [0], "params": []},
      {"gate": "cx", "qubits": [0,1], "params": []},
      {"gate": "measure", "qubits": [0], "params": []},
      {"gate": "measure", "qubits": [1], "params": []}
    ],
    "measured": [0,1]
  },
  "shots": 1024,
  "options": {
    "loss_per_cycle": 0.005, "target_logical_err": 1e-9,
    "alpha": 2.0, "code": "surface", "fault_tolerant": true
  }
}
```
Response:
```json
{ "job_id": "da33697ed6ba", "status": "queued|running|completed|failed" }
```

### GET /jobs/{id}
```json
{ "job_id": "...", "status": "completed" }
```

### GET /jobs/{id}/result
```json
{
  "job_id": "...", "status": "completed",
  "result": {
    "counts": {"00": 503, "11": 497},
    "shots": 1000,
    "resources": { "regime": "fault-tolerant", "distance": 53, "cats_per_logical": 5617,
                   "hw_modes_per_logical": 89872, "attempts_per_cat": 239.5,
                   "p_erase": 0.0188, "p_pauli": 6.05e-4 },
    "noise": { "loss_per_cycle": 0.005, "heralded_erasure_fraction": 0.019 }
  }
}
```
Resource numbers above are the measured SDK output at the 0.5 percent per-cycle loss
spec with the corrected 0.79 percent circuit-level threshold (June 2026 calibration).
If `loss_per_cycle` is at or above the threshold (for example the retired 1 percent
point), the report returns `"regime": "above-threshold"` with `"distance": null` and a
`note` field; the NISQ / error-detected estimate is supplied in
`logical_error_estimate` instead.

## Gate set (v1.0)
Single qubit: i, x, y, z, h, s, sdg, t, tdg, and parametric rx, ry, rz, p.
Two qubit: cx, cz, swap. Plus measure. Qubit 0 is the leftmost bit in result strings.

## Native lowering (hardware side)
The control plane lowers the gate program to native H-cat operations (cat preparation,
hybrid fusion, parity and homodyne readout) via the OpenForge back-end. The native program
is not part of the public protocol.

## Notes for the control-plane implementers
- Jobs may be executed synchronously (reference server) or queued. The SDK polls until the
  status leaves queued or running.
- Authentication, rate limiting, and multi-user queues are out of scope for v1.0 and added
  at the gateway.
