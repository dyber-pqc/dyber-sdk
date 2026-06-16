"""
Dyber SDK: interact with the H-cat photonic quantum computer.

Write a circuit once, run it on the local simulator today and on the H-cat QPU later,
unchanged. The simulator is physics-informed by the validated H-cat resource and loss
models.

    from dyber import Dyber, Circuit
    dy = Dyber()
    c = Circuit(2); c.h(0); c.cx(0, 1); c.measure_all()
    job = dy.backend("local_simulator").run(c, shots=1000)
    print(job.result().counts())
"""
from .circuit import Circuit
from .result import Result, Job
from .provider import Dyber

__version__ = "0.1.0"
__all__ = ["Dyber", "Circuit", "Result", "Job", "__version__"]
