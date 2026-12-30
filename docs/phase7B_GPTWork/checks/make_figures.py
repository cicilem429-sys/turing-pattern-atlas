#!/usr/bin/env python3
"""Redraw data-driven figures for Phase 7B from the original records."""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize

plt.rcParams.update({
    "font.family": ["Songti SC", "STSong", "Heiti SC", "DejaVu Sans"],
    "mathtext.fontset": "stix",
    "axes.unicode_minus": False,
    "savefig.bbox": "tight",
    "figure.dpi": 160,
})

BLUE = "#0072B2"
ORANGE = "#D55E00"
GREEN = "#009E73"
GREY = "#8C8C8C"
PURPLE = "#CC79A7"


def read_csv(p):
    with open(p, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--p7a", required=True)
    ap.add_argument("--phase6", required=True)
    ap.add_argument("--derived", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    p7a = Path(args.p7a)
    phase6 = Path(args.phase6)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    derived = json.loads(Path(args.derived).read_text())
    jobs = read_csv(p7a / "tables" / "jobs.csv")
    cls = read_csv(p7a / "tables" / "classification.csv")
    jobd = {r["name"]: r for r in jobs}

    # ---------------------------------------------------------------
    # Figure: 19 trace-positive cases among the 521 joint hits.
    # ---------------------------------------------------------------
    fig, axes = plt.subplots(1, 2, figsize=(11.8, 4.4), gridspec_kw={"width_ratios": [1, 1.3]})
    ax = axes[0]
    xs_classic = [float(r["trace"]) for r in cls if int(r["classic"]) == 1]
    ys_classic = [float(r["g"]) for r in cls if int(r["classic"]) == 1]
    xs_pos = [float(r["trace"]) for r in cls if int(r["classic"]) == 0]
    ys_pos = [float(r["g"]) for r in cls if int(r["classic"]) == 0]
    ax.scatter(xs_classic, ys_classic, s=10, c=BLUE, alpha=0.35, label="经典线性判据成立 (525)")
    ax.scatter(xs_pos, ys_pos, s=26, c=ORANGE, edgecolor="white", linewidth=0.4,
               label="无扩散态已不稳定 (19)")
    ax.axvline(0, color="black", lw=0.8, ls="--")
    ax.set_xlabel(r"无扩散雅可比矩阵的迹 $\operatorname{tr}J_*$")
    ax.set_ylabel(r"离散允许谱上的最大增长率 $g$")
    ax.set_xlim(-4.2, 0.5)
    ax.set_ylim(-0.02, 0.75)
    ax.legend(fontsize=8, loc="upper left", frameon=False)
    ax.set_title("(a) 544 份正式推荐的线性分类", fontsize=10.5)

    ax = axes[1]
    reps = ["primary_06_3_B1", "primary_08_3_B0", "count_21_2_B0"]
    repcols = [BLUE, GREEN, ORANGE]
    repnames = [r["name"] for r in derived["trace_positive_cases"]]
    mu = np.linspace(0, 0.85, 3000)
    for r in derived["trace_positive_cases"]:
        s, q, d = r["s"], r["q"], r["theta"][2]
        tr = r["trace"]
        B = d * q - s * s
        h = s * s - B * mu + d * mu * mu
        tm = tr - (1 + d) * mu
        sig = (tm + np.sqrt(np.maximum(tm * tm - 4 * h, 0))) / 2
        color = repcols[reps.index(r["name"])] if r["name"] in reps else GREY
        lw = 1.7 if r["name"] in reps else 0.65
        alpha = 1 if r["name"] in reps else 0.35
        ax.plot(mu, sig, color=color, lw=lw, alpha=alpha)
    ax.axhline(0, color="black", lw=0.8)
    ax.set_xlim(0, 0.85)
    ax.set_ylim(-0.05, 0.70)
    ax.set_xlabel(r"连续平方波数 $\mu=k^2$")
    ax.set_ylabel(r"最大实部 $\sigma(\mu)$")
    ax.set_title("(b) 19 例的连续色散关系", fontsize=10.5)
    for i, name in enumerate(reps):
        r = next(x for x in derived["trace_positive_cases"] if x["name"] == name)
        ax.axvline(r["mu_star"], color=repcols[i], lw=0.8, ls=":", alpha=0.85)
        ax.plot([r["mu_star"]], [r["sigma_star"]], marker="o", ms=3.2,
                color=repcols[i], mec="white", mew=0.4, zorder=5)
    # concise labels, avoid overlap
    ax.text(0.44, 0.61, "蓝：最小迹\n绿：中等迹\n橙：最大迹", fontsize=8, va="top")
    fig.tight_layout()
    fig.savefig(out / "fig_trace19_dispersion.pdf")
    fig.savefig(out / "fig_trace19_dispersion.png", dpi=240)
    plt.close(fig)

    # ---------------------------------------------------------------
    # Figure: three representative terminal u fields (true data).
    # ---------------------------------------------------------------
    fig, axes = plt.subplots(1, 3, figsize=(9.9, 3.35), constrained_layout=True)
    for ax, name, col in zip(axes, reps, repcols):
        r = next(x for x in derived["trace_positive_cases"] if x["name"] == name)
        jr = jobd[name]
        p = phase6 / "runs" / name / f"{int(jr['index']):02d}" / "end.npz"
        u = np.load(p)["u"]
        im = ax.imshow(u, cmap="magma", origin="lower", extent=[0, 40, 0, 40], vmin=0.0, vmax=3.7)
        ax.set_title(
            f"{name}\n$\\operatorname{{tr}}J_*={r['trace']:.3f}$, $N={jr['N']}/{jr['K']}$",
            fontsize=8.3,
        )
        ax.set_xlabel("x")
        ax.set_ylabel("y")
    fig.colorbar(im, ax=axes, shrink=0.82, label="u(x,T)")
    fig.savefig(out / "fig_trace19_patterns.pdf")
    fig.savefig(out / "fig_trace19_patterns.png", dpi=240)
    plt.close(fig)

    # ---------------------------------------------------------------
    # Figure: verification of the algebraic identity on random valid draws.
    # (small auxiliary figure for the appendix; optional to include)
    # ---------------------------------------------------------------
    rng = np.random.default_rng(7)
    xs, ys = [], []
    for _ in range(20000):
        s = rng.uniform(0.05, 4.0)
        q = rng.uniform(1e-4, 0.9999)
        d = math.exp(rng.uniform(math.log(1.01), math.log(80.0)))
        if not (q < s * s and d * q - s * s > 2 * s * math.sqrt(d)):
            continue
        r = math.sqrt(1 + q)
        ms = ((d + 1) * s * r / math.sqrt(d) - q - s * s) / (d - 1)
        xs.append(r - 1)
        ys.append(ms)
    xs = np.array(xs)
    ys = np.array(ys)
    fig, ax = plt.subplots(figsize=(4.8, 3.7))
    ax.scatter(xs, ys, s=3, alpha=0.25, c=BLUE)
    lim = max(xs.max(), ys.max()) * 1.03
    ax.plot([0, lim], [0, lim], color=ORANGE, lw=1)
    ax.axhline(math.sqrt(2) - 1, color=GREEN, lw=0.9, ls="--")
    ax.axvline(math.sqrt(2) - 1, color=GREEN, lw=0.9, ls="--")
    ax.set_xlim(0, 0.44)
    ax.set_ylim(0, 0.44)
    ax.set_xlabel(r"$r-1=\sqrt{1+q}-1$")
    ax.set_ylabel(r"$\mu_*$")
    ax.set_title("随机可行参数上的严格上界", fontsize=10)
    fig.tight_layout()
    fig.savefig(out / "fig_bound_check.pdf")
    fig.savefig(out / "fig_bound_check.png", dpi=220)
    plt.close(fig)
    print("wrote", sorted(p.name for p in out.glob("fig_*")))


if __name__ == "__main__":
    main()
