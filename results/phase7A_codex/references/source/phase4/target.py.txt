import shutil

from PIL import Image

from phase4.core import R, batch, load, save, sha

if __name__ == "__main__":
    pool = load("private/pool.json")
    key = {}
    for name, i in zip("pqrstx", [5, 0, 11, 12, 1, 10]):
        p = R / "blind" / (name + ".png")
        p.parent.mkdir(exist_ok=True)
        assert not p.exists()
        shutil.copy(R / pool[i]["path"] / "u.png", p)
        assert not Image.open(p).info
        key[name] = dict(theta=pool[i]["theta"], index=i, sha=sha(p))
    save("private/key.json", key)
    a = batch(
        [
            (f"private/control/{n}", v["theta"], 610001, f"blind/{n}.png", None)
            for n, v in key.items()
        ]
    )
    for r in a:
        assert sha(R / r["path"] / "u.png") == sha(R / r["img"]) and r["ssim"] == 1
        print(r["img"], r["N"], r["loss"], r["hit"])
    save("private/control.json", a)
