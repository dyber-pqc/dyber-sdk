# Dyber SDK

Open-source Python SDKs for the Dyber H-cat hybrid CV-DV photonic quantum computer.

- **`dyber`** is the product SDK: build a gate-model circuit once and run it on the local
  simulator today, and on the H-cat QPU later, with no change to your code.
- **`dyberforge`** is the physics SDK: cat-state generation, loss models, and the
  resource model behind the [QuantaForge](https://quantaforge.dyber.org) platform.

Both are published on PyPI and licensed Apache-2.0.

## Install

```bash
pip install dyber          # the product SDK
pip install dyberforge     # the physics / resource SDK
```

## Hello, H-cat

```python
from dyber import Dyber, Circuit

dy = Dyber()
c = Circuit(2, "bell")
c.h(0); c.cx(0, 1); c.measure_all()

job = dy.backend("local_simulator").run(c, shots=1024)
res = job.result()
print(res.counts())       # {'00': ~500, '11': ~500}
print(res.resources)      # code distance, cats per logical, hardware modes
```

## What is in here

| Path | Package | Role |
|---|---|---|
| `dyber/` | `dyber` | Circuit API, statevector simulator with a physics-informed noise model, the local and remote backends, and the job protocol. |
| `dyberforge/` | `dyberforge` | Cat generation, loss budget, and the resource model, calibrated to Dyber's validation campaign. |

The native lowering shown here (gates to cat preparation, hybrid fusion, and parity
readout) is illustrative. The production lowering, the OpenForge compiler, the foundry
process, and the hardware control plane are not part of this SDK.

## Status

The simulator and resource models run today. The `hcat_qpu` hardware backend is a
placeholder until the hardware is available; the same code will target it unchanged.

## Links

- Platform: https://quantaforge.dyber.org
- PyPI: https://pypi.org/project/dyber/ and https://pypi.org/project/dyberforge/
- Company: https://dyber.org

Dyber, Inc.
