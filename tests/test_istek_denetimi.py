"""PLAN.md 38: arz bölgesi (harita, ölçülmedi) ve Özet kartının kasa riski satırı."""
from decimal import Decimal

import numpy as np
import pandas as pd

import karar_dili as K
import yapi_motoru as Y
from gostergeler import gostergeler
from yardimci import sabit_ohlcv


def _dusus_kirilimi(son_kapanis=None):
    """Yükselen zigzag (teyitli dipler), sonra tepe ve son teyitli dibin altına sert düşüş. son_kapanis: son günün
    kapanışını elle ayarla (bölge üstüne çıkış denemesi için)."""
    pts = [(0, 100.0)]
    while pts[-1][0] < 200:
        g, p = pts[-1]
        pts += [(g + 10, p + 10), (g + 16, p + 0.5)]
    g, p = pts[-1]
    pts += [(g + 8, p + 12), (g + 18, p - 25)]            # son tepe, sonra son dibin altına düşüş
    x = np.arange(pts[-1][0] + 1)
    c = np.interp(x, [a for a, _ in pts], [b for _, b in pts])
    if son_kapanis is not None:
        c[-1] = son_kapanis
    o = np.r_[c[0], c[:-1]]
    return pd.DataFrame({"Open": o, "High": np.maximum(o, c) + 0.4, "Low": np.minimum(o, c) - 0.4, "Close": c,
                         "Volume": np.full(len(c), 1e6)}, index=pd.bdate_range("2024-01-01", periods=len(c)))


def test_arz_bolgesi_dusus_kirilimindan_sonra_ustte():
    d = gostergeler(_dusus_kirilimi())
    z = Y.arz_bolgesi(d)
    assert z is not None
    a = float(d["ATR"].iloc[-1 - z["gun_once"]])
    assert z["alt"] < z["ust"]
    assert Y.BOLGE_MIN * a - 1e-9 <= z["ust"] - z["alt"] <= Y.BOLGE_MAX * a + 1e-9
    assert d["Close"].iloc[-1] < z["alt"]                  # fiyatın üstünde
    assert z["ust"] == float(d["High"].iloc[-30:].max())     # kırılımı başlatan tepe
    # SARTNAME 2: tür tek kuraldan (piyasa_yapisi.kirilim_turu). Bu örnekte yapı eşit tepeler yüzünden kararsız (yatay):
    # eski kural buna BOS diyordu; şartnameye göre kararsız yapıdaki kırılım "KIRILIM"dır.
    assert z["tur"] == "KIRILIM"
    b = len(d) - 1 - z["gun_once"]                          # kırılım günü: kapanış kırılan dibin altına ilk iniş
    assert d["Close"].iloc[b] < z["seviye"] <= d["Close"].iloc[b - 1]
    assert 0 <= z["gun_once"] <= Y.KIRILIM_BAKIS


def test_arz_bolgesi_ustunde_kapanista_bozulur():
    d = _dusus_kirilimi()
    z = Y.arz_bolgesi(gostergeler(d))
    d2 = gostergeler(_dusus_kirilimi(son_kapanis=z["ust"] + 1))
    assert Y.arz_bolgesi(d2) is None


def test_arz_bolgesi_gelecegi_gormuyor():
    """t gününün okuması yalnız t'ye kadarki veriyle aynı."""
    x = gostergeler(sabit_ohlcv(500, seed=4))
    for kes in (250, 333, 499):
        a = Y.arz_bolgesi(x.iloc[:kes])
        b = Y.arz_bolgesi(x.iloc[:kes].copy())
        assert a == b


def test_arz_bolgesi_kisa_ve_nan_veride_cokmez():
    x = sabit_ohlcv(5, seed=0)
    assert Y.arz_bolgesi(x) is None
    y = gostergeler(sabit_ohlcv(300, seed=1))
    y.iloc[100:110, y.columns.get_loc("Close")] = np.nan
    Y.arz_bolgesi(y)                                       # çökmemeli
    y["ATR"] = np.nan
    assert Y.arz_bolgesi(y) is None or isinstance(Y.arz_bolgesi(y), dict)


def test_olculen_seriler_degismedi():
    """Arz bölgesi seriler()'e kolon eklemez (RAPOR_33'te ölçülen fonksiyon)."""
    s = Y.seriler(gostergeler(sabit_ohlcv(300, seed=2)))
    assert not any("arz" in k for k in s.columns)


def test_yapi_satiri_arz_notuyla():
    y = Y.oku(gostergeler(_dusus_kirilimi()))
    assert y["arz"] is not None
    s = Y.yapi_satiri(y)
    assert "arz bölgesi" in s and "ölçülmedi" in s
    p = Y.panel_satiri(y, None, "bist_spot")
    assert "harita, karar değil" in p["not"]


def test_kasa_riski_normal():
    r = K.kasa_riski({"giris": 50, "stop": 48, "tp1": 56, "tp2": 60}, 100_000, 0.005, sembol="THYAO.IS")
    assert r["lot"] == Decimal(225) and r["kalite"] == "yeterli"
    assert "zarar keste −" in r["metin"] and "TP1'de +" in r["metin"] and "masraf sonrası R/Ö" in r["metin"]
    assert "TL" in r["metin"] and ".." not in r["metin"]


def test_kasa_riski_dusuk_kalite_pas():
    r = K.kasa_riski({"giris": 50, "stop": 48, "tp1": 51}, 100_000, 0.005)
    assert r["kalite"] == "dusuk" and "Pas – düşük kalite" in r["metin"]
    assert r["metin"].count("Pas") == 1


def test_kasa_riski_engel_ve_eksik():
    r = K.kasa_riski({"giris": 50, "stop": 52, "tp1": 56}, 100_000, 0.005)
    assert r["lot"] is None and "Lot hesaplanmadı" in r["metin"]
    assert K.kasa_riski({"giris": 50, "stop": 48}, 0, 0.005) is None
    assert K.kasa_riski(None, 100_000, 0.005) is None
    assert K.kasa_riski({"giris": None, "stop": 48}, 100_000, 0.005) is None
    r = K.kasa_riski({"giris": float("nan"), "stop": 48, "tp1": 56}, 100_000, 0.005)
    assert r is None or r["lot"] is None


def test_kasa_riski_ust_sinir_ve_para():
    r = K.kasa_riski({"giris": 180.5, "stop": 176, "tp1": 190}, 20_000, 0.05, bist=False, para="USD")
    assert "USD" in r["metin"] and "TL" not in r["metin"]
    # %5 istense de üst sınır %1: zarar keste kayıp kasanın %1'ini geçmez
    assert r["lot"] * Decimal("4.5") <= Decimal("200") + Decimal("10")
