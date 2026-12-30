from phase4.core import batch, load, save, stats
from phase4.live import Panel, brief, compact, group

names = "pqrstx"


def research(n):
    b = load("locks/B" + n + ".json")
    rec = b["selected"]
    p = Panel("rob" + n, 6, [620001, 620002, 620003], f"blind/{n}.png")
    p.sid = rec["rows"][0]["sid"]
    rows = load("logs/det" + n + ".rows.json")
    short = [
        dict(
            t=x["theta"],
            loss=x["loss"],
            N=x["N"],
            hit=x["hit"],
            shape=brief(x["rows"][0]["f"]),
        )
        for x in sorted([x for x in rows if not x["flag"]], key=lambda x: x["loss"])[:6]
    ]
    p.ask(
        "请延续刚才的目标图。你推荐的序号是"
        + str(b["agent"])
        + "，按先达标再最低损失规则锁定的是"
        + str(rec["index"])
        + "。确定性实验摘要"
        + str(compact(short))
        + "。更换随机初值后能否找到比原参数更鲁棒的其他参数？原参数保持盲态。请调用image并自主选6个不同候选分批实验，每组自动3个新初值。先尝试几组，根据实际风险和数量分布、形态决定剩余候选。请提出可证伪的数学解释。",
        "风险=mean+.5sd，先hits多再风险低。图像合格要求相对数量差≤15%、杂质≤.1、损失≤.15、无告警。第三阶段用生成真值换5个初值，达标分别4、1、1次。",
    )


def select():
    finalists = {}
    for n in names:
        xs = load("logs/rob" + n + ".rows.json")
        ordered = sorted(
            [x for x in xs if not x["flag"]], key=lambda x: (-x["hits"], x["risk"])
        )
        unique = {}
        for x in ordered:
            unique.setdefault(tuple(x["theta"]), x)
        finalists[n] = list(unique.values())[:3]
    tasks = [
        (f"select/{n}/{i}/{s}", x["theta"], 630001 + s, f"blind/{n}.png", None)
        for n in names
        for i, x in enumerate(finalists[n])
        for s in range(3)
    ]
    rows = batch(tasks)
    for n in names:
        vals = []
        for i, x in enumerate(finalists[n]):
            sample = [r for r in rows if r["path"].startswith(f"select/{n}/{i}/")]
            vals.append(dict(index=x["index"], theta=x["theta"], **stats(sample)))
        c = min(vals, key=lambda v: (v["hits"] < 2, v["risk"]))
        save(
            "locks/C" + n + ".json",
            dict(selected=c, plain=min(vals, key=lambda v: v["risk"]), all=vals),
        )
        print(n, c, flush=True)


if __name__ == "__main__":
    group(research, names, 5)
    select()
