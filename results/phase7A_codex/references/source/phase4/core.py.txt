import hashlib
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image
from skimage.metrics import structural_similarity

from patternagent.features import read_target
from patternagent.goals import evaluate
from patternagent.media import dump, render
from patternagent.solver import solve
from patternagent.spot_protocol import measure, protocol, qualifies

R = Path(__file__).resolve().parent


def save(p, v):
    p = R / p
    p.parent.mkdir(exist_ok=True, parents=True)
    p.write_text(dump(v))


def load(p):
    return json.loads((R / p).read_text())


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def gray(u):
    z = np.array(
        Image.fromarray(u.astype("f")).resize((256, 256), Image.Resampling.BICUBIC)
    )
    return np.rint(255 * (z - z.min()) / max(np.ptp(z), 1e-12)).astype("uint8")


def goal(img=None, k=None):
    g = protocol("inverse", measure(read_target(img), True) if img else None, k)
    g["image"] = bool(img)
    return g


def run(req):
    path, theta, seed, img, k, *other = req
    opt = other[0] if other else {}
    d = R / path
    if (d / "m.json").exists():
        r = load(d / "m.json")
        assert (
            r["theta"] == list(theta)
            and r["seed"] == seed
            and r["opt"] == opt
            and r["img"] == img
            and r["k"] == k
        )
        return r
    d.mkdir(exist_ok=True, parents=True)
    r = dict(
        path=path,
        theta=list(theta),
        seed=seed,
        img=img,
        k=k,
        opt=opt,
        loss=1.0,
        hit=False,
        flag=True,
        N=0,
    )
    cfg = dict(n=96, T=300, dt=0.05, frames=2, seed=seed)
    cfg.update(opt)
    try:
        m, x = solve(*theta, **cfg)
    except (ValueError, ArithmeticError) as e:
        r["error"] = str(e)
        save(d / "m.json", r)
        return r
    z = x["u"][-1]
    f = measure(z)
    g = goal(R / img if img else None, k)
    m.update(features=f, objective=g, score=evaluate(f, g))
    a = gray(z)
    Image.fromarray(a).save(d / "u.png")
    np.savez_compressed(d / "end.npz", u=z, v=x["v"][-1])
    if cfg["frames"] > 2:
        render(d, m, x)
    save(d / "meta.json", m)
    r.update(
        loss=m["score"]["loss"],
        hit=qualifies(m),
        N=f["count"],
        flag=m["flagged"],
        steady=m["steady"],
        res=m["residual"],
        f=f,
        sec=m["seconds"],
        digest=sha(d / "end.npz"),
    )
    if img:
        r["ssim"] = float(
            structural_similarity(np.array(read_target(R / img)), a, data_range=255)
        )
    save(d / "m.json", r)
    return r


def batch(tasks, n=6):
    with ProcessPoolExecutor(n) as pool:
        return list(pool.map(run, tasks))


def stats(rows):
    a = np.array([r["loss"] for r in rows])
    return dict(
        mean=a.mean(),
        sd=a.std(),
        risk=a.mean() + 0.5 * a.std(),
        hits=sum(r["hit"] for r in rows),
        N=[r["N"] for r in rows],
        fail=sum("error" in r for r in rows),
    )


def eligible(r):
    return not r["flag"] and r["N"] >= 2 and r["f"]["impurity"] <= 0.1


def theta(c):
    return [c[x] for x in "abd"]


if __name__ == "__main__":
    old = load("../phase3/truth/key.json")
    qs = []
    for name, v in old.items():
        p = "../phase3/targets/" + name + ".png"
        assert sha(R / p) == v["sha"]
        for i in range(5):
            qs.append((f"old/{name}/{i}", theta(v["config"]), 3200000 + i, p, None))
    a = batch(qs)
    save("old.json", a)
    for i, name in enumerate(old):
        print(name, stats(a[5 * i : 5 * i + 5]), flush=True)
    pts = [
        [0.31, 0.813, 47],
        [0.27, 0.78, 54],
        [0.18, 0.815, 51],
        [0.35, 0.935, 64],
        [0.21, 0.96, 33],
        [0.14, 1.08, 38],
        [0.11, 1.15, 27],
        [0.09, 1.32, 33],
        [0.053, 1.59, 41],
        [0.1, 1.63, 45],
        [0.055, 1.07, 35],
        [0.047, 1.23, 25],
        [0.182, 1.03, 31],
        [0.255, 0.91, 49],
        [0.23, 1.04, 39],
        [0.17, 1.2, 30],
        [0.086, 1.48, 31],
        [0.08, 0.95, 31],
        [0.103, 1.11, 53],
        [0.347, 0.8, 63],
    ]
    rows = batch(
        [(f"private/pool/{i}", t, 610001, None, None) for i, t in enumerate(pts)]
    )
    save("private/pool.json", rows)
    for i, r in enumerate(rows):
        print(
            i,
            r["theta"],
            eligible(r),
            r["N"],
            round(r.get("f", {}).get("area", 0), 1),
            r.get("flag"),
        )
