"""Kripto yeni Teknik ekranında (22.12.2026, kullanıcı isteği): 7/24 takvim, küçük fiyat, kesirli adet, doğru dil. Karar yalnız GÖZLEM ya da BEKLE'dir."""
from datetime import datetime

import numpy as np
import pandas as pd
import pytest

import piyasa_yapisi as PY
from kurum import bicim, grafik, islem_plani, motor, pazar, saglama, zaman
from test_kurum_pazar import _hepsi
from test_kurum_tutarlilik import seri

SIMDI = datetime(2026, 12, 22, 9, 0)                                             # İstanbul saati: 21.12 mumu 03.00'te kapandı


@pytest.fixture(autouse=True)
def bist_sonra():
    yield
    pazar.ayarla("bist")


def _kripto(tur="yukselen", tohum=2, olcek=1.0, son="2026-12-21"):
    d = seri(tur, tohum=tohum)
    d.index = pd.date_range(end=son, periods=len(d), freq="D")
    d[["Open", "High", "Low", "Close"]] *= olcek
    return d


def _coz(d, s="BTC-USD", **k):
    return motor.analiz(d, None, k.pop("saatlik", None), {}, s, simdi=k.pop("simdi", SIMDI), bist=False, **k)


def test_pazar_ve_ad():
    assert [pazar.bul(s) for s in ("BTC-USD", "ETH-USDT", "BRK-B", "GC=F", "TUPRS.IS")] == ["kripto", "kripto", "abd", "ons", "bist"]
    assert _coz(_kripto())["ad"] == "Bitcoin" and _coz(_kripto(), "PEPE-USD")["ad"] == "PEPE"


@pytest.mark.parametrize("fiyat,yazi,adim", [(45712.4, "45.712", 1), (1485.67, "1.485,7", .1), (57.45, "57,45", .01), (7.5, "7,500", .001), (.7497, "0,7497", .0001), (.04741, "0,04741", .00001)])
def test_fiyat_hassasiyeti(fiyat, yazi, adim):
    pazar.ayarla("kripto")
    assert bicim.f(fiyat) == yazi and pazar.fiyat_adimi(fiyat) == pytest.approx(adim) and adim / fiyat < 1.1e-3
    pazar.ayarla("bist")
    assert bicim.f(1234.5) == "1.234,50" and bicim.f(.76) == "0,76"


def test_hafta_pazar_ay_takvimle_biter():
    d = _kripto(son="2026-12-20")                                                # pazar
    w = PY.haftalik_veri(d)
    assert w.index[-1] == pd.Timestamp("2026-12-20") and w["High"].iloc[-1] == d["High"].iloc[-7:].max()
    assert PY.haftalik_veri(d.iloc[:-1]).index[-1] == pd.Timestamp("2026-12-13")   # cumartesi: hafta bitmedi
    m = _kripto(son="2026-10-31")                                                # cumartesiye denk gelen ay sonu
    assert str(zaman.aylik_veri(m).index[-1]) == "2026-10" and str(zaman.aylik_veri(m.iloc[:-1]).index[-1]) == "2026-09"
    b = seri("yukselen", tohum=2)
    assert not PY.yedi_gun(b.index) and PY.haftalik_veri(b).equals(PY.haftalik_veri(b, "W-FRI"))      # borsa takvimi değişmedi


def test_gun_ucte_kapanir_ve_acik_mum_kendi_gunune_cizilir():
    """Gece 01:30'da (İstanbul) UTC günü hâlâ 21.12'dir: o mum açıktır, grafikte 22.12 diye çizilmez."""
    a = _coz(_kripto(), simdi=datetime(2026, 12, 22, 1, 30))
    assert a["veri"]["acik_mum"] and a["tarih"] == pd.Timestamp("2026-12-20") and grafik.veri(a)["t"][-1] == "2026-12-21"
    assert not _coz(_kripto(), simdi=datetime(2026, 12, 22, 3, 30))["veri"]["acik_mum"]


@pytest.mark.parametrize("olcek", [1.0, 400.0, 1e-3, 1e-4])
@pytest.mark.parametrize("tur", ["yukselen", "dusen", "yatay", "oynak"])
def test_motor_her_fiyat_buyuklugunde(tur, olcek):
    for t in (2, 3):
        a = _coz(_kripto(tur, t, olcek))
        assert a["gecerli"] and a["pazar"] == "kripto" and not a["hatalar"] and a["hacim"]["var"] and a["karar"]["etiket"] in ("GÖZLEM", "BEKLE")
        assert [q["ad"] for q in saglama.kontrol(a) if not q["tamam"]] == []
        m = _hepsi(a) + " ".join(x for _, l in islem_plani.adimlar(a, bilancolu=False) for x in l)
        for y in ("lira", " TL", "hisse", "BIST 50", "BIST 100", "işlem günü", "ertesi açılış", "seans", "bir yıl", "Altın", " lot"):
            assert y not in m, (y, [c for c in m.split(". ") if y in c][:2])
        assert not a.get("cumle_hatasi")
        for p in (a["senaryo"][k] for k in ("kirilim", "cekilme") if a["senaryo"][k]):
            al = (p["giris_ust"] + pazar.fiyat_adimi(p["giris_ust"])) * 1.0015
            sat = (p["stop"] - pazar.fiyat_adimi(p["stop"])) * .9985
            assert p["stop"] < p["giris"] <= p["giris_ust"] and p["lot"] * (al - sat) <= 1000.01 and p["lot"] * p["giris_ust"] <= 20_000.01
        c = grafik.veri(a)["c"]
        assert len(set(c[-60:])) > 40 and abs(c[-1] / a["fiyat"] - 1) < 1e-3        # küçük fiyatta mumlar düzleşmez


def test_kesirli_adet():
    """100.000 dolarla 45.000 dolarlık Bitcoin alınabilmeli: tam sayıya yuvarlanınca adet 0 çıkıyordu."""
    a = _coz(_kripto("yukselen", 2, 400.0))
    l = [p["lot"] for p in (a["senaryo"]["kirilim"], a["senaryo"]["cekilme"]) if p]
    assert l and all(0 < v < 1 or v != int(v) or v > 1 for v in l) and bicim.adet(.4444) == "0,4444" and bicim.adet(52) == "52" and bicim.adet(1250) == "1.250"


def test_saatlik_hacim_kullanilmaz():
    """Yahoo'nun saatlik kripto hacminin yarısı sıfır (22.12.2026): profil günlük mumlardan kurulur."""
    ix = pd.date_range("2026-06-01", "2026-12-21 23:00", freq="60min", tz="UTC")
    s = pd.DataFrame({k: 100.0 for k in ("Open", "High", "Low", "Close")} | {"Volume": np.where(np.arange(len(ix)) % 2, 5e6, 0)}, index=ix)
    a = _coz(_kripto(), saatlik=s)
    assert a["profil"]["yontem"] == "günlük mumlardan yaklaşık"


def test_panel_kriptoyu_yeni_motora_baglar():
    import yatirim_paneli as Y
    assert Y.kurum_kapsar("BTC-USD", "kripto") and Y.kurum_kapsar("TUPRS.IS", "hisse") and not Y.kurum_kapsar("USDTRY=X", "doviz") and not Y.kurum_kapsar("BTC-TRY", "kripto")


def test_yuvarlanmis_kaynakta_yorum_yok():
    """SHIB 22.12.2026: kaynak 0,000003 ile 0,000004 arasında zıplıyor; bundan destek, stop ya da hedef çıkarılmaz."""
    d = _kripto("yatay", 2, 4e-8)
    d[["Open", "High", "Low", "Close"]] = d[["Open", "High", "Low", "Close"]].round(6)
    a = _coz(d, "SHIB-USD")
    assert not a["gecerli"] and "yuvarlayarak" in a["karar"]["neden"]


def test_sinav_sonucu_ekranda_gercegi_yazar():
    """RAPOR_47: hiçbiri tutmadı. Sonuç dosyası değişirse yazı da değişmeli; tutmayan okuma karar gibi gösterilemez."""
    from kurum import olasilik
    r = olasilik.kripto_sinavi()
    n = sum(v["ort"] >= 0 for v in r["uzak"].values())
    assert not r["uzak_gecti"] and not r["al_gecti"] and not any(q["gecti"] for q in r["soz"].values())
    a = _coz(_kripto("dusen"))
    assert n == 2 and "üç dönemin ikisinde geride kalmadı" in a["karar"]["not"] and f"{len(r['coin'])} coinde" in a["karar"]["not"] and a["karar"]["etiket"] == "GÖZLEM"


def test_gecmeyen_denemeler_plana_girmedi():
    """RAPOR_46: iki değişiklik de geçmedi; motorun planı bugünkü kuralla aynı kalmalı."""
    from kurum import olasilik, teknik
    from olcum import plan_deneme_testi as PD
    s = olasilik.plan_denemesi()["sonuc"]
    assert not any(s[k]["plan_degisir"] or s[k]["al_yazar"] for k in s)
    x = teknik.hazirla(seri("oynak", tohum=4))
    p, m = PD.dunku(x, len(x) - 1)["mevcut"], teknik.oku(x)["plan"]
    assert p and all(p[k][q] == pytest.approx(m[k][q]) for k in p for q in ("giris", "stop", "h1", "h2"))
