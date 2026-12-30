import numpy as np
from PIL import Image, ImageOps
from scipy.ndimage import sobel
from scipy.spatial import cKDTree
from skimage.filters import threshold_otsu
from skimage.measure import label, regionprops

from .theory import L


def read_target(path):
    with Image.open(path) as im:
        if im.width * im.height > 16000000 or min(im.size) < 8:
            raise ValueError("目标图大小无效")
        gray = ImageOps.exif_transpose(im).convert("RGBA")
        bg = Image.new("RGBA", gray.size, "white")
        bg.alpha_composite(gray)
        return ImageOps.fit(bg.convert("L"), (256, 256))


def features(field, image=False, polarity="auto"):
    z = np.asarray(field, dtype=float)
    if z.ndim != 2 or z.shape[0] != z.shape[1] or not np.isfinite(z).all():
        raise ValueError("需输入有限方阵")
    std = float(z.std())
    if std < (1e-6 if image else 0.02):
        return dict(flat=True, std=std, count=0, components=0)
    # Common analysis resolution, preserving physical dimensions.
    a = np.array(
        Image.fromarray(z.astype("f")).resize((256, 256), Image.Resampling.BICUBIC),
        dtype=float,
    )
    high = a > threshold_otsu(a)
    if polarity == "dark" or (image and polarity == "auto" and high.mean() > 0.5):
        high = ~high
    h = L / 256
    props = [p for p in regionprops(label(high, connectivity=2)) if p.area >= 12]
    area = np.array([p.area * h * h for p in props])
    circ = np.array(
        [min(1, 4 * np.pi * p.area / p.perimeter_crofton**2) for p in props]
    )
    spots = [p for p, c in zip(props, circ) if c >= 0.55 and p.eccentricity < 0.92]
    nn = np.array([])
    if len(spots) > 1:
        nn = (
            cKDTree([p.centroid for p in spots]).query(
                [p.centroid for p in spots], k=2
            )[0][:, 1]
            * h
        )
    gx, gy = sobel(a, axis=1), sobel(a, axis=0)
    direction = abs(np.mean((gx + 1j * gy) ** 2)) / np.mean(gx**2 + gy**2)
    power = abs(np.fft.fft2(a - a.mean())) ** 2
    f = np.fft.fftfreq(256) * 256
    bins = np.rint(np.hypot(f[:, None], f)).astype(int)
    hist = np.bincount(np.minimum(40, bins.ravel()), weights=power.ravel())[1:]
    hist /= hist.sum()
    k = 2 * np.pi * (1 + np.argmax(hist)) / L

    def cv(x):
        return float(x.std() / x.mean()) if len(x) > 1 else None

    return dict(
        flat=False,
        std=std,
        count=len(spots),
        components=len(props),
        fraction=float(high.mean()),
        area=float(area.mean()) if len(area) else 0,
        area_cv=cv(area),
        circularity=float(circ.mean()) if len(circ) else 0,
        nn=float(nn.mean()) if len(nn) else None,
        nn_cv=cv(nn),
        direction=float(direction),
        wavenumber=float(k),
        wavelength=float(2 * np.pi / k),
        spectrum=hist.round(8).tolist(),
    )


# Default targets and relative weights. User goals override the defaults.
DEFAULTS = {
    "spots": (
        {"circularity": 0.9, "area_cv": 0, "nn_cv": 0, "fraction": 0.24},
        {
            "count": 5,
            "circularity": 2,
            "area_cv": 1,
            "nn_cv": 1,
            "fraction": 1,
            "area": 1,
            "nn": 1,
            "spectrum": 2,
        },
    ),
    "stripes": (
        {"direction": 0.92, "fraction": 0.5, "circularity": 0.18},
        {
            "direction": 4,
            "fraction": 2,
            "circularity": 1,
            "wavelength": 2,
            "spectrum": 3,
        },
    ),
    "maze": (
        {"direction": 0.08, "fraction": 0.5, "circularity": 0.1, "components": 3},
        {
            "direction": 2,
            "fraction": 2,
            "circularity": 3,
            "components": 1,
            "wavelength": 2,
            "spectrum": 3,
        },
    ),
}


def score(f, kind="spots", goal=None, target=None, weights=None, frozen=False):
    if target and target["flat"]:
        raise ValueError("目标图缺少对比度")
    defaults, w = DEFAULTS[kind]
    desired = {
        **(
            defaults
            if not target
            else {k: target[k] for k in w if target.get(k) is not None}
        ),
        **(goal or {}),
    }
    if frozen:
        desired = goal
    w = {**w, **(weights or {})}
    if f["flat"]:
        return dict(loss=1.0, similarity=0.0, terms={}, reason="低对比度")
    terms = {}
    for k, y in desired.items():
        x = f.get(k)
        if k == "spectrum":
            err = 0.5 * np.abs(np.array(x) - y).sum()
        elif x is None:
            err = 1.0
        elif k in (
            "direction",
            "fraction",
            "circularity",
            "area_cv",
            "nn_cv",
            "impurity",
        ):
            err = abs(x - y)
        else:
            err = abs(x - y) / max(abs(y), 1e-6)
        terms[k] = dict(
            target=y, actual=x, error=float(min(1, err)), weight=w.get(k, 2)
        )
    total = sum(t["weight"] for t in terms.values())
    if total <= 0:
        raise ValueError("权重总和须为正")
    loss = sum(t["weight"] * t["error"] for t in terms.values()) / total
    return dict(loss=loss, similarity=1 - loss, terms=terms)
