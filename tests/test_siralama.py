"""Aşama 5: hisseler arası sıralama ve yeni ölçüm araçları."""
import numpy as np
import pandas as pd

import siralama as S
from olcum.altyapi import (bh_duzeltme, endeks_donemi_getirisi, fazla_getiri, maliyet_duyarlilik, portfoy_ozet,
                           tarih_bootstrap)
from ozellikler import hazirla
from yardimci import sabit_ohlcv


def _evren(n=6, gun=700):
    endeks = sabit_ohlcv(n=gun, seed=99)
    return {f"H{i}": hazirla(sabit_ohlcv(n=gun, seed=i), endeks, seviye=False) for i in range(n)}, endeks


def test_puan_tablosu_sirasi():
    t = pd.DataFrame({"MOM_12_1": [0.5, 0.1, -0.2], "RS126": [0.3, 0.0, -0.1], "EGIM200": [1, 0, -1],
                      "ADX": [30, 20, 10], "ATR_YUZDE": [0.01, 0.02, 0.03]}, index=["A", "B", "C"])
    p = S.puan_tablosu(t)
    assert list(p.index) == ["A", "B", "C"] and p.loc["A", "sira"] == 1
    assert p["puan"].between(0, 100).all()


def test_puan_eksik_faktor():
    t = pd.DataFrame({"MOM_12_1": [0.5, np.nan], "RS126": [0.3, np.nan], "EGIM200": [1, np.nan],
                      "ADX": [30, 20], "ATR_YUZDE": [0.01, 0.02]}, index=["A", "B"])
    p = S.puan_tablosu(t)
    assert np.isnan(p.loc["B", "puan"])                 # 2 faktörle sıralanmaz (en az 3 gerekir)
    assert np.isfinite(S.puan_tablosu(t[["ADX"]], {"ADX": 1}).loc["B", "puan"])   # tek faktörlü test çalışır


def test_siralama_gelecegi_gormuyor():
    """Bir gündeki sıralama, o günden sonraki veriler kesilince değişmemeli."""
    oz, endeks = _evren()
    t = list(oz.values())[0].index[500]
    tam = S.puan_tablosu(S.gun_tablosu(oz, t))
    kesik_endeks = endeks.iloc[:501]
    kesik = {f"H{i}": hazirla(sabit_ohlcv(n=700, seed=i).iloc[:501], kesik_endeks, seviye=False) for i in range(6)}
    k = S.puan_tablosu(S.gun_tablosu(kesik, t))
    pd.testing.assert_series_equal(tam["puan"].sort_index(), k["puan"].sort_index())


def test_gun_tablosu_bayat_veri_disarida():
    oz, _ = _evren(n=2)
    t = oz["H0"].index[-1]
    oz["H1"] = oz["H1"].iloc[:-20]
    assert list(S.gun_tablosu(oz, t).index) == ["H0"]


def test_ay_sonlari():
    idx = pd.bdate_range("2024-01-01", "2024-03-31")
    a = S.ay_sonlari(idx)
    assert list(a.strftime("%m-%d")) == ["01-31", "02-29", "03-29"]


def test_sembol_satiri():
    kayit = {"gecti": True, "ilk_n": 2, "son": {"tarih": "2026-12-11", "liste": [{"sembol": "A.IS"}, {"sembol": "B.IS"},
                                                                                    {"sembol": "C.IS"}]}}
    assert "2. sırada, ilk 2'te" in S.sembol_satiri("B.IS", kayit)
    assert "3. sırada." in S.sembol_satiri("C.IS", kayit)
    assert S.sembol_satiri("Z.IS", kayit) is None


def test_fazla_getiri_ve_endeks_donemi():
    assert np.allclose(fazla_getiri([0.05, -0.01], [0.02, 0.01]), [0.03, -0.02])
    ec = pd.Series([100.0, 110.0, 121.0], index=pd.bdate_range("2024-01-01", periods=3))
    r = endeks_donemi_getirisi(ec, [ec.index[0]], [ec.index[2]])
    assert abs(r[0] - 0.21) < 1e-12


def test_bootstrap_araligi():
    rng = np.random.default_rng(0)
    t = pd.bdate_range("2020-01-01", periods=600)
    pozitif = tarih_bootstrap(rng.normal(0.01, 0.01, 600), t)
    assert pozitif["alt"] > 0 and pozitif["pozitif_olasilik"] > 0.99
    sifir = tarih_bootstrap(rng.normal(0.0, 0.05, 600), t)
    assert sifir["alt"] < 0 < sifir["ust"]
    # aynı haftadaki işlemler birbirinin kopyasıysa aralık bağımsız varsayımdan geniş olmalı
    r = np.repeat(rng.normal(0, 0.02, 120), 5)
    tt = np.repeat(pd.date_range("2020-01-06", periods=120, freq="W-MON"), 5)
    b = tarih_bootstrap(r, tt)
    naif = 1.645 * r.std() / np.sqrt(len(r))
    assert (b["ust"] - b["alt"]) / 2 > 1.5 * naif


def test_maliyet_ve_bh():
    m = maliyet_duyarlilik([0.004, 0.004], (0.001, 0.003))
    assert abs(m[0][1] - 0.003) < 1e-12 and abs(m[1][1] - 0.001) < 1e-12
    assert list(bh_duzeltme([0.001, 0.5, 0.04], q=0.10)) == [True, False, True]
    assert not bh_duzeltme([0.2, 0.5]).any()


def test_portfoy_ozet():
    o = portfoy_ozet([0.1, -0.1, 0.1, 0.0])
    assert o["n"] == 4 and abs(o["en_buyuk_dusus"] + 0.1) < 1e-12 and abs(o["toplam"] - (1.1 * 0.9 * 1.1 - 1)) < 1e-12
