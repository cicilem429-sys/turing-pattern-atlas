"""Matched tests. Each line connects the same target after averaging repeats."""

from phase6.art import load, plt, C, end, sub, np


def draw():
    z = load("analysis.json")
    a = {(r["suite"], r["m"], r["j"]): r for r in z["by"]}
    fig, axes = plt.subplots(1, 4, figsize=(13.6, 4.1))
    for i, (ax, k, title) in enumerate(
        zip(
            axes,
            ["loss", "ssim", "risk", "loss"],
            ["推荐损失", "空间 SSIM", "五初值风险", "推荐损失"],
        )
    ):
        if i < 3:
            ids = [0, 1, 5, 6, 10, 11]
            u, v = "primary", "unknown"
            names = ["已知", "未知"]
        else:
            ids = [15, 16, 17]
            u, v = "twin", "fine"
            names = ["标准图", "细图"]
        for b, m in enumerate(["A2", "B2"]):
            X = np.array([0, 1]) + b * 1.6
            Y = np.array([[a[g, m, j][k] for g in [u, v]] for j in ids])
            ax.plot(X, Y.T, c=C[b], alpha=0.39, lw=1, marker=".", ms=6)
            ax.plot(X, Y.mean(axis=0), c=C[b], lw=3, marker="o", ms=5)
        ax.set(
            xticks=[0, 1, 1.6, 2.6],
            xticklabels=names * 2,
            title=title,
            xlabel="A2                      B2",
        )
        ax.axvline(1.3, color=sub, ls=":", lw=0.7)
        ax.margins(x=0.12)
    end(
        fig,
        "16_transfer",
        "条件变化下的配对结果",
        "前三图为 6 幅目标的扰动对照，右图为 3 对不同精度生成的目标，均在标准网格反演。细线为每图三次均值，粗线为图间平均。",
    )


if __name__ == "__main__":
    draw()
