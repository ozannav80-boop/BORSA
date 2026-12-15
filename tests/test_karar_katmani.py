"""PLAN.md 37, 1. adım: enstrüman profilleri, kapanmış mum, senaryo geçerliliği, dört durumlu karar dili, spot/VİOP
ayrımı, TP2 ve VİOP sözleşme hesabı. Al/sat kuralı değişmez; bu katman yalnızca daha temkinli gösterir."""
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import enstruman as E
import gecerlilik as G
import islem_plani as P
import karar_dili as KD
from gostergeler import gostergeler
from yardimci import sabit_ohlcv

VERI = Path(__file__).resolve().parent / "veri"


@pytest.fixture(scope="module")
def tuprs():
    from seviyeler import trend_cizgileri
    d = gostergeler(pd.read_csv(VERI / "TUPRS_IS_20261211.csv", index_col=0, parse_dates=True))
    tc = trend_cizgileri(d)
    har = P.ortak_harita(d, tc)
    kh = P.plan_hesapla(d, tc, P.KISA, sembol="TUPRS.IS", harita=har)
    uh = P.plan_hesapla(d, tc, P.UZUN, sembol="TUPRS.IS", harita=har)
    return d, P.kart(kh, d, True, "TUPRS.IS"), P.kart(uh, d, True, "TUPRS.IS")


# ---------------------------------------------------------------- enstrüman
@pytest.mark.parametrize("s,t", [("THYAO.IS", "bist_spot"), ("AAPL", "abd_hisse"), ("GRAM-ALTIN", "emtia"),
                                 ("GC=F", "emtia"), ("USDTRY=X", "doviz"), ("BTC-USD", "kripto"),
                                 ("XU100.IS", "endeks"), ("^GSPC", "endeks")])
def test_tur(s, t):
    assert E.tur(s) == t


def test_viop_profili_ve_eski_ayrim():
    assert E.tur("GARAN.IS", viop=True) == "viop"
    assert E.profil("GARAN.IS").aciga_satis == "viop"            # spot: açığa satış yalnız VİOP ekranında
    assert E.profil("GARAN.IS", viop=True).aciga_satis == "serbest"
    assert E.profil("AAPL").aciga_satis == "yok"
    import veri
    for s, v in (("GRAM-ALTIN", "emtia"), ("EURTRY=X", "doviz"), ("XU100.IS", "endeks"), ("ETH-USD", "kripto"),
                 ("THYAO.IS", "hisse"), ("AAPL", "hisse")):
        assert veri.varlik_turu(s) == v


def _gunluk(son_gun, n=5, tz=None):
    idx = pd.date_range(end=son_gun, periods=n, freq="B", tz=tz)
    return pd.DataFrame({"Open": 10.0, "High": 11.0, "Low": 9.0, "Close": 10.0, "Volume": 1e6}, index=idx)


def test_kapali_mum_bist():
    h = _gunluk("2026-12-15", tz="Europe/Istanbul")
    k, c = E.kapali_mumlar(h, "THYAO.IS", datetime(2026, 12, 15, 14, 0))       # seans içi: bugünkü mum atılır
    assert len(k) == 4 and c is not None and pd.Timestamp(c.name).day == 15
    k, c = E.kapali_mumlar(h, "THYAO.IS", datetime(2026, 12, 15, 18, 45))      # 18:30 sonrası kesin
    assert len(k) == 5 and c is None
    k, c = E.kapali_mumlar(h, "THYAO.IS", datetime(2026, 12, 16, 9, 0))        # ertesi sabah kesin
    assert len(k) == 5 and c is None


def test_kapali_mum_abd_ve_kripto():
    h = _gunluk("2026-12-15", tz="America/New_York")
    # 15.12 22:00 İstanbul = 15:00 New York: seans açık
    k, c = E.kapali_mumlar(h, "AAPL", datetime(2026, 12, 15, 22, 0))
    assert len(k) == 4 and c is not None
    # 16.12 00:30 İstanbul = 15.12 17:30 New York: kapandı (İstanbul tarihi ertesi gün olsa da)
    k, c = E.kapali_mumlar(h, "AAPL", datetime(2026, 12, 16, 0, 30))
    assert len(k) == 5 and c is None
    hk = _gunluk("2026-12-15", tz="UTC")
    assert len(E.kapali_mumlar(hk, "BTC-USD", datetime(2026, 12, 15, 23, 0))[0]) == 4   # 7/24: gün bitmeden kesin değil


def test_beklenen_son_kapanis():
    assert str(E.beklenen_son_kapanis("XU100.IS", datetime(2026, 12, 15, 14, 0))) == "2026-12-14"
    assert str(E.beklenen_son_kapanis("XU100.IS", datetime(2026, 12, 15, 19, 0))) == "2026-12-15"
    assert str(E.beklenen_son_kapanis("XU100.IS", datetime(2026, 12, 14, 9, 0))) == "2026-12-11"   # pazartesi → cuma


def test_veri_durumu_eksik_nan_likidite():
    assert not E.veri_durumu(None, "THYAO.IS")["tamam"]
    d = sabit_ohlcv(300)
    d["Volume"] = 1_000_000.0
    assert E.veri_durumu(d, "THYAO.IS")["tamam"] or E.veri_durumu(d, "THYAO.IS")["likidite"]["tutar"] > 0
    kisa = sabit_ohlcv(30)
    v = E.veri_durumu(kisa, "AAPL")
    assert not v["tamam"] and any("kısa" in n for n in v["nedenler"])
    nan = sabit_ohlcv(300)
    nan.iloc[-1, nan.columns.get_loc("Close")] = np.nan
    assert any("NaN" in n for n in E.veri_durumu(nan, "AAPL")["nedenler"])
    dusuk = sabit_ohlcv(300)
    dusuk["Volume"] = 10.0                                         # ~100 × 10 = 1.000 TL/gün
    v = E.veri_durumu(dusuk, "THYAO.IS")
    assert v["likidite"]["dusuk"] and any("Düşük likidite" in n for n in v["nedenler"])
    g = sabit_ohlcv(300)
    g["Volume"] = 0.0                                              # sentetik gram: hacim yok, likidite aranmaz
    assert E.veri_durumu(g, "GRAM-ALTIN")["tamam"]
    assert not E.veri_durumu(sabit_ohlcv(300), "XU100.IS")["tamam"]   # endeks doğrudan alınmaz


# ---------------------------------------------------------------- geçerlilik
def _kart(durum="bekleme_emri", giris=100.0, stop=95.0, tp1=110.0, tp2=115.0, bant=(99.0, 101.0), tekrar=None):
    p = None if durum == "uzak_dur" else {"giris": giris, "stop": stop, "tp1": tp1, "tp2": tp2, "bant": bant, "rr": 2.0}
    return {"durum": durum, "plan": p, "tekrar_bak": tekrar, "ad": P.DURUM_AD[durum], "yon": "yukarı",
            "metin": {"alim": "şart", "zarar": "Zarar kes 95"}}


def _c(lo, hi, c):
    return pd.Series({"Low": lo, "High": hi, "Close": c})


def test_rr_ve_kalite():
    assert G.rr(100, 95, 110) == pytest.approx(2.0)
    assert G.rr(100, 105, 90, -1) == pytest.approx(2.0)
    assert G.rr(100, 100, 110) is None and G.rr(100, 95, 90) is None and G.rr(np.nan, 95, 110) is None
    assert G.kalite(1.2) == "dusuk" and G.kalite(1.5) == "yeterli" and G.kalite(None) == "yok"


def test_gecerlilik_stop_ve_tp1():
    assert G.denetle(_kart(), _c(94.9, 102, 96))["durum"] == "gecersiz"            # zarar kes görüldü
    assert G.denetle(_kart(), _c(103, 110.5, 109))["durum"] == "gecersiz"          # TP1 görüldü
    sat = _kart("aciga_satis", giris=100, stop=105, tp1=90, tp2=85, bant=(99, 101))
    assert G.denetle(sat, _c(98, 105.2, 104))["durum"] == "gecersiz"               # açığa satışta stop yukarıda
    assert G.denetle(_kart(), None)["durum"] == "aktif"                            # gün kapalı: plan aktif


def test_gecerlilik_simdi_al_kovalanmaz_ve_teyitler():
    g = G.denetle(_kart("simdi_al"), _c(101, 106, 106))       # güncel R/Ö (110−106)/(106−95) = 0,36
    assert g["durum"] == "gecersiz" and "Kovalanmaz" in g["neden"]
    assert G.denetle(_kart("simdi_al"), _c(99, 101, 100.5))["durum"] == "aktif"
    assert G.denetle(_kart("kirilimda_al"), _c(99, 100.5, 100.2))["durum"] == "beklemede"
    assert G.denetle(_kart("bekleme_emri", giris=99, bant=(98, 100)), _c(99.5, 103, 102))["durum"] == "beklemede"
    assert G.denetle(_kart("uzak_dur", tekrar=104), _c(100, 105, 104.5))["durum"] == "beklemede"


def test_gecerlilik_bayat_veri():
    g = G.denetle(_kart(), None, plan_gunu="2026-12-01", simdi=datetime(2026, 12, 15, 12))
    assert g["durum"] == "gecersiz" and "bayat" in g["neden"]
    assert G.tarama_eski("2026-12-11", "2026-12-14") and not G.tarama_eski("2026-12-14", "2026-12-14")


# ---------------------------------------------------------------- karar dili
def test_dort_durum_eslemesi():
    pr = E.profil("THYAO.IS")
    tamam = {"tamam": True, "nedenler": []}
    assert KD.karar(_kart("simdi_al"), pr, tamam)["etiket"] == "İşlem Koşulu Uygun"
    assert KD.karar(_kart("bekleme_emri"), pr, tamam)["etiket"] == "Teyit Bekleniyor"
    assert KD.karar(_kart("kirilimda_al"), pr, tamam)["etiket"] == "Teyit Bekleniyor"
    assert KD.karar(_kart("uzak_dur"), pr, tamam)["etiket"] == "Uzak Dur"
    g = G.denetle(_kart(), _c(94, 101, 96))
    kd = KD.karar(_kart(), pr, tamam, g)
    assert kd["etiket"] == "Senaryo Geçersiz" and not kd["plan_goster"] and kd["tp1"] is None
    v = {"tamam": False, "nedenler": ["Düşük likidite: ..."]}
    kd = KD.karar(_kart("simdi_al"), pr, v)
    assert kd["etiket"] == "Uzak Dur" and "likidite" in kd["neden"] and not kd["plan_goster"]


def test_dusuk_rr_pas_ve_hedef_satiri():
    pr = E.profil("AAPL")
    kd = KD.karar(_kart("simdi_al", tp1=106, tp2=None), pr)          # R/Ö 1,2
    assert kd["durum"] == "uzak" and "Pas" in kd["neden"]
    kd = KD.karar(_kart("simdi_al"), pr)
    assert kd["rr1"] == pytest.approx(2.0) and kd["rr2"] == pytest.approx(3.0) and kd["kalite"] == "yeterli"
    assert KD.hedef_satiri(kd) == "TP1 110,00 (R/Ö 1 : 2,0) · TP2 115,00 (R/Ö 1 : 3,0)"
    assert KD.KURAL_NOTU.startswith("Kural: şartlar günlük kapanışla oluşmazsa işlem yok")


def test_aciga_satis_spotta_uzak_viopta_uygun():
    sat = _kart("aciga_satis", giris=100, stop=105, tp1=90, tp2=85)
    kd = KD.karar(sat, E.profil("TUPRS.IS"))
    assert kd["etiket"] == "Uzak Dur" and "VİOP" in kd["neden"] and not kd["plan_goster"]
    assert "VİOP" not in kd["giris"]
    assert KD.karar(sat, E.profil("AAPL"))["etiket"] == "Uzak Dur"
    kv = KD.karar(sat, E.profil("TUPRS.IS", viop=True))
    assert kv["etiket"] == "İşlem Koşulu Uygun" and kv["rr1"] == pytest.approx(2.0)


def test_tarayici_durumu():
    assert KD.tarayici_durumu("uygun") == "uygun" and KD.tarayici_durumu("bekle") == "teyit"
    assert KD.tarayici_durumu("uzak") == "uzak" and KD.tarayici_durumu("veri_yok") == "uzak"
    assert KD.tarayici_durumu("uygun", eski=True) == "gecersiz"


# ---------------------------------------------------------------- TUPRS: spot kartta VİOP yönlendirmesi yok
def test_tuprs_spot_kart_viop_yonlendirmesi_yok(tuprs):
    d, k, u = tuprs
    assert k["durum"] == "aciga_satis" and "VİOP" in k["metin"]["alim"]     # ham kart (ölçüm/defter) değişmedi
    s = P.spot_gorunumu(k, E.profil("TUPRS.IS"))
    assert s["durum"] == "uzak_dur" and s["plan"] is None and s["ad"] == "UZAK DUR"
    assert "VİOP'ta açığa satış" not in s["metin"]["alim"] and "Araçlar → VİOP" in s["neden"]
    assert s["tekrar_bak"] is not None and s["tekrar_bak"] > k["fiyat"]
    assert k["durum"] == "aciga_satis"                                     # girdi değişmez
    assert P.spot_gorunumu(k, E.profil("TUPRS.IS", viop=True)) is k
    an = P.analist_anlatimi(d, s, u, None, None)
    assert not any("açığa satış" in b.lower() for b, _ in an["kisa"]["senaryolar"])
    u = dict(u, haftalik_yapi=P.haftalik_yapi(d))                          # panel önbelleğiyle aynı
    kd = KD.karar(s, E.profil("TUPRS.IS"), E.veri_durumu(d, "TUPRS.IS"), uzun=u)
    assert kd["etiket"] == "Uzak Dur" and "haftalık" in kd["yon_yapi"]


# ---------------------------------------------------------------- risk: TP2, kalite, VİOP sözleşme
def test_risk_hesabi_tp2_ve_kalite():
    from risk.boyut import risk_hesabi
    r = risk_hesabi(100_000, "50", "48", "56", hedef2="60", sembol=None)
    assert r["engel"] is None and r["hedef2"] == Decimal("60") and r["rr2_net"] > r["rr_net"] > Decimal("1.5")
    assert r["kalite"] == "yeterli"
    r = risk_hesabi(100_000, "50", "48", "51")
    assert r["kalite"] == "dusuk"
    assert risk_hesabi(100_000, "50", "48")["kalite"] == "yok"


def test_viop_sozlesme_hesabi_elle():
    from risk.viop import viop_risk_hesabi
    # risk %1 × 100.000 = 1.000 TL; sözleşme başı kayıp = 2 × 100 + 2 × 0,0003 × 50 × 100 = 203 → 4 sözleşme
    r = viop_risk_hesabi(100_000, "50", "48", "56", "60", yon=1)
    assert r["sozlesme"] == 4 and r["birim_kayip"] == Decimal("203.0000") and r["stop_kayip"] == Decimal("812.0000")
    assert r["teminat"] == Decimal("3000.00") and r["kasa_riski"] == Decimal("0.00812")
    assert r["rr_net"] == (Decimal(600) - Decimal(3)) * 4 / Decimal(812)
    s = viop_risk_hesabi(100_000, "50", "52", "44", yon=-1)                # açığa satış: stop yukarıda
    assert s["sozlesme"] == 4 and s["kalite"] == "yeterli"
    assert viop_risk_hesabi(100_000, "50", "52", "56", yon=1)["engel"]       # yanlış yön
    t = viop_risk_hesabi(10_000, "50", "49.9", "56", yon=1, risk="0.01")    # teminat sınırı: 10.000 × 0,5 / 750 = 6
    assert t["sozlesme"] == 6 and t["notlar"]
    assert viop_risk_hesabi(1_000, "50", "40", yon=1)["engel"]               # 1 sözleşme bile fazla
