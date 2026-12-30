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
    tmp = p.with_suffix(".tmp")
    tmp.write_text(dump(v))
    tmp.replace(p)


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
    g.update(search_cap=24, seeds={"scheme": "plan.json + PHASE6_PROTOCOL.md"})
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
