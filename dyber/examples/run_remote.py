"""Run a circuit over the network against the reference control plane.

First, in one terminal:   python -m dyber.server
Then, in another:         python examples/run_remote.py

This is the exact path used to reach the real H-cat QPU later: the SDK speaks the job
protocol over HTTP; today the server executes on the simulator, tomorrow on hardware.
"""
from dyber import Dyber, Circuit

dy = Dyber()
c = Circuit(3, "ghz")
c.h(0); c.cx(0, 1); c.cx(1, 2); c.measure_all()

backend = dy.backend("remote", url="http://127.0.0.1:8787")
print("control plane online:", backend.online)

job = backend.run(c, shots=1000)
print("job:", job.job_id, job.status())
res = job.result()
print("counts:", res.counts())
print("resources regime:", res.resources["regime"])
