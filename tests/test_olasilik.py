"""Olasılık motoru: özellikler geleceği görmüyor, etiket doğru günde, model JSON'a yazılıp okunuyor."""
import numpy as np
import pandas as pd

from olasilik import model as MD
from olasilik.etiket import etiketle
from olasilik.ozellik import OZELLIKLER, hisse_ozellikleri
from olcum.veri_paneli import hisse_hazirla
from yardimci import sabit_ohlcv


def _xu(d):
    x = pd.DataFrame({"Open": 100.0, "Close": 100.0, "USD": 30.0, "REJIM_USD": True, "VOL_YUZDELIK": 0.5,
                      "USD20": 0.01}, index=d.index)
    return x


def _hazir(d):
    x = hisse_hazirla(d, _xu(d))
    x["CARPAN"], x["SUPHELI"] = 1.0, False
    return x


def test_ozellikler_gelecegi_gormuyor():
    d = sabit_ohlcv(700)
    tam = hisse_ozellikleri(_hazir(d), _xu(d))
    for k in (320, 512, 690):
        kis = hisse_ozellikleri(_hazir(d.iloc[:k]), _xu(d.iloc[:k]))
        a, b = tam.iloc[:k].to_numpy(float), kis.to_numpy(float)
        assert np.allclose(a, b, equal_nan=True)


def test_etiket_ust_bariyer():
    d = sabit_ohlcv(400)
    x = _hazir(d)
    e = etiketle(x)
    t = int(np.flatnonzero(e["GECERLI"].to_numpy())[100])
    o, h, l = x["Open"].to_numpy(), x["High"].to_numpy(), x["Low"].to_numpy()
    S = (x["Low"].rolling(10).min() - 0.5 * x["ATR"]).to_numpy()[t]
    E = o[t + 1]
    U = 2 * E - S
    beklenen = 0
    for j in range(t + 1, t + 11):
        if (j > t + 1 and o[j] <= S) or l[j] <= S:
            beklenen = -1
            break
        if (j > t + 1 and o[j] >= U) or h[j] >= U:
            beklenen = 1
            break
    assert e["SINIF"].iloc[t] == beklenen


def test_model_json_gidis_donus(tmp_path):
    rng = np.random.default_rng(0)
    X = rng.normal(size=(600, len(OZELLIKLER)))
    y = (X[:, 0] + rng.normal(size=600) > 0).astype(float)
    m = MD.OlasilikModeli(OZELLIKLER).egit(X[:400], y[:400], X[400:], y[400:])
    f = tmp_path / "m.json"
    MD.kaydet({"olasilik": m.sozluk(), "kantil": {}}, f)
    m2 = MD.yukle(f)["olasilik"]
    assert np.allclose(m.olasilik(X[:50]), m2.olasilik(X[:50]))
    assert 0 <= m2.esik <= 1
