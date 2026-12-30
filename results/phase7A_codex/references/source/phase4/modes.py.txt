import numpy as np
from scipy.fft import dctn

from patternagent.theory import growth, theory
from phase4.core import R, run, save

if __name__ == "__main__":
    t = [0.1, 1.72, 38]
    rows = []
    for seed in [3200002, 710001]:
        p = "high/f8/0" if seed == 3200002 else "diag/modal"
        if seed == 710001:
            run((p, t, seed, None, 20, dict(frames=121)))
        with np.load(R / p / "fields.npz") as z:
            for tt, u in zip(z["t"], z["u"]):
                if tt not in [0, 10, 20, 30, 40, 50, 75, 100, 150, 200, 250, 300]:
                    continue
                power = dctn(u - u.mean(), norm="ortho") ** 2
                i, j = np.unravel_index(power.argmax(), power.shape)
                shell = np.add.outer(np.arange(len(u)) ** 2, np.arange(len(u)) ** 2)
                r = dict(
                    seed=seed,
                    t=tt,
                    std=u.std(),
                    mode=[i, j],
                    shell=shell[i, j],
                    peak=power.max() / power.sum(),
                    low=power[shell <= 5].sum() / power.sum(),
                    rate=growth(*t, shell[i, j] * np.pi**2 / 1600),
                )
                rows.append(r)
                print(seed, tt, round(u.std(), 5), int(shell[i, j]), round(r["low"], 6))
    save("modes.json", rows)
    print(theory(*t))
