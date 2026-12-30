"""Exploratory only. No PDE, relabelling of official scores or parameter selection."""

from phase5.core import goal, evaluate, qualifies, load
from phase5.results import out, table
import csv


def main():
    g = goal(None, 20)
    rows = []
    for source in ["search", "hold"]:
        for x in csv.DictReader((out / (source + ".csv")).open(encoding="utf-8-sig")):
            if int(x["N"]) < 20:
                continue
            r = load(x["path"] + "/m.json")
            f = r["f"]
            z = dict(features=f, objective=g, score=evaluate(f, g), flagged=r["flag"])
            rows.append(
                dict(
                    source=source,
                    **{
                        k: x[k]
                        for k in [
                            "path",
                            "seed",
                            "a",
                            "b",
                            "d",
                            "N",
                            "circularity",
                            "area_cv",
                            "nn_cv",
                            "impurity",
                            "flag",
                            "hit",
                            "loss",
                        ]
                    },
                    hypothetical_L20=z["score"]["loss"],
                    hypothetical_gate=qualifies(z),
                )
            )
    table("incidental", rows)
    from phase5.fig import raw, field, end, plt

    y = [x for x in rows if x["source"] == "search" and x["flag"] == "0"]
    fig, ax = plt.subplots(1, len(y), figsize=(11, 3.9))
    hi = max(raw(x).max() for x in y)
    for a, x in zip(ax, y):
        field(a, raw(x), x["path"][5:] + "    " + x["N"] + " 斑", hi)
    end(
        fig,
        "incidental",
        "在其他目标的搜索中偶然出现的高计数样本",
        "列出全部无离散告警且计数至少为 20 的在线点。独立于 D 任务的正式判定，计数不代表其他条件均合格。",
    )


if __name__ == "__main__":
    main()
