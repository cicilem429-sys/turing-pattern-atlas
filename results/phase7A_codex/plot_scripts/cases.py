from pathlib import Path
import shutil, json, sys, csv
import numpy as np

P = Path(__file__).resolve().parents[1]
root = P.parent
sys.path.insert(0, str(root))
from patternagent.spot_protocol import measure
from patternagent.solver import residual
from skimage.metrics import structural_similarity
from PIL import Image

D = P / "verified_dialogues"


def read(p):
    return json.loads(p.read_text())


def cases():
    for n in ["primary_04_1_B2", "count_19_1_B2", "hypothesis"]:
        p = root / "phase6/runs" / n
        a = read(p / "audit.json")
        z = read(p / "final.json")
        r = z["rows"][z["index"] - 1]
        seq = [f"# {n}", a["job"]["question"], "## 公开决策和实测反馈"]
        for e in a["events"]:
            if e["kind"] != "decision":
                continue
            v = e["data"]
            args = v["args"]
            seq.append(
                f"### {v['tool']} · {args.get('method', '直接提参' if 'points' in args and v['tool'] == 'search' else '查询')}"
            )
            seq.append(args["reason"])
            points = [x for x in z["rows"] if x["call"] == v["call"]]
            if points:
                seq.append(
                    "|序号|a,b,d|斑数|损失|告警|联合|\n|---|---|---|---|---|---|\n"
                    + "\n".join(
                        f"|{x['i']}|{x['theta']}|{x['N']}|{x['loss']:.7f}|{x['flag']}|{x['hit']}|"
                        for x in points
                    )
                )
            else:
                fb = next(
                    (
                        w["data"]["result"]
                        for w in a["events"]
                        if w["kind"] == "feedback"
                        and w["data"].get("call") == v["call"]
                    ),
                    None,
                )
                seq.append(
                    "反馈节选 `" + json.dumps(fb, ensure_ascii=False)[:230] + "`"
                )
        seq += [
            "## 模型提交原文（含待纠正表述）",
            a["job"]["messages"][-1]["content"],
            f"[完整审计记录]({n}.json)",
            f"![推荐终场]({n}.png)",
        ]
        shutil.copyfile(p / "audit.json", D / (n + ".json"))
        shutil.copyfile(root / "phase6" / r["path"] / "u.png", D / (n + ".png"))
        with np.load(root / "phase6" / r["path"] / "end.npz") as field:
            assert measure(field["u"]) == r["f"]
            res = residual(np.stack([field["u"], field["v"]]), *r["theta"])
            assert abs(res - r["res"]) < 1e-10
        seq += [
            "## 复核",
            f"原终场重测 {r['N']} 斑，残差 {res:.8g}。原种子 {r['seed']}。",
        ]
        if n != "hypothesis":
            for k in range(5):
                x = read(root / f"phase6/hold/{n}/{k}/m.json")
                seq.append(
                    f"- 种子 {x['seed']}，N={x['N']}，损失 {x['loss']:.7f}，联合 {x['hit']}"
                )
        else:
            j = read(root / "phase6/review.json")["job"]
            seq += [
                j["question"],
                j["messages"][-1]["content"],
                "核查更正见案例三与高密度表。",
            ]
        (D / (n + ".md")).write_text("\n\n".join(seq) + "\n")
    for fn in ["review.json", "blind/im04.png"]:
        shutil.copy(root / "phase6" / fn, D)
    for f in [
        "phase4/model.json",
        "phase4/dev.json",
        "phase4/test_metrics.json",
        "phase6/ledger.json",
        "phase6/PHASE6_PROTOCOL.md",
        "phase5/PHASE5_PROTOCOL.md",
        "phase3/PROTOCOL.md",
        "phase6/versions.txt",
    ]:
        shutil.copy(root / f, P / "references")
    for fn in [
        "phase6/tables/truth.csv",
        "phase6/tables/resources.csv",
        "phase6/tables/budget.csv",
        "phase6/tables/pairs.csv",
        "phase5/tables/summary.csv",
        "acceptance_v1/summary.csv",
        "acceptance_v2/summary.csv",
        "phase3/summary.csv",
        "phase4/image_metrics.json",
    ]:
        shutil.copy(root / fn, P / "tables" / (fn.split("/")[0] + "_" + Path(fn).name))
    for f in (root / "phase6/final_research_assets").glob("*"):
        if f.name[0].isdigit():
            shutil.copy(f, P / "figures")


if __name__ == "__main__":
    cases()
