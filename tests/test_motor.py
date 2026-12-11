"""Aşama 3: motor.karar(), stop/hedef, lojistik regresyon, tahmin defteri."""
import copy

import numpy as np
import pandas as pd
import pytest

import defter
import motor as M
from ozellikler import hazirla
from yardimci import sabit_ohlcv


@pytest.fixture(scope="module")
def veri():
    return sabit_ohlcv(n=700), sabit_ohlcv(n=700, seed=9)


def _ayar(guvenilir=True, tip="kural"):
    a = M.ayar_yukle()
    if a is None:
        pytest.skip("motor_ayar.json yok (python -m olcum.motor_egit)")
    a = copy.deepcopy(a)
    for hz in ("kisa", "uzun"):
        a[hz]["guvenilir"] = guvenilir
    return a


def test_karar_yapisi(veri):
    k = M.karar(veri[0], veri[1], {"kritik": 0}, ayar=_ayar())
    assert set(k) >= {"kisa", "uzun", "celiski", "veri_uyarisi"}
    for hz in ("kisa", "uzun"):
        v = k[hz]
        assert set(v) >= {"sinyal", "olasilik", "giris", "stop", "hedef", "guven", "kanit", "gecersiz", "nedenler"}
        assert v["sinyal"] in ("AL", "BEKLE", "SAT")
        assert 0 <= v["guven"] <= 100 and 1 <= len(v["nedenler"]) <= 3
        if v["sinyal"] == "AL":
            assert v["stop"] < v["giris"] < v["hedef"] and v["risk_odul"] >= M.MIN_RISK_ODUL
        if v["sinyal"] == "SAT":
            assert v["hedef"] < v["giris"] < v["stop"]


def test_guvenilir_degilse_hep_bekle(veri):
    k = M.karar(veri[0], veri[1], {"kritik": 0}, ayar=_ayar(guvenilir=False))
    for hz in ("kisa", "uzun"):
        assert k[hz]["sinyal"] == "BEKLE" and "güvenilir sinyal yok" in k[hz]["kanit"]


def test_ayar_yoksa_bekle(veri, tmp_path):
    k = M.karar(veri[0], veri[1], ayar={})
    assert k["kisa"]["sinyal"] == "BEKLE" and "motor_egit" in k["kisa"]["kanit"]


def test_kisa_veri():
    k = M.karar(sabit_ohlcv(n=100))
    assert k["kisa"]["sinyal"] == "BEKLE" and k["veri_uyarisi"] == "Veri yetersiz."


def test_kullanici_ayari_karari_degistirmez(veri):
    import yatirim_paneli as yp
    a = _ayar()
    once = M.karar(veri[0], veri[1], ayar=a)
    yedek = dict(yp.KS_AYAR)
    try:
        yp.KS_AYAR.update(ufuk=99, min_olas=0.9, maks_atr=0.1)
        sonra = M.karar(veri[0], veri[1], ayar=a)
    finally:
        yp.KS_AYAR.clear()
        yp.KS_AYAR.update(yedek)
    assert once == sonra


def test_temel_kritik_bayrak_uzun_al_engeller(veri):
    a = _ayar()
    a["uzun"] = {"tip": "kural", "kural_olasilik": {"1": 0.6, "0": 0.5, "-1": 0.4}, "guvenilir": True, "kanit": {}}
    # kuralı her gün AL verecek şekilde zorla
    eski = M.kural
    try:
        M.kural = lambda hz, f: pd.Series(1, index=f.index)
        temiz = M.karar(veri[0], veri[1], {"kritik": 0}, ayar=a)["uzun"]
        bayrakli = M.karar(veri[0], veri[1], {"kritik": 1}, ayar=a)["uzun"]
    finally:
        M.kural = eski
    if temiz["sinyal"] == "AL":
        assert bayrakli["sinyal"] == "BEKLE" and any("temel" in n for n in bayrakli["nedenler"])


def test_ozellik_tablosu_gelecegi_gormuyor(veri):
    d, e = veri
    tam, _ = M.ozellik_tablosu(hazirla(d, e))
    for k in (400, 650):
        kes, _ = M.ozellik_tablosu(hazirla(d.iloc[:k], e))
        for kol in set(M.OZELLIK["kisa"]) | set(M.OZELLIK["uzun"]):
            assert np.allclose(tam[kol].iloc[:k].astype(float), kes[kol].astype(float), equal_nan=True), kol


@pytest.mark.parametrize("hz", ["kisa", "uzun"])
def test_stop_hedef(hz):
    s, h, rr = M.stop_hedef(hz, 1, 100.0, 2.0, 97.0, 110.0, 95.0, 105.0, 120.0)
    assert s < 100 < h and rr == pytest.approx((h - 100) / (100 - s))
    s, h, rr = M.stop_hedef(hz, -1, 100.0, 2.0, 90.0, 103.0, 95.0, 105.0)
    assert h < 100 < s
    assert all(np.isnan(v) for v in M.stop_hedef(hz, 1, 100.0, np.nan, 97, 110, 95, 105))


def test_kisa_yakin_direnc_risk_odulu_dusurur():
    s, h, rr = M.stop_hedef("kisa", 1, 100.0, 2.0, 99.0, 100.5, 95, 105)
    assert rr < M.MIN_RISK_ODUL


def test_lojistik_isaret_ve_olasilik():
    rng = np.random.default_rng(0)
    Z = rng.normal(size=(2000, 2))
    y = (Z[:, 0] + 0.3 * rng.normal(size=2000) > 0).astype(float)
    w = M.lojistik_egit(Z, y, l2=1.0)
    assert w[1] > 1 and abs(w[2]) < 0.5
    p = M.lojistik_tahmin(Z, w)
    assert ((p > 0) & (p < 1)).all() and ((p > 0.5) == (y == 1)).mean() > 0.85


def test_matris_nan_ve_kirpma():
    f = pd.DataFrame({"a": [1.0, np.nan, 3.0, 1000.0]})
    Z, ort, std = M.matris(f, ["a"])
    assert np.isfinite(Z).all() and Z.max() <= 5


def test_ayar_dosyasi():
    a = M.ayar_yukle()
    if a is None:
        pytest.skip("motor_ayar.json yok")
    for hz in ("kisa", "uzun"):
        assert a[hz]["tip"] in ("kural", "lojistik") and isinstance(a[hz]["guvenilir"], bool)
        assert "son_sinav" in a[hz]


# ---------- defter ----------
def test_defter_yaz_tekrar_yok_ve_puanla(tmp_path):
    f = tmp_path / "d.csv"
    idx = pd.bdate_range("2025-01-01", periods=30)
    c = pd.Series(np.linspace(100, 130, 30), index=idx)
    k = {"tarih": "2025-01-01", "ayar_tarihi": "x",
         "kisa": {"sinyal": "BEKLE", "ham_sinyal": "AL", "olasilik": 0.5, "stop": None, "hedef": None},
         "uzun": {"sinyal": "AL", "ham_sinyal": "AL", "olasilik": 0.6, "stop": 90, "hedef": 120}}
    assert defter.deftere_yaz("X", k, 100, f) == 1
    assert defter.deftere_yaz("X", k, 100, f) == 0
    k2 = dict(k, tarih=f"{idx[-1]:%Y-%m-%d}")
    assert defter.deftere_yaz("X", k2, 130, f) == 1
    p = defter.puanla({"X": c}, f)
    assert p["kisa"]["n"] == 0 and p["kisa"]["ham_n"] == 1 and p["kisa"]["ham_isabet"] == 1.0
    assert p["uzun"]["n"] == 1 and p["uzun"]["isabet"] == 1.0
    assert p["kisa"]["bekleyen"] == 1
    assert "ham görüşü 1 kez" in defter.karne_satiri(p, "kisa")


def test_defter_gecersiz_fiyati_yazmaz(tmp_path):
    f = tmp_path / "d.csv"
    k = {"tarih": "2025-01-02", "kisa": {"sinyal": "BEKLE"}, "uzun": {"sinyal": "BEKLE"}}
    assert defter.deftere_yaz("X", k, float("nan"), f) == -1 and not f.exists()


def test_defter_eski_bicimi_kenara_alir(tmp_path):
    f = tmp_path / "tahmin_defteri.csv"
    f.write_text("kayit_zamani,sembol,tahmin\n2025-01-01,X,AL\n", encoding="utf-8-sig")
    assert defter.oku(f) is None
    k = {"tarih": "2025-01-02", "ayar_tarihi": "x",
         "kisa": {"sinyal": "BEKLE", "ham_sinyal": "BEKLE"}, "uzun": {"sinyal": "BEKLE", "ham_sinyal": "AL"}}
    assert defter.deftere_yaz("X", k, 100, f) == 1
    assert (tmp_path / "tahmin_defteri_eski.csv").exists()
    assert defter.oku(f)["uzun_ham"].tolist() == ["AL"]


def test_karar_seviyeleri(veri):
    k = M.karar(veri[0], veri[1], ayar=_ayar())
    for rol, p, kaynak in k["seviyeler"]:
        assert rol in ("destek", "direnç") and p > 0 and kaynak
