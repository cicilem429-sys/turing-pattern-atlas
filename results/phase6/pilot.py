from phase6.trial import *

if __name__ == "__main__":
    start = time.time()
    z = run(("pilot/target", [0.143827, 1.05647, 41.219], 6101091, None, None))
    print(z["N"], z["sec"], flush=True)
    tasks = [
        dict(
            name="pilot" + m,
            method=m,
            t="pilot",
            seed=6101091,
            rng=6120010,
            rep=1,
            cap=8,
            img="pilot/target/u.png",
            k=None,
        )
        for m in "A0 A1 A2 B0 B1 B2 S1 S2 S3".split()
    ]
    launch(tasks)
    save(
        "pilot/usage.json",
        dict(elapsed=time.time() - start, usage=getagent().db.usage()),
    )
