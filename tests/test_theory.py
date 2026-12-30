import numpy as np

from patternagent.theory import growth, jacobian, stability, theory


def test_basics():
    assert not theory(0.1, 0.9, 1)["turing"]
    r = theory(0.1, 0.9, 10)
    np.testing.assert_allclose(r["band"], [0.2, 0.5])
    assert r["modes"] > 0 and r["turing"]
    for mu in [0, 0.2, 0.3, 0.5, 1, 10]:
        np.testing.assert_allclose(
            growth(0.1, 0.9, 10, mu),
            np.linalg.eigvals(jacobian(0.1, 0.9) - mu * np.diag([1, 10])).real.max(),
            atol=1e-12,
        )
    assert not theory(0.01, 0.2, 10)["ode_stable"]
    assert stability(0.1, 0.9, 1, 32, 0.05)["peak_rate"] < 0
    assert stability(0.1, 0.9, 10, 64, 0.05)["time_only"] == 0
