"""Independent trajectory measurements, fixed after search, not used in candidate selection."""

import numpy as np
from scipy.fft import dctn

from patternagent.goals import evaluate, theta
from patternagent.media import dump, render
from patternagent.solver import residual, solve
from patternagent.spot_protocol import measure
from phase3.live import ROOT, agent, records


def wavelength(u):
    if u.std() < 0.02:
        return None
    r = np.abs(dctn(u - u.mean(), norm="ortho"))
    r[0, 0] = 0
    i, j = np.unravel_index(r.argmax(), r.shape)
    return 80 / np.hypot(i, j)


def overlaps(src, dst):
    # Count multiple substantial overlaps, not inferred from a count change alone.
    out = []
    for k in np.unique(src):
        if not k:
            continue
        a = src == k
        ids, counts = np.unique(dst[a], return_counts=True)
        partners = [
            int(j)
            for j, n in zip(ids, counts)
            if j and n >= 0.25 * min(a.sum(), (dst == j).sum())
        ]
        if len(partners) > 1:
            out.append([int(k), partners])
    return out


def run(name):
    p = ROOT / "long" / name
    assert not p.exists()
    db = agent().db
    rec = records(name)[0]
    eid = next(
        e["data"]["focus"] for e in db.events(rec["job"]) if e["kind"] == "verified"
    )
    m = db.rows("select data from experiments where id=?", eid)[0]["data"]
    g = m["objective"]
    meta, x = solve(*theta(m), **g["final"], extend_to=1200, seed=4100000, frames=161)
    meta.update(parent=eid, objective=g, source="independent trajectory")
    render(p, meta, x)
    series = []
    prev = None
    for t, u, v in zip(x["t"], x["u"], x["v"]):
        if t < 300:
            continue
        f, z = measure(u, with_labels=True)
        res = residual(np.stack([u, v]), *theta(m))
        i = int(t)
        tail = max(x["rate"][i - 5 : i])
        out = dict(
            t=t,
            features=f,
            score=evaluate(f, g),
            residual=res,
            tail=tail,
            steady=bool(max(tail, res) < 1e-5),
            dct=wavelength(u),
            merges=overlaps(z, prev) if prev is not None else [],
            splits=overlaps(prev, z) if prev is not None else [],
        )
        series.append(out)
        prev = z
        if i % 300 == 0:
            print(
                name,
                i,
                f["count"],
                f.get("circularity"),
                out["score"]["loss"],
                res,
                out["dct"],
                out["steady"],
                flush=True,
            )
    (p / "series.json").write_text(dump(series))


if __name__ == "__main__":
    for name in "ABC":
        run(name)
