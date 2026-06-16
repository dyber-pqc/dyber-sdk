"""Dyber SDK: the user-facing circuit model.

A small gate-model circuit you write once and run on any Dyber backend (local
simulator today, H-cat QPU later). Qubit 0 is the leftmost bit in result strings.
"""
from __future__ import annotations

_1Q = {"i", "x", "y", "z", "h", "s", "sdg", "t", "tdg"}
_1Q_PARAM = {"rx", "ry", "rz", "p"}
_2Q = {"cx", "cz", "swap"}


class Circuit:
    def __init__(self, num_qubits: int, name: str = "circuit"):
        if num_qubits < 1:
            raise ValueError("num_qubits must be >= 1")
        self.num_qubits = int(num_qubits)
        self.name = name
        self.ops = []          # list of dicts: {gate, qubits, params}
        self.measured = []     # ordered list of measured qubit indices

    # ---- single-qubit gates ----
    def _add1(self, g, q):
        self._check(q)
        self.ops.append({"gate": g, "qubits": [int(q)], "params": []})
        return self
    def i(self, q): return self._add1("i", q)
    def x(self, q): return self._add1("x", q)
    def y(self, q): return self._add1("y", q)
    def z(self, q): return self._add1("z", q)
    def h(self, q): return self._add1("h", q)
    def s(self, q): return self._add1("s", q)
    def sdg(self, q): return self._add1("sdg", q)
    def t(self, q): return self._add1("t", q)
    def tdg(self, q): return self._add1("tdg", q)

    def _add1p(self, g, theta, q):
        self._check(q)
        self.ops.append({"gate": g, "qubits": [int(q)], "params": [float(theta)]})
        return self
    def rx(self, theta, q): return self._add1p("rx", theta, q)
    def ry(self, theta, q): return self._add1p("ry", theta, q)
    def rz(self, theta, q): return self._add1p("rz", theta, q)
    def p(self, theta, q): return self._add1p("p", theta, q)

    # ---- two-qubit gates ----
    def _add2(self, g, a, b):
        self._check(a); self._check(b)
        if a == b:
            raise ValueError("two-qubit gate needs distinct qubits")
        self.ops.append({"gate": g, "qubits": [int(a), int(b)], "params": []})
        return self
    def cx(self, ctrl, tgt): return self._add2("cx", ctrl, tgt)
    def cz(self, a, b): return self._add2("cz", a, b)
    def swap(self, a, b): return self._add2("swap", a, b)

    # ---- measurement ----
    def measure(self, q):
        self._check(q)
        if q not in self.measured:
            self.measured.append(int(q))
        self.ops.append({"gate": "measure", "qubits": [int(q)], "params": []})
        return self
    def measure_all(self):
        for q in range(self.num_qubits):
            self.measure(q)
        return self

    def _check(self, q):
        if not (0 <= q < self.num_qubits):
            raise ValueError(f"qubit {q} out of range 0..{self.num_qubits-1}")

    # ---- serialization (wire protocol) ----
    def to_dict(self):
        return {"num_qubits": self.num_qubits, "name": self.name,
                "ops": self.ops, "measured": self.measured}

    @classmethod
    def from_dict(cls, d):
        c = cls(d["num_qubits"], d.get("name", "circuit"))
        c.ops = list(d.get("ops", []))
        c.measured = list(d.get("measured", []))
        return c

    def depth_2q(self):
        return sum(1 for o in self.ops if o["gate"] in _2Q)

    def __repr__(self):
        return (f"Circuit(name={self.name!r}, qubits={self.num_qubits}, "
                f"ops={len(self.ops)}, measured={self.measured})")
