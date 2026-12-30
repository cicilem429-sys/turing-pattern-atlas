"""Opt-in finite-time protocol. Old metrics and evidence remain replayable."""

import numpy as np
from PIL import Image
from scipy.spatial import cKDTree
from skimage.filters import threshold_otsu
from skimage.measure import label, regionprops

from .features import features
from .theory import L

VERSION = "spot-3.0"
BOUNDS = [[0.02, 0.4], [0.6, 1.8], [8.0, 65.0]]
SEEDS = dict(
    search=[731, 731],
    validation=[1100001, 1100002, 1100003],
    holdout=[3200000, 3200004],
)
SHAPE = {"circularity": 1.0, "area_cv": 0.0, "nn_cv": 0.0, "impurity": 0.0}
WEIGHTS = {
    "count": 50,
    "circularity": 15,
    "area_cv": 12.5,
    "nn_cv": 12.5,
    "impurity": 10,
}
IMAGE = {
    "count": 3,
    "area": 1,
    "nn": 1,
    "area_cv": 1,
    "nn_cv": 1,
    "circularity": 1,
    "fraction": 1,
    "spectrum": 2,
    "impurity": 1,
}
FINAL = dict(n=96, T=300.0, dt=0.05, eps=0.01)


def objects(a, offset=0):
    """Reflect a component across each touched face once, retaining one object ID."""
    t = float(threshold_otsu(a) + offset * np.ptp(a))
    fg = a > t
    labs = label(fg, connectivity=2)
    props = [p for p in regionprops(labs) if p.area >= 12]
    items = []
    for p in props:
        box = p.bbox
        z = p.image
        center = np.array(p.centroid) + 0.5
        faces = 0
        if any(box[i] == 0 and box[i + 2] == len(a) for i in (0, 1)):
            continue
        for i in (0, 1):
            if box[i] == 0 or box[i + 2] == len(a):
                faces += 1
                left = box[i] == 0
                center[i] = 0.0 if left else len(a)
                pair = [np.flip(z, i), z]
                z = np.concatenate(pair if left else pair[::-1], axis=i)
        q = regionprops(z.astype(int))[0] if faces else p
        circ = min(1.0, float(4 * np.pi * q.area / q.perimeter_crofton**2))
        if circ >= 0.55 and q.eccentricity < 0.92:
            items.append(
                (
                    p.label,
                    center * L / len(a),
                    float(q.area * (L / len(a)) ** 2),
                    circ,
                    faces,
                    float(p.area),
                )
            )
    return items, labs, fg, t


def measure(z, image=False, offset=0, with_labels=False):
    f = features(z, image, "bright")
    if f["flat"]:
        return (f, np.zeros((256, 256), int)) if with_labels else f
    a = np.asarray(
        Image.fromarray(np.asarray(z, dtype="f")).resize(
            (256, 256), Image.Resampling.BICUBIC
        ),
        float,
    )
    spots, labs, fg, t = objects(a, offset)
    area = np.array([x[2] for x in spots])
    xy = [x[1] for x in spots]
    nn = cKDTree(xy).query(xy, k=2)[0][:, 1] if len(xy) > 1 else np.array([])

    def cv(v):
        return float(v.std() / v.mean()) if len(v) > 1 and v.mean() > 0 else None

    f.update(
        count=len(area),
        area=float(area.mean()) if len(area) else 0.0,
        area_cv=cv(area),
        circularity=float(np.mean([x[3] for x in spots])) if spots else 0.0,
        nn=float(nn.mean()) if len(nn) else None,
        nn_cv=cv(nn),
        fraction=float(fg.mean()),
        impurity=1.0 - sum(x[5] for x in spots) / max(int(fg.sum()), 1),
        boundary=sum(int(x[4] > 0) for x in spots),
        threshold=t,
    )
    if with_labels:
        return f, np.where(np.isin(labs, [x[0] for x in spots]), labs, 0)
    return f


def protocol(mode, target=None, count=None):
    if target is not None:
        if target["count"] < 2:
            raise ValueError("目标过于稀疏")
        desired = {k: target[k] for k in IMAGE}
        weights = IMAGE.copy()
    else:
        desired = SHAPE.copy()
        if count is not None:
            desired["count"] = count
        weights = {k: WEIGHTS[k] for k in desired}
    return dict(
        kind="spots",
        metric=VERSION,
        study=mode,
        targets=desired,
        weights=weights,
        bounds=BOUNDS,
        final=FINAL,
        normalization="数量、面积和距离相对偏差，其余几何量绝对偏差，谱总变差，截断至1",
        seeds=SEEDS,
        loss_limit=0.15,
        polarity="bright",
        search_cap=30 if mode == "inverse" else 16,
    )


def instruction(g, task):
    text = "研究协议优先。实际PDE均固定 n=96,dt=0.05,T=300,eps=0.01，初值种子731，传入seed只影响搜索算法。参数边界 a∈[0.02,0.4],b∈[0.6,1.8],d∈[8,65]。按实测选择，离散异常 flagged 的场不能作可靠推荐。"
    if task == "robust":
        return text + "只调用 test_robustness，锁定 baseline，count=5, review=true。"
    text += f"本轮最多{g['search_cap']}次探索（失败也扣，自动加密另计），本轮不开放复核或留出。"
    if g["study"] == "map":
        return (
            text
            + "先调用理论工具再按你的假设设计数值实验，实际分析反馈；报告假设用 hypothesis，勿输出自由文本。"
        )
    return (
        text
        + "若有目标图先调用 analyze_target_image，使用 bright。自主选择算法与范围，分批计算并按反馈调整，尽量充分利用预算。务必用搜索原始实验 ID 指定 candidate。若有无异常的优质解优先选择。"
    )


def qualifies(m):
    """Protocol gate independent of the continuous optimization loss."""
    g = m["objective"]
    f = m["features"]
    if (
        m["flagged"]
        or f["flat"]
        or f["count"] < 2
        or m["score"]["loss"] > g["loss_limit"]
        or f["impurity"] > 0.1
    ):
        return False
    k = g["targets"].get("count")
    if k is None:
        return False
    relative = abs(f["count"] - k) / k
    if g.get("image"):
        return relative <= 0.15
    return (
        relative <= 0.10
        and f["circularity"] >= 0.82
        and f["area_cv"] is not None
        and f["area_cv"] <= 0.30
        and f["nn_cv"] is not None
        and f["nn_cv"] <= 0.22
    )
