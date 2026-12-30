import os

import numpy as np

from phase5.core import R, load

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
        "axes.titleweight": "medium",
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
P = R / "figures"
P.mkdir(exist_ok=True)


def end(fig, key, title, sub):
    fig.text(
        0.02, 1 + 0.30 / fig.get_figheight(), title, ha="left", weight="bold", size=17
    )
    fig.text(0.02, 1.0, sub, ha="left", fontsize=10, color="#486578")
    if key == "hold":
        fig.text(0.64, 1.0, r"$R=\bar L+0.5\,\sigma_L$", fontsize=11)
    fig.tight_layout(
        pad=1.15,
        h_pad=3.1 if key in ("scale", "atlas", "dense", "cases", "actions") else 1.5,
        w_pad=1.4,
    )
    fig.savefig(P / (key + ".png"), bbox_inches="tight", dpi=175, pad_inches=0.22)
    plt.close(fig)


from phase5.results import names, select, T, pairs
from matplotlib.ticker import PercentFormatter
from matplotlib.lines import Line2D
import matplotlib as mpl
import csv

colors = ["#63758b", "#c2943d", "#2664b2", "#bd4960", "#008571", "#714fa6"]
labels = [f"M{i} {names[i]}" for i in range(1, 7)]
methods = range(1, 7)
ink = "#18344b"


def labels_m(ax):
    ax.set_xticks(range(6), [f"M{i}" for i in methods])


def legend(a, cols=3):
    a.legend(
        handles=[
            Line2D([], [], label=l, color=c, lw=3) for c, l in zip(colors, labels)
        ],
        frameon=False,
        ncol=cols,
        fontsize=9,
    )


def read(name):
    return list(
        csv.DictReader((R / "tables" / f"{name}.csv").open(encoding="utf-8-sig"))
    )


def results():
    z = load("tables/analysis.json")
    global data, bud, avr, delta
    data = z["data"]
    bud = {(x["group"], x["m"], x["i"]): x for x in z["budget"]}
    avr = {(x["group"], x["m"]): x for x in z["summary"]}
    delta = {(x["group"], x["left"], x["right"], x["key"]): x for x in z["paired"]}


def performance():
    fig, a = plt.subplots(figsize=(12, 3.6))
    a.axis("off")
    cols = [
        "方法",
        "推荐损失 ↓",
        "联合达标 ↑",
        "精确计数 ↑",
        "留出风险 ↓",
        "留出达标 ↑",
        "历史最小 ↓",
        "曲线均值 ↓",
        "首次等待 ↓",
    ]
    a.set_xlim(0, 10)
    a.set_ylim(0, 7.15)

    def row(i, vals):
        for j, x in enumerate(vals):
            a.text(
                0.07 if not j else j + 1.31,
                6.55 - i,
                x,
                ha="center" if j else "left",
                va="center",
                weight="bold" if not j or not i else "normal",
                color=colors[i - 1] if not j and i else ink,
                fontsize=11,
            )

    row(0, cols)
    fields = ["loss", "hit", "exact", "risk", "hold_hit", "best", "auc", "wait"]
    for i in methods:
        if i % 2:
            a.axhspan(6.05 - i, 7.05 - i, color="#f0f5f8")
        vals = []
        for j, k in enumerate(fields):
            v = avr["all", i][k]
            rate = k in ("hit", "exact", "hold_hit")
            vals.append(
                f"{v:.1%}" if rate else f"{v:.2f}" if k == "wait" else f"{v:.4f}"
            )
            if v == (max if rate else min)(avr["all", q][k] for q in methods):
                a.add_patch(
                    mpl.patches.Rectangle(
                        (j + 1.85, 6.13 - i), 0.91, 0.84, color="#ccefe3"
                    )
                )
        row(i, [labels[i - 1]] + vals)
    end(
        fig,
        "overview",
        "六种方法在相同求解上限下的表现",
        "十个目标等权汇总，绿底标注该列最优观察值。未达标的首次等待按 24 次计，精确计数只检查数量与有效性。",
    )
    for k, title, ylabel in [
        ("best", "相同预算下，搜索能找到多低的损失？", "历史最低有效损失"),
        ("ever", "相同预算下，有多少搜索至少达标一次？", "累计联合达标率"),
    ]:
        fig, ax = plt.subplots(1, 3, figsize=(13, 4.2), sharey=True)
        for a, g, t in zip(
            ax, ["all", "number", "image"], ["全部目标", "指定数量", "目标图片"]
        ):
            for i in methods:
                a.plot(
                    range(1, 25),
                    [bud[g, i, j][k] for j in range(1, 25)],
                    color=colors[i - 1],
                    marker=["o", "v", "s", "d", "^", "P"][i - 1],
                    ms=4,
                    markevery=(3, 4),
                    lw=2,
                )
            a.set_title(t)
            a.set_xticks([1, 4, 8, 12, 16, 20, 24])
            a.set_xlabel("允许的 PDE 求解次数")
            if k == "ever":
                a.yaxis.set_major_formatter(PercentFormatter(1))
                a.set_ylim(-0.02, 1.04)
            else:
                a.set_yscale("log")
                a.yaxis.set_major_formatter(mpl.ticker.StrMethodFormatter("{x:g}"))
        ax[0].set_ylabel(ylabel)
        legend(ax[0], 2)
        end(
            fig,
            k,
            title,
            "逐目标平均。提前停止后维持最后观测值。"
            + (
                "纵轴取对数，尚无有效点时记 1。"
                if k == "best"
                else "按搜索历史计，最终推荐的联合达标率另列。"
            ),
        )
    fig, ax = plt.subplots(1, 2, figsize=(12, 4))
    for a, g, t in zip(
        ax, ["number", "image"], ["数量任务  ·  各 16 场", "图片任务  ·  各 18 场"]
    ):
        a.set_title(t)
        a.set_ylabel("最终推荐损失")
        for i in methods:
            y = np.array(
                [
                    x["loss"]
                    for x in select(data, i, "ABCD" if g == "number" else "uvwxyz")
                ]
            )
            c = colors[i - 1]
            a.boxplot(
                y,
                positions=[i - 1],
                widths=0.56,
                patch_artist=True,
                showfliers=False,
                boxprops={"fc": c, "alpha": 0.20},
                medianprops={"color": c, "lw": 2},
            )
            a.scatter(
                i - 1 + np.linspace(-0.19, 0.19, len(y)), y, s=19, color=c, alpha=0.78
            )
        labels_m(a)
    end(
        fig,
        "loss",
        "同一方法在不同重复中的波动",
        "每点一场，包含所有失败。中线为中位数，箱体覆盖中间 50%，须延伸至 1.5 倍四分位距内的最远点。",
    )
    fig, ax = plt.subplots(1, 3, figsize=(12, 4.2))
    for a, k, t in zip(
        ax, ["loss", "hit", "risk"], ["推荐损失", "推荐联合达标率", "留出风险"]
    ):
        for m in methods:
            a.plot(
                [0, 1, 2],
                [avr[g, m][k] for g in ["low", "mid", "high"]],
                color=colors[m - 1],
                linewidth=2,
                marker="o",
            )
        if k == "hit":
            a.yaxis.set_major_formatter(PercentFormatter(1))
            a.set_ylim(-0.02, 1.04)
        a.set_xticks([0, 1, 2], ["稀疏", "中等", "密集"])
        a.set_title(t)
    fig.legend(
        handles=[
            Line2D([], [], label=lab, color=c, lw=3) for lab, c in zip(labels, colors)
        ],
        loc="upper center",
        bbox_to_anchor=(0.5, 0.018),
        ncol=6,
        frameon=False,
    )
    end(
        fig,
        "density",
        "密度与反演表现",
        "稀疏组 A、u、v，中等组 B、w、x，密集组 C、D、y、z。每组目标构成不同，折线仅辅助阅读。",
    )


def paired():
    fig, ax = plt.subplots(1, 3, figsize=(12.7, 3.6), sharey=True)
    for a, k, t in zip(
        ax,
        ["loss", "hit", "risk"],
        ["推荐损失差  ·  左侧更好", "联合达标率差  ·  右侧更好", "风险差  ·  左侧更好"],
    ):
        a.axvline(0, color="#6c8698", ls="--")
        for i, (l, r) in enumerate(pairs):
            p = delta["all", l, r, k]
            a.hlines(3 - i, p["lower"], p["upper"], color=colors[l - 1], lw=3)
            a.scatter(
                p["delta"], 3 - i, color=colors[l - 1], s=65, ec="white", zorder=3
            )
        a.set_ylim(-0.6, 3.6)
        a.set_title(t, fontsize=11)
        a.set_yticks(range(3, -1, -1), [f"M{l} − M{r}" for l, r in pairs])
        if k == "hit":
            a.xaxis.set_major_formatter(PercentFormatter(1, 0))
    end(
        fig,
        "pairs",
        "配对效应及不确定性",
        "同目标、同重复先相减，按目标聚类重抽 10 000 次，横线为描述性 95% 百分位区间。",
    )
    fig, ax = plt.subplots(1, 3, figsize=(12, 4.2))
    for a, k, t in zip(
        ax,
        ["clean_share", "auc", "hold_hit"],
        ["无告警低杂质成斑比例", "累计最小损失的阶梯均值", "换初值联合达标率"],
    ):
        for i, (m, l) in enumerate([(4, 5), (3, 6)]):
            for j, task in enumerate(T):
                v = [avr[task, r][k] for r in [m, l]]
                off = 0.18 * (j - 4.5) / 5
                a.plot(
                    [i * 2 + off, i * 2 + 1 + off],
                    v,
                    color=colors[l - 1],
                    alpha=0.26,
                    marker=".",
                    lw=1,
                )
            a.plot(
                [i * 2, i * 2 + 1],
                [avr["all", r][k] for r in [m, l]],
                color=colors[l - 1],
                lw=3,
                marker="o",
            )
        a.set_xticks(range(4), ["M4", "M5", "M3", "M6"])
        a.set_title(t, fontsize=11)
        if k != "auc":
            a.yaxis.set_major_formatter(PercentFormatter(1))
    end(
        fig,
        "prior",
        "提供同一套数学先验，哪些指标发生变化？",
        "浅线为各目标，粗线为十目标均值。先验同时包含失稳条件、增长率门槛与经验预测排序。",
    )
    fig, ax = plt.subplots(1, 2, figsize=(11, 4))
    for a, k, t in zip(ax, ["risk", "hold_hit"], ["留出风险", "留出联合达标率"]):
        for m in methods:
            Y = [avr[s, m][k] for s in T]
            a.scatter(
                m - 1 + np.linspace(-0.2, 0.2, 10),
                Y,
                color=colors[m - 1],
                s=23,
                alpha=0.56,
            )
            a.hlines(avr["all", m][k], m - 1.33, m - 0.67, color=ink, lw=3)
        a.set_title(t)
        labels_m(a)
    ax[1].yaxis.set_major_formatter(PercentFormatter(1))
    end(
        fig,
        "hold",
        "更换随机初值后的推荐质量",
        r"每点一个目标，横杠表示目标等权均值。每个推荐使用五个配对新种子。",
    )
    fig, ax = plt.subplots(1, 3, figsize=(12.5, 4.25))
    for a, k, t in zip(
        ax,
        ["n", "elapsed", "cny"],
        ["实际探索 PDE 数", "搜索耗时 / 秒", "API 估算费用 / 元"],
    ):
        for m in methods:
            a.scatter(
                avr["all", m][k],
                avr["all", m]["loss"],
                s=76,
                c=colors[m - 1],
                edgecolor="white",
            )
            a.annotate(
                "M" + str(m),
                (avr["all", m][k], avr["all", m]["loss"]),
                xytext={
                    1: (5, -9),
                    2: (-20, 6),
                    3: (5, 5),
                    4: (5, 5),
                    5: (5, 5),
                    6: (5, 5),
                }[m],
                textcoords="offset points",
                color=colors[m - 1],
                weight="bold",
            )
        a.set_xlabel(t)
        a.margins(x=0.22, y=0.16)
    ax[0].set_ylabel("推荐损失")
    end(
        fig,
        "cost",
        "达到这些结果使用了多少资源？",
        "按目标平均的单场成本。耗时包含并发负载和模型等待，排除人工暂停。传统方法无 API 开销。",
    )


def field(ax, u, title, high):
    ax.imshow(u, cmap=cm, vmin=0, vmax=high, interpolation="bicubic")
    ax.axis("off")
    ax.set_title(title, fontsize=10)


def raw(r):
    with np.load(R / r["path"] / "end.npz") as x:
        return x["u"]


def atlas():
    key = load("private/key.json")
    for repeat in [1, 2, 3]:
        fig, ax = plt.subplots(6, 7, figsize=(14.6, 12.7))
        for row, t in zip(ax, "uvwxyz"):
            z = [key[t]] + [
                next(x for x in select(data, m, t) if x["rep"] == repeat)
                for m in methods
            ]
            U = [raw(r) if r.get("path") else None for r in z]
            high = max(u.max() for u in U if u is not None)
            for i, (a, r, u) in enumerate(zip(row, z, U)):
                if u is None:
                    a.axis("off")
                    a.text(0.5, 0.5, "无推荐", ha="center")
                    continue
                title = (
                    f"{t}   目标  {r['f']['count']} 斑"
                    if not i
                    else f"M{i}    {r['N']} 斑   {r['loss']:.3f}"
                )
                field(a, u, title, high)
                a.title.set_color(ink if not i or r["hit"] else "#ba3a34")
        end(
            fig,
            "atlas" + str(repeat),
            f"六幅独立目标的反演结果     /     第 {repeat} 次重复",
            "原始浓度场，逐行共享 0 到该行最大值的色标。标题标出实测斑数和特征损失，红字表示未达联合标准。",
        )
    fig, ax = plt.subplots(4, 6, figsize=(13, 8.75))
    for row, t in zip(ax, "ABCD"):
        z = [next(x for x in select(data, m, t) if x["rep"] == 1) for m in methods]
        U = [raw(r) if r.get("path") else None for r in z]
        hi = max(u.max() for u in U if u is not None)
        for m, (a, x, u) in enumerate(zip(row, z, U), 1):
            if u is None:
                a.axis("off")
                continue
            field(a, u, f"{t}   M{m}    {x['N']} 斑   {x['loss']:.3f}", hi)
            a.title.set_color(ink if x["hit"] else "#ba3a34")
    end(
        fig,
        "dense",
        "指定数量任务的真实推荐结果",
        "自上而下依次为 10、15、18、20 斑目标。统一展示第 1 次重复，每行共用浓度范围，红字表示未达联合标准。",
    )


def tracks():
    fig, ax = plt.subplots(2, 3, figsize=(12.5, 7))
    for m, a in enumerate(ax.flat, 1):
        f = load(f"runs/D1M{m}/final.json")
        r = f["rows"]
        x, y, d = np.array([x["theta"] for x in r]).T
        a.plot(x, y, color="#ced7e1", lw=0.9)
        for i, p in enumerate(r):
            a.scatter(
                x[i],
                y[i],
                s=12 + 1.2 * d[i],
                marker="x" if p["flag"] else "o",
                c=i + 1,
                vmin=1,
                vmax=24,
                cmap="viridis",
                zorder=2,
            )
        if f["index"]:
            j = f["index"] - 1
            a.scatter(x[j], y[j], s=180, fc="none", ec="#c63748", lw=1.6)
        a.set(xlim=(0, 0.42), ylim=(0.54, 1.86), xlabel="$a$", ylabel="$b$")
        a.set_title(labels[m - 1], color=colors[m - 1])
    end(
        fig,
        "tracks",
        "同一个 20 斑任务，参数搜索走向何处？",
        "第 1 次重复，紫色到黄色为求解顺序，面积随扩散比 d 增加。叉号为离散告警或失败，红圈为实际推荐。",
    )


def actions():
    r = load("runs/D1M5/final.json")["rows"]
    fig = plt.figure(figsize=(12, 6.1))
    g = fig.add_gridspec(2, 5, height_ratios=[1.38, 1])
    a = fig.add_subplot(g[0, :])
    for lo, hi, label in [
        (1, 6, "全域尝试"),
        (7, 12, "降低 b 与 d"),
        (13, 18, "越界后修正"),
        (19, 24, "细分局部区域"),
    ]:
        a.text((lo + hi) / 2, 21, label, ha="center", color=ink)
        a.axvline(lo - 0.5, color="#c9d9e3")
    for x in r:
        a.scatter(
            x["i"],
            x["N"],
            color=colors[4] if x["hit"] else colors[3] if x["flag"] else colors[0],
            s=62,
            marker="x" if x["flag"] else "o",
        )
    a.axhline(20, color=ink, ls="--")
    a.set(
        xticks=range(1, 25),
        ylim=(8, 22.3),
        xlim=(0.5, 24.5),
        ylabel="实际数量",
        xlabel="PDE 求解序号",
    )
    q = [r[i - 1] for i in [1, 5, 10, 15, 21]]
    high = max(raw(x).max() for x in q)
    for j, x in enumerate(q):
        a = fig.add_subplot(g[1, j])
        field(a, raw(x), f"#{x['i']}    {x['N']} 斑    损失 {x['loss']:.4f}", high)
    end(
        fig,
        "actions",
        "一次有实测反馈的调整    /    D1M5",
        "虚线为 20 斑目标。绿色为联合达标，灰色为未达标，红叉为告警。模型最终提交第 21 点。",
    )


def cases():
    fig, ax = plt.subplots(2, 4, figsize=(11, 5.7))
    for row, t, n in zip(ax, "vx", ["v2M5", "x1M4"]):
        x = load("runs/" + n + "/final.json")
        r = x["rows"]
        from phase5.trial import best

        q = [
            load("private/key.json")[t],
            r[x["index"] - 1],
            best(r),
            load(f"hold/{n}/0/m.json"),
        ]
        hi = max(raw(z).max() for z in q)
        for a, z, title in zip(
            row, q, ["目标 " + t, n + " 推荐", "门槛优先最优", "留出种子 1"]
        ):
            field(a, raw(z), title + "   " + str(z["f"]["count"]) + " 斑", hi)
    end(
        fig,
        "cases",
        "搜索到合格图案与最终选中它，是两项能力",
        "上排是一场主动提前提交的搜索。下排推荐误差为 2/13，超过 15% 门槛，且历史中已有合格图案。",
    )


if __name__ == "__main__":
    results()
    performance()
    paired()
    atlas()
    tracks()
    actions()
    cases()
