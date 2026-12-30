"""Neumann modes on [0,40]^2. mu is squared wavenumber."""

from functools import lru_cache

import numpy as np
from scipy.optimize import minimize_scalar

L = 40.0


def equilibrium(a, b):
    if not (np.isfinite([a, b]).all() and min(a, b) > 0):
        raise ValueError("参数应为有限正数")
    return [a + b, b / (a + b) ** 2]


def jacobian(a, b):
    s, v = equilibrium(a, b)
    return np.array([[2 * s * v - 1, s * s], [-2 * s * v, -s * s]])


def growth(a, b, d, mu):
    j = jacobian(a, b)
    t = np.trace(j) - (1 + d) * mu
    det = (a + b) ** 2 - (d * j[0, 0] + j[1, 1]) * mu + d * mu**2
    return (t + np.sqrt(np.maximum(t * t - 4 * det, 0))) / 2


def eigenvalues(n, discrete=True, L=L):
    k = np.arange(n) * np.pi / L
    if discrete:
        k = 2 * n / L * np.sin(k * L / (2 * n))
    return k[:, None] ** 2 + k**2


def theory(a, b, d, L=L):
    if not np.isfinite(d) or d <= 0:
        raise ValueError("d 必须为正")
    j = jacobian(a, b)
    t, det = float(np.trace(j)), (a + b) ** 2
    B = float(d * j[0, 0] + j[1, 1])
    out = dict(
        equilibrium=equilibrium(a, b),
        jacobian=j.tolist(),
        trace=t,
        det=det,
        ode_stable=t < -1e-12,
        band=None,
        modes=0,
        dominant=None,
        turing=False,
    )
    if t >= -1e-12 or B <= 2 * np.sqrt(d * det) + 1e-12:
        return out
    delta = np.sqrt(B**2 - 4 * d * det)
    lo, hi = 2 * det / (B + delta), (B + delta) / (2 * d)
    out["band"] = [lo, hi]
    out["band_definition"] = "mu=k², strict open interval"
    out["k_open_interval"] = [np.sqrt(lo), np.sqrt(hi)]
    opt = minimize_scalar(
        lambda x: -growth(a, b, d, x), bounds=(lo, hi), method="bounded"
    )
    out["continuous_wavelength"] = 2 * np.pi / np.sqrt(opt.x)
    n = int(np.ceil(np.sqrt(hi) * L / np.pi)) + 1
    if n > 2048:
        raise ValueError("模态范围过大")
    mu = eigenvalues(n, False, L)
    idx = np.argwhere((mu > lo + 1e-12) & (mu < hi - 1e-12))
    out.update(modes=len(idx), turing=bool(len(idx)))
    if len(idx):
        vals = mu[tuple(idx.T)]
        rates = growth(a, b, d, vals)
        i = np.argmax(rates)
        out["dominant"] = dict(
            mode=idx[i].tolist(),
            mu=vals[i],
            rate=rates[i],
            wavelength=2 * np.pi / np.sqrt(vals[i]),
        )
    return out


@lru_cache(maxsize=64)
def stability(a, b, d, n, dt, L=L):
    """Spectral radius of the linearized SBDF2 companion matrices."""
    q = eigenvalues(n, L=L)
    i, j = np.triu_indices(n)
    m = q[i, j]
    r = 1 / (3 + 2 * dt * m[:, None] * np.array([1, d]))
    J = jacobian(a, b)
    M = np.zeros((len(m), 4, 4))
    M[:, :2, :2] = r[:, :, None] * (4 * np.eye(2) + 4 * dt * J)
    M[:, :2, 2:] = r[:, :, None] * (-np.eye(2) - 2 * dt * J)
    M[:, 2:, :2] = np.eye(2)
    rho = np.max(np.abs(np.linalg.eigvals(M)), axis=1)
    continuous = growth(a, b, d, eigenvalues(n, False, L)[i, j]) > 1e-10
    space = growth(a, b, d, m) > 1e-10
    fully = rho > 1 + 1e-10
    return dict(
        space_only=int(sum(space & ~continuous)),
        missed=int(sum(~space & continuous)),
        time_only=int(sum(fully & ~space)),
        lost=int(sum(~fully & space)),
        peak_rate=float(np.log(rho.max()) / dt),
    )
