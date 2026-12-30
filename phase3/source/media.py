import json

import numpy as np
from PIL import Image, ImageDraw


def dump(x):
    return json.dumps(
        x, ensure_ascii=False, allow_nan=False, default=lambda a: a.tolist()
    )


def render(path, meta, data):
    path.mkdir(exist_ok=True, parents=True)
    np.savez_compressed(path / "fields.npz", **data, config=dump(meta["config"]))
    u = data["u"]
    lo, hi = float(u.min()), float(u.max())
    meta["color_range"] = [lo, hi]
    colors = np.array(
        [[10, 23, 50], [18, 72, 113], [20, 151, 158], [115, 219, 183], [254, 237, 143]]
    )
    lut = np.stack(
        [np.interp(np.linspace(0, 4, 256), np.arange(5), c) for c in colors.T], 1
    ).astype("uint8")
    imgs = []
    for z, t in zip(u, data["t"]):
        x = (z - lo) / (hi - lo) if hi - lo > 1e-10 else np.full_like(z, 0.5)
        im = Image.fromarray(lut[(255 * x).astype("uint8")]).resize(
            (400, 400), Image.Resampling.BICUBIC
        )
        if t == data["t"][-1]:
            im.save(path / "pattern.png")
        draw = ImageDraw.Draw(im)
        draw.rectangle((0, 0, 88, 24), fill="#0a1732")
        draw.text((7, 4), f"t = {t:g}", fill="white", font_size=14)
        imgs.append(im)
    imgs[0].save(
        path / "evolution.gif",
        save_all=True,
        append_images=imgs[1:],
        loop=0,
        duration=[110] * (len(imgs) - 1) + [1200],
    )
    (path / "result.json").write_text(dump(meta))
