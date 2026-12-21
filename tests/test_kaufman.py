import numpy as np
import pandas as pd

from gostergeler import kaufman
from olcum.kaufman_testi import olay_serileri
from yardimci import sabit_ohlcv


def test_gelecegi_gormuyor():
    x = sabit_ohlcv()
    tam, kes = olay_serileri(x), olay_serileri(x.iloc[:450])
    assert tam.to_numpy().any()
    assert (tam.iloc[:450].to_numpy() == kes.to_numpy()).all()


def test_olay_dogru_gunde():
    c = pd.Series(np.r_[np.linspace(100, 80, 80), [120.0], [121.0], np.linspace(122, 130, 8), [60.0], [59.0]],
                  index=pd.bdate_range("2024-01-01", periods=92))
    o = olay_serileri(pd.DataFrame({"Close": c}))
    assert list(np.flatnonzero(o["kaufman_ustu"])) == [80]        # yalnız ikisinin de üstüne çıktığı ilk gün
    assert list(np.flatnonzero(o["kaufman_alti"])) == [90]        # yalnız altına indiği ilk gün


def test_kaufman_tanimi():
    c = pd.Series(np.arange(1.0, 101.0))                          # düz yükseliş: verim 1, katsayı 0,666²
    k = kaufman(c)
    assert k.iloc[:21].isna().all()
    assert np.isclose(k.iloc[50] - k.iloc[49], 0.666 ** 2 * (50 + 1 - k.iloc[49]))
