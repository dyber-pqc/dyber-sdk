"""Dyber SDK: local statevector simulator with optional physics-informed noise.

Exact for small circuits. The noise model is a planning-grade estimate: it takes the
effective logical error per qubit from the validated H-cat resource model and applies it
as output bit flips, and reports the heralded-erasure fraction. It is not a full physical
H-cat simulation (that lives in the research repo); it is enough to interact with circuits
and see realistic, loss-dependent results.
"""
from __future__ import annotations
import numpy as np

I = np.array([[1, 0], [0, 1]], complex)
X = np.array([[0, 1], [1, 0]], complex)
Y = np.array([[0, -1j], [1j, 0]], complex)
Z = np.array([[1, 0], [0, -1]], complex)
H = np.array([[1, 1], [1, -1]], complex) / np.sqrt(2)
S = np.array([[1, 0], [0, 1j]], complex)
SDG = np.array([[1, 0], [0, -1j]], complex)
T = np.array([[1, 0], [0, np.exp(1j * np.pi / 4)]], complex)
TDG = np.array([[1, 0], [0, np.exp(-1j * np.pi / 4)]], complex)
P0 = np.array([[1, 0], [0, 0]], complex)
P1 = np.array([[0, 0], [0, 1]], complex)
_1Q = {"i": I, "x": X, "y": Y, "z": Z, "h": H, "s": S, "sdg": SDG, "t": T, "tdg": TDG}


def _rot(g, th):
    c, s = np.cos(th / 2), np.sin(th / 2)
    if g == "rx": return np.array([[c, -1j * s], [-1j * s, c]], complex)
    if g == "ry": return np.array([[c, -s], [s, c]], complex)
    if g == "rz": return np.array([[np.exp(-1j * th / 2), 0], [0, np.exp(1j * th / 2)]], complex)
    if g == "p":  return np.array([[1, 0], [0, np.exp(1j * th)]], complex)
    raise ValueError(g)


def _op_on(n, factors):
    """Full 2^n operator: factors maps qubit index -> 2x2, default identity.
    Qubit 0 is the most significant tensor factor."""
    mats = [factors.get(q, I) for q in range(n)]
    out = mats[0]
    for m in mats[1:]:
        out = np.kron(out, m)
    return out


def _gate_matrix(n, op):
    g, qs = op["gate"], op["qubits"]
    if g in _1Q:
        return _op_on(n, {qs[0]: _1Q[g]})
    if g in ("rx", "ry", "rz", "p"):
        return _op_on(n, {qs[0]: _rot(g, op["params"][0])})
    if g == "cx":
        c, t = qs
        return _op_on(n, {c: P0}) + _op_on(n, {c: P1, t: X})
    if g == "cz":
        c, t = qs
        return _op_on(n, {c: P0}) + _op_on(n, {c: P1, t: Z})
    if g == "swap":
        a, b = qs
        lo_hi = np.array([[0, 1], [0, 0]], complex)   # |0><1|
        hi_lo = np.array([[0, 0], [1, 0]], complex)   # |1><0|
        return (_op_on(n, {a: P0, b: P0}) + _op_on(n, {a: P1, b: P1})
                + _op_on(n, {a: lo_hi, b: hi_lo}) + _op_on(n, {a: hi_lo, b: lo_hi}))
    raise ValueError(f"unknown gate {g}")


def statevector(circuit):
    n = circuit.num_qubits
    if n > 14:
        raise ValueError("local simulator supports up to 14 qubits")
    psi = np.zeros(1 << n, complex); psi[0] = 1.0
    for op in circuit.ops:
        if op["gate"] == "measure":
            continue
        psi = _gate_matrix(n, op) @ psi
    return psi


def _bits(idx, n):
    return format(idx, "0" + str(n) + "b")


def run(circuit, shots=1024, seed=None, loss_per_cycle=None, resources=None):
    """Return a dict: counts, probabilities, and optional noise summary."""
    rng = np.random.default_rng(seed)
    n = circuit.num_qubits
    psi = statevector(circuit)
    probs = np.abs(psi) ** 2
    probs = probs / probs.sum()
    meas = circuit.measured if circuit.measured else list(range(n))

    # sample full-register outcomes, then project onto measured qubits
    draws = rng.choice(len(probs), size=shots, p=probs)
    out_bits = []
    for idx in draws:
        full = _bits(int(idx), n)
        out_bits.append("".join(full[q] for q in meas))

    noise = None
    if loss_per_cycle is not None and resources is not None:
        # effective logical error per logical qubit for this operating point
        p_log = resources.get("logical_error_estimate")
        p_erase = resources.get("p_erase", 0.0)
        if p_log:
            flipped = []
            for bs in out_bits:
                b = list(bs)
                for i in range(len(b)):
                    if rng.random() < p_log:
                        b[i] = "1" if b[i] == "0" else "0"
                flipped.append("".join(b))
            out_bits = flipped
        # heralded-erasure shots (flagged, not discarded here)
        erased = int(sum(1 for _ in range(shots) if rng.random() < p_erase))
        noise = {"loss_per_cycle": loss_per_cycle,
                 "logical_error_per_qubit": p_log,
                 "heralded_erasure_fraction": round(erased / shots, 4)}

    counts = {}
    for bs in out_bits:
        counts[bs] = counts.get(bs, 0) + 1
    return {"counts": counts, "probabilities": {_bits(i, n): float(probs[i])
            for i in range(len(probs)) if probs[i] > 1e-12},
            "measured": meas, "noise": noise}
