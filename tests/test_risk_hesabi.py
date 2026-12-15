"""PLAN.md 36: risk hesabı (risk/boyut.risk_hesabi). Elle hesaplanmış örnekler, maliyetin tarayıcıyla aynılığı ve sınır
durumları. Mevcut pozisyon() testleri tests/test_risk.py'de, değişmeden kalır."""
from decimal import Decimal as D

import tarayici as TR
from risk.boyut import pozisyon, risk_hesabi


def test_elle_ornek_1_bist_hedefli():
    # 100 000 TL, %0,5 risk → bütçe 500. Giriş 50 (adım 0,05): alış 50,05 × 1,0015 = 50,125075.
    # Zarar kes 48 (adım 0,02): satış 47,98 × 0,9985 = 47,908030. Hisse başı kayıp 2,217045 → 500 / 2,217045 = 225,5 → 225.
    # Hedef 56 (adım 0,05): satış 55,95 × 0,9985 = 55,866075 → kazanç (55,866075 − 50,125075) × 225 = 1 291,725.
    r = risk_hesabi(100_000, "50", "48", "56")
    assert r["engel"] is None and r["lot"] == 225
    assert r["alis_birim"] == D("50.125075") and r["satis_birim"] == D("47.908030")
    assert r["stop_kayip"] == D("498.835125") and r["hedef_kazanc"] == D("1291.725")
    assert r["pozisyon_tl"] == D("11278.141875")
    assert round(r["rr_net"], 4) == D("2.5895")
    # kötü gün: 45'ten (adım 0,02) satış 44,98 × 0,9985 = 44,912530 → (50,125075 − 44,912530) × 225 = 1 172,822625
    assert r["taban_kayip"] == D("1172.822625")
    assert r["uyarilar"] == []


def test_elle_ornek_2_sermaye_siniri_ve_uyarilar():
    # 10 000 TL, %1 → bütçe 100. Giriş 100 (adım 0,10): alış 100,10 × 1,0015 = 100,25015. Zarar kes 99,5 (adım 0,05):
    # satış 99,45 × 0,9985 = 99,300825. Kayıp 0,949325 → 105 lot; 105 × 100,25015 > 10 000 → 10 000 / 100,25015 = 99.
    r = risk_hesabi(10_000, 100, "99.5", risk="0.01")
    assert r["lot"] == 99 and r["stop_kayip"] == D("99") * D("0.949325")
    assert any("sermayeyi aşacağı" in n for n in r["notlar"])
    assert any("tek hisseye" in u for u in r["uyarilar"])          # sermayenin ~%99'u
    assert any("Masraf" in u for u in r["uyarilar"])               # (0,949325 − 0,5) / 0,949325 ≈ %47
    assert r["hedef_kazanc"] is None and r["rr_net"] is None


def test_elle_ornek_3_kripto_kesirli_bist_disi():
    # 1 000, %1 → 10. Adım yok, komisyon %0,1: alış 60 060, satış 56 943 → kayıp 3 117 → 10 / 3 117 = 0,003208…
    r = risk_hesabi(1_000, 60_000, 57_000, risk="0.01", bist=False, komisyon="0.001", kesirli=True)
    assert r["lot"] == D("0.003208") and r["birim_kayip"] == D("3117.000")
    assert r["stop_kayip"] == D("0.003208") * D("3117.000")


def test_maliyet_tarayici_net_getirisiyle_ayni():
    for g, s in (("50", "48"), ("307.25", "303.5"), ("18.37", "17.9"), ("1240", "1190")):
        r = risk_hesabi(1_000_000, g, s)
        assert r["satis_birim"] / r["alis_birim"] - 1 == TR.net_getiri(r["giris"], r["stop"])


def test_zarar_kes_girisin_ustunde_engel():
    assert "düşük olmalı" in risk_hesabi(100_000, 50, 50)["engel"]
    assert "düşük olmalı" in risk_hesabi(100_000, 50, 52)["engel"]
    assert risk_hesabi(0, 50, 48)["engel"] and risk_hesabi(100_000, None, 48)["engel"]


def test_sifir_lot_engel():
    r = risk_hesabi(1_000, 2_000, 1_000, risk="0.0025")
    assert "1 lot bile" in r["engel"] and r["lot"] == 0


def test_risk_ust_siniri_yuzde_bir():
    assert risk_hesabi(100_000, 50, 48, risk="0.05")["risk_orani"] == D("0.01")


def test_dusus_freni():
    assert risk_hesabi(89_000, 50, 48, zirve=100_000)["risk_orani"] == D("0.0025")
    assert "Düşüş freni" in risk_hesabi(84_000, 50, 48, zirve=100_000)["engel"]


def test_sektor_ve_toplam_acik_risk():
    acik = [{"sembol": "AKBNK.IS", "giris": 10, "stop": 9.5, "lot": 10}, {"sembol": "GARAN.IS", "giris": 10, "stop": 9.5, "lot": 10}]
    assert "sektör" in risk_hesabi(100_000, 50, 48, acik=acik, sembol="YKBNK.IS")["engel"]
    assert risk_hesabi(100_000, 50, 48, acik=acik, sembol="THYAO.IS")["engel"] is None
    dolu = [{"sembol": f"X{i}", "giris": 10.0, "stop": 9.0, "lot": 1000} for i in range(4)]   # 4 000 TL = %4
    assert "%4" in risk_hesabi(100_000, 50, 48, acik=dolu)["engel"]
    yari = [{"sembol": "X", "giris": 10.0, "stop": 9.0, "lot": 3800}]                         # kalan 200 TL
    r = risk_hesabi(100_000, 50, 48, acik=yari)
    assert r["risk_butce"] == D("200") and any("küçültüldü" in n for n in r["notlar"])


def test_fiyat_adimina_yuvarlama_ve_yakin_stop():
    r = risk_hesabi(100_000, "50.03", "50.02")                      # 50,03 → 50,05; 50,02 → 50,00 (adım 0,05)
    assert r["giris"] == D("50.05") and r["stop"] == D("50") and any("yuvarlandı" in n for n in r["notlar"])
    assert any("2 fiyat adımından" in u for u in r["uyarilar"])     # 50,05 − 50,00 = 0,05 < 2 × 0,05
    assert not any("2 fiyat adımından" in u for u in risk_hesabi(100_000, "50.05", "49.9")["uyarilar"])


def test_dusuk_rr_ve_uzak_stopta_kotu_gun_yok():
    r = risk_hesabi(100_000, 50, 40, 52)
    assert any("Hedef riske göre küçük" in u for u in r["uyarilar"])
    assert r["taban_kayip"] is None                                 # zarar kes zaten %10'dan uzak
    assert any("girişin üstünde değil" in u for u in risk_hesabi(100_000, 50, 48, 49)["uyarilar"])


def test_eski_pozisyon_degismedi():
    p = pozisyon(100_000, 50.0, 48.0)
    assert p["lot"] == 250 and p["engel"] is None


def test_yuzde_iyelik_eki():
    from risk.boyut import yz_ek
    assert [yz_ek(D(x), h) for x, h in (("0.25", 0), ("0.22", 0), ("0.005", 2), ("0.0496", 2), ("0.03", 0))] == \
        ["%25'i", "%22'si", "%0,50'si", "%4,96'sı", "%3'ü"]
