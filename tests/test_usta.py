"""Usta kuralları (RAPOR_17, RAPOR_18): Turtle seviyeleri ve işlem kuralı, trend şablonu, geleceği görmeme."""
import numpy as np
import pandas as pd

from olcum import turtle_testi as TT
from olcum import usta_portfoy_testi as UP
from yardimci import sabit_ohlcv


def _seri(c, yay=0.5):
    idx = pd.bdate_range("2020-01-01", periods=len(c))
    c = np.asarray(c, float)
    return pd.DataFrame({"Open": c, "High": c + yay, "Low": c - yay, "Close": c, "Volume": 1e6}, index=idx)


def test_seviyeler_gelecegi_gormuyor():
    x = sabit_ohlcv()
    tam, kes = TT.seviyeler(x), TT.seviyeler(x.iloc[:400])
    pd.testing.assert_frame_equal(tam.iloc[:400], kes)


def test_islem_kirilim_ve_20_gun_cikisi():
    """60 gün yatay (100), sonra yükseliş, sonra sert düşüş: giriş kırılımın ertesi açılışı, çıkış 20 gün dibinin altı."""
    c = np.r_[np.full(60, 100.0), np.linspace(101, 130, 30), np.linspace(129, 100, 30)]
    x = _seri(c)
    isl = TT.islemler(x)
    t, g, ci, fiyat, giris, acik, neden = isl[0]
    assert t == 60 and g == 61 and giris == c[61]
    sv = TT.seviyeler(x)
    assert c[ci] < sv["alt20"].iloc[ci] and all(c[k] >= sv["alt20"].iloc[k] for k in range(g, ci))
    assert neden in ("20 gün dibi", "stop") and fiyat == (c[ci + 1] if neden == "20 gün dibi" else fiyat)


def test_stop_acilis_boslugu():
    """Girişten sonra açılış stop'un altına düşerse çıkış açılıştan."""
    c = np.r_[np.full(60, 100.0), [102.0, 103.0, 80.0, 80.0]]
    x = _seri(c, yay=0.5)
    t, g, ci, fiyat, giris, acik, neden = TT.islemler(x)[0]
    assert neden == "stop" and ci == 62 and fiyat == 80.0


def test_kontrol_kirilimsiz_giris():
    c = np.r_[np.full(60, 100.0), np.full(10, 99.0)]
    x = _seri(c)
    assert TT.islemler(x) == [] or all(e[0] >= 55 for e in TT.islemler(x))
    assert len(TT.islemler(x, kirilim=False)) >= 1


def test_trend_sablonu():
    yukari = _seri(np.linspace(50, 150, 400))
    assert UP.trend_sablonu(yukari, yukari.index[-1])
    asagi = _seri(np.linspace(150, 50, 400))
    assert not UP.trend_sablonu(asagi, asagi.index[-1])
    kisa = _seri(np.linspace(50, 150, 200))
    assert not UP.trend_sablonu(kisa, kisa.index[-1])
    # geleceği görmez: a sonrasındaki veri sonucu değiştirmez
    uz = _seri(np.r_[np.linspace(50, 150, 400), np.linspace(150, 20, 100)])
    assert UP.trend_sablonu(uz, uz.index[399]) == UP.trend_sablonu(yukari, yukari.index[-1])
