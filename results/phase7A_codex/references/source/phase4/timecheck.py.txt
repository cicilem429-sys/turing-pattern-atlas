from phase4.core import batch, load, save

if __name__ == "__main__":
    t = load("frozen_hold.json")["t"]["B"]
    rows = batch(
        [
            (f"tcheck/{n}/{j}", t, 610001, "blind/t.png", None, dict(n=n, dt=dt))
            for n in (144, 192)
            for j, dt in enumerate((0.025, 0.0125))
        ],
        4,
    )
    save("tcheck.json", rows)
    print([(r["N"], r["loss"], r["ssim"], r["flag"]) for r in rows])
