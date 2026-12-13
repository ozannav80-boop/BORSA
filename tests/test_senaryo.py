"""Senaryo karnesi (senaryo.py, PLAN.md 24)."""
import numpy as np
import pandas as pd

import senaryo as S


def _x(o, h, l, c, bas="2026-12-11"):
    return pd.DataFrame({"Open": o, "High": h, "Low": l, "Close": c}, index=pd.bdate_range(bas, periods=len(c)))


def test_islem_hedef_ve_stop():
    x = _x([100, 101, 102, 103] + [103] * 10, [101, 102, 111, 104] + [104] * 10, [99, 100, 101, 102] + [102] * 10,
           [100, 101, 110, 103] + [103] * 10)
    g, j, s = S._islem(x, 0, stop=95, hedef=110)
    assert s == "hedef" and j == 2 and abs(g - (110 / 101 - 1 - S.A_MALIYET)) < 1e-12
    x2 = _x([100, 101, 96] + [96] * 11, [101, 102, 97] + [97] * 11, [99, 100, 90] + [90] * 11, [100, 101, 92] + [92] * 11)
    g, j, s = S._islem(x2, 0, stop=95, hedef=110)
    assert s == "stop" and abs(g - (95 / 101 - 1 - S.A_MALIYET)) < 1e-12


def test_islem_vadesi_dolmadi():
    x = _x([100] * 5, [101] * 5, [99] * 5, [100] * 5)
    assert S._islem(x, 0, 95, 110) is None


def test_senaryo_ilk_olan():
    x = _x([100] * 7, [101, 101, 106, 101, 101, 101, 101], [99] * 7, [100, 100, 100, 100, 100, 100, 100])
    assert S._senaryo(x, 0, alim_alt=97, satis=105) == "yukari"
    y = _x([100] * 7, [101] * 7, [95] * 7, [100, 96, 100, 100, 100, 100, 100])
    assert S._senaryo(y, 0, alim_alt=97, satis=105) == "asagi"
    z = _x([100] * 7, [101] * 7, [99] * 7, [100] * 7)
    assert S._senaryo(z, 0, alim_alt=97, satis=105) == "yatay"


def test_yaz_bir_kez_ve_canli_baslangic(tmp_path):
    f = tmp_path / "s.csv"
    sat = {"veri_gunu": "2026-12-11", "sembol": "X", "kapanis": 1, "atr": 1, "alim_alt": 1, "alim_ust": 1, "stop": 1, "satis": 2,
           "kirilim": 2, "hedef2": None, "kod": "orta", "momentum": "alıcı", "alim_sinyali": 0}
    assert S.yaz(sat, f) == 1 and S.yaz(sat, f) == 0
    assert S.yaz(dict(sat, veri_gunu="2026-12-01", sembol="Y"), f) == 0


def test_puanla_uctan_uca(tmp_path):
    f = tmp_path / "s.csv"
    n = 15
    x = _x([100] + [101] * (n - 1), [101, 102, 111] + [104] * (n - 3), [99] * n, [100, 101, 110] + [103] * (n - 3))
    S.yaz({"veri_gunu": "2026-12-11", "sembol": "X", "kapanis": 100, "atr": 2, "alim_alt": 98, "alim_ust": 100, "stop": 95,
           "satis": 110, "kirilim": 111, "hedef2": None, "kod": "alim_yerinde", "momentum": "alıcı", "alim_sinyali": 1}, f)
    e = pd.Series(np.full(n, 1000.0), index=x.index)
    k = S.puanla({"X": x}, {"X": e}, f)
    assert k["A"]["n"] == 1 and k["A"]["fark"] > 0 and k["A"]["gecti"] is None
    assert k["B"]["n"] == 1 and k["B"]["yukari"] == 1
    assert "1/30" in S.karne_cumlesi(k)


def test_ozet_satiri_kisa():
    import senaryo as SN
    t = SN.ozet_satiri({"gecti": False}, {"A": {"n": 3, "min_n": 30, "gecti": None}})
    assert "geçmedi" in t and "3/30" in t and "%" not in t


def test_v2_cumlesi():
    import senaryo as SN
    z = {"n": 10, "fazla": -0.004}
    g = {"gecti": False, **{d: {"olay": z, "taban": z, "v1": z} for d in ("gelistirme", "dogrulama", "son_sinav")}}
    t = SN.v2_cumlesi(g)
    assert "geçmedi" in t and "30 işlem" in t and "%-0,40" in t
    assert SN.v2_cumlesi(None) == ""
