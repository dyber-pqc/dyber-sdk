"""Run a Bell circuit on the local H-cat simulator.  python examples/run_local.py"""
from dyber import Dyber, Circuit

dy = Dyber()
print("backends:", dy.backends())

c = Circuit(2, "bell")
c.h(0); c.cx(0, 1); c.measure_all()

backend = dy.backend("local_simulator")

# fault-tolerant run at the 0.5 percent per-cycle loss spec (negligible noise)
job = backend.run(c, shots=2000, target_logical_err=1e-9, fault_tolerant=True,
                  loss_per_cycle=0.005)
res = job.result()
print("\nfault-tolerant run (0.5% loss spec):")
print("  counts:", res.counts())
print("  resources:", {k: res.resources[k] for k in
      ("regime", "distance", "cats_per_logical", "hw_modes_per_logical")})

# NISQ run at 1 percent loss: physics-informed noise appears
job2 = backend.run(c, shots=2000, fault_tolerant=False, loss_per_cycle=0.01)
res2 = job2.result()
print("\nNISQ run (1% loss, no outer code):")
print("  counts:", res2.counts())
print("  noise:", res2.noise)

# 1 percent loss with a fault-tolerant target: honest above-threshold answer.
# 1 percent is above the 0.79 percent circuit-level loss threshold, so no code
# distance reaches 1e-9; the report falls back to the NISQ estimate.
job3 = backend.run(c, shots=2000, target_logical_err=1e-9, fault_tolerant=True,
                   loss_per_cycle=0.01)
res3 = job3.result()
print("\nfault-tolerant target at 1% loss (above circuit-level threshold):")
print("  resources:", {k: res3.resources[k] for k in
      ("regime", "distance", "note")})
print("  noise:", res3.noise)
