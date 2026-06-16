"""Dyber Forge Workbench quickstart. Run: python examples/quickstart.py"""
import dyberforge as df

print("dyberforge", df.__version__)

# 1. Generate a cat at 6 dB squeezing
res = df.generate_cat(s_db=6.0, k=1, N=40)
print(f"cat fidelity {res['fidelity']:.3f}, parity {res['parity']:+.3f}")

# 2. Loss budget with and without parity stabilization at the 3.2 dB chain
rows = df.loss_curves(2.0, [10 ** -0.32], eta_det=0.99)
print(f"loss-budget uncorrected {rows[0]['F_unc']:.3f}, "
      f"stabilized {rows[0]['F_cor_shrunk']:.3f}")

# 3. Resource estimate: operating point -> device spec
# (v2, June 2026 circuit-level calibration; 0.5 percent per-cycle loss spec)
est = df.estimate(gamma=0.005, target_logical_err=1e-9, spatial=16, wavelength=32)
print(f"distance {est['distance']}, cats/logical {est['cats_per_logical']}, "
      f"hw modes/logical {est['hw_modes_per_logical']}")

# At the retired 1 percent point the v2 model honestly reports above-threshold:
# no code distance reaches a fault-tolerant target there.
est_1pct = df.estimate(gamma=0.01, target_logical_err=1e-9)
print(f"at 1% loss (above the 0.79% circuit-level threshold): "
      f"distance {est_1pct['distance']}")
