import os

import numpy as np
from PIL import Image

from phase4.core import R, load

os.environ["MPLCONFIGDIR"] = str(R / ".mpl")
import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.font_manager import fontManager

fontManager.addfont("/System/Library/Fonts/PingFang.ttc")
plt.rcParams.update(
    {
        "font.family": ["DejaVu Sans", "PingFang HK", "Hiragino Sans GB"],
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": "#b6c6d3",
        "axes.titleweight": "bold",
        "axes.titlecolor": "#18344b",
        "text.color": "#18344b",
        "axes.labelcolor": "#18344b",
        "font.size": 10,
        "axes.grid": True,
        "grid.color": "#e7eff2",
        "axes.axisbelow": True,
    }
)
cm = LinearSegmentedColormap.from_list(
    "u", ["#061936", "#124e74", "#078e99", "#76d6bb", "#ffda70", "#fff7be"]
)
colors = ["#617997", "#c95639", "#009481"]
labels = ["原策略", "波长辅助", "新式辅助"]
P = R / "figures"
P.mkdir(exist_ok=True)
names = "qts pxr".replace(" ", "")


def end(fig, key, title, sub):
    fig.text(
        0.02, 1 + 0.30 / fig.get_figheight(), title, ha="left", weight="bold", size=17
    )
    fig.text(0.02, 1.0, sub, ha="left", fontsize=10, color="#486578")
    fig.tight_layout(
        pad=1.15,
        h_pad=3.1 if key in ("scale", "alias", "atlas", "dense") else 1.5,
        w_pad=1.4,
    )
    fig.savefig(P / (key + ".png"), bbox_inches="tight", dpi=175, pad_inches=0.22)
    plt.close(fig)


def pic(ax, path, title):
    ax.imshow(Image.open(R / path), cmap=cm, vmin=0, vmax=255)
    ax.axis("off")
    ax.set_title(title, size=10)


def target(n):
    return "blind/" + n + ".png"


def img(r):
    return r["path"] + "/u.png"


def det(n):
    return load("locks/B" + n + ".json")["selected"]["rows"][0]


def figs():
    fig, ax = plt.subplots(3, 6, figsize=(14, 8.65))
    for i, n in enumerate(names):
        b = det(n)
        c = load("hold/" + n + "/C/0/m.json")
        a = load("private/pool.json")[load("private/key.json")[n]["index"]]
        pic(ax[0, i], target(n), f"{n}   目标 {a['N']} 斑")
        pic(ax[1, i], img(b), f"B   {b['N']} 斑   SSIM {b['ssim']:.3f}")
        pic(ax[2, i], img(c), f"C   {c['N']} 斑   损失 {c['loss']:.3f}")
    end(
        fig,
        "atlas",
        "六幅盲图的反演结果",
        "第一行为目标。第二行为同一扰动的确定性候选。第三行为鲁棒候选在首个新初值 650001 的结果。各场单独归一化，亮色为高浓度。",
    )
    fig, ax = plt.subplots(2, 4, figsize=(12, 6.5))
    for a, n in zip(ax, ["x", "p"]):
        b = det(n)
        for j, (path, title) in enumerate(
            [
                (target(n), n + "  目标"),
                (img(b), "确定性反演"),
                (f"hold/{n}/A/0/u.png", "原参数 · 新初值"),
                (f"hold/{n}/B/0/u.png", "反演参数 · 新初值"),
            ]
        ):
            pic(a[j], path, title)
    end(
        fig,
        "alias",
        "相似图案可以对应不同参数",
        "左两列使用生成扰动，右两列统一换用 650001。每列显示真实浓度栅格，独立归一化。",
    )
    fig, ax = plt.subplots(2, 5, figsize=(12, 5.2))
    for aa, n in zip(ax, ["q", "p"]):
        for a, L in zip(aa, [20, 30, 40, 50, 60]):
            r = load(f"scale/{n}/{L}/0/m.json")
            pic(a, img(r), f"B{n}    L={L}    N={r['N']}")
    end(
        fig,
        "scale",
        "区域尺度改变时的计数",
        "两行各固定一组动力学参数。每幅画面填满对应方域，空间步长相同，扰动种子 690001。",
    )
    fig, ax = plt.subplots(2, 3, figsize=(10, 7.7))
    for a, path, t in zip(
        ax.flat,
        [
            "high/f8/0",
            "diag/f8/0",
            "diag/r/0",
            "high/time/0/300",
            "high/time/0/600",
            "high/time/2/300",
        ],
        [
            "同参数 · 初值 3200002",
            "同参数 · 初值 710001",
            "另一参数 · 初值 720011",
            "短波点 · T=300",
            "短波点 · T=600",
            "原盒专项 · T=300",
        ],
    ):
        r = load(path + "/m.json")
        pic(a, img(r), t + f"  /  {r['N']} 斑")
    end(
        fig,
        "dense",
        "短波、成斑和高计数是不同条件",
        "上排左、中为同一组参数的两种扰动。下排左、中为同一轨迹的两个时刻。计数仅统计筛选后的亮圆斑。",
    )
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.5))
    h = load("hold_stats.json")
    for i, m in enumerate("ABC"):
        x = np.arange(6) + 0.23 * (i - 1)
        ax[0].bar(
            x,
            [h[n][m]["risk"] for n in names],
            0.21,
            color=colors[i],
            label=["A 原始", "B 确定性", "C 鲁棒"][i],
        )
        for j, n in enumerate(names):
            ax[0].text(
                x[j], h[n][m]["risk"] + 0.002, str(h[n][m]["hits"]), ha="center", size=8
            )
    ax[0].legend(ncol=3, frameon=False, loc="upper left")
    ax[0].set(xticks=range(6), xticklabels=list(names), ylim=(0, 0.12), ylabel="风险")
    for j, n in enumerate(names):
        c = h[n]["CA"]
        lo, hi = c["riskCI"]
        ax[1].plot([lo, hi], [j, j], lw=2, color=colors[0])
        ax[1].scatter(c["risk"], j, color=colors[2 if c["risk"] < 0 else 1])
    ax[1].axvline(0, c="#334966", ls="--")
    ax[1].set(
        yticks=range(6), yticklabels=list(names), xlabel="风险差 C − A（负值有利于 C）"
    )
    end(
        fig,
        "risk",
        "留出验证   /   每幅图 10 对新初值",
        "柱顶为联合达标次数。横线为配对重采样的 95% 区间。未根据留出表现重新选择。",
    )
    test = load("test.json")
    ok = [r for r in test if r["form"] and r["features"]]
    y = np.array([r["N"] for r in ok])
    pred = np.array([r["pred"] for r in ok]).T
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.6))
    for a, i, k in zip(ax, [0, 1], ["a", "b"]):
        for form in [False, True]:
            ls = [r for r in test if r["form"] == form]
            sc = a.scatter(
                [r["theta"][i] for r in ls],
                [r["theta"][2] for r in ls],
                c=[r["N"] for r in ls] if form else "#c6cfd7",
                cmap="viridis" if form else None,
                s=40,
                alpha=0.8,
                marker="o" if form else "x",
            )
        a.set(xlabel=k, ylabel="d")
    fig.colorbar(sc, ax=ax[1], label="实测 N")
    end(
        fig,
        "space",
        "独立测试   /   60 组参数的投影",
        "彩点为无告警、至少两斑、杂质不超过 10% 的样本，灰叉为其余。每个参数有两个种子，位置重叠。",
    )
    fig, ax = plt.subplots(1, 3, figsize=(13, 4.2))
    w = np.array([40 / np.sqrt(r["features"]["X"]) for r in ok])
    ax[0].scatter(w, y, c=colors[2], alpha=0.55)
    t = np.linspace(w.min(), w.max(), 150)
    ax[0].plot(t, 1.5542 * 1600 / t**2, c=colors[1])
    ax[0].set(xlabel="理论主波长", ylabel="实测数量")
    for i in (2, 3):
        ax[1].scatter(pred[i], y, color=colors[i - 1], alpha=0.6, label=labels[i - 1])
    ax[1].plot([6, 20], [6, 20], "--", color=colors[0])
    ax[1].set(xlabel="预测数量", ylabel="实测数量")
    ax[1].legend(frameon=False)
    values = np.mean(abs(pred - y), axis=1)
    bars = ax[2].bar(
        ["均值", "面积", "旧式", "新式"], values, color=["#a9bdd0", *colors]
    )
    ax[2].bar_label(bars, fmt="%.2f")
    ax[2].set(ylabel="平均绝对误差", ylim=(0, 5.4))
    end(
        fig,
        "fit",
        "理论尺度与条件计数预测",
        "独立测试的 28 个参数、56 个成斑样本。左图曲线为第三阶段经验式，中图虚线为理想预测。",
    )
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.5))
    for a, k in zip(ax, [10, 18]):
        for i in range(3):
            curves = []
            for j in [1, 2, 3]:
                rows = load(f"logs/pair{k}_{j}_{i}.rows.json")
                curves.append(
                    np.minimum.accumulate(
                        [r["loss"] if not r["flag"] else 1 for r in rows]
                    )
                )
            a.plot(
                range(1, 9),
                np.mean(curves, 0),
                color=colors[i],
                lw=2,
                marker="o",
                label=labels[i],
            )
        a.set(
            xlabel="累计 PDE 次数",
            ylabel="当前最小损失均值",
            title=f"目标 {k} 斑",
            yscale="log",
        )
        a.legend(frameon=False)
    end(
        fig,
        "paths",
        "相同求解预算下的搜索效率",
        "每条线为三次独立会话的平均轨迹。尚无无告警点时计 1。纵轴使用对数刻度。",
    )


if __name__ == "__main__":
    figs()
