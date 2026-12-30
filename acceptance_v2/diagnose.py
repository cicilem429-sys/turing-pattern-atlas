"""Independent diagnosis on V1 fields and repeated integrations."""

from pathlib import Path

import numpy as np

from patternagent import Agent
from patternagent.media import dump
from patternagent.solver import residual, solve

base = Path(__file__).parent
records = Agent().db.experiments("6bbad230faaf4ac8")
checks = []
for r in records:
    m = r["data"]
    c = m["config"]
    with np.load(Path("results") / r["id"] / "fields.npz") as z:
        v = residual(np.stack([z["u"][-1], z["v"][-1]]), c["a"], c["b"], c["d"])
        checks.append(
            dict(
                id=r["id"],
                rate=m["rate"],
                residual=v,
                tail_max=z["rate"][-5:].max(),
                space_only=m["linear"]["space_only"],
            )
        )
print(
    len(checks),
    min(x["residual"] for x in checks),
    max(x["residual"] for x in checks),
    flush=True,
)
trial = []
for c in [
    (0.1, 0.9, 10),
    (0.1, 1.2, 30),
    (0.08899991419384397, 1.299566717464069, 35.03745894058394),
]:
    for dt in [0.05, 0.025]:
        m, z = solve(*c, n=96, T=300, extend_to=900, seed=7, dt=dt, frames=31)
        trial.append(m)
        np.savez_compressed(
            base / f"diagnosis_{len(trial)}.npz", config=dump(m["config"]), **z
        )
        print(c, dt, m["milestones"], flush=True)
(base / "diagnosis.json").write_text(dump(dict(v1=checks, reruns=trial)))
