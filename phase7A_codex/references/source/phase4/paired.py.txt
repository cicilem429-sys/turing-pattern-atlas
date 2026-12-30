import numpy as np
from scipy.stats import qmc

from patternagent.spot_protocol import BOUNDS
from phase4.core import load, save
from phase4.live import Panel, compact, group, pts
from phase4.predict import features, predict


def pair(key):
    k, rep, mode = key
    name = f"pair{k}_{rep}_{mode}"
    p = Panel(name, 8, [680000 + rep], k=k)
    extra = ""
    if mode:
        m = load("model.json")

        def screen(bounds=BOUNDS):
            a = qmc.scale(
                qmc.LatinHypercube(3, seed=880000 + rep).random(600),
                *np.array(bounds).T,
            )
            options = []
            for t in a:
                f = features(t)
                if not f or f["rate"] < 0.03:
                    continue
                n = 1.5542 * f["X"] if mode == 1 else predict(f, m)
                options.append(dict(theta=list(t), N=n, rate=f["rate"]))
            return compact(sorted(options, key=lambda u: abs(k - u["N"]))[:12])

        p.add(
            "screen",
            screen,
            "免PDE，按预测数量接近目标排序，限经典增长率≥.03，bounds可省略。",
            bounds=pts,
        )
        extra = "请先调用screen，再自主选点试验，预测仅是先验。筛选公式为" + (
            "1.5542X，X=1600/理论波长平方"
            if mode == 1
            else "新回归式，含截距，列与系数" + str([m["cols"], m["coef"]])
        )
    p.ask(
        f"寻找约{k}个大小相近、分布均匀的圆形斑点。"
        + extra
        + "请分批实际模拟并根据反馈调整，使用满8点，不重复。数量误差≤10%、圆度≥.82、面积CV≤.30、间距CV≤.22、杂质≤.1、损失≤.15、无告警才达标。优先达标再最小损失。",
        "可以自由选理论、图灵筛选与随机、局部、贝叶斯等搜索策略。",
    )
    save("locks/" + name + ".json", dict(agent=p.lock))


if __name__ == "__main__":
    group(pair, [(k, r, m) for r in (1, 2, 3) for k in (10, 18) for m in (0, 1, 2)], 4)
