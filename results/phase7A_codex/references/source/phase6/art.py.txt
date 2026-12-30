from phase6.core import R, load
import os, shutil, csv, sys

os.environ["MPLCONFIGDIR"] = str(R / ".mpl")
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.font_manager import fontManager
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.ticker import PercentFormatter
from PIL import Image
import numpy as np
from patternagent.theory import growth

for font in [
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
]:
    if os.path.isfile(font):
        fontManager.addfont(font)
ink = "#152f47"
sub = "#4e6780"
plt.rcParams.update(
    {
        "font.family": ["DejaVu Sans", "PingFang HK", "Hiragino Sans GB"],
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": "#c7d7e3",
        "text.color": ink,
        "axes.labelcolor": ink,
        "xtick.color": sub,
        "ytick.color": sub,
        "axes.grid": True,
        "grid.color": "#e4ecf3",
        "axes.axisbelow": True,
        "pdf.fonttype": 42,
        "font.size": 10,
    }
)
C = ["#385991", "#bd5b30", "#007d70", "#914672", "#cb932f"]
cm = LinearSegmentedColormap.from_list(
    "sea", ["#081930", "#194a76", "#088598", "#83d3bb", "#fee48a", "#fff6d4"]
)
P = R / "final_research_assets"
P.mkdir(exist_ok=True)


def read(k):
    return list(csv.DictReader((R / "tables" / f"{k}.csv").open(encoding="utf-8-sig")))


def end(fig, key, title, desc):
    fig.text(0.02, 1 + 0.28 / fig.get_figheight(), title, fontsize=16, weight="bold")
    fig.text(0.02, 1, desc, color=sub, fontsize=10)
    fig.tight_layout(pad=1.3, w_pad=2, h_pad=2.1)
    for ext in ["png", "pdf"]:
        fig.savefig(P / f"{key}.{ext}", bbox_inches="tight", pad_inches=0.22, dpi=210)
    plt.close(fig)


def image(a, u, t, mx=255):
    a.imshow(u, cmap=cm, vmin=0, vmax=mx, interpolation="bicubic")
    a.axis("off")
    a.set_title(t, fontsize=10)


def history():
    for src, dst in [
        ("phase3/figures/scatter", "02_space"),
        ("phase3/figures/wavelength", "04_wave"),
        ("phase5/figures/overview", "06_fifth"),
        ("phase4/figures/alias", "11_similar"),
        ("phase5/figures/cases", "14_cases"),
    ]:
        shutil.copyfile(R.parent / (src + ".png"), P / (dst + ".png"))
    src = R / "high/h2/g0"
    shutil.copyfile(src / "evolution.gif", P / "15_evolution.gif")
    data = np.load(src / "fields.npz")
    fig, ax = plt.subplots(1, 6, figsize=(13.6, 2.8))
    for a, i in zip(ax, [0, 2, 4, 8, 20, 40]):
        image(a, data["u"][i], f"t = {data['t'][i]:g}", data["u"].max())
    end(
        fig,
        "01_formation",
        "从均匀态附近的扰动到有限时间斑图",
        "H3 原扰动，网格 96 × 96。所有时刻共享从 0 到采样全程最大值的浓度色标。",
    )
    fig, ax = plt.subplots(1, 2, figsize=(11, 3.7))
    mu = np.linspace(0, 0.8, 1001)
    for a, d in zip(ax, [1, 10]):
        y = growth(0.1, 0.9, d, mu)
        a.set(xlabel=r"$\mu = k^2$", ylabel=r"$\max\,\Re(\lambda)$", title=f"d = {d}")
        a.plot(mu, y, color=C[0], lw=2)
        a.axhline(0, color=ink, ls=":", lw=1)
        if d == 10:
            a.axvspan(0.2, 0.5, color=C[2], alpha=0.12)
            w = (
                np.unique(np.add.outer(np.arange(13) ** 2, np.arange(13) ** 2))
                * np.pi**2
                / 1600
            )
            w = w[(w > 0.2) & (w < 0.5)]
            a.scatter(
                w,
                growth(0.1, 0.9, d, w),
                s=22,
                c=C[2],
                edgecolors="white",
                linewidth=0.4,
                zorder=4,
            )
            a.set_ylim(-0.24, 0.085)
    end(
        fig,
        "03_dispersion",
        "扩散比改变允许模态的增长率",
        "a = 0.1，b = 0.9，区域边长 40。阴影为连续失稳带，绿点为带内不同的允许平方波数，重根只画一次。",
    )
    fig, ax = plt.subplots(1, 2, figsize=(10, 4.3))
    y = read("predict4")
    for a, k, t, c in zip(
        ax, ["old", "new"], ["第三阶段  ·  面积修正", "第四阶段  ·  六变量回归"], C
    ):
        v = np.array([float(r[k]) for r in y])
        u = np.array([int(r["N"]) for r in y])
        a.plot([5, 21], [5, 21], ls="--", color=sub)
        a.scatter(u, v, s=36, fc=c, alpha=0.62, ec="white", lw=0.6)
        a.set(
            xlim=(5, 21),
            ylim=(5, 21),
            xlabel="实测圆斑数",
            ylabel="预测值",
            title=t + f"     MAE {np.mean(abs(u - v)):.3f}",
        )
    end(
        fig,
        "05_model",
        "独立测试中的条件计数误差",
        "第四阶段共 120 场。仅绘制 28 组参数的 56 个经典失稳、低杂质且无告警的成斑场，重复点可能重叠。",
    )


def high():
    y = load("high.json")
    fig, ax = plt.subplots(
        1, 2, figsize=(12, 4.4), gridspec_kw={"width_ratios": [1, 1.45]}
    )
    for i, x in enumerate(y):
        a = ax[0]
        a.scatter(
            i + 1 + np.linspace(-0.19, 0.19, 20), x["sample"], s=23, c=C[i], alpha=0.72
        )
        a.scatter(i + 1, x["N"], marker="*", s=170, c=ink, zorder=4)
        q = [r for r in read("evolution") if int(r["h"]) == i]
        ax[1].plot(
            [float(r["T"]) for r in q],
            [float(r["count"]) for r in q],
            label=f"H{i + 1}",
            lw=1.7,
            c=C[i],
        )
    ax[0].set(
        xticks=range(1, 6),
        xticklabels=[f"H{i}" for i in range(1, 6)],
        ylabel="圆斑数",
        title="更换初值，T = 300",
    )
    ax[1].set(
        xticks=[0, 300, 600, 900, 1200],
        xlabel="模拟时间",
        ylabel="按同一规则识别的数量",
        title="原始扰动，延长至 T = 1200",
    )
    ax[1].legend(ncol=3, frameon=False, loc="lower right")
    end(
        fig,
        "12_sensitivity",
        "高密度样本对扰动与时间的敏感性",
        "左侧各 20 个共同新种子，星号为原条件。右侧每 15 时间单位取一次快照。保持计数不等于达到近稳态。",
    )
    fig, ax = plt.subplots(5, 5, figsize=(11, 10.6))
    for i, row in enumerate(ax):
        src = [R / f"high/h{i}/g{j}" for j in [0, 1, 2, 4, 6]]
        u = [np.load(p / "end.npz")["u"] for p in src]
        for a, p, v, h in zip(
            row,
            src,
            u,
            ["96 · .05", "144 · .05", "192 · .05", "96 · .0125", "192 · .0125"],
        ):
            x = load(p / "m.json")
            image(
                a,
                v,
                f"H{i + 1}   {h}   {x['N']} 斑" + (" *" if x["flag"] else ""),
                max(t.max() for t in u),
            )
    end(
        fig,
        "13_refine",
        "相同扰动下的空间与时间加密",
        "每行同一历史参数和同一色标。标题列出网格边数、时间步及 T = 300 的数量。星号为离散告警。",
    )


def main():
    z = load("analysis.json")
    runs = z["runs"]
    ag = {(r["suite"], r["m"]): r for r in z["agg"] if r["stratum"] == "all"}
    by = {(r["suite"], r["m"], r["j"]): r for r in z["by"]}
    mm = "A0 A1 A2 B0 B1 B2".split()
    for g, methods, pairs, prefix, title in [
        (
            "primary",
            mm,
            ["A1 A0", "A2 A1", "B1 B0", "B2 B1", "B2 A2"],
            "08_priors",
            "同样的计算预算，增加哪一层先验更有效？",
        ),
        (
            "strict",
            ["S1", "S2", "S3"],
            ["S3 S2", "S3 S1", "S2 S1"],
            "09_actions",
            "相同起点与动作集合下的调度效果",
        ),
    ]:
        fig, ax = plt.subplots(1, 3, figsize=(14, 4.3))
        for i, m in enumerate(methods):
            c = C[i % 3]
            r = ag[g, m]
            curve = [q for q in z["curves"] if q["suite"] == g and q["m"] == m]
            ax[0].bar(
                i, r["loss"], color=c, width=0.65, alpha=0.68 if m[0] == "A" else 1
            )
            ax[0].text(
                i, r["loss"], f"{r['loss']:.3f}", ha="center", va="bottom", size=9
            )
            ax[1].plot(
                [x["i"] for x in curve],
                [x["best"] for x in curve],
                lw=2,
                ls="--" if m.startswith("A") else "-",
                label=m,
                color=c,
            )
        ax[0].set(xticks=range(len(methods)), xticklabels=methods, title="推荐损失均值")
        ax[0].margins(y=0.17)
        ax[1].legend(ncol=2, frameon=False)
        ax[1].set(title="历史最低有效损失", xlabel="在线 PDE 起算次数", yscale="log")
        for i, p in enumerate(pairs):
            a, b = p.split()
            r = next(
                x
                for x in z["pairs"]
                if x["suite"] == g
                and x["left"] == a
                and x["right"] == b
                and x["metric"] == "loss"
            )
            ax[2].hlines(-i, r["lower"], r["upper"], color=C[0], lw=3)
            ax[2].scatter(r["delta"], -i, c=C[0], s=55, ec="white", zorder=4)
        ax[2].axvline(0, c=ink, ls="--")
        ax[2].set(
            title="配对推荐损失差",
            yticks=-np.arange(len(pairs)),
            yticklabels=[x.replace(" ", " − ") for x in pairs],
            ylim=(-len(pairs) + 0.5, 0.5),
        )
        end(
            fig,
            prefix,
            title,
            "15 幅新图，每图 3 次独立搜索。中图采用对数纵轴。右图为整图配对重抽 95% 区间，负值有利于左侧方法。",
        )
    fig, ax = plt.subplots(figsize=(11, 4.8))
    zmat = np.array([[by["primary", m, j]["loss"] for j in range(15)] for m in mm])
    a = ax.imshow(zmat, cmap="YlGnBu", aspect="auto", vmin=0)
    for i, j in np.ndindex(zmat.shape):
        ax.text(
            j,
            i,
            f"{zmat[i, j]:.3f}",
            ha="center",
            va="center",
            color="white" if zmat[i, j] > 0.55 * zmat.max() else ink,
            size=8,
        )
    ax.grid(False)
    ax.set(
        xticks=range(15),
        xticklabels=[f"{j:02d}" for j in range(15)],
        yticks=range(6),
        yticklabels=mm,
        xlabel="独立盲图编号",
    )
    for x in [4.5, 9.5]:
        ax.axvline(x, c="white", lw=3)
    end(
        fig,
        "10_generalization",
        "每幅独立目标上的平均推荐损失",
        "从左到右各五图为稀疏、中等、密集。每格为三次重复均值，颜色越深损失越大。",
    )
    fig, ax = plt.subplots(3, 7, figsize=(15, 6.85))
    for j, row in zip([0, 5, 10], ax):
        image(row[0], Image.open(R / f"blind/im{j:02d}.png"), f"目标 {j:02d}")
        for k, m in enumerate(mm, 1):
            r = next(
                x
                for x in runs
                if x["suite"] == "primary"
                and x["m"] == m
                and x["j"] == j
                and x["rep"] == 1
            )
            if not r.get("path"):
                row[k].axis("off")
                row[k].text(0.5, 0.5, "无推荐")
                continue
            image(
                row[k],
                Image.open(R / r["path"] / "u.png"),
                f"{m}   {r['N']} 斑   {r['loss']:.3f}",
            )
            if not r["hit"]:
                row[k].title.set_color("#b33838")
    end(
        fig,
        "07_inverse",
        "新盲图与六种方法的实际反演结果",
        "预定每层第一幅、第一次重复。各场按灰度独立归一化，标题列出数量和损失，红字为未过联合门槛。",
    )


if __name__ == "__main__":
    if "history" in sys.argv:
        history()
    elif "high" in sys.argv:
        high()
    else:
        main()
