from statistics7 import load, save
import numpy as np, json
from collections import Counter


def main():
    out = []
    for r in load("jobs"):
        if not r["theta"]:
            continue
        a, b, d = json.loads(r["theta"])
        s = a + b
        q = (b - a) / s
        u = (
            np.add.outer(np.arange(16) ** 2, np.arange(16) ** 2) * np.pi**2 / 1600
        ).ravel()
        J = np.array([[q, s * s], [-1 - q, -s * s]])
        rates = np.linalg.eigvals(J - u[:, None, None] * np.diag([1, d])).real.max(1)
        out.append(
            dict(
                name=r["name"],
                suite=r["suite"],
                method=r["method"],
                hit=r["hit"],
                trace=q - s * s,
                g=rates.max(),
                classic=int(q < s * s and rates.max() > 0),
            )
        )
    save("classification", out)
    print(Counter((x["suite"], x["hit"]) for x in out if not x["classic"]))
    print(
        Counter(
            (x["method"], x["hit"])
            for x in out
            if not x["classic"] and x["suite"] == "primary"
        )
    )
    print(Counter(x["hit"] for x in out))


if __name__ == "__main__":
    main()
