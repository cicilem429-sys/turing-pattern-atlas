"""Generate result tables for the report entirely from frozen numerical receipts."""

import numpy as np

from phase4.audit import csvout
from phase4.core import R, goal, load, save
from phase4.live import choose

names = "qtspxr"


def table(header, rows):
    return "\n".join(
        "|" + "|".join(map(str, x)) + "|"
        for x in [header.split(), ["---"] * len(header.split()), *rows]
    )


def trip(x):
    return ", ".join(f"{v:.6g}" for v in x)


def tables():
    out = {}

    def add(name, h, rows):
        out[name] = table(h, rows)

    a = []
    b = []
    c = []
    d = []
    e = []
    params = []
    sense = []
    gs = []
    conf = load("frozen_hold.json")
    for n in names:
        truth = conf[n]["A"]
        sel = load(f"locks/B{n}.json")
        u = sel["selected"]
        r = u["rows"][0]
        rows = load(f"logs/det{n}.rows.json")
        h = load("hold_stats.json")[n]
        target = goal(R / "blind" / f"{n}.png")["targets"]
        f = r["f"]
        delta = np.array(u["theta"]) / truth - 1
        a.append(
            [
                f"[{n}](phase4/blind/{n}.png)",
                trip(truth),
                trip(u["theta"]),
                f"{max(abs(delta)):.1%}",
                trip(conf[n]["C"]),
            ]
        )
        b.append(
            [
                n,
                target["count"],
                r["N"],
                round(r["loss"], 5),
                round(r["ssim"], 4),
                next(x["index"] for x in rows if x["hit"]),
                sum(x["hit"] for x in rows),
                sel["agent"],
                u["index"],
            ]
        )
        st = load(r["path"] + "/meta.json")["score"]["terms"]
        c.append(
            [
                n,
                *[
                    f"{target[k]:.3f}→{f[k]:.3f}"
                    for k in [
                        "area",
                        "nn",
                        "circularity",
                        "area_cv",
                        "nn_cv",
                        "fraction",
                    ]
                ],
                round(st["spectrum"]["error"], 4),
            ]
        )
        for m in "ABC":
            v = h[m]
            gs.append(dict(image=n, group=m, **v))
            d.append(
                [
                    n,
                    m,
                    *[round(v[k], 5) for k in ["mean", "sd", "risk"]],
                    f"{v['hits']}/10",
                    f"{(10 - v['hits']) * 10}%",
                    ",".join(map(str, v["N"])),
                ]
            )
        z = h["CA"]

        def ci(k):
            return "[%.4f, %.4f]" % tuple(z[k])

        e.append(
            [
                n,
                round(z["mean"], 5),
                ci("interval"),
                round(z["risk"], 5),
                ci("riskCI"),
                z["wins"],
            ]
        )
        params.append(
            dict(
                name=n,
                truth=truth,
                B=u["theta"],
                C=conf[n]["C"],
                relative=delta.tolist(),
                plain_index=min(
                    (x for x in rows if not x["flag"]), key=lambda x: x["loss"]
                )["index"],
                joint_index=u["index"],
                target=target,
                score=st,
            )
        )
        for m in "BC":
            base = r if m == "B" else load(f"verify/{n}/C/0/m.json")
            for i in (0, 1):
                x = load(f"check/{n}/{m}/{i}/m.json")
                sense.append(
                    dict(
                        n=n,
                        group=m,
                        condition=["grid", "half"][i],
                        base=base["loss"],
                        delta=x["loss"] - base["loss"],
                        N0=base["N"],
                        N=x["N"],
                        flag=x["flag"],
                        ssim=x["ssim"],
                    )
                )
    save("image_metrics.json", params)
    csvout("sensitivity", sense)
    csvout("robust", gs)
    add("param", "图 A真值 B固定扰动 B最大相对误差 C鲁棒候选", a)
    add("match", "图 目标N 实测N 损失 SSIM 首次达标 达标点数 模型序号 B序号", b)
    add("shape", "图 面积 最近邻 圆度 面积CV 间距CV 前景比例 谱总变差", c)
    add("hold", "图 参数 均值 总体SD 风险 达标 未达标率 十次计数", d)
    add("diff", "图 均值差 95%区间 风险差 95%区间 C损失较低次数", e)
    z = load("test_metrics.json")
    add(
        "model",
        "模型 MAE RMSE R² 误差5%、25%、50%、75%、95% 低MAE 中MAE 高MAE",
        [
            [
                k,
                *[round(z["total"][i][v], 4) for v in ["mae", "rmse", "r2"]],
                ", ".join(f"{v:.2f}" for v in z["total"][i]["quant"]),
                *[round(z[v][i]["mae"], 3) for v in ["low", "med", "high"]],
            ]
            for i, k in enumerate(["固定均值", "理论面积", "第三阶段", "第四阶段"])
        ],
    )
    t = [r for r in load("test.json") if r["form"] and r["features"]]
    dif = (
        np.array([abs(r["N"] - r["pred"][3]) - abs(r["N"] - r["pred"][2]) for r in t])
        .reshape(-1, 2)
        .mean(1)
    )
    assert all(x["theta"] == y["theta"] for x, y in zip(t[::2], t[1::2]))
    print(
        "MAE delta",
        dif.mean(),
        np.percentile(
            np.random.default_rng(661).choice(dif, (5000, len(dif))).mean(1),
            [2.5, 97.5],
        ),
    )
    data = load("scale.json")
    add(
        "scale",
        "L Bq三次 Bq均值 Bp三次 Bp均值",
        [
            [
                L,
                *[
                    a
                    for n in "qp"
                    for v in [
                        [
                            r["N"]
                            for r in data
                            if r["opt"]["L"] == L and "/" + n + "/" in r["path"]
                        ]
                    ]
                    for a in [str(v), round(np.mean(v), 2)]
                ],
            ]
            for L in [20, 30, 40, 50, 60]
        ],
    )
    rows = []
    for k in [10, 18]:
        for m, lab in enumerate(["原策略", "旧式", "新式"]):
            group = [load(f"logs/pair{k}_{j}_{m}.rows.json") for j in range(1, 4)]
            rows.append(
                [
                    k,
                    lab,
                    *[
                        str(next((x["index"] for x in g if x["hit"]), "未达"))
                        for g in group
                    ],
                    ", ".join(f"{choose(g)['loss']:.4f}" for g in group),
                    str([choose(g)["N"][0] for g in group]),
                ]
            )
    add("pair", "目标 策略 首达1 首达2 首达3 三次最优损失 三次对应N", rows)
    print(
        "largest",
        max(abs(v["delta"]) for v in sense),
        [(v["n"], v["group"]) for v in sense if v["N"] != v["N0"]],
    )
    print("gates", [(v["name"], v["plain_index"], v["joint_index"]) for v in params])
    return out


if __name__ == "__main__":
    doc = (
        (R / "report.template").read_text() if (R / "report.template").exists() else ""
    )
    for k, v in tables().items():
        doc = doc.replace("@@" + k + "@@", v)
    if doc:
        assert "@@" not in doc
        (R.parent / "PHASE4_RESEARCH_REPORT.md").write_text(doc)
