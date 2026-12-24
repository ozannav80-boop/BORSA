"""Döviz ve endeksler yeni motorda (23.12.2026, kullanıcı isteği: tek motor)."""
from datetime import datetime

import pandas as pd
import pytest

import enstruman as E
from kurum import bicim, denetim, grafik, kutu, motor, pazar, yorum
from test_kurum_tutarlilik import seri


@pytest.fixture(autouse=True)
def bist_sonra():
    yield
    pazar.ayarla("bist")


def _coz(tur, t, s, olcek):
    d = seri(tur, tohum=t)
    d[["Open", "High", "Low", "Close"]] *= olcek
    if not s.startswith(("^", "XU")):
        d["Volume"] = 0.0
    return motor.analiz(d, None, None, None, s, simdi=pd.Timestamp(d.index[-1]).to_pydatetime().replace(hour=9) + pd.Timedelta(days=1), bist=False)


def test_pazar_ve_yazim():
    assert [pazar.bul(s) for s in ("USDTRY=X", "EURTRY=X", "EURUSD=X", "DX-Y.NYB", "XU100.IS", "XBANK.IS", "^GSPC", "THYAO.IS", "XOM")] == ["kur", "kur", "parite", "dxy", "endeks", "endeks", "endeks", "bist", "abd"]
    pazar.ayarla("parite")
    assert bicim.f(1.06758) == "1,0676" and pazar.fiyat_adimi(1.06) == pytest.approx(1e-4)
    pazar.ayarla("endeks")
    assert bicim.f(10949.43) == "10.949,43" and pazar.fiyat_adimi(10949.) == .01 and pazar.uyarla("1 lira riske 2 lira; hissenin yeri") == "1 puan riske 2 puan; endeksin yeri"


def test_metinler_tutarli_ve_endekste_adet_yok():
    n = plan = 0
    for s, o in (("USDTRY=X", .5), ("EURUSD=X", .01), ("DX-Y.NYB", 1.), ("XU100.IS", 100.), ("^GSPC", 70.)):
        for tur in ("yukselen", "dusen", "yatay", "oynak"):
            for t in range(1, 5):
                a = _coz(tur, t, s, o)
                if not a["gecerli"]:
                    continue
                n += 1
                m = " ".join(denetim.metinler(a))
                assert not a.get("cumle_hatasi"), (s, tur, t, a["cumle_hatasi"])
                assert a["karar"]["etiket"] in ("GÖZLEM", "BEKLE") and "uzak dur uyarısı" not in m.lower() and " hissenin" not in m
                if pazar.PAZAR[a["pazar"]].get("alinmaz"):
                    assert " adet;" not in m and " lira" not in m and " TL" not in m, (s, tur, t)
                    assert all(not p["lot"] for p in (a["senaryo"]["kirilim"], a["senaryo"]["cekilme"]) if p)
                    plan += bool(a["anlam"]["planlar"])
                if s in ("USDTRY=X", "EURUSD=X", "DX-Y.NYB"):
                    assert "hacimli" not in " ".join(kutu.satirlar(a)) and "acim verisi yok" in " ".join(a["veri"]["notlar"])
                assert grafik.veri(a)["ond"] == (4 if s.endswith("=X") else 2)
    assert n >= 50 and plan >= 3


def test_yabanci_endeksin_mumu_kendi_saatinde_kapanir():
    """S&P 500'ün 23.12 mumu İstanbul 18.30'da kapanmış sayılıyordu; New York o saatte yeni açılmıştır."""
    g = pd.Timestamp("2026-12-23")
    z = lambda sa, dk=0, gun=23: datetime(2026, 12, gun, sa, dk)                    # İstanbul saati
    assert [E.son_mum_kesin(g, "^GSPC", z(*q)) for q in ((19, 0), (23, 30))] == [False, False] and E.son_mum_kesin(g, "^GSPC", z(0, 30, 24))
    assert not E.son_mum_kesin(g, "^GDAXI", z(18, 45)) and E.son_mum_kesin(g, "^GDAXI", z(20, 15))
    assert not E.son_mum_kesin(g, "XU100.IS", z(18, 0)) and E.son_mum_kesin(g, "XU100.IS", z(18, 45))      # BIST değişmedi
    assert not E.son_mum_kesin(g, "USDTRY=X", z(23, 0)) and E.son_mum_kesin(g, "USDTRY=X", z(4, 0, 24))
    assert yorum.kisa
