"""Dört durumlu plan kartı (plan_karti.py, PLAN.md madde 28) ve TUPRS vakası."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import ozet as O
import plan_karti as K
from gostergeler import gostergeler
from yardimci import sabit_ohlcv

VERI = Path(__file__).resolve().parent / "veri"


@pytest.fixture(scope="module")
def tuprs():
    from seviyeler import trend_cizgileri
    d = gostergeler(pd.read_csv(VERI / "TUPRS_IS_20261211.csv", index_col=0, parse_dates=True))
    return d, K.plan_karti(d, trend_cizgileri(d), True)


def test_tuprs_su_olursa_al(tuprs):
    d, k = tuprs
    assert k["durum"] == 2 and k["ad"] == "ŞU OLURSA AL"
    p = k["plan"]
    assert p["rr"] >= K.RR_MIN and p["stop"] < p["bolge"][0] < p["bolge"][1] <= p["giris"] + 0.01 < d["Close"].iloc[-1]
    assert p["tp1"] > d["Close"].iloc[-1]
    assert 0 < k["olasilik"] <= 1
    assert k["elinde"][0] == "azalt"                          # kırılım + sert mum günü
    # bir alt bant (200 günlük ort. + 300) de R/Ö ≥ 2 veriyor (kullanıcının beklediği bant)
    s200 = float(d["SMA200"].iloc[-1])
    alt = [x for x in K.bekleme_adaylari(k["g"]) if x[0]["alt"] - 1 <= s200 <= x[0]["ust"] + 1]
    assert alt and alt[0][5] >= K.RR_MIN


def test_kart_hic_bos_degil_ve_kurallar():
    x = gostergeler(sabit_ohlcv())
    for t in range(260, len(x), 25):
        k = K.plan_karti(x.iloc[:t + 1], olasilik=False)
        assert k["durum"] in (1, 2, 3, 4) and k["ad"] and k["fikir"] and k["elinde"][1]
        if k["durum"] == 4:
            assert k["neden"] and k["plan"] is None
        else:
            p = k["plan"]
            assert p["giris"] > p["stop"] and p["tp1"] > p["giris"] and p["rr"] >= K.RR_MIN - 0.05
            assert k["g"]["uzun_vade"] != "aşağı"
        if k["durum"] in (1, 3):
            assert not k["g"]["sert_mum"]


def test_durum3_kirilimda_al():
    m = lambda alt, ust, puan: {"alt": alt, "ust": ust, "puan": puan, "dipler": [], "kaynak": ["x"]}
    g = {"sert_mum": False, "plan": {"atr": 2.0, "fiyat": 99.5},
         "direncler": [m(100, 101, 7), m(102, 102.5, 3), m(106, 107, 6)]}
    p = K.durum3(g)
    assert p["giris"] == 101 and p["stop"] == 99 and p["tp1"] == 106 and p["rr"] == 2.5
    g["plan"]["fiyat"] = 98.5                                  # dirence 1,5 ATR uzak → yok
    assert K.durum3(g) is None
    g["plan"]["fiyat"], g["sert_mum"] = 99.5, True
    assert K.durum3(g) is None


def test_lot_ve_olasilik():
    assert K.lot(100.0, 95.0, 100_000) == 200 and K.lot(100.0, 101.0, 100_000) == 0
    x = gostergeler(sabit_ohlcv())
    assert K.banda_gelme_olasiligi(x, 0) == 1.0
    a, b = K.banda_gelme_olasiligi(x, 0.5), K.banda_gelme_olasiligi(x, 3)
    assert 0 <= b <= a <= 1


def test_gelecegi_gormuyor():
    ham = sabit_ohlcv()
    tam = gostergeler(ham)
    for t in (300, 380):
        a = K.plan_karti(tam.iloc[:t + 1], olasilik=True)
        b = K.plan_karti(gostergeler(ham.iloc[:t + 1]), olasilik=True)
        assert a["durum"] == b["durum"] and a["plan"] == b["plan"] and a["olasilik"] == b["olasilik"]


def test_tetik_gunleri():
    from olcum.plan_karti_testi import tetik_gunleri
    i = pd.date_range("2024-01-01", periods=30, freq="B")
    x = pd.DataFrame({"Low": 100.0, "Close": 101.0, "Volume": 1000.0}, index=i)
    x.iloc[5, x.columns.get_loc("Low")] = 95.0                      # 5. gün banda iner, kapanış 101 ≥ alt
    x.iloc[25, x.columns.get_loc("Close")] = 110.0                  # 25. gün kırılım, hacim yüksek
    x.iloc[25, x.columns.get_loc("Volume")] = 2000.0
    kart = pd.DataFrame({"durum": [2, 3, 2], "giris": [96.0, 105.0, 50.0], "b_alt": [94.0, np.nan, 40.0],
                         "b_ust": [96.0, np.nan, 50.0]}, index=[i[2], i[20], i[2]])
    assert list(tetik_gunleri(x, kart)) == [5, 25, -1]


def test_olcum_kartlari_gelecegi_gormuyor():
    from olcum.plan_karti_testi import gunluk_kartlar
    x = gostergeler(sabit_ohlcv())
    tam, kes = gunluk_kartlar(x.iloc[:300]), gunluk_kartlar(x.iloc[:290])
    pd.testing.assert_frame_equal(tam.iloc[:len(kes)], kes)


def test_kart_metni_tuprs(tuprs):
    _, k = tuprs
    m = K.kart_metni(k, hesap=100_000, ist=None, sira={"sira": 4, "liste_n": 31, "ilk_n": 5})
    adlar = [a for a, _ in m["satirlar"]]
    assert m["baslik"] == "ŞU OLURSA AL" and "Bekleme bandı" in adlar and "Lot (hesabın %1'i riskte)" in adlar
    assert "10 günde banda gelme" in adlar and "31 hisse içinde 4." in m["sira"]
    assert m["elinde"][0] == "Azalt" and "ölçülmedi" in m["olcum"]
    ist = {"gecti": {"2": False}, **{d: {"2": {"fazla": -0.003}} for d in ("gelistirme", "dogrulama", "son_sinav")}}
    assert "endeksi geçmedi" in K.kart_metni(k, ist=ist)["olcum"]
