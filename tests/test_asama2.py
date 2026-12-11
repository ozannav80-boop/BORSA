"""Aşama 2 modülleri: rejim, zaman dilimi, seviyeler, kurulumlar, güven, ölçüm altyapısı."""
import numpy as np
import pandas as pd
import pytest

import kurulumlar as K
import seviyeler as SV
from guven import guven_puani, isaretler
from olcum.altyapi import ozet, simule
from olcum.evren import GIDIS_DONUS, donem
from ozellikler import hazirla
from rejim import YUKSELEN, rejim_serisi
from yardimci import sabit_ohlcv
from zaman_dilimi import haftalik_yon_serisi, saatlik_onay


@pytest.fixture(scope="module")
def tam():
    d, e = sabit_ohlcv(), sabit_ohlcv(seed=9)
    return d, e, hazirla(d, e)


def _esit(a, b):
    for k in b.columns:
        x, y = a[k], b[k]
        if x.dtype == object or y.dtype == object or x.dtype == bool:
            assert [None if (v is None or (isinstance(v, float) and np.isnan(v))) else v for v in x] == \
                   [None if (v is None or (isinstance(v, float) and np.isnan(v))) else v for v in y], k
        else:
            assert np.allclose(x.astype(float), y.astype(float), equal_nan=True, rtol=1e-9, atol=1e-9), k


@pytest.mark.parametrize("k", [300, 451, 599])
def test_hazirla_gelecegi_gormuyor(tam, k):
    d, e, x = tam
    _esit(x.iloc[:k], hazirla(d.iloc[:k], e))


@pytest.mark.parametrize("k", [300, 451, 599])
def test_kurulumlar_gelecegi_gormuyor(tam, k):
    d, e, x = tam
    a, b = K.tara(x), K.tara(hazirla(d.iloc[:k], e))
    for ad in K.KURULUMLAR:
        _esit(a[ad].iloc[:k], b[ad])


def test_seviyeler_canli_ile_seri_ayni(tam):
    d, _, x = tam
    for k in (300, 450, 600):
        canli = SV.seviyeler(d.iloc[:k])
        seri = x.iloc[k - 1]
        if canli["destek"]:
            assert canli["destek"][0]["p"] == pytest.approx(seri["S1"])
        if canli["direnc"]:
            assert canli["direnc"][0]["p"] == pytest.approx(seri["R1"])


def test_seviyeler_yapisi(tam):
    s = SV.seviyeler(tam[0])
    assert len(s["destek"]) <= 2 and len(s["direnc"]) <= 2
    assert all(m["p"] < s["fiyat"] for m in s["destek"]) and all(m["p"] > s["fiyat"] for m in s["direnc"])
    for m in s["destek"] + s["direnc"]:
        assert m["guc"] > 0 and m["kaynak"]


def test_yuvarlak_adim():
    assert SV.yuvarlak_adim(334) == 50 and SV.yuvarlak_adim(34) == 5 and SV.yuvarlak_adim(3.4) == 0.5
    assert SV.yuvarlak_adim(800) == 100


def test_rejim_yukselen():
    c = pd.Series(np.linspace(10, 40, 400), index=pd.bdate_range("2020-01-01", periods=400))
    d = pd.DataFrame({"Open": c, "High": c * 1.01, "Low": c * 0.99, "Close": c, "Volume": 1.0})
    r = rejim_serisi(d)["REJIM"]
    assert r.iloc[:199].isna().all()
    assert (r.iloc[-50:] == YUKSELEN).all()


def test_haftalik_yon_sadece_tamamlanmis_hafta():
    d = sabit_ohlcv()
    a = haftalik_yon_serisi(d)
    b = d.copy()
    b.iloc[-3:, b.columns.get_loc("Close")] *= 5          # bu haftanın son günleri değişse de
    son_hafta = d.index[-1].to_period("W-FRI")
    gunler = [i for i, t in enumerate(d.index) if t.to_period("W-FRI") == son_hafta]
    assert np.allclose(a.iloc[gunler], haftalik_yon_serisi(b).iloc[gunler], equal_nan=True)


def test_saatlik_onay():
    idx = pd.to_datetime(["2025-01-02 10:00", "2025-01-02 11:00", "2025-01-03 10:00", "2025-01-03 11:00"])
    d60 = pd.DataFrame({"Open": [10, 10, 10, 10.0], "High": [10, 12, 10, 10.0], "Low": [10, 10, 8, 10.0],
                        "Close": [10, 12, 8, 9.0], "Volume": [1, 1, 1, 1.0]}, index=idx)
    s = saatlik_onay(d60)
    assert s.loc["2025-01-02"] == 1 and s.loc["2025-01-03"] == -1


def test_tespit_hedef_risk_odul(tam):
    x = tam[2]
    for ad, df in K.tara(x).items():
        v = df[df["VAR"]]
        risk = (v["GIRIS"] - v["STOP"]) * v["YON"]
        assert (risk > 0).all()
        assert np.allclose((v["HEDEF"] - v["GIRIS"]) * v["YON"], 1.5 * risk)


def test_guven_puani():
    assert guven_puani(6, 0.70) == 100 and guven_puani(0, 0.30) == 0
    assert guven_puani(3, np.nan) == 25


def test_isaretler_kolonlari(tam):
    i = isaretler(tam[2], 1, [YUKSELEN])
    assert list(i.columns) == ["rejim", "haftalik", "seviye", "hacim", "endeks", "goreceli"]
    assert set(np.unique(i.to_numpy())) <= {0, 1}


# ---------- işlem simülasyonu ----------
def _x(rows):
    return pd.DataFrame(rows, columns=["Open", "High", "Low", "Close"], index=pd.bdate_range("2024-01-01", periods=len(rows)))


def test_simule_ayni_gun_ikisi_de_stop_sayilir():
    x = _x([(100, 100, 100, 100), (100, 100, 100, 100), (100, 120, 80, 100), (100, 100, 100, 100)])
    r = simule(x, [0], [1], [90.0], [110.0], 2)
    assert r.loc[0, "sonuc"] == "stop" and r.loc[0, "cikis"] == 90


def test_simule_hedef_ve_maliyet():
    x = _x([(100, 100, 100, 100), (100, 101, 99, 100), (100, 111, 99, 105), (100, 100, 100, 100)])
    r = simule(x, [0], [1], [90.0], [110.0], 2)
    assert r.loc[0, "sonuc"] == "hedef"
    assert r.loc[0, "getiri"] == pytest.approx(0.10 - GIDIS_DONUS)


def test_simule_bosluk_stopun_altinda_acilis():
    x = _x([(100, 100, 100, 100), (100, 101, 99, 100), (85, 86, 84, 85), (100, 100, 100, 100)])
    r = simule(x, [0], [1], [90.0], [110.0], 2)
    assert r.loc[0, "sonuc"] == "stop" and r.loc[0, "cikis"] == 85


def test_simule_sure_dolar_ve_satis_yonu():
    x = _x([(100, 100, 100, 100), (100, 101, 99, 100), (100, 101, 97, 98), (100, 100, 100, 100)])
    r = simule(x, [0], [-1], [110.0], [85.0], 2)
    assert r.loc[0, "sonuc"] == "sure" and r.loc[0, "getiri"] == pytest.approx(0.02 - GIDIS_DONUS)


def test_simule_vade_disi_ve_supheli_atlanir():
    x = _x([(100, 100, 100, 100)] * 4)
    assert simule(x, [2], [1], [90.0], [110.0], 2).empty
    assert simule(x, [0], [1], [90.0], [110.0], 2, supheli=np.array([False, True, False, False])).empty


def test_ozet():
    o = ozet(pd.DataFrame({"getiri": [0.02, -0.01, 0.03, -0.02]}))
    assert o["n"] == 4 and o["isabet"] == 0.5 and o["beklenen"] == pytest.approx(0.005)


def test_donemler():
    assert donem("2019-05-01") == "gelistirme" and donem("2024-05-01") == "dogrulama"
    assert donem("2026-01-05") == "son_sinav" and donem("2017-05-01") == "isinma"
