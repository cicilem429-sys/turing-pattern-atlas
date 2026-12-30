from phase4.core import batch, load, save
from phase4.hold import compare, names, stats

if __name__ == "__main__":
    conf = load("frozen_hold.json")
    tasks = [
        (f"confirm/{n}/{m}/{i}", conf[n][m], 720001 + i, f"blind/{n}.png", None)
        for n in "sr"
        for m in "AC"
        for i in range(30)
    ]
    rows = batch(tasks, 5)
    save("confirm.json", rows)
    out = {}
    for n in "sr":
        a, c = [
            [r for r in rows if r["path"].startswith(f"confirm/{n}/{k}/")] for k in "AC"
        ]
        out[n] = dict(A=stats(a), C=stats(c), CA=compare(c, a))
        print(n, out[n], flush=True)
    save("confirm_stats.json", out)
    rows = batch(
        [
            (
                f"check/{n}/{m}/{i}",
                conf[n][m],
                610001 if m == "B" else 640001,
                f"blind/{n}.png",
                None,
                opt,
            )
            for n in names
            for m in "BC"
            for i, opt in enumerate([dict(n=144), dict(dt=0.025)])
        ],
        4,
    )
    save("sensitive.json", rows)
    batch(
        [
            (f"movies/{n}", conf[n][m], s, f"blind/{n}.png", None, dict(frames=121))
            for n, m, s in [("t", "B", 610001), ("r", "C", 650001)]
        ],
        2,
    )
