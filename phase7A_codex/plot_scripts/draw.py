from pathlib import Path
import os, tempfile

P = Path(__file__).resolve().parents[1]
os.environ.setdefault("MPLCONFIGDIR", tempfile.mkdtemp())
import csv, numpy as np, matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.font_manager import fontManager
from matplotlib.colors import ListedColormap
from matplotlib.patches import FancyBboxPatch

for f in [
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
]:
    if Path(f).exists():
        fontManager.addfont(f)
ink = "#142f49"
teal = "#007d70"
orange = "#bd5b30"
blue = "#385991"
plt.rcParams.update(
    {
        "font.family": [
            "DejaVu Sans",
            "PingFang HK",
            "Hiragino Sans GB",
            "Noto Sans CJK SC",
        ]
        if not Path("/System/Library").exists()
        else ["DejaVu Sans", "PingFang HK", "Hiragino Sans GB"],
        "text.color": ink,
        "axes.labelcolor": ink,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "pdf.fonttype": 42,
    }
)


def read(name):
    return list(
        csv.DictReader((P / "tables" / (name + ".csv")).open(encoding="utf-8-sig"))
    )


def end(fig, k, title, note):
    fig.text(0.02, 1.04, title, size=16, weight="bold")
    fig.text(0.02, 0.985, note, size=10)
    fig.tight_layout(pad=1.3)
    for t in ["png", "pdf"]:
        fig.savefig(
            P / "figures" / f"{k}.{t}", dpi=230, bbox_inches="tight", pad_inches=0.25
        )
    plt.close(fig)


z = read("jobs")
fig, axes = plt.subplots(1, 3, figsize=(12, 4))
for ax, key, title in zip(
    axes, ["loss", "ssim", "risk"], ["特征损失", "空间 SSIM", "留出风险"]
):
    for i, m in enumerate(["A2", "B2"]):
        Y = np.array(
            [
                [
                    np.mean(
                        [
                            float(r[key])
                            for r in z
                            if r["suite"] == s and r["method"] == m and int(r["j"]) == j
                        ]
                    )
                    for s in ["primary", "unknown"]
                ]
                for j in [0, 1, 5, 6, 10, 11]
            ]
        )
        X = np.arange(2) + i * 1.6
        ax.plot(X, Y.T, color=[blue, teal][i], alpha=0.34, marker=".", lw=1)
        ax.plot(X, Y.mean(0), color=[blue, teal][i], marker="o", lw=3)
    ax.set(
        xticks=[0, 1, 1.6, 2.6],
        xticklabels=["已知", "未知"] * 2,
        xlabel="A2                       B2",
        title=title,
    )
end(
    fig,
    "16_transfer",
    "隐藏目标初始扰动后，空间吻合度下降",
    "6 幅配对图，每图 3 次搜索。细线表示各图均值，粗线表示六图平均。风险另用五个留出种子。",
)
fig, axes = plt.subplots(1, 3, figsize=(12.6, 4))
a, b = np.meshgrid(np.linspace(0.02, 0.4, 300), np.linspace(0.6, 1.8, 300))
s = a + b
q = (b - a) / s
m = np.unique(np.add.outer(np.arange(14) ** 2, np.arange(14) ** 2)) * np.pi**2 / 1600
for ax, d in zip(axes, [10, 25, 50]):
    B = d * q - s * s
    ok = np.zeros_like(s, bool)
    for u in m:
        ok |= s * s - B * u + d * u * u < 0
    code = np.where(q >= s * s, 0, np.where(ok, 2, 1))
    ax.imshow(
        code,
        origin="lower",
        extent=[0.02, 0.4, 0.6, 1.8],
        aspect="auto",
        cmap=ListedColormap(["#f6c9a3", "#dbe5f0", teal]),
        vmin=0,
        vmax=2,
    )
    ax.contour(a, b, B - 2 * s * np.sqrt(d), levels=[0], colors=ink, linewidths=1)
    ax.set(title=f"d = {d}", xlabel="a", ylabel="b")
end(
    fig,
    "17_region",
    "Neumann 方形区域的线性失稳分区",
    "边长 40。橙色为动力学非渐近稳定，蓝灰为动力学稳定且无增长格点，绿色为经典图灵区。深线仅标连续带临界等式。",
)


def diagram(key, title, items, note):
    fig, ax = plt.subplots(figsize=(12, 4.1))
    ax.axis("off")
    for i, (h, t) in enumerate(items):
        x = [0.17, 0.5, 0.83, 0.83, 0.5, 0.17][i]
        y = 0.76 if i < 3 else 0.25
        c = blue if i < 3 else teal
        ax.add_patch(
            FancyBboxPatch(
                (x - 0.14, y - 0.16),
                0.28,
                0.32,
                boxstyle="round,pad=.007,rounding_size=.025",
                ec=c,
                fc=c + "0e",
                lw=1.4,
            )
        )
        ax.text(x, y + 0.065, h, ha="center", weight="bold", color=c, fontsize=13)
        ax.text(x, y - 0.06, t, ha="center", va="center", fontsize=10)
        if i in [0, 1, 3, 4]:
            v = 1 if i < 3 else -1
            ax.annotate(
                "",
                (x + v * 0.183, y),
                (x + v * 0.147, y),
                arrowprops={"arrowstyle": "->", "color": ink},
            )
        if i == 2:
            ax.annotate(
                "", (x, 0.425), (x, 0.59), arrowprops={"arrowstyle": "->", "color": ink}
            )
    end(fig, key, title, note)


diagram(
    "18_architecture",
    "PatternAgent 的任务与证据流",
    [
        ("输入", "网页、CLI、HTTP、Python"),
        ("任务配置", "通用合同或冻结实验面板"),
        ("DeepSeek", "依据历史选择函数及参数"),
        ("工具执行", "理论计算、选点、PDE 积分"),
        ("实测反馈", "特征、损失、告警回传模型"),
        ("核验与输出", "记录回执、锁定候选、独立复核"),
    ],
    "模型在第 3 至 5 个节点循环。实验面板限定工具集合，严格组由程序终选。来源为 agent.py、trial.py 与审计事件。",
)
diagram(
    "19_case",
    "第 04 号盲图的实际反演路径",
    [
        ("11 斑目标", "首轮 B2，扰动 6200004"),
        ("查询理论池", "history → prior → 预测筛选"),
        ("反馈后换策略", "首批 5 个点后调用 GP-EI"),
        ("局部细化", "围绕实测 11 斑候选调整"),
        ("锁定第 22 点", "11 斑，损失 0.00288"),
        ("独立留出", "5 次中 3 次联合达标"),
    ],
    "来自 primary_04_1_B2 的决策与五次留出。第 18 点有数值告警。",
)
diagram(
    "20_history",
    "六阶段研究如何推进",
    [
        ("一 · 实验闭环", "接入真实工具，发现虚构复验"),
        ("二 · 证据核验", "固定目标与候选，分离种子"),
        ("三 · 反演预试", "统一圆斑对象，拟合面积律"),
        ("四 · 数量模型", "引入谱量与分块验证"),
        ("五 · 六法比较", "发现整体差异与混杂因素"),
        ("六 · 独立消融", "盲图、同动作调度、敏感性"),
    ],
    "各阶段回答的问题不同。研究设计与证据来源见六阶段迭代表。",
)
fig, ax = plt.subplots(figsize=(9, 3.5))
for i, r in enumerate(
    r for r in read("contrasts") if r["suite"] == "primary" and r["contrast"] == "B2-B1"
):
    lo, hi, v = [float(r[k]) for k in ["lo", "hi", "delta"]]
    ax.hlines(-i, lo, hi, lw=3, color=blue)
    ax.scatter(v, -i, c=teal, s=75, zorder=3)
    ax.text(0.004, -i, f"{v:.5f}", va="center")
ax.axvline(0, ls=":", c=orange)
ax.set(
    yticks=[0, -1, -2],
    yticklabels=["含失败惩罚", "双方均推荐", "统一终选"],
    xlabel="B2 − B1 推荐损失差",
    xlim=(-0.15, 0.028),
    ylim=(-2.6, 0.6),
)
end(
    fig,
    "21_effect",
    "经验先验的估计收益随终选口径变化",
    "按 15 幅图配对重抽 20,000 次的 95% 区间。负值有利于 B2。后两行是事后敏感性检查。",
)
