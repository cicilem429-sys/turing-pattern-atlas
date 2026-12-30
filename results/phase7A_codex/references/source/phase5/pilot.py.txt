import time, shutil
from phase5.trial import launch, task, getagent
from phase5.core import run, R, save

if __name__ == "__main__":
    t = time.time()
    r = run(("pilot/target", [0.132782, 1.01728, 36.127], 811100, None, None))
    print("pilot", r["N"], r["flag"], r["sec"], flush=True)
    (R / "blind").mkdir(exist_ok=True)
    shutil.copyfile(R / "pilot/target/u.png", R / "blind/Z.png")
    launch([task(i, "Z", 1, 6) for i in range(1, 8)], 7)
    save("pilot/time.json", dict(wall=time.time() - t, usage=getagent().db.usage()))
