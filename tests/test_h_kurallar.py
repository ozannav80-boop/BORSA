"""Aşama 2 kuralları: geleceği görmeme ve elle kurulmuş örnekler."""
import numpy as np
import pandas as pd

from olcum.h_kurallar import KURALLAR, bayraklar, islemler
from olcum.veri_paneli import hisse_hazirla
from yardimci import sabit_ohlcv


def _xu(d):
    return pd.DataFrame({"Open": d["Close"] * 0 + 100.0, "Close": d["Close"] * 0 + 100.0, "USD": 30.0}, index=d.index)


def _hazir(d):
    x = hisse_hazirla(d, _xu(d))
    x["CARPAN"], x["SUPHELI"] = 1.0, False
    return x


def test_bayraklar_gelecegi_gormuyor():
    d = sabit_ohlcv(700)
    tam = bayraklar(_hazir(d))
    for k in (300, 451, 640):
        kis = bayraklar(_hazir(d.iloc[:k]))
        assert (tam.iloc[:k].to_numpy() == kis.to_numpy()).all()


def test_h1_cikis_sma5_ustu_kapanis():
    d = sabit_ohlcv(400)
    x = _hazir(d)
    olay = pd.Series(False, index=x.index)
    olay.iloc[300] = True
    df = islemler(x, olay, "h1", pd.Series(True, index=x.index), "X")
    assert len(df) == 1
    r = df.iloc[0]
    j = int(r.t + r.gun)
    c, s5 = x["Close"].to_numpy(), x["SMA5"].to_numpy()
    ilk = next((k for k in range(301, 311) if c[k] > s5[k]), 310)
    assert j == ilk and r.giris == x["Open"].iloc[301]


def test_kirilim_stop_gun_ici():
    d = sabit_ohlcv(400)
    x = _hazir(d)
    olay = pd.Series(False, index=x.index)
    olay.iloc[300] = True
    df = islemler(x, olay, "kirilim", pd.Series(True, index=x.index), "X")
    if len(df):
        r = df.iloc[0]
        if r.sebep == "stop":
            assert r.cikis <= r.stop + 1e-9 or r.cikis == x["Open"].iloc[int(r.t + r.gun)]
        assert 1 <= r.gun <= 20 and r.net < r.brut
