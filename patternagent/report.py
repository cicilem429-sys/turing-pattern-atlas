from .media import dump


def report(db, j):
    job = db.job(j)
    path = db.root / j
    path.mkdir(exist_ok=True)
    rows = [r for r in db.experiments(job["sid"]) if r["job"] == j]
    events = db.events(j)
    u = db.usage(j)
    attempts = [x for x in events if x["kind"] == "attempt"]
    retries = sum(bool(x["data"].get("replay")) for x in attempts)
    from .verdict import audited

    audit_rows = rows
    try:
        approved = (
            {m["id"] for m in audited(db, job)} if "contract" in job["opts"] else set()
        )
    except (ValueError, KeyError, OSError):
        approved = set()
    rows = [r for r in rows if r["id"] in approved]
    text = [
        "# PatternAgent 实验报告",
        job["question"],
        f"任务 {j} · {job['state']} · {job['opts']['model']}",
        f"请求 {u['calls']} 次，Token {u['tokens']}，高峰估算 {u['cny']:.6f} 元，含未确认预留 {u['pending']} 次。",
        f"求解尝试 {len(attempts)} 次（含恢复后发起 {retries} 次），登记 {len(audit_rows)} 次，文件及数值复核 {len(rows)} 次。",
        "## 核验结果（原始模型输出仅存 audit.json）",
        (job["answer"] or job["error"] or "暂未完成")
        if len(rows) == len(audit_rows)
        else "证据不一致，不导出结论",
        "## Python 数值记录",
        "Schnakenberg，边长 40，零通量，单元中心差分 + SBDF2。损失越低越好，不同目标或离散设置须分组解读。",
    ]
    if rows:
        table = [
            "|实验 ID|来源|网格|种子|亮斑数|损失|相似度|近稳态|",
            "|---|---|---:|---:|---:|---:|---:|---|",
        ]
        for row in rows:
            m = row["data"]
            table.append(
                f"|{m['id']}|{m['source']}|{m['config']['n']}|{m['config']['seed']}|{m['features']['count']}|{m['score']['loss']:.6f}|{m['score']['similarity']:.6f}|{m['steady']}|"
            )
        text[3:3] = ["## 程序核算表", "\n".join(table)]
    for r in rows:
        m = r["data"]
        text.extend(
            [
                f"### {r['id']} · {m['source']}",
                m["stage"] + (" · 离散异常" if m["flagged"] else ""),
                dump(m["config"]),
                f"损失 {m['score']['loss']:.5f}，相似度 {m['score']['similarity']:.5f}，近稳态 {m['steady']}，线性图灵条件 {m['theory']['turing']}。",
                "各项对比与权重\n\n```json\n" + dump(m["score"]) + "\n```",
            ]
        )
    text.extend(
        [
            "## 局限",
            "线性失稳不保证最终形态。有限时间、网格、分割阈值和样本量都会影响估计。相似度仅对应所选特征。",
        ]
    )
    (path / "report.md").write_text("\n\n".join(text))
    (path / "audit.json").write_text(
        dump(dict(job=job, usage=u, events=events, experiments=audit_rows))
    )
