"""Scientific panels generated exclusively from the saved fields and audited measurements."""

import os

from phase3.analyse import ROOT, load, write

os.environ["MPLCONFIGDIR"] = str(ROOT / ".mpl")
import matplotlib

matplotlib.use("Agg")

import numpy as np
from matplotlib import font_manager as fm
from matplotlib import pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.ticker import MaxNLocator
from PIL import Image
from scipy.stats import spearmanr

from patternagent.media import dump

ink = "#172f45"
teal = "#027e78"
blue = "#3464a4"
red = "#c54b34"
gold = "#b1780d"
muted = "#587080"
cm = LinearSegmentedColormap.from_list(
    "concentration", ["#0c203c", "#145777", "#009594", "#68ccb0", "#ffdf76", "#fff3b5"]
)
colors = [teal, blue, "#8560a3", "#c77e20", red]
font = "/System/Library/Fonts/PingFang.ttc"
if os.path.exists(font):
    fm.fontManager.addfont(font)
plt.rcParams.update(
    {
        "font.family": ["DejaVu Sans", "PingFang HK", "Hiragino Sans GB"]
        if os.path.exists(font)
        else ["DejaVu Sans", "Noto Sans CJK SC"],
        "font.size": 11,
        "axes.edgecolor": "#d3dde4",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.labelcolor": ink,
        "text.color": ink,
        "axes.titleweight": "bold",
        "axes.titlesize": 12,
        "xtick.color": muted,
        "ytick.color": muted,
        "axes.axisbelow": True,
        "axes.grid": True,
        "grid.color": "#e7eef2",
        "figure.facecolor": "white",
        "axes.unicode_minus": False,
    }
)
P = ROOT / "figures"
rows = load("all.json")
s = load("summary.json")
extra = load("extra.json")


def finish(fig, name, title, subtitle, top=0.78):
    fig.subplots_adjust(top=top)
    fig.text(0.058, 0.964, title, fontsize=17, color=ink, weight="bold", va="top")
    fig.text(
        0.058,
        0.964 - 0.39 / fig.get_figheight(),
        subtitle,
        fontsize=10.6,
        color=muted,
        va="top",
    )
    fig.savefig(P / (name + ".png"), dpi=172, bbox_inches="tight", pad_inches=0.23)
    plt.close(fig)


def field(r):
    with np.load(ROOT / r["path"] / "fields.npz") as z:
        return z["u"][-1]


def im(ax, z):
    ax.grid(False)
    ax.imshow(z, cmap=cm, interpolation="bicubic")
    ax.set_axis_off()


def vec(group, key):
    return np.array([r[key] for r in group], float)


def basics():
    fig, axs = plt.subplots(1, 5, figsize=(14.2, 4.45))
    fig.subplots_adjust(left=0.057, right=0.986, wspace=0.08, bottom=0.19)
    for i, (r, ax) in enumerate(zip(s, axs)):
        im(ax, field(r))
        ax.set_title(
            f"{r['name']}    目标 {r['target']}   /   实测 {r['count']}",
            color=ink,
            pad=10,
        )
        ax.text(
            0.5,
            -0.105,
            f"损失 {r['loss']:.4f}    ·    留出 {r['hits']}/5",
            ha="center",
            transform=ax.transAxes,
            color=teal if r["robust"] else red,
        )
    finish(
        fig,
        "panel",
        "数量反演  /  五个独立会话选定的终场",
        "Schnakenberg     ·     96 × 96    /    T = 300    /    初值种子 731    ·    颜色按各图的 u 浓度范围独立归一，亮色表示高浓度。",
        0.702,
    )
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(12.5, 5.6))
    fig.subplots_adjust(left=0.075, right=0.975, wspace=0.26, bottom=0.14)
    ax.plot([8, 31], [8, 31], ls="--", c=muted, label="精确命中")
    ax.fill_between(
        [8, 31], [7.2, 27.9], [8.8, 34.1], color="#e2f2ed", label="数量容差 ±10%"
    )
    ax.plot(
        vec(s[:5], "target"),
        vec(s[:5], "count"),
        "-o",
        lw=2.3,
        c=blue,
        label="探索初值",
    )
    for r in s[:5]:
        ax.text(
            r["target"] + 0.15, r["count"] + 1, f"{r['count']}", color=blue, ha="center"
        )
    ax.set(
        xlabel="目标数量",
        ylabel="实际亮斑数",
        xticks=[10, 15, 20, 25, 30],
        ylim=(6, 33),
        xlim=(8, 32),
    )
    ax.legend(frameon=False, loc="upper left")
    for i, r in enumerate(s[:5]):
        for k, v in enumerate(r["hold_counts"]):
            bx.scatter(i + (k - 2) * 0.074, v, s=45, c=colors[i], alpha=0.83)
        bx.plot([i - 0.28, i + 0.28], [r["target"]] * 2, c=ink, lw=2)
        bx.text(i, 6.9, f"{r['hits']}/5", color=colors[i], ha="center", weight="bold")
    bx.set(
        xticks=range(5),
        xticklabels=list("ABCDE"),
        xlabel="任务编号",
        ylabel="五个留出初值的亮斑数",
        ylim=(5.9, 32),
    )
    finish(
        fig,
        "counts",
        "目标数量与泛化表现",
        "左图为单一探索初值。右图短线表示目标，圆点表示每次独立复验，底部为数量及形态联合达标次数。",
    )
    fig, axes = plt.subplots(2, 4, figsize=(14.6, 7.1))
    fig.subplots_adjust(left=0.06, right=0.985, wspace=0.28, hspace=0.43, bottom=0.08)
    for a, r in zip(axes.flat, s):
        tr = [x for x in rows if x["name"] == r["name"] and x["role"] == "search"]
        a.plot(
            vec(tr, "idx"), vec(tr, "loss"), color="#bed0da", lw=0.9, marker=".", ms=4
        )
        bad = [x for x in tr if x["flagged"]]
        a.scatter(vec(bad, "idx"), vec(bad, "loss"), c=red, marker="x", s=22, zorder=4)
        a.step(vec(tr, "idx"), vec(tr, "best_clean"), where="post", lw=2, color=teal)
        a.set_title(f"{r['name']}    /    最低 {r['best_loss']:.4f}", loc="left")
        a.set_yscale("log")
        a.set(
            xlim=(0, 31),
            xticks=[1, 10, 20, 30],
            ylim=(0.008, 1.25),
            yticks=[0.01, 0.1, 1],
            yticklabels=["0.01", "0.1", "1"],
        )
        a.minorticks_off()
    finish(
        fig,
        "loss",
        "各任务损失随探索次数变化",
        "横轴为原始探索顺序，纵轴为对数刻度。浅色点线为当次损失，红叉为离散异常，深绿阶梯为无异常历史最低。不同目标分别评价。",
        0.795,
    )
    fig, axes = plt.subplots(2, 4, figsize=(14.6, 6.5))
    fig.subplots_adjust(left=0.06, right=0.985, wspace=0.28, hspace=0.43, bottom=0.08)
    for a, r in zip(axes.flat, s):
        tr = [x for x in rows if x["name"] == r["name"] and x["role"] == "search"]
        for k, c in zip("abd", (teal, blue, red)):
            v = vec(tr, k)
            if k == "d":
                v /= 40
            a.plot(vec(tr, "idx"), v, color=c, marker=".", ms=3.9, lw=1.1)
        a.set_title(r["name"], loc="left")
        a.set(xlim=(0, 31), xticks=[1, 10, 20, 30], ylim=(0, 1.9))
    finish(
        fig,
        "paths",
        "八个任务的参数轨迹",
        "横轴为探索次数。青色为 a，蓝色为 b，红色为 d / 40。模型选择范围与算法，算法或模型提供试验点。",
        0.78,
    )
    fig, ax = plt.subplots(figsize=(11.5, 5.4))
    fig.subplots_adjust(left=0.07, bottom=0.14, right=0.99)
    for i, r in enumerate(s):
        hs = [
            x
            for x in rows + extra
            if x["name"] == r["name"] and x["role"] == "holdout" and "exclude" not in x
        ]
        hs.sort(key=lambda v: v["seed"])
        for j, h in enumerate(hs):
            ax.scatter(
                i + 0.078 * (j - 2),
                h["loss"],
                c=teal if h["qualified"] else red,
                s=38,
                zorder=3,
            )
        ax.hlines(r["mean"], i - 0.27, i + 0.27, color=ink, lw=1.7)
        ax.scatter(
            i,
            r["loss"],
            marker="D",
            s=44,
            facecolor="white",
            edgecolor=blue,
            lw=1.6,
            zorder=4,
        )
        ax.text(i, 0.308, f"{r['hits']}/5", ha="center", weight="bold")
    ax.set(
        xticks=range(8),
        xticklabels=[r["name"] for r in s],
        ylabel="损失",
        ylim=(0, 0.33),
    )
    ax.axvline(4.5, color=muted, ls=":")
    finish(
        fig,
        "robust",
        "锁定候选在新初值下的损失",
        "空心菱形为探索值，短线为五次均值。绿点联合达标，红点未达标。虚线右侧为图像任务，其中 m2 使用独立补算。",
    )


def image_panel():
    fig, axs = plt.subplots(2, 3, figsize=(10.5, 7.85))
    fig.subplots_adjust(left=0.07, right=0.985, bottom=0.095, hspace=0.085, wspace=0.05)
    for i, r in enumerate(s[5:]):
        name = r["name"]
        im(axs[0, i], np.asarray(Image.open(ROOT / "targets" / (name + ".png"))))
        im(axs[1, i], field(r))
        axs[0, i].set_title(f"{name}    ·    目标 {r['target']} 斑")
        axs[1, i].text(
            0.5,
            -0.098,
            f"反演 {r['count']} 斑   /   损失 {r['loss']:.4f}",
            ha="center",
            transform=axs[1, i].transAxes,
        )
    finish(
        fig,
        "images",
        "盲图反演  /  上排为目标，下排为反演终场",
        "原图仅含灰度像素。为便于比较，展示时各幅使用相同色带独立缩放。m2 为格式核验失败后审计的候选。",
        0.815,
    )


def wave():
    raw = [
        r
        for r in rows
        if r["role"] == "search" and r["name"] == "map" and not r["flagged"]
    ]
    pts = list({(r["a"], r["b"], r["d"]): r for r in raw}.values())
    clean = [r for r in pts if r["theory"] and r["count"] >= 2 and r["impurity"] <= 0.1]
    line = sorted(
        [r for r in pts if r["a"] == 0.1 and r["b"] == 1], key=lambda r: r["d"]
    )
    write("map_clean", pts)
    fig, axs = plt.subplots(1, 3, figsize=(13.8, 5))
    fig.subplots_adjust(left=0.067, right=0.98, bottom=0.15, wspace=0.23)
    for key, ax in zip("abd", axs):
        for ls, c, marker in [(pts, "#c1cdd6", "o"), (clean, teal, "o")]:
            ax.scatter(
                vec(ls, key),
                vec(ls, "count"),
                c=c,
                s=48,
                alpha=0.8,
                marker=marker,
                edgecolors="white",
                lw=0.5,
            )
        if key == "d":
            ax.plot(vec(line, "d"), vec(line, "count"), c=red, marker=".", lw=1.5)
        ax.set(xlabel=key, ylim=(-1, 20))
        ax.yaxis.set_major_locator(MaxNLocator(integer=True, nbins=5))
    axs[0].set_ylabel("合格亮斑数")
    finish(
        fig,
        "scatter",
        "参数与数量  /  单因素切片和探索样本",
        "仅研究一，排除离散异常并按参数去重。青色为有理论预测的低杂质圆斑场，灰色为其余场。红线只连接 a = 0.1、b = 1 的实测点。",
        0.745,
    )
    x = vec(clean, "theory")
    y = vec(clean, "dct")
    n = vec(clean, "count")
    cells = vec(clean, "cells")
    alpha = cells @ n / (cells @ cells)
    loo = np.array(
        [(cells @ n - i * j) / (cells @ cells - i * i) * i for i, j in zip(cells, n)]
    )
    summary = dict(
        total=len(pts),
        kept=len(clean),
        rho_wave=float(spearmanr(x, y).statistic),
        rho_count=float(spearmanr(x, n).statistic),
        rho_nn=float(spearmanr(x, vec(clean, "nn")).statistic),
        ape=float(np.median(abs(y / x - 1))),
        alpha=alpha,
        mae=float(np.mean(abs(cells - n))),
        mae_loo=float(np.mean(abs(loo - n))),
        mae_constant=float(np.mean(abs(n - (n.sum() - n) / (len(n) - 1)))),
    )
    (ROOT / "wave.json").write_text(dump(summary))
    print(summary)
    fig, (a, b) = plt.subplots(1, 2, figsize=(12, 5.55))
    fig.subplots_adjust(left=0.075, right=0.98, wspace=0.24, bottom=0.15)
    a.plot([9, 19], [9, 19], ls="--", c=muted)
    a.scatter(x, y, s=52, c=blue, alpha=0.82)
    a.set(
        xlabel="有限域最快增长波长", ylabel="终场 DCT 波长", xlim=(9, 19), ylim=(9, 19)
    )
    b.scatter(cells, n, c=teal, s=50, alpha=0.78)
    xx = np.linspace(4, 14)
    b.plot(xx, xx, ls="--", c=muted, label="每波长方格一斑")
    b.plot(xx, xx * alpha, c=red, label=f"通过原点拟合，系数 {alpha:.2f}")
    b.set(xlabel="区域面积 / 理论波长平方", ylabel="实际亮斑数")
    b.legend(frameon=False, loc="upper left", fontsize=9)
    finish(
        fig,
        "wavelength",
        "线性理论能预测到什么程度？",
        f"研究一筛选后 n = {len(clean)} 个不同参数。左图虚线表示波长相等，右图两条线都是经验计数模型。重合点可能遮挡。",
    )
    fig, (a, b) = plt.subplots(1, 2, figsize=(11.4, 5.25), sharey=True)
    fig.subplots_adjust(left=0.075, right=0.98, bottom=0.19, wspace=0.14)
    data = load("contrast/summary.json")
    for i, ax in enumerate((a, b)):
        u, v = data[i * 2 : i * 2 + 2]
        for k in range(5):
            ax.plot(
                [0, 1],
                [u[k]["count"], v[k]["count"]],
                color=colors[k],
                marker="o",
                lw=1.5,
                alpha=0.85,
            )
        ax.set(
            xticks=[0, 1],
            xticklabels=[
                f"{group[0]['parent'][:6]}…\n波长 {group[0]['theory']:.3f}"
                for group in [u, v]
            ],
            xlim=(-0.3, 1.3),
            ylim=(10, 20),
        )
        ax.set_title(["更短波长，反而更少", "相同理论波长，数量不同"][i], loc="left")
    a.set_ylabel("亮斑数")
    finish(
        fig,
        "contrasts",
        "两个反例的独立配对复算",
        "每条线使用同一初值种子，横轴标签为模型实验编号前缀。五对结果均保留，重合线段可查原始表格。",
        0.71,
    )


if __name__ == "__main__":
    basics()
    image_panel()
    wave()
