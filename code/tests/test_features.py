import numpy as np

from patternagent.features import features, score


def test_features():
    z = np.tile(np.cos(np.arange(64) * 2 * np.pi / 16), (64, 1))
    f = features(z)
    assert f["direction"] > 0.99 and f["wavelength"] == 10
    assert score(f, "stripes")["loss"] < score(f, "maze")["loss"]
    assert score(features(z.T), "stripes", target=f)["loss"] < 1e-6
    assert score(features(np.ones_like(z)))["loss"] == 1
