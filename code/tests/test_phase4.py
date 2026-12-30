import numpy as np
import pytest

from patternagent.solver import initial, solve
from patternagent.theory import eigenvalues, theory


@pytest.mark.parametrize("L", [20, 30, 40, 50, 60])
def test_domain(L):
    n = int(L * 2.4)
    assert eigenvalues(n, False, L)[1, 2] == pytest.approx(5 * np.pi**2 / L**2)
    assert eigenvalues(n, True, L)[1, 0] == pytest.approx(
        (2 * n / L * np.sin(np.pi / 2 / n)) ** 2
    )
    t = theory(0.11, 0.85, 24, L)["dominant"]
    assert t["mu"] == pytest.approx(np.pi**2 / L**2 * sum(x * x for x in t["mode"]))
    a = initial(0.11, 0.85, n, 690001, L=L)
    assert a.shape == (2, n, n)
    r, x = solve(0.11, 0.85, 24, n=n, L=L, seed=690001, T=0.1, frames=2)
    assert np.array_equal(a, x["u"][0:1].tolist() + x["v"][0:1].tolist())
    assert r["theory"]["dominant"] == t
