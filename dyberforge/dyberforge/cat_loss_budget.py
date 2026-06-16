"""
Cat loss budget and parity stabilization: "how long does a cat last, and how do
we make it last longer?"

Vendored into dyberforge so the package is self-contained. This module ships the
public physics only: the parity-stabilized loss-curve calculation. The
architecture-specific component loss chain, the plotting, and the file output of
the research script are deliberately not included here.

For a flying photonic cat, "lifetime" = loss budget. Photon loss (transmissivity
eta) does TWO physically distinct things to a cat |C(alpha)>:

  (1) PARITY FLIP per lost photon, detectable by a parity measurement and
      correctable by a classical feedforward (Pauli-frame) update.
  (2) AMPLITUDE DECAY  alpha -> sqrt(eta)*alpha, the no-jump shrinkage; NOT
      visible to parity and NOT correctable without re-amplification (breeding).

Key consequence:

  * WITHOUT correction, loss looks like dephasing whose rate ~ |alpha|^2, so
    bigger cats die faster.
  * WITH parity stabilization, the dephasing channel is removed; the cat stays a
    perfect (smaller) cat and the only limit is amplitude decay below the usable
    threshold alpha_min. The survivable loss budget is then

        budget(dB) = 20 * log10(alpha0 / alpha_min)

    which GROWS with alpha0: parity stabilization inverts the size/lifetime
    tradeoff.
"""
from __future__ import annotations

import numpy as np
import qutip as qt

from . import cat_generation as cg

N = 50
ALPHA_MIN = 1.0          # usable-cat threshold (well-separated lobes)


def parity_projectors(n):
    P = (1j * np.pi * cg._num(n)).expm()
    Peven = (qt.qeye(n) + P) / 2
    Podd = (qt.qeye(n) - P) / 2
    return Peven, Podd


def loss_curves(alpha0, etas, eta_det=1.0):
    """
    For each transmissivity eta, return logical fidelities of an even-cat |+_L>:
      F_unc        : fidelity to the original even cat, no correction (dephasing)
      F_cor_fixed  : parity-frame corrected, compared to original-amplitude cat
                     (residual error = amplitude mismatch only)
      F_cor_shrunk : parity-frame corrected, compared to the decayed-amplitude cat
                     (coherence preserved -> ~1; this is the stabilized lifetime)
    eta_det < 1 models an imperfect parity measurement (mis-assigns the sector with
    probability (1-eta_det)/2), which re-introduces some dephasing into the
    corrected curves.
    """
    Peven, Podd = parity_projectors(N)
    cat0 = cg.ideal_cat(N, alpha0, "even")
    rows = []
    for eta in etas:
        rho = cg.apply_loss(cat0, float(eta))
        a_dec = np.sqrt(eta) * alpha0

        even0 = cg.ideal_cat(N, alpha0, "even")
        odd0 = cg.ideal_cat(N, alpha0, "odd")
        evend = cg.ideal_cat(N, a_dec, "even")
        oddd = cg.ideal_cat(N, a_dec, "odd")

        F_unc = float(np.real(qt.expect(rho, even0)))

        pe = float(np.real((Peven * rho).tr()))
        po = float(np.real((Podd * rho).tr()))
        rho_e = (Peven * rho * Peven) / max(pe, 1e-12)
        rho_o = (Podd * rho * Podd) / max(po, 1e-12)

        # perfect parity assignment
        Fcf = pe * float(np.real(qt.expect(rho_e, even0))) + \
              po * float(np.real(qt.expect(rho_o, odd0)))
        Fcs = pe * float(np.real(qt.expect(rho_e, evend))) + \
              po * float(np.real(qt.expect(rho_o, oddd)))

        # imperfect parity measurement: probability em of mis-assigning sector
        if eta_det < 1.0:
            em = (1.0 - eta_det) / 2.0
            Fcf = (1 - em) * Fcf + em * (
                pe * float(np.real(qt.expect(rho_e, odd0))) +
                po * float(np.real(qt.expect(rho_o, even0))))
            Fcs = (1 - em) * Fcs + em * (
                pe * float(np.real(qt.expect(rho_e, oddd))) +
                po * float(np.real(qt.expect(rho_o, evend))))

        rows.append({"eta": float(eta), "loss_db": float(-10 * np.log10(eta)),
                     "alpha0": alpha0, "alpha_decayed": float(a_dec),
                     "F_unc": F_unc, "F_cor_fixed": Fcf, "F_cor_shrunk": Fcs})
    return rows


def budget_db(alpha0, alpha_min=ALPHA_MIN):
    """Parity-stabilized amplitude-decay loss budget, 20 log10(alpha0/alpha_min)."""
    return 20 * np.log10(alpha0 / alpha_min)
