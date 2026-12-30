from phase4.core import batch, load, save

if __name__ == "__main__":
    t = load("logs/expand.rows.json")[14]["theta"]
    f = [0.1, 1.72, 38]
    tasks = [
        (f"diag/expand/{i}", t, 710001, None, 20, c)
        for i, c in enumerate([dict(n=144, dt=0.025), dict(dt=0.0125)])
    ]
    tasks += [
        (f"diag/f8/{i}", f, 710001, None, 20, c)
        for i, c in enumerate(
            [{}, dict(dt=0.0125), dict(n=144), dict(T=600, frames=61)]
        )
    ]
    tasks += [
        (
            f"diag/t/{i}",
            load("frozen_hold.json")["t"]["B"],
            610001,
            "blind/t.png",
            None,
            c,
        )
        for i, c in enumerate([dict(n=144, dt=0.025), dict(dt=0.0125)])
    ]
    tasks += [
        (f"diag/r/{i}", load("frozen_hold.json")["r"]["A"], 720011, None, 20, c)
        for i, c in enumerate([{}, dict(n=144), dict(dt=0.025)])
    ]
    rows = batch(tasks, 5)
    save("diag.json", rows)
    for r in rows:
        print(
            r["path"],
            r["N"],
            r["flag"],
            r["hit"],
            round(r["f"].get("impurity", 1), 4),
            r.get("ssim"),
        )
