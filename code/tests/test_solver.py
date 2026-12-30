import numpy as np
from scipy.fft import dctn, idctn
from scipy.ndimage import laplace

from patternagent.solver import initial, solve
from patternagent.theory import L, eigenvalues


def test_boundary():
    y = initial(0.1, 0.9, 32, 11)[0]
    np.testing.assert_allclose(
        idctn(-eigenvalues(32) * dctn(y)),
        laplace(y, mode="reflect") * (32 / L) ** 2,
        atol=1e-13,
    )


def test_fixed():
    m, x = solve(eps=0, T=6, n=32)
    np.testing.assert_allclose(x["u"], 1, atol=1e-12)
    assert m["steady"]
