"""GOREV_10 madde 2-3: seviyeler dar, yakın ve gerçek dönüşlere dayanır; alım yeri yalnız iki kapıdan gelir."""
import numpy as np
import pandas as pd
import pytest

import analiz_motoru as AM
from olcum.maliyet import KOMISYON


def _seri(kapanis, genlik=1.0, hacim=None):
    """Kapanış listesinden sade günlük veri: açılış = önceki kapanış, gün içi ± genlik."""
    c = np.asarray(kapanis, float)
    o = np.r_[c[0], c[:-1]]
    idx = pd.bdate_range("2025-01-01", periods=len(c))
    return pd.DataFrame({"Open": o, "High": np.maximum(o, c) + genlik, "Low": np.minimum(o, c) - genlik, "Close": c,
                         "Volume": np.full(len(c), 1e6) if hacim is None else hacim}, index=idx)


def _zikzak(noktalar, adim=8):
    out = [noktalar[0]]
    for a, b in zip(noktalar[:-1], noktalar[1:]):
        out += list(np.linspace(a, b, adim + 1)[1:])
    return out


def _bolge(ana, atr=4.0, genis=0.0, donus=2, sinandi=True, guclu=True, rol=None, c=100.0):
    alt, ust = ana - genis / 2, ana + genis / 2
    return {"alt": alt, "ust": ust, "ana": ana, "orta": ana, "donus": donus, "guclu": guclu, "sinandi": sinandi,
            "rol": rol or ("destek" if ust < c else "direnç"), "neden": "test", "tarihler": [], "uyeler": [],
            "haftalik": False, "ilk_tarih": None, "son_tarih": None}


def _kapilar(bolgeler, c=100.0, atr=4.0, o=None, l=None, hacim=1.0, onceki=None):
    d = _seri([c] * 30, 0.5)
    d.iloc[-1, d.columns.get_loc("Open")] = c if o is None else o
    d.iloc[-1, d.columns.get_loc("Low")] = min(c, d["Open"].iloc[-1]) - 0.1 if l is None else l
    if onceki is not None:
        d.iloc[-2, d.columns.get_loc("Close")] = onceki
    sv = AM.sec_seviyeler(sorted(bolgeler, key=lambda b: b["ana"]), c, atr)
    return AM.kapilar(d, sv, atr, {"hacim_orani": hacim}, True)


@pytest.fixture(scope="module")
def veri():
    ev = AM.evren_yukle(canli=False)
    if "TUPRS.IS" not in ev:
        pytest.skip("önbellek yok")
    return ev, AM.onbellek_yukle("XU100.IS", canli=False)


@pytest.fixture(scope="module")
def ornekler(veri):
    ev, e = veri
    out = []
    for s in ("TUPRS.IS", "BIMAS.IS", "THYAO.IS", "GARAN.IS", "ASELS.IS", "EREGL.IS"):
        for t in ev[s].index[-250::25]:
            out.append(AM.analiz_et(s, ev[s], e, ev, tarih=t, benzer=False))
    return out


# ---------------------------------------------------------------- seviyeler
def test_tepki_olusmadan_seviye_yok():
    """Tepe, 5 gün içinde 1 ATR geri çekilme olana kadar seviye adayı değildir."""
    govde = _zikzak([100, 110, 100, 110, 100, 120])           # son tepe 120, henüz dönüş yok
    d = _seri(govde + [119.9, 119.8, 119.7, 119.8])            # teyit için 3 gün var ama tepki yok
    assert not any(abs(z["fiyat"] - 121) < 0.5 for z in AM.donusler(d))
    d2 = _seri(govde + [117, 114, 111, 108])                  # sert dönüş: artık gerçek dönüş
    assert any(abs(z["fiyat"] - 121) < 0.5 for z in AM.donusler(d2))


def test_tek_donus_tek_cizgidir_ve_zayiftir():
    d = _seri(_zikzak([100, 112, 100, 130, 108, 116]))
    bl = AM.seviyeler(d, float(AM._atr(d).iloc[-1]))
    tek = [b for b in bl if b["donus"] == 1]
    assert tek and all(b["alt"] == b["ust"] == b["ana"] for b in tek)
    assert all(not b["guclu"] for b in tek if not b["haftalik"])


def test_bolge_dar_yakin_tarihli(ornekler):
    for a in ornekler:
        sv = a.seviyeler
        sinir = min(3 * a.atr, 0.10 * a.fiyat)
        assert len(sv["destekler"]) <= 2 and len(sv["direncler"]) <= 2
        for b in sv["destekler"] + sv["direncler"]:
            assert b["ust"] - b["alt"] <= 0.6 * a.atr + 1e-6, (a.sembol, a.tarih, b)
            assert b["alt"] <= b["ana"] <= b["ust"]
            assert abs(b["ana"] - a.fiyat) <= sinir + 1e-6, (a.sembol, a.tarih, b)
            assert b["guclu"] and (b["donus"] >= 2 or b["haftalik"])
            assert b["tarihler"] and all(pd.Timestamp(t) <= a.tarih for t in b["tarihler"])
            assert f"{b['tarihler'][-1]:%d.%m}" in b["neden"]


def test_en_yakin_guclu_seviye_secilir(ornekler):
    """Seçilen desteğin fiyata daha yakınında gösterilmeyen güçlü seviye kalmaz."""
    for a in ornekler:
        sv, c = a.seviyeler, a.fiyat
        guc = [b for b in sv["hepsi"] if b["guclu"]]
        for liste, aday in ((sv["destekler"], [b for b in guc if b["ust"] < c]), (sv["direncler"], [b for b in guc if b["alt"] > c])):
            sirali = sorted(aday, key=lambda b: abs(b["ana"] - c))
            assert [b["ana"] for b in liste] == [b["ana"] for b in sirali[:len(liste)]]


def test_eski_gunluk_donus_yalniz_haftaliksa(ornekler, veri):
    ev, _ = veri
    for a in ornekler:
        x = AM.kes(ev[a.sembol], a.tarih)
        sinir = x.index[-AM.GUNLUK_BAKIS]
        for b in a.seviyeler["hepsi"]:
            for z in b["uyeler"]:
                assert z["haftalik"] or z["tarih"] >= sinir


# ---------------------------------------------------------------- kapılar
def test_net_ro_elle_hesap():
    """Giriş 100, zarar kes 96, hedef 110 (fiyat adımı 100 ve üstünde 0,10, altında 0,05)."""
    al = (100 + 0.10) * (1 + KOMISYON)
    sat_h, sat_z = (110 - 0.10) * (1 - KOMISYON), (96 - 0.05) * (1 - KOMISYON)
    assert AM.net_ro(100, 96, 110) == pytest.approx((sat_h - al) / (al - sat_z), abs=1e-9)
    assert AM.net_ro(100, 96, 110) < 10 / 4                     # masraf oranı düşürür


def test_geri_cekilme_kapisi_uygun():
    k = _kapilar([_bolge(98.0), _bolge(112.0)])["geri_cekilme"]
    assert k["uygun"] and not k["onay"]
    assert k["giris"] == 98.0 and k["hedef"] == 112.0
    assert k["zarar_kes"] == 94.0                              # girişten 1 ATR (yapının 0,25 ATR altı 97 daha yakın)
    assert k["net_ro"] >= 1.5


def test_geri_cekilme_uzaksa_sinanmadiysa_uygun_degil():
    uzak = _kapilar([_bolge(93.0), _bolge(112.0)])["geri_cekilme"]
    assert not uzak["uygun"] and uzak["giris"] is None and "uzak" in uzak["neden"]
    s = _kapilar([_bolge(98.0, sinandi=False, rol="yeni aşıldı, sınanmadı"), _bolge(112.0)])["geri_cekilme"]
    assert not s["uygun"] and s["giris"] is None


def test_geri_cekilme_onayi_yesil_kapanis():
    b = [_bolge(98.0), _bolge(112.0)]
    assert _kapilar(b, o=99.0, l=97.8)["geri_cekilme"]["onay"]
    assert not _kapilar(b, o=101.0, l=97.8)["geri_cekilme"]["onay"]      # kırmızı gün
    assert not _kapilar(b, o=99.0, l=98.6)["geri_cekilme"]["onay"]       # banda değmedi


def test_kirilim_ilk_uygun_direnci_bulur():
    """102 ile 104 dip dibe: 102 atlanır; 104'ün üstü 115'e kadar boş → kapı 104."""
    k = _kapilar([_bolge(102.0), _bolge(104.0), _bolge(115.0)])["kirilim"]
    assert k["uygun"] and k["giris"] == 104.0 and k["hedef"] == 115.0 and k["net_ro"] >= 1.5


def test_kirilim_hedef_uydurmaz():
    k = _kapilar([_bolge(98.0), _bolge(103.0)])["kirilim"]
    assert not k["uygun"] and k["giris"] is None and k["hedef"] is None and "hedef hesaplanamıyor" in k["neden"]


def test_kirilim_onayi_kapanis_ve_hacim():
    b = [_bolge(98.0, rol="yeni aşıldı, sınanmadı", sinandi=False), _bolge(112.0)]
    assert _kapilar(b, onceki=97.0, hacim=1.3)["kirilim"]["onay"]
    assert not _kapilar(b, onceki=97.0, hacim=1.0)["kirilim"]["onay"]


def test_iki_kapi_kapaliysa_fiyat_uydurulmaz(ornekler):
    kapali = acik = 0
    for a in ornekler:
        kp, k = a.seviyeler["kapilar"], a.karar
        uygun = [kp[z] for z in ("geri_cekilme", "kirilim") if kp[z]["uygun"]]
        for z in uygun:
            assert z["net_ro"] >= AM.RO_MIN and z["bolge"]["guclu"] and z["zarar_kes"] < z["giris"] < z["hedef"]
            assert z["giris"] - z["zarar_kes"] >= a.atr - 1e-6
        if kp["geri_cekilme"]["uygun"]:
            assert a.fiyat - kp["geri_cekilme"]["giris"] <= 1.5 * a.atr + 1e-6
            assert kp["geri_cekilme"]["ust"] - kp["geri_cekilme"]["alt"] <= 0.5 * a.atr + 1e-6
        for z in (kp[y] for y in ("geri_cekilme", "kirilim") if not kp[y]["uygun"]):
            assert z["giris"] is None and z["neden"]
        if not uygun:
            kapali += 1
            assert k["beklenen_fiyat"] is None and k["giris"] != "ŞARTLAR TAMAM"
            if k["giris"] == "BEKLE":
                assert "ne aşağıda ne yukarıda uygun alım yeri var" in k["beklenen_metin"]
        elif k["giris"] == "BEKLE":
            acik += 1
            assert k["beklenen_fiyat"] in [z["giris"] for z in uygun]
    assert kapali and acik


# ---------------------------------------------------------------- karar
def test_iptal_kurallari(ornekler):
    for a in ornekler:
        k = a.karar
        assert k["iptal_kisa"] < a.fiyat
        if k["iptal_uzun"] is not None:
            assert k["iptal_uzun"] < a.fiyat and k["iptal_uzun"] <= k["iptal_kisa"] + 1e-9


def test_alti_sart_kararla_ayni(ornekler):
    for a in ornekler:
        s = a.karar["sartlar"]
        assert [z["ad"] for z in s] == ["Piyasa", "Hisse gücü", "Yapı", "Seviye", "Hacim / onay", "Kazanç / zarar"]
        assert (a.karar["giris"] == "ŞARTLAR TAMAM") == all(z["tamam"] for z in s)


def test_kirmizi_piyasada_sartlar_tamam_yok():
    """Kırılım kapısı onaylı, her şey tamam: yeşil piyasada ŞARTLAR TAMAM çıkabilir, kırmızıda çıkamaz."""
    kp = _kapilar([_bolge(98.0, rol="yeni aşıldı, sınanmadı", sinandi=False), _bolge(112.0)], onceki=97.0, hacim=1.5)
    assert kp["kirilim"]["uygun"] and kp["kirilim"]["onay"]
    y = {"gunluk": {"yon": "yukselis"}, "haftalik": {"yon": "yukselis"}}
    for isik, bekle in (("yesil", "ŞARTLAR TAMAM"), ("kirmizi", "BEKLE"), (None, "VERİ YETERSİZ")):
        k = AM.karar({"etiket": "GÜÇLÜ", "puan": 80.0}, {"isik": isik, "isik_ad": isik}, y, {"kapilar": kp},
                     {"kovalama": False, "sma20_uzaklik_atr": 1.0}, {"tur": "kirilim", "ad": "kırılım"},
                     {"zarar_kes": 94.0}, [], {"iptal_kisa": 94.0, "iptal_uzun": None, "iptal_uzun_metin": ""})
        assert k["giris"] == bekle, isik


def test_evren_yokken_sahte_guc_yok(veri):
    ev, e = veri
    g = AM.hisse_gucu("TUPRS.IS", ev["TUPRS.IS"], e, {}, None)
    assert g["puan"] is None and g["etiket"] == "VERİ YOK"
    a = AM.analiz_et("TUPRS.IS", ev["TUPRS.IS"], e, {}, benzer=False)
    assert a.karar["hisse"] == "VERİ YOK" and a.karar["giris"] != "ŞARTLAR TAMAM"
