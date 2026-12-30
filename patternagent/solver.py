import time

import numpy as np
from scipy.fft import dctn, idctn

from .theory import eigenvalues, equilibrium, stability, theory


def initial(a, b, n, seed, eps=0.01, L=40.0):
    # Same band-limited random function on every grid
    c = np.zeros((2, n, n))
    bw = round(16 * L / 40)
    if not 1 <= bw <= n:
        raise ValueError("初始谱超出网格")
    c[:, :bw, :bw] = np.random.default_rng(seed).normal(size=(2, bw, bw)) * n / bw
    return np.array(equilibrium(a, b))[:, None, None] + eps * idctn(
        c, axes=(-2, -1), norm="ortho"
    )


def residual(y, a, b, d, L=40.0):
    """RMS of the semi-discrete PDE right hand side, not a step difference."""
    u, v = y
    h = u * u * v
    q = eigenvalues(u.shape[0], L=L) * np.array([1, d])[:, None, None]
    lap = idctn(-q * dctn(y, axes=(-2, -1)), axes=(-2, -1))
    return float(np.sqrt(np.mean((lap + np.stack((a - u + h, b - h))) ** 2)))


def flagged(lin):
    return any(lin[k] for k in ("space_only", "missed", "time_only", "lost"))


def solve(
    a=0.1,
    b=0.9,
    d=10,
    n=64,
    dt=0.05,
    T=300,
    seed=0,
    eps=0.01,
    frames=41,
    progress=None,
    extend_to=None,
    steady_tol=1e-5,
    L=40.0,
):
    start = time.perf_counter()
    initial_T = T
    if extend_to is not None:
        if extend_to <= T or abs(T / dt - round(T / dt)) > 1e-8:
            raise ValueError("延长终点需大于原终点且时间对齐")
        T = extend_to
    if not 0 < steady_tol <= 1e-5:
        raise ValueError("近稳态阈值只允许维持或收紧")
    if not (
        0 < a <= 3
        and 0 < b <= 3
        and 0 < d <= 200
        and 24 <= n <= 256
        and 0 < dt <= 0.1
        and dt <= T <= 2000
        and T / dt <= 100000
        and 0 <= eps <= 0.05
        and 2 <= frames <= 201
    ):
        raise ValueError("参数或离散设置越界")
    steps = round(T / dt)
    if abs(steps * dt - T) > 1e-8:
        raise ValueError("T 必须为 dt 的整数倍")
    lin = stability(a, b, d, n, dt, L)
    if lin["time_only"] or lin["lost"]:
        raise ValueError("时间离散改变稳定性，请减小 dt")
    q = eigenvalues(n, L=L) * np.array([1, d])[:, None, None]
    inv = 1 / (3 + 2 * dt * q)
    y = initial(a, b, n, seed, eps, L)
    if y.min() <= 0:
        raise ValueError("初始浓度非正，减小 eps")
    sample = set(np.rint(np.linspace(0, steps, frames)).astype(int))
    sample.add(round(initial_T / dt))
    milestones = []
    ys, times = [y], [0.0]
    rates = []
    old = prev = None
    with np.errstate(over="raise", invalid="raise", divide="raise"):
        for k in range(1, steps + 1):
            u, v = y
            uv = u * u * v
            f = np.stack((a - u + uv, b - uv))
            if k == 1:
                rhs, mult = y + dt * f, 1 / (1 + dt * q)
            else:
                rhs, mult = 4 * y - old + 2 * dt * (2 * f - prev), inv
            z = idctn(dctn(rhs, axes=(-2, -1)) * mult, axes=(-2, -1))
            if not np.isfinite(z).all() or z.min() < 0 or z.max() > 1e4:
                raise FloatingPointError(
                    f"异常浓度 t={k * dt:g}, min={z.min():.5g}, max={z.max():.5g}，请检查参数或减小 dt"
                )
            if k % max(1, round(1 / dt)) == 0 or k in (round(initial_T / dt), steps):
                rates.append(float(np.sqrt(np.mean(((z - y) / dt) ** 2))))
                if progress:
                    progress(k / steps)
            old, prev, y = y, f, z
            if k in (round(initial_T / dt), steps):
                res = residual(y, a, b, d, L)
                near = bool(
                    len(rates) >= 5
                    and max(rates[-5:]) < steady_tol
                    and res < steady_tol
                )
                milestones.append(
                    dict(t=k * dt, rate=rates[-1], residual=res, steady=near)
                )
            if k in sample:
                times.append(k * dt)
                ys.append(y)
    cfg = dict(a=a, b=b, d=d, n=n, dt=dt, T=T, seed=seed, eps=eps, frames=frames)
    if L != 40:
        cfg["L"] = L
    cfg.update(initial_T=initial_T, steady_tol=steady_tol)
    coeff = np.abs(dctn(y[0] - y[0].mean(), norm="ortho"))
    coeff[0, 0] = 0
    mode = (
        list(map(int, np.unravel_index(coeff.argmax(), coeff.shape)))
        if y[0].std() >= 0.02
        else None
    )
    meta = dict(
        measured_mode=mode,
        config=cfg,
        theory=theory(a, b, d, L),
        linear=lin,
        rate=rates[-1],
        steady=near,
        residual=res,
        milestones=milestones,
        flagged=flagged(lin),
        stage=("长期复核·" if T > initial_T else "")
        + ("近稳态" if near else "有限时间"),
        std0=float(ys[0][0].std()),
        std=float(y[0].std()),
        seconds=time.perf_counter() - start,
    )
    return meta, dict(
        t=np.array(times),
        u=np.stack([x[0] for x in ys]),
        v=np.stack([x[1] for x in ys]),
        rate=np.array(rates),
    )
