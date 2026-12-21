"""KURUM motoru: geleceği görmüyor mu, seviyeler ve planlar tutarlı mı, karar yasaklara uyuyor mu."""
import numpy as np
import pandas as pd
import pytest

from kurum import karar as KR
from kurum import teknik as T
from yardimci import sabit_ohlcv


@pytest.fixture(scope="module")
def d():
    return sabit_ohlcv()


def _ayni(a, b):
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_ayni(a[k], b[k]) for k in a)
    if isinstance(a, (list, tuple)):
        return len(a) == len(b) and all(_ayni(p, q) for p, q in zip(a, b))
    return np.isclose(a, b, equal_nan=True) if isinstance(a, (float, np.floating)) else a == b


def test_gelecegi_gormez(d):
    tam = T.hazirla(d)
    for i in (300, 351, 402, 449):
        assert _ayni(T.oku(tam, i), T.oku(T.hazirla(d.iloc[:i + 1]))), i


def test_seviye_ve_plan_tutarli(d):
    x = T.hazirla(d)
    for i in range(260, len(x), 7):
        o = T.oku(x, i)
        c, a = o["fiyat"], o["atr"]
        for bs, y in ((o["direnc"], 1), (o["destek"], -1)):
            for b in bs:
                assert b["ust"] - b["alt"] <= T.BOLGE_ATR * a + 1e-9 and b["neden"] and y * (b["alt"] - c) >= -1e-9 or y < 0 and b["ust"] <= c
            u = [b["alt"] if y > 0 else -b["ust"] for b in bs]
            assert u == sorted(u)
        for k in ("yukari", "cekilme"):
            p = o["plan"].get(k)
            if p:
                assert p["stop"] <= p["giris"] - a + 1e-9 and p["giris"] - p["stop"] <= 2 * a + 1e-9
                assert p["giris"] < p["h1"] <= p["h2"] <= p["giris"] + 5 * a + 1e-9
                ara = [b["alt"] for b in o["direnc"] if p["giris"] < b["alt"] < p["h1"] - 1e-9]
                assert not ara, "aradaki direnç atlanmış"


def _okuma(**k):
    p = dict(giris=100.0, stop=95.0, h1=110.0, h2=115.0, bolge=dict(alt=98, ust=100))
    return {**dict(ana=1, uzama=1.0, rsi=60.0, fiyat=101.0, hacim=1.5, dusuk=100.5, yesil=True, plan=dict(yukari=p)), **k}


def test_karar_yasaklari():
    once = _okuma(fiyat=99.0)
    assert KR.karar(_okuma(), once, 80)["karar"] == "AL"
    assert KR.karar(_okuma(ana=-1), once, 80)["karar"] == "UZAK DUR"
    assert KR.karar(_okuma(), once, 20)["karar"] == "UZAK DUR"
    for ok, on, pn in ((_okuma(ana=0), once, 80), (_okuma(), once, 50), (_okuma(rsi=80.0), once, 80), (_okuma(uzama=3.0), once, 80),
                       (_okuma(hacim=1.0), once, 80), (_okuma(fiyat=99.5), once, 80), (_okuma(), _okuma(fiyat=100.5), 80), (_okuma(), once, None),
                       (_okuma(fiyat=109.0), once, 80)):
        assert KR.karar(ok, on, pn)["karar"] == "BEKLE"


def test_puan():
    assert KR.puan(90, None, None) == pytest.approx((90 + 50 + 50) / 3)
    assert KR.puan(None, None, float("nan")) is None


def test_bilanco_acilandigi_gunden_once_kullanilmaz():
    from olcum.kurum_testi import sutunlar
    k = pd.DataFrame(dict(sembol=["A", "B"], gun=pd.to_datetime(["2025-05-05", "2025-05-05"]), tahmin=[1.0, 1.0], gercek=[2.0, 0.5], surpriz=[100.0, -50.0]))
    assert not len(sutunlar(k, pd.DataFrame(), pd.Timestamp("2025-05-04"), ["A", "B"]).dropna(how="all"))
    s = sutunlar(k, pd.DataFrame(), pd.Timestamp("2025-05-05"), ["A", "B"])
    assert s.loc["A", "kazanc"] > s.loc["B", "kazanc"]
