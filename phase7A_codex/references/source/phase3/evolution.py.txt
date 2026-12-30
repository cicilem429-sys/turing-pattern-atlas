"""Time-series figures and animation. No hand-drawn patterns."""

import numpy as np
from PIL import ImageDraw, ImageFont

from phase3.analyse import write
from phase3.plots import ROOT, Image, P, cm, colors, finish, ink, load, muted, plt


def run():
    fig, axs = plt.subplots(2, 2, figsize=(12, 7.8))
    fig.subplots_adjust(left=0.09, right=0.98, bottom=0.08, hspace=0.35, wspace=0.22)
    full = []
    fields = []
    scales = []
    for i, key in enumerate("ABC"):
        s = load("long/" + key + "/series.json")
        with np.load(ROOT / "long" / key / "fields.npz") as z:
            fields.append(z["u"])
            times = z["t"]
            scales.append((float(fields[-1].min()), float(fields[-1].max())))
        for m in s:
            f = m["features"]
            full.append(
                dict(
                    name=key,
                    t=m["t"],
                    count=f["count"],
                    circularity=f["circularity"],
                    area=f["area"],
                    loss=m["score"]["loss"],
                    residual=m["residual"],
                    dct=m["dct"],
                    steady=m["steady"],
                    merge=len(m["merges"]),
                    split=len(m["splits"]),
                )
            )
        for a, k, title in zip(
            axs.flat,
            ["count", "loss", "residual", "dct"],
            ["亮斑数", "本任务综合损失", "方程残差 RMS", "实测 DCT 波长"],
        ):
            y = [m[k] for m in full if m["name"] == key]
            a.plot([m["t"] for m in s], y, c=colors[i], label=key, lw=1.8)
            a.set_title(title, loc="left")
            a.set(xlim=(295, 1205), xticks=[300, 600, 900, 1200])
    axs[1, 0].set_yscale("log")
    axs[1, 0].axhline(1e-5, ls="--", c=muted)
    axs[0, 0].legend(frameon=False, ncol=3, loc="center right")
    finish(
        fig,
        "time",
        "时间延长  /  数量平台与浓度场变化",
        "同一新种子 4100000，横轴为时间。残差虚线是近稳态必要阈值。不同任务的损失只比较各自随时间的变化。",
        0.79,
    )
    write("time_series", full)
    images = []
    font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 19)
    for j, t in enumerate(times):
        pic = Image.new("RGB", (1040, 407), "#f4f7f9")
        pen = ImageDraw.Draw(pic)
        pen.text(
            (15, 8),
            f"Schnakenberg    /    u(x,y,t)      t = {t:g}       |       seed 4100000     |     96 x 96",
            font=font,
            fill=ink,
        )
        for i, field in enumerate(fields):
            lo, hi = scales[i]
            img = Image.fromarray(
                (255 * cm((field[j] - lo) / (hi - lo))[:, :, :3]).astype("uint8")
            ).resize((330, 330), Image.Resampling.BICUBIC)
            x = 12 + 343 * i
            pic.paste(img, (x, 38))
            pen.text(
                (x, 375),
                f"{'ABC'[i]}     target {10 + 5 * i}    /    u [{lo:.2f}, {hi:.2f}]",
                font=font,
                fill=ink,
            )
        images.append(pic)
    images[0].save(
        P / "evolution.gif",
        save_all=True,
        append_images=images[1:],
        duration=[800 if t % 300 == 0 else 75 for t in times],
        loop=0,
    )


if __name__ == "__main__":
    run()
