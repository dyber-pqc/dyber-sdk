"""Dyber SDK: lowering to native H-cat operations and the resource report.

transpile() maps a gate-model circuit onto native H-cat operations (cat preparation,
hybrid fusion, parity readout). On real hardware this lowering is performed by the
proprietary OpenForge back-end; here it is an illustrative mapping plus the resource
estimate, which also supplies the simulator's physics-informed noise rate.
"""
from __future__ import annotations
import math

# ---- v2 calibration constants ----
# Hardcoded so the SDK stays dependency-light.
#
# Circuit-level distance calibration:
#   Lambda(gamma) = (p_th_circ / gamma)^1.61
#   LER(d) = A_CIRC * Lambda^(-(d+1)/2)
P_TH_CIRC = 0.0079            # corrected circuit-level loss threshold per cycle
                              # (default; folds in the validated ~2.9x silent-Pauli
                              # digital-twin correction)
P_TH_CIRC_UNCORRECTED = 0.00898  # default-knob circuit-level threshold
                                 # (bootstrap 95 percent CI 0.852-0.916 percent)
LAMBDA_EXP = 1.61             # margin-ladder fit exponent
A_CIRC = 0.30                 # global prefactor, fit so the model reproduces the
                              # authoritative circuit-level points:
                              # d(1e-9) = 29 / 41 / 61 at gamma = 0.4 / 0.5 / 0.6
                              # percent with the uncorrected threshold
QLDPC_GAIN = 10.0
ALPHA0 = 1.0

# Cat production: heralded generation and breeding success, plus the multiplexing
# herald-collision tax at a 2 spatial x 8 wavelength architecture (231.5 -> 239.5):
P_GEN = 0.30
P_BREED = 0.24
MUX_ATTEMPT_FACTOR = 239.0 / 231.0

# Loss-split correction factors: exact channel measured on the bred-cat density
# matrix vs the Poisson closed form, ratio (measured / Poisson) for erase and pauli:
_SPLIT_GAMMA_GRID = (0.005, 0.010, 0.020, 0.030)
_SPLIT_F_ERASE = (0.9583507007766099, 0.9205203546179248,
                  0.854608265667542, 0.7994035470416974)
_SPLIT_F_PAULI = (3.0846032998386854, 2.919170374042666,
                  2.629331412714363, 2.384856621831815)


def _split_correction(gamma):
    """Digital-twin correction factors (f_erase, f_pauli), linearly interpolated
    on the measured grid gamma in [0.5, 3] percent and CLIPPED outside it
    (constant extrapolation at the nearest measured point), exactly as the v2
    resource model does. Below 0.5 percent the measured pauli ratio rises
    monotonically (2.38 -> 3.08), so holding 3.08 flat is conservative."""
    g = min(max(gamma, _SPLIT_GAMMA_GRID[0]), _SPLIT_GAMMA_GRID[-1])
    for i in range(len(_SPLIT_GAMMA_GRID) - 1):
        g0, g1 = _SPLIT_GAMMA_GRID[i], _SPLIT_GAMMA_GRID[i + 1]
        if g <= g1:
            t = (g - g0) / (g1 - g0)
            f_e = _SPLIT_F_ERASE[i] + t * (_SPLIT_F_ERASE[i + 1] - _SPLIT_F_ERASE[i])
            f_p = _SPLIT_F_PAULI[i] + t * (_SPLIT_F_PAULI[i + 1] - _SPLIT_F_PAULI[i])
            return f_e, f_p
    return _SPLIT_F_ERASE[-1], _SPLIT_F_PAULI[-1]


def _loss_split(alpha, gamma):
    """Per-cycle loss -> (heralded erasure, unheralded Pauli), v2 calibrated:
    Poisson closed form times the digital-twin correction factors."""
    lam = alpha * alpha * gamma
    p_e = max((1 - math.exp(-2 * lam)) / 2, 0.0)            # heralded erasure
    p_z = max((1 + math.exp(-2 * lam)) / 2 - math.exp(-lam), 0.0)  # unheralded Pauli
    f_e, f_p = _split_correction(gamma)
    return p_e * f_e, p_z * f_p


def _rounds(alpha):
    return max(0, math.ceil(2 * math.log2(alpha / ALPHA0)))


def _distance(gamma, target_err, corrected_threshold=True):
    """v2 circuit-level distance: smallest odd d with
    A_CIRC * Lambda^(-(d+1)/2) <= target, Lambda = (p_th_circ/gamma)^1.61.
    Returns None at or above threshold (Lambda <= 1: increasing d makes the
    logical error worse, as measured at gamma = 1 percent)."""
    p_th = P_TH_CIRC if corrected_threshold else P_TH_CIRC_UNCORRECTED
    lam = (p_th / gamma) ** LAMBDA_EXP
    if lam <= 1.0:
        return None
    m = math.ceil(math.log(A_CIRC / target_err) / math.log(lam))   # = (d+1)/2
    return max(3, 2 * m - 1)


def transpile(circuit):
    """Return a native H-cat program summary for the circuit."""
    n = circuit.num_qubits
    native = []
    for q in range(n):
        native.append({"op": "prepare_cat", "qubit": q})
    fusions = 0
    for op in circuit.ops:
        g = op["gate"]
        if g == "measure":
            native.append({"op": "measure_parity", "qubit": op["qubits"][0]})
        elif g in ("cx", "cz", "swap"):
            native.append({"op": "hybrid_fusion", "qubits": op["qubits"]})
            fusions += 1
        else:
            native.append({"op": "single_mode_op", "gate": g, "qubits": op["qubits"]})
    summary = {"cat_preparations": n, "hybrid_fusions": fusions,
               "parity_measurements": len(circuit.measured) or n,
               "native_op_count": len(native)}
    return {"native": native, "summary": summary}


def resource_report(circuit, loss_per_cycle=0.005, target_logical_err=1e-9,
                    alpha=2.0, p_herald=None, spatial=16, wavelength=32,
                    code="surface", fault_tolerant=True, corrected_threshold=True,
                    p_gen=P_GEN, p_breed=P_BREED):
    """Device-level resource estimate for running this circuit, plus the effective
    error rate the simulator uses for physics-informed noise.

    v2 calibrated. The default operating
    point is the 0.5 percent per-cycle loss spec (d=53, 5,617 cats per logical at
    1e-9 with the corrected 0.79 percent circuit-level threshold; pass
    corrected_threshold=False for the uncorrected 0.898 percent calibration,
    d=41 / 3,361). At 1 percent loss the model honestly reports the
    above-threshold regime: no code distance reaches a fault-tolerant target,
    and the NISQ / error-detected estimate is returned instead.

    p_herald, if given, overrides both p_gen and p_breed (legacy single-knob
    behavior). The mux herald-collision tax (239/231) is always applied.
    """
    gamma = loss_per_cycle
    p_e, p_z = _loss_split(alpha, gamma)
    if p_herald is not None:
        p_gen = p_breed = p_herald
    att = (2.0 / p_breed) ** _rounds(alpha) / p_gen * MUX_ATTEMPT_FACTOR

    rep = {"loss_per_cycle": gamma, "alpha": alpha, "p_erase": p_e, "p_pauli": p_z,
           "attempts_per_cat": att, "breeding_rounds": _rounds(alpha),
           "outer_code": code if fault_tolerant else "none"}

    # ops touching each qubit (for NISQ noise accumulation)
    nq = circuit.num_qubits
    touch = [0] * nq
    for op in circuit.ops:
        if op["gate"] == "measure":
            continue
        for q in op["qubits"]:
            touch[q] += 1
    avg_ops = sum(touch) / max(nq, 1)

    # NISQ / physical-regime error accumulation (also the honest fallback when
    # the operating point is above the circuit-level threshold)
    p_nisq = min(1.0 - (1.0 - p_z) ** max(avg_ops, 1), 0.5)

    if not fault_tolerant or target_logical_err >= 0.01:
        # NISQ / physical regime: unheralded Pauli accumulates over the circuit
        rep.update({"regime": "nisq", "distance": 1, "cats_per_logical": 1,
                    "hw_modes_per_logical": spatial,
                    "logical_error_estimate": p_nisq})
    else:
        d = _distance(gamma, target_logical_err, corrected_threshold)
        if d is None:
            # Above the circuit-level threshold: no code distance reaches the
            # target (increasing d makes the logical error worse). Report the
            # NISQ / error-detected estimate so the simulator still has an
            # honest physics-informed noise rate.
            p_th = P_TH_CIRC if corrected_threshold else P_TH_CIRC_UNCORRECTED
            rep.update({"regime": "above-threshold", "distance": None,
                        "cats_per_logical": None, "hw_modes_per_logical": None,
                        "logical_error_estimate": p_nisq,
                        "note": ("per-cycle loss exceeds the circuit-level "
                                 "threshold ({:.3g} percent); no fault-tolerant "
                                 "distance exists, NISQ / error-detected regime "
                                 "reported instead").format(p_th * 100)})
        else:
            cpl = 2 * d * d - 1
            hw = spatial * cpl
            if code == "qldpc":
                hw = max(1, round(hw / QLDPC_GAIN))
            # below threshold: logical error is approximately the target
            rep.update({"regime": "fault-tolerant", "distance": d,
                        "cats_per_logical": cpl, "hw_modes_per_logical": hw,
                        "logical_error_estimate": float(target_logical_err)})
    rep["throughput_per_logical"] = att * (rep.get("cats_per_logical") or 1)
    return rep
