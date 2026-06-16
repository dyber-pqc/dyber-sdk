"""
dyberforge: the open H-cat simulation SDK (Workbench).

One import surface over the validated, public H-cat simulation physics:
cat-state generation, the cat loss budget with parity stabilization, and the
end-to-end physical-to-logical resource model.

    import dyberforge as df
    df.generate_cat(s_db=6.0, k=1, N=40)            # cat fidelity, parity, state
    df.loss_curves(2.0, [10**-0.32])                # loss budget, parity stabilization
    df.estimate(gamma=0.005, target_logical_err=1e-9)   # target -> device spec

Public, non-proprietary science only. The proprietary compiler passes, the
calibration internals, the architecture loss-chain ledger, and the foundry
recipes are NOT part of this package. The physics modules are vendored into the
package so it is fully self-contained (no path injection into a research repo).
"""
from .cat_generation import (  # noqa: F401
    generate_cat, ideal_cat, squeezed_vacuum, subtract_ideal,
    apply_loss, parity, mean_n, purity, best_squeezed_cat_fidelity,
)
from .cat_loss_budget import loss_curves  # noqa: F401
from .resource_model import (  # noqa: F401
    estimate, attempts_per_cat, code_distance, cats_per_logical, loss_to_errors,
)

__version__ = "0.1.0"

__all__ = [
    "generate_cat", "ideal_cat", "squeezed_vacuum", "subtract_ideal", "apply_loss",
    "parity", "mean_n", "purity", "best_squeezed_cat_fidelity", "loss_curves",
    "estimate", "attempts_per_cat", "code_distance", "cats_per_logical", "loss_to_errors",
    "__version__",
]
