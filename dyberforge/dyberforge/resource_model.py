"""
H-cat integrated end-to-end resource model (v2 calibrated, v1 preserved).

Vendored into dyberforge so the package is self-contained. This module ships the
public physics-to-logical estimate: the loss split, the outer-code distance, the
cats-per-logical count, and the production-throughput estimate. The internal
roadmap tables, the architecture loss-chain ledger, the plotting, and the file
output of the research script are deliberately not included here.

Chains the validated sub-results into one physical-to-logical estimate:

  squeezing -> kitten -> breeding (multiplexing) -> usable cat
            -> photon loss -> heralded erasure + quadratic Pauli residue
            -> outer surface code (distance d) -> logical qubit

Two model versions
------------------
model="v1"  pure exact-Kraus loss split on the ideal cat, phenomenological
            sub-threshold scaling with p_th = 0.68 percent.
model="v2"  (default) recalibrated loss split (digital-twin correction factors)
            and circuit-level code distance, threshold p_th_circ = 0.79 percent
            (corrected; 0.898 percent uncorrected option),
            Lambda(gamma) = (p_th_circ/gamma)^1.61, LER(d) = A_CIRC*Lambda^(-(d+1)/2).
"""
from __future__ import annotations

from math import factorial, ceil, log
import numpy as np

from . import cat_generation as cg

MODEL_DEFAULT = "v2"

# ---- validated constants ----
P_GEN = 0.30           # heralded subtraction success
P_BREED = 0.24         # breeding herald success (realistic)
P_TH = 0.0068          # v1 phenomenological surface threshold
ERASURE_TH = 0.5       # surface-code erasure threshold (literature/standard)
C_SUB = 0.1            # v1 sub-threshold prefactor (standard QEC scaling)
ALPHA0 = 1.0           # kitten amplitude
ALPHA_TARGET = 2.0     # usable computational cat
ALPHA_MIN = 1.0        # parity-stabilized amplitude floor

# ---- v2 calibration constants ----
# Circuit-level calibration:
P_TH_CIRC = 0.0079             # corrected threshold (3x p_pauli folded in); default
P_TH_CIRC_UNCORRECTED = 0.00898  # uncorrected circuit-level threshold
LAMBDA_EXP = 1.61              # Lambda(gamma) = (p_th/gamma)^1.61 (margin ladder fit)
A_CIRC = 0.30                  # LER(d) = A_CIRC * Lambda^(-(d+1)/2)

# Mux/feedforward herald-collision tax (16-candidate architecture):
MUX_ATTEMPT_FACTOR = 239.0 / 231.0

# v2 operating points
GAMMA_SPEC = 0.005           # per-cycle loss spec
GAMMA_STRETCH = 0.004        # stretch case

# ---- digital-twin loss-split correction factors ----
# exact channel measured on the bred-cat density matrix vs the Poisson closed form
_SPLIT_GAMMA_GRID = np.array([0.005, 0.010, 0.020, 0.030])
_SPLIT_F_ERASE = np.array([0.9583507007766099, 0.9205203546179248,
                           0.854608265667542, 0.7994035470416974])
_SPLIT_F_PAULI = np.array([3.0846032998386854, 2.919170374042666,
                           2.629331412714363, 2.384856621831815])


def split_correction(gamma):
    """
    Digital-twin correction factors (f_erase, f_pauli) for the Poisson loss
    split, linearly interpolated on the measured grid gamma in [0.5, 3] percent.
    Outside the grid the interpolation is CLIPPED (constant extrapolation at the
    nearest measured point).
    """
    g = float(np.clip(gamma, _SPLIT_GAMMA_GRID[0], _SPLIT_GAMMA_GRID[-1]))
    f_e = float(np.interp(g, _SPLIT_GAMMA_GRID, _SPLIT_F_ERASE))
    f_p = float(np.interp(g, _SPLIT_GAMMA_GRID, _SPLIT_F_PAULI))
    return f_e, f_p


# ---------------------------------------------------------------------------
# Stage A -- cat production throughput
# ---------------------------------------------------------------------------
def breeding_rounds(alpha0=ALPHA0, alpha_target=ALPHA_TARGET):
    """alpha *= sqrt(2) per round -> rounds to reach target."""
    return max(0, ceil(2 * np.log2(alpha_target / alpha0)))


def attempts_per_cat(p_gen=P_GEN, p_breed=P_BREED, alpha0=ALPHA0, alpha_target=ALPHA_TARGET):
    """Expected raw subtraction attempts to deliver one usable cat (ideal
    routing; estimate() applies the MUX_ATTEMPT_FACTOR collision tax on top)."""
    R = breeding_rounds(alpha0, alpha_target)
    kittens = (2.0 / p_breed) ** R          # binary breeding tree w/ herald losses
    return kittens / p_gen, R


# ---------------------------------------------------------------------------
# Stage B -- loss -> erasure + Pauli, and outer-code distance
# ---------------------------------------------------------------------------
def _loss_distribution(alpha, gamma, N=50):
    cat = cg.ideal_cat(N, alpha, "even")
    rho = cat * cat.dag()
    eta = 1.0 - gamma
    a = cg._destroy(N)
    eta_half_n = (0.5 * np.log(eta) * cg._num(N)).expm()
    P = []
    for l in range(N):
        E = np.sqrt((1.0 - eta) ** l / factorial(l)) * eta_half_n * (a ** l)
        P.append(float(np.real((E * rho * E.dag()).tr())))
    return np.array(P)


def poisson_loss_split(gamma, alpha=ALPHA_TARGET):
    """Closed-form Poisson loss split at lambda = alpha^2 gamma:
    p_erase = (1 - exp(-2 lam))/2, p_pauli = (1 + exp(-2 lam))/2 - exp(-lam)."""
    lam = alpha * alpha * gamma
    p_e = 0.5 * (1.0 - np.exp(-2.0 * lam))
    p_z = 0.5 * (1.0 + np.exp(-2.0 * lam)) - np.exp(-lam)
    return float(p_e), float(p_z)


def loss_to_errors(gamma, alpha=ALPHA_TARGET, model=MODEL_DEFAULT):
    """
    Per-cycle physical loss -> (erasure rate, unheralded Pauli rate).

    v1: exact Kraus loss distribution on the IDEAL cat (odd losses -> heralded
        erasure, even >= 2 -> silent Pauli).
    v2: Poisson closed form x digital-twin correction factors (split_correction).
    """
    if model == "v1":
        P = _loss_distribution(alpha, gamma)
        p_e = P[1::2].sum()      # odd losses -> heralded erasure
        p_z = P[2::2].sum()      # even(>=2) losses -> unheralded Pauli
        return p_e, p_z
    p_e0, p_z0 = poisson_loss_split(gamma, alpha)
    f_e, f_p = split_correction(gamma)
    return p_e0 * f_e, p_z0 * f_p


def code_distance(p_z, target_logical_err, p_th=P_TH, c=C_SUB):
    """v1: smallest odd distance d with C (p_z/p_th)^((d+1)/2) <= target."""
    if p_z >= p_th:
        return None          # above threshold: no distance helps
    ratio = p_z / p_th
    m = log(target_logical_err / c) / log(ratio)     # = (d+1)/2
    d = int(2 * ceil(m) - 1)
    return max(d, 3)


def lambda_circ(gamma, corrected=True):
    """Circuit-level error-suppression factor per distance step,
    Lambda(gamma) = (p_th_circ/gamma)^1.61."""
    p_th = P_TH_CIRC if corrected else P_TH_CIRC_UNCORRECTED
    return (p_th / gamma) ** LAMBDA_EXP


def code_distance_v2(gamma, target_logical_err, corrected=True):
    """
    v2: smallest odd distance d with A_CIRC * Lambda^(-(d+1)/2) <= target,
    Lambda = (p_th_circ/gamma)^1.61. corrected=True (default) folds in the
    digital-twin 3x p_pauli correction via the 0.79 percent threshold. Returns
    None at or above threshold (Lambda <= 1: increasing d makes the logical
    error worse).
    """
    lam = lambda_circ(gamma, corrected)
    if lam <= 1.0:
        return None
    m = ceil(log(A_CIRC / target_logical_err) / log(lam))   # = (d+1)/2
    d = int(2 * m - 1)
    return max(d, 3)


def cats_per_logical(d):
    """Rotated surface code: d^2 data + (d^2 - 1) ancilla."""
    return 2 * d * d - 1


# ---------------------------------------------------------------------------
# Stage C -- hardware split
# ---------------------------------------------------------------------------
def hardware_modes_per_logical(attempts, cats_per_log, spatial, wavelength):
    """
    Total attempt-throughput is spread over spatial x wavelength x temporal
    multiplexing. hardware sources per cat = spatial; temporal bins absorb the
    rest: T = ceil(D / (spatial*wavelength)).
    hardware modes per logical = spatial * cats_per_logical.
    """
    T = max(1, ceil(attempts / (spatial * wavelength)))
    hw_modes = spatial * cats_per_log
    return hw_modes, T


# ---------------------------------------------------------------------------
# end-to-end
# ---------------------------------------------------------------------------
QLDPC_GAIN = 10.0      # quantum-LDPC overhead reduction vs surface code
                       # (Panteleev-Kalachev 2022 / Bravyi 2024)


def estimate(gamma, target_logical_err, p_gen=P_GEN, p_breed=P_BREED,
             alpha_target=ALPHA_TARGET, spatial=8, wavelength=32,
             use_outer_code=True, verbose=False, model=MODEL_DEFAULT,
             corrected_threshold=True):
    """
    End-to-end physical-to-logical estimate at one operating point.

    model="v2" (default) applies the calibrated digital-twin loss split, the
    circuit-level code distance (corrected_threshold selects 0.79 vs 0.898
    percent), and the mux herald-collision attempts tax. model="v1" reproduces
    the historical phenomenological model.
    """
    att_ideal, R = attempts_per_cat(p_gen, p_breed, ALPHA0, alpha_target)
    if model == "v1":
        att = att_ideal
        p_e, p_z = loss_to_errors(gamma, alpha_target, model="v1")
    else:
        att = att_ideal * MUX_ATTEMPT_FACTOR
        p_e, p_z = loss_to_errors(gamma, alpha_target, model="v2")

    # NISQ regime: H-cat loss detection only, no outer code (target ~>= 1e-2)
    if not use_outer_code:
        cpl = 1
        hw, T = hardware_modes_per_logical(att, cpl, spatial, wavelength)
        return {"gamma": gamma, "target_err": target_logical_err, "rounds": R,
                "attempts_per_cat": att, "p_erase": p_e, "p_pauli": p_z,
                "distance": 1, "cats_per_logical": cpl,
                "throughput_per_logical": att * cpl, "hw_modes_per_logical": hw,
                "time_bins": T, "erasure_ok": p_e < ERASURE_TH, "model": model}

    if model == "v1":
        d = code_distance(p_z, target_logical_err)
    else:
        d = code_distance_v2(gamma, target_logical_err, corrected_threshold)
    res = {"gamma": gamma, "target_err": target_logical_err,
           "rounds": R, "attempts_per_cat": att,
           "p_erase": p_e, "p_pauli": p_z, "distance": d, "model": model}
    if d is None:
        res.update({"cats_per_logical": None, "throughput_per_logical": None,
                    "hw_modes_per_logical": None, "time_bins": None,
                    "erasure_ok": p_e < ERASURE_TH})
        return res
    cpl = cats_per_logical(d)
    hw, T = hardware_modes_per_logical(att, cpl, spatial, wavelength)
    res.update({"cats_per_logical": cpl,
                "throughput_per_logical": att * cpl,
                "hw_modes_per_logical": hw, "time_bins": T,
                "erasure_ok": p_e < ERASURE_TH})
    if verbose:
        thr = (P_TH if model == "v1" else
               (P_TH_CIRC if corrected_threshold else P_TH_CIRC_UNCORRECTED))
        print(f"  [{model}] gamma={gamma*100:.2f}%/cycle, "
              f"target eL={target_logical_err:.0e}")
        print(f"    breeding rounds R={R}, attempts/cat={att:.0f}")
        print(f"    loss -> erasure p_e={p_e:.3e} (<{ERASURE_TH}: {res['erasure_ok']}),"
              f" Pauli p_z={p_z:.3e} (threshold ref {thr})")
        print(f"    code distance d={d}, cats/logical={cpl}")
        print(f"    throughput/logical={att*cpl:.3e} attempts; "
              f"hw modes/logical={hw} (spatial {spatial} x wl {wavelength}, "
              f"{T} time bins)")
    return res
