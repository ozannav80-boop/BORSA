"""RAPOR_22: rastgele portföy kıyası."""
import numpy as np
import pandas as pd

from olcum import saglamlik_testi as T


def test_rastgele_yollar_tekrarsiz_ve_nan_atlar():
    G = pd.DataFrame([[0.01, 0.02, 0.03, np.nan, 0.05, 0.06], [0.1] * 6], columns=list("ABCDEF"))
    R = T.rastgele_yollar(G, n=5, yol=200)
    # ilk ayda yalnızca 5 geçerli hisse var: her yol hepsini seçer
    assert np.allclose(R[:, 0], np.mean([0.01, 0.02, 0.03, 0.05, 0.06]))
    assert np.allclose(R[:, 1], 0.1)


def test_rastgele_yollar_dagilim_ortasi_evren_ortalamasi():
    rng = np.random.default_rng(3)
    G = pd.DataFrame(rng.normal(0, 0.1, (50, 31)))
    R = T.rastgele_yollar(G, yol=2000)
    assert abs(np.nanmean(R) - G.to_numpy().mean()) < 0.003


def test_yuzdelik_ve_sart():
    assert T.yuzdelik(1.0, [0, 0.5, 2, 3]) == 0.5
    assert T.yuzdelik(0.5, [0, 0.5, 2, 3]) == 0.375
    o = {d: {"yuzdelik": 0.97} for d in T.DONEMLER}
    assert T.gecer_mi(o)
    o["son_sinav"]["yuzdelik"] = 0.94
    assert not T.gecer_mi(o)
