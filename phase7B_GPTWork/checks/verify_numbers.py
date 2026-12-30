#!/usr/bin/env python3
"""Independent numerical verification for the Phase 7B paper.

All inputs are read-only: Phase 7A compact tables and selected Phase 6 npz/meta
files.  Nothing is written outside this script's --out directory.

Usage:
  python verify_numbers.py --p7a /path/to/phase7A_codex \
      --phase6 /path/to/phase6 --out derived_numbers.json
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter
from pathlib import Path

import numpy as np


def read_csv(path: Path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def spectral(theta):
    a, b, d = map(float, theta)
    s = a + b
    q = (b - a) / s
    J = np.array([[q, s * s], [-1.0 - q, -s * s]])
    tr = q - s * s
    det = s * s
    eig0 = np.linalg.eigvals(J)
    mu = (np.add.outer(np.arange(16) ** 2, np.arange(16) ** 2) * np.pi**2 / 1600).ravel()
    rates = np.linalg.eigvals(J - mu[:, None, None] * np.diag([1.0, d])).real.max(1)
    return dict(s=s, q=q, J=J.tolist(), trace=tr, det=det,
                eig0_real=eig0.real.tolist(), eig0_imag=eig0.imag.tolist(),
                g=float(rates.max()), classic=int(tr < 0 and rates.max() > 0))


def mu_star(s, q, d):
    r = math.sqrt(1.0 + q)
    return ((d + 1.0) * s * r / math.sqrt(d) - q - s * s) / (d - 1.0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--p7a", required=True)
    ap.add_argument("--phase6", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    p7a = Path(args.p7a)
    phase6 = Path(args.phase6)
    tab = p7a / "tables"

    jobs = read_csv(tab / "jobs.csv")
    cls = read_csv(tab / "classification.csv")
    contrasts = read_csv(tab / "contrasts.csv")
    target_pairs = read_csv(tab / "target_pairs.csv")
    test120 = read_csv(tab / "test120.csv")
    groups = read_csv(tab / "groups.csv")

    out = {}
    out["formal_counts"] = {
        "jobs": len(jobs),
        "submitted": sum(bool(r["theta"]) for r in jobs),
        "failed": sum(int(r["fail"]) for r in jobs),
        "hit": sum(int(r["hit"]) for r in jobs),
        "hit0": sum(int(r["hit"]) == 0 for r in jobs),
        "steady": sum(int(r["steady"]) for r in jobs),
    }
    out["submitted_by_suite"] = dict(Counter(r["suite"] for r in jobs if r["theta"]))
    out["failed_jobs"] = [
        dict(name=r["name"], suite=r["suite"], method=r["method"], j=r["j"], rep=r["rep"],
             K=r["K"], index=r["index"], error=r["error"])
        for r in jobs if int(r["fail"])
    ]

    # Independent spectrum re-computation for all 544 submitted recommendations.
    mismatch = []
    rec = Counter()
    for r in cls:
        jr = next(x for x in jobs if x["name"] == r["name"])
        sp = spectral(json.loads(jr["theta"]))
        if abs(sp["trace"] - float(r["trace"])) > 1e-10 or abs(sp["g"] - float(r["g"])) > 1e-10:
            mismatch.append(r["name"])
        if sp["classic"] != int(r["classic"]):
            mismatch.append(r["name"] + ":classic")
        rec[(int(r["hit"]), int(r["classic"]), sp["trace"] > 0)] += 1
    out["classification_recomputed"] = {
        "rows": len(cls), "mismatches": mismatch[:20], "n_mismatch": len(mismatch),
        "counts_hit_classic_tracepos": {"%d,%d,%d" % k: v for k, v in rec.items()},
        "hit": sum(int(r["hit"]) for r in cls),
        "classic": sum(int(r["classic"]) for r in cls),
        "trace_positive_hit": sum(int(r["hit"]) == 1 and int(r["classic"]) == 0 for r in cls),
    }
    tp = [r for r in cls if int(r["hit"]) == 1 and int(r["classic"]) == 0]
    out["trace_positive_by_suite"] = dict(Counter(r["suite"] for r in tp))
    out["trace_positive_by_method"] = dict(Counter(r["method"] for r in tp))
    traces = []
    for r in tp:
        jr = next(x for x in jobs if x["name"] == r["name"])
        theta = json.loads(jr["theta"])
        sp = spectral(theta)
        s, q, d = sp["s"], sp["q"], theta[2]
        ms = mu_star(s, q, d)
        # continuous peak by dense scan (cross-check the closed form)
        mu = np.linspace(0, 5, 500001)
        B = d * q - s * s
        h = s * s - B * mu + d * mu * mu
        tm = sp["trace"] - (1 + d) * mu
        sig = (tm + np.sqrt(np.maximum(tm * tm - 4 * h, 0))) / 2
        traces.append(dict(name=r["name"], suite=r["suite"], method=r["method"],
                           theta=theta, s=s, q=q, trace=sp["trace"], det=sp["det"],
                           eig0_real=sp["eig0_real"], eig0_imag=sp["eig0_imag"],
                           mu_star=ms, lambda_star=2 * math.pi / math.sqrt(ms),
                           sigma_star=float(sig.max()), g=sp["g"],
                           loss=float(jr["loss"]), K=jr["K"], N=jr["N"],
                           ssim=float(jr["ssim"]) if jr["ssim"] else None))
    out["trace_positive_cases"] = traces

    # Equality / inequality checks for every classical two-dimensional pair.
    # Also sample the full positive parameter cone as a numerical proof aid.
    rng = np.random.default_rng(20261222)
    ok = 0
    tried = 0
    seq = []
    for _ in range(200000):
        s = rng.uniform(0.05, 4.0)
        q = rng.uniform(1e-4, 0.9999)
        d = math.exp(rng.uniform(math.log(1.01), math.log(80.0)))
        if not (q < s * s and d * q - s * s > 2 * s * math.sqrt(d)):
            continue
        tried += 1
        ms = mu_star(s, q, d)
        ok += (0.0 < ms < math.sqrt(1 + q) - 1 < math.sqrt(2) - 1)
        if len(seq) < 8:
            seq.append([s, q, d, ms])
    out["bound_sampling"] = {"valid_draws": tried, "all_inequalities": bool(ok == tried),
                             "example": seq}
    # Verify the algebra symbolically by numeric residual of the factor identity.
    residual = []
    for s, q, d, ms in seq:
        r = math.sqrt(1 + q)
        x = s / math.sqrt(d)
        lhs = (d - 1) * (r - 1 - ms)
        rhs = (r - 1 - x) * (d * (1 - x) + r)
        residual.append(abs(lhs - rhs))
    out["bound_sampling"]["factor_identity_max_residual"] = max(residual)

    # Three paired-statistics rules for B2-B1 on primary targets.
    main = {}
    for rule in ["penalty", "paired", "common"]:
        c = next(r for r in contrasts if r["rule"] == rule and r["suite"] == "primary"
                 and r["contrast"] == "B2-B1")
        main[rule] = {k: float(c[k]) if k in
                      {"left", "right", "sdL", "sdR", "delta", "sdD", "lo", "hi", "p", "holm"}
                      and c[k] != "" else c[k]
                      for k in ["n", "targets", "left", "right", "delta", "lo", "hi", "p", "holm"]}
        d = np.array([float(r["delta"]) for r in target_pairs
                      if r["rule"] == rule and r["suite"] == "primary"
                      and r["contrast"] == "B2-B1"])
        a = np.sort(np.abs(d))
        # exact two-sided enumeration of all sign flips (same convention as Phase 7A)
        signs = 1 - 2 * ((np.arange(2 ** len(d))[:, None] >> np.arange(len(d))) & 1)
        p = float(np.mean(np.abs(signs @ d) >= abs(d.sum()) - 1e-12))
        main[rule]["p_recomputed"] = p
        main[rule]["negative_targets"] = int((d < 0).sum())
        main[rule]["positive_targets"] = int((d > 0).sum())
        main[rule]["target_deltas"] = [round(x, 8) for x in d]
    out["B2_minus_B1_primary"] = main

    # Fourth-stage 120-field test provenance.
    thetas = {r["theta"] for r in test120}
    inc = [r for r in test120 if r["include"] == "True"]
    out["phase4_test120"] = {
        "rows": len(test120), "unique_theta": len(thetas),
        "unique_seed": len({r["seed"] for r in test120}),
        "seed_counts": dict(Counter(r["seed"] for r in test120)),
        "include": len(inc), "include_theta": len({r["theta"] for r in inc}),
        "include_by_seed": dict(Counter(r["seed"] for r in inc)),
        "classic": sum(r["classic"] == "True" for r in test120),
        "form": sum(r["form"] == "True" for r in test120),
        "flagged": sum(r["flag"] == "True" for r in test120),
        "old_mae": float(np.mean([abs(float(r["old"]) - int(r["N"])) for r in inc])),
        "new_mae": float(np.mean([abs(float(r["new"]) - int(r["N"])) for r in inc])),
        "old_rmse": float(np.sqrt(np.mean([(float(r["old"]) - int(r["N"])) ** 2 for r in inc]))),
        "new_rmse": float(np.sqrt(np.mean([(float(r["new"]) - int(r["N"])) ** 2 for r in inc]))),
    }

    # Representative cases: confirm arrays and metadata exist and are finite.
    rep_names = ["primary_06_3_B1", "primary_08_3_B0", "count_21_2_B0"]
    reps = {}
    for name in rep_names:
        jr = next(r for r in jobs if r["name"] == name)
        d = phase6 / "runs" / name / f"{int(jr['index']):02d}"
        z = np.load(d / "end.npz")
        meta = json.loads((d / "meta.json").read_text())
        reps[name] = {
            "index": int(jr["index"]), "theta": json.loads(jr["theta"]),
            "K": jr["K"], "N": jr["N"], "loss": float(jr["loss"]),
            "ssim": float(jr["ssim"]) if jr["ssim"] else None,
            "u_shape": list(z["u"].shape), "u_min": float(z["u"].min()),
            "u_max": float(z["u"].max()), "meta_measure_count": meta["features"]["count"],
            "meta_measure_loss": meta["objective"]["loss"] if "loss" in meta["objective"] else None,
            "measured_mode": meta.get("measured_mode"),
        }
    out["representative_cases"] = reps

    out["groups_check"] = {
        row["suite"] + ":" + row["method"]: dict(n=int(row["n"]), hit=int(row["hit"]),
                                                  exact=int(row["exact"]), failed=int(row["failed"]))
        for row in groups
    }

    Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ["formal_counts", "classification_recomputed",
                                             "trace_positive_by_suite", "phase4_test120"]},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
