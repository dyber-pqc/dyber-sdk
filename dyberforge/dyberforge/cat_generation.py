"""
H-cat cat-state generation from squeezed vacuum by photon subtraction.

Vendored into dyberforge so the package is self-contained (no path injection
into the research repo). Pure published physics, all in a truncated Fock space
with QuTiP:

  squeezed vacuum  ->  photon subtraction (herald)  ->  approximate Schroedinger cat
       S(r)|0>              a^k |psi>  (ideal)              compare to ideal |cat(alpha)>
                       or  beamsplitter tap + PNR (realistic)

Key quantities returned for each generated state:
  - fidelity to the best-matched ideal cat (amplitude alpha optimized)
  - purity  Tr(rho^2)
  - mean photon number <n>
  - parity  <(-1)^n>     (the H-cat readout signature / loss syndrome)

Squeezing convention
--------------------
Squeezing in dB of the squeezed quadrature variance relative to vacuum:
    S_dB = -10 log10(V),   V = e^{-2r}   =>   r = S_dB * ln(10) / 20
So 3.5 dB -> r=0.403, 6 dB -> r=0.691, 8 dB -> r=0.921, 10 dB -> r=1.151.

References
----------
Lee, Park & Jeong, PRX Quantum 5, 030322 (2024)  (H-cat architecture)
Ourjoumtsev et al., Science 312, 83 (2006)        (photon subtraction -> kitten)
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
import qutip as qt


# ---------------------------------------------------------------------------
# cached primitives
# ---------------------------------------------------------------------------
# qt.squeeze / qt.coherent build a matrix exponential / displacement each call.
# In the (alpha, s) fidelity scans these get hit ~10^5 times for a handful of
# distinct values, so cache on quantized keys (1e-3 resolution is plenty).
@lru_cache(maxsize=None)
def _squeeze_op(N: int, r_milli: int) -> qt.Qobj:
    return qt.squeeze(N, r_milli / 1000.0)


@lru_cache(maxsize=None)
def _coherent(N: int, a_milli: int) -> qt.Qobj:
    return qt.coherent(N, a_milli / 1000.0)


def squeeze_op(N: int, r: float) -> qt.Qobj:
    return _squeeze_op(N, int(round(r * 1000)))


def coherent_state(N: int, alpha: float) -> qt.Qobj:
    return _coherent(N, int(round(alpha * 1000)))


@lru_cache(maxsize=None)
def _destroy(N: int) -> qt.Qobj:
    return qt.destroy(N)


@lru_cache(maxsize=None)
def _num(N: int) -> qt.Qobj:
    return qt.num(N)


# ---------------------------------------------------------------------------
# conversions
# ---------------------------------------------------------------------------
def db_to_r(s_db: float) -> float:
    """Squeezing in dB -> squeezing parameter r (real)."""
    return s_db * np.log(10.0) / 20.0


def r_to_db(r: float) -> float:
    return 20.0 * r / np.log(10.0)


# ---------------------------------------------------------------------------
# ideal reference states
# ---------------------------------------------------------------------------
@lru_cache(maxsize=None)
def _ideal_cat(N: int, a_milli: int, parity: str) -> qt.Qobj:
    alpha = a_milli / 1000.0
    plus = coherent_state(N, alpha)
    minus = coherent_state(N, -alpha)
    if parity == "even":
        psi = plus + minus
    elif parity == "odd":
        psi = plus - minus
    else:
        raise ValueError("parity must be 'even' or 'odd'")
    return psi.unit()


def ideal_cat(N: int, alpha: float, parity: str = "odd") -> qt.Qobj:
    """Normalized even/odd Schroedinger cat |alpha> +/- |-alpha>."""
    return _ideal_cat(N, int(round(alpha * 1000)), parity)


def squeezed_vacuum(N: int, s_db: float) -> qt.Qobj:
    """Single-mode squeezed vacuum S(r)|0> for a given squeezing in dB."""
    r = db_to_r(s_db)
    return squeeze_op(N, r) * qt.basis(N, 0)


def ideal_squeezed_cat(N: int, alpha: float, s: float, parity: str = "odd") -> qt.Qobj:
    """
    Squeezed cat  S(s)(|alpha> +/- |-alpha>).  This is the natural output of
    photon subtraction from squeezed vacuum (Ourjoumtsev 2006), so it is the
    correct high-fidelity reference manifold for a heralded kitten. s is a real
    squeezing parameter (can be negative).
    """
    cat = ideal_cat(N, alpha, parity)
    return (squeeze_op(N, s) * cat).unit()


# ---------------------------------------------------------------------------
# photon subtraction
# ---------------------------------------------------------------------------
def subtract_ideal(state: qt.Qobj, k: int = 1) -> qt.Qobj:
    """
    Ideal k-photon subtraction: apply a^k and renormalize.
    Subtracting an odd number of photons from squeezed vacuum yields an
    approximate odd cat; an even number yields an approximate even cat.
    """
    N = state.shape[0]
    a = _destroy(N)
    out = a ** k * state
    return out.unit()


def subtract_beamsplitter(state: qt.Qobj, k: int = 1, tap_db: float = 13.0,
                          eta_det: float = 1.0) -> qt.Qobj:
    """
    Realistic heralded subtraction: send the signal through a weakly-reflecting
    beamsplitter (tap), detect exactly k photons in the tap arm with a PNR
    detector of efficiency eta_det, and keep the conditional signal state.

    tap_db : tap arm reflectivity expressed as -10 log10(R)  (e.g. 13 dB -> R~0.05).
    Returns the (mixed) conditional density matrix of the signal mode.
    """
    N = state.shape[0]
    R = 10 ** (-tap_db / 10.0)          # tap reflectivity (small)
    theta = np.arcsin(np.sqrt(R))       # beamsplitter mixing angle
    Ntap = max(k + 4, 8)

    a = qt.tensor(qt.destroy(N), qt.qeye(Ntap))
    b = qt.tensor(qt.qeye(N), qt.destroy(Ntap))
    BS = (theta * (a.dag() * b - a * b.dag())).expm()

    sig = state if state.isket else state
    full = qt.tensor(sig, qt.basis(Ntap, 0))
    if full.isket:
        full = full * full.dag()
    rho = BS * full * BS.dag()

    # PNR projector onto exactly k photons in the tap arm (with detector loss)
    if eta_det >= 1.0:
        proj = qt.tensor(qt.qeye(N), qt.basis(Ntap, k) * qt.basis(Ntap, k).dag())
        cond = (proj * rho * proj).ptrace(0)
    else:
        # detector efficiency: photons arriving m >= k, click registers k
        cond = 0
        for m in range(k, Ntap):
            pm = qt.basis(Ntap, m) * qt.basis(Ntap, m).dag()
            weight = _binom(m, k) * eta_det ** k * (1 - eta_det) ** (m - k)
            blk = qt.tensor(qt.qeye(N), pm) * rho * qt.tensor(qt.qeye(N), pm)
            cond = cond + weight * blk.ptrace(0)
    return cond.unit()


def _binom(n: int, k: int) -> float:
    from math import comb
    return float(comb(n, k))


# ---------------------------------------------------------------------------
# loss channel (pure-loss / vacuum) on a single mode
# ---------------------------------------------------------------------------
def apply_loss(rho: qt.Qobj, eta: float, kmax: int | None = None) -> qt.Qobj:
    """
    Pure-loss bosonic channel with transmissivity eta (eta=1 -> lossless).
    Kraus operators E_l = sqrt((1-eta)^l / l!) * eta^{n/2} a^l. This is the
    standard trace-preserving (sum_l E_l.dag E_l = I) pure-loss / amplitude-damping
    form and is exactly the t-integral of the Lindblad dissipator kappa D[a] with
    eta = exp(-kappa t); the operator order eta^{n/2} a^l (number-weight applied
    after the lowering) is what makes the coefficient (1-eta)^l correct.
    """
    if rho.isket:
        rho = rho * rho.dag()
    N = rho.shape[0]
    if eta >= 1.0:
        return rho
    a = _destroy(N)
    n = _num(N)
    eta_half_n = (0.5 * np.log(eta) * n).expm()      # eta^{n/2}
    if kmax is None:
        kmax = N - 1
    from math import factorial
    out = 0
    one_m_eta = 1.0 - eta
    for l in range(kmax + 1):
        coeff = np.sqrt(one_m_eta ** l / factorial(l))
        E = coeff * eta_half_n * (a ** l)
        out = out + E * rho * E.dag()
    # trace is preserved exactly by the Kraus set; renormalize only to absorb the
    # tiny Fock-truncation defect from cutting the l-sum / a^l at the boundary.
    return out.unit()


# ---------------------------------------------------------------------------
# observables
# ---------------------------------------------------------------------------
def parity(state: qt.Qobj) -> float:
    """<(-1)^n>  (Wigner value at the origin, up to a factor)."""
    N = state.shape[0]
    P = (1j * np.pi * qt.num(N)).expm()
    return float(np.real(qt.expect(P, state)))


def mean_n(state: qt.Qobj) -> float:
    N = state.shape[0]
    return float(np.real(qt.expect(_num(N), state)))


def purity(state: qt.Qobj) -> float:
    rho = state * state.dag() if state.isket else state
    return float(np.real((rho * rho).tr()))


def best_cat_fidelity(state: qt.Qobj, parity_hint: str = "odd",
                      alpha_grid: np.ndarray | None = None) -> tuple[float, float]:
    """
    Fidelity to the best-matched bare ideal cat, optimizing over amplitude.
    Returns (max_fidelity, best_alpha).  For a pure target |c>, <c|rho|c> is the
    (squared) state fidelity.
    """
    N = state.shape[0]
    if alpha_grid is None:
        alpha_grid = np.linspace(0.3, 2.8, 60)
    rho = state if state.isoper else state * state.dag()
    best_f, best_a = 0.0, 0.0
    for a in alpha_grid:
        tgt = ideal_cat(N, a, parity_hint)
        f = float(np.real(qt.expect(rho, tgt)))
        if f > best_f:
            best_f, best_a = f, a
    return best_f, best_a


def best_squeezed_cat_fidelity(state: qt.Qobj, parity_hint: str = "odd",
                               alpha_min: float = 0.3,
                               alpha_max: float = 2.8,
                               n_alpha: int = 40,
                               s_grid: np.ndarray | None = None
                               ) -> tuple[float, float, float]:
    """
    Fidelity to the best-matched squeezed cat, optimizing over (alpha, s) with
    alpha constrained to [alpha_min, alpha_max]. This is the physically correct
    reference for photon-subtracted squeezed vacuum.

    Set alpha_min ~ 1.0 to demand a usable cat: a cat with |alpha| < ~1 has
    strongly overlapping lobes (|<alpha|-alpha>|^2 = exp(-4 alpha^2)) and is not
    a good logical qubit, so an unconstrained fit (alpha -> 0) over-reports
    quality. Returns (max_fidelity, best_alpha, best_s).
    """
    N = state.shape[0]
    alpha_grid = np.linspace(alpha_min, alpha_max, n_alpha)
    if s_grid is None:
        s_grid = np.linspace(-1.4, 1.4, 43)
    rho = state if state.isoper else state * state.dag()
    best = (0.0, alpha_min, 0.0)
    for a in alpha_grid:
        for s in s_grid:
            tgt = ideal_squeezed_cat(N, a, s, parity_hint)
            f = float(np.real(qt.expect(rho, tgt)))
            if f > best[0]:
                best = (f, a, s)
    return best


# ---------------------------------------------------------------------------
# one-shot generator + characterization
# ---------------------------------------------------------------------------
def generate_cat(s_db: float, k: int = 1, N: int = 40, method: str = "ideal",
                 eta_loss: float = 1.0, **kw) -> dict:
    """
    Generate an approximate cat at a given squeezing level and characterize it.

    method: 'ideal'        -> apply a^k
            'beamsplitter' -> tap + PNR heralding (pass tap_db, eta_det)
    eta_loss: optional downstream transmissivity applied AFTER generation.
    """
    sv = squeezed_vacuum(N, s_db)
    if method == "ideal":
        state = subtract_ideal(sv, k)
    elif method == "beamsplitter":
        state = subtract_beamsplitter(sv, k, **kw)
    else:
        raise ValueError("method must be 'ideal' or 'beamsplitter'")

    if eta_loss < 1.0:
        state = apply_loss(state, eta_loss)

    parity_hint = "odd" if (k % 2 == 1) else "even"
    fid_bare, alpha_bare = best_cat_fidelity(state, parity_hint)
    fid_uncon, a_uncon, s_uncon = best_squeezed_cat_fidelity(
        state, parity_hint, alpha_min=0.3)
    fid_use, a_use, s_use = best_squeezed_cat_fidelity(
        state, parity_hint, alpha_min=1.0)   # demand a usable (well-separated) cat
    return {
        "s_db": s_db,
        "k": k,
        "method": method,
        "eta_loss": eta_loss,
        # primary engineering metric: fidelity to a usable squeezed cat (|a|>=1)
        "fidelity": fid_use,
        "alpha": a_use,
        "out_squeeze": s_use,
        # intrinsic (unconstrained) squeezed-cat fidelity
        "fidelity_uncon": fid_uncon,
        "alpha_uncon": a_uncon,
        # bare-cat fidelity (no output squeezing allowed)
        "fidelity_bare": fid_bare,
        "alpha_bare": alpha_bare,
        "purity": purity(state),
        "mean_n": mean_n(state),
        "parity": parity(state),
        "state": state,
    }
