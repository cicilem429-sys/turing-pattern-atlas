"""Exploratory correction only. Does not expose any formal trials."""

from phase6.trial import getagent, feedback, R, load, save, spec, dump, compact, stopped


class Review:
    g = {}
    registry = {
        "inspect": spec(
            "inspect", "读取旧点的网格、减步、延时和20个留出扰动实测，以及上一轮12点。"
        )
    }

    def run(self, name, args, call):
        assert name == "inspect" and not stopped()
        self.db.log(self.j, "decision", dict(tool=name, args=args, call=call))
        return compact(
            dict(
                history=[
                    feedback(q) for q in load("runs/hypothesis/final.json")["rows"]
                ],
                review=load("high.json"),
            )
        )

    def judge(self, db, job, raw, allowed):
        if not any(x["kind"] == "feedback" for x in db.events(self.j)):
            raise ValueError("请先读取实测")
        import json

        a = json.loads(raw.strip().removeprefix("```json").removesuffix("```"))
        if (
            not isinstance(a, dict)
            or a.get("N10") != load("runs/hypothesis/final.json")["rows"][9]["N"]
        ):
            raise ValueError("必须给出整数 N10 并按实测核对")
        return "verified", dump(dict(N10=a["N10"])), dict(N10=a["N10"])


def main():
    if (R / "review.json").exists():
        return
    x = Review()
    a = getagent()
    x.db = a.db
    prev = load("runs/hypothesis/audit.json")["job"]
    q = "请重新检查你刚才的结论。近似达标与精确20斑有何区别？第10点是否确为20？是否真的重算了原参数？请调用inspect读取我按历史原参数所做的独立复核，并尝试反驳你提出的解释。只给JSON，N10为上轮第十点实测数量，analysis为修正解释、证据局限与尚可检验的猜想。不要新增PDE。"
    messages = [
        dict(
            role="system",
            content="你是PatternAgent高密度课题复核助手。上一轮解释未经核验，必须依工具回执修正。只给公开结论，不提供私有思维链。",
        ),
        dict(role="user", content=prev["question"]),
        prev["messages"][-1],
        dict(role="user", content=q),
    ]
    x.j = a.db.start(prev["sid"], q, None, prev["opts"], messages)
    a.loop(a.db.job(x.j), panel=x)
    save(
        "review.json",
        dict(job=a.db.job(x.j), events=a.db.events(x.j), usage=a.db.usage(x.j)),
    )


if __name__ == "__main__":
    main()
