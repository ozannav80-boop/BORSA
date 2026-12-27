"""27.12.2026: bankaların sermaye yeterliliği ve takipteki kredisi, holdinglerin net aktif değeri, KAP duyuruları, sektör pencereleri. Ağsız."""
import json
from datetime import date, datetime

import pytest

from bilanco import banka_oran as B, denetim, evren, holding as H, karne as K, olay as O, usta


# ---------------------------------------------------------------- Bankalar Birliği dosyası
class Sayfa:
    def __init__(self, satir):
        self.r, self.nrows = satir, len(satir)

    def row_values(self, i):
        return self.r[i]

    def cell_value(self, i, j):
        return self.r[i][j]


class Kitap(dict):
    sheet_by_name = dict.__getitem__


AD = [f"{a} A.Ş." for a in B.BANKA]


def kitaplar(syr=15.0, bozuk=False, oran=.03):
    s = Sayfa([[""] * 4] * 4 + [["", "Risk", "Özkaynak", "Sermaye Yeterliliği Oranı"], ["Banka", "", "", ""], [""] * 4, ["Sektör", 1., 1., 14.9]] + [[a, 1., 1., syr + i / 10] for i, a in enumerate(AD)])
    bas = ["", "Dönem Sonu Bakiyesi", "Karşılık (-)"] * 1 + ["Dönem Sonu Bakiyesi", "Karşılık (-)"] * 3
    top = 1000 * oran
    sat = lambda a: [a, top / 2, 1., top / 4, 1., top / 4, 1., top * (2 if bozuk else 1), top * .6]
    d = Sayfa([[""] * 9] * 4 + [bas, [""] * 9, [""] * 9] + [sat(a) for a in ["Sektör Toplamı", *AD]])
    v = Sayfa([[""] * 4] * 4 + [["", "Krediler ", "Kiralama İşlemleri", "Faktoring Alacakları"], [""] * 4] + [[a, 900., 60., 40.] for a in ["Sektör Toplamı", *AD]])
    return Kitap({"Sermaye Std. Oranı": s}), Kitap({"Donuk Alacak": d, "Varlıklar": v})


def test_banka_oranlari_okunur():
    d = B.derle((2026, 6), {"konsolide": kitaplar()})
    assert set(d["banka"]) == {k + ".IS" for k in B.BANKA.values()} and d["banka"]["GARAN.IS"] == dict(syr=.15, tga=.03, tga_karsilik=.6) and d["sektor"]["syr"] == .149
    assert denetim.denetle("banka_oran.json", d) == [] and denetim.denetle("banka_oran.json", {**d, "adet": 5})


def test_konsolide_once_gelir_tutmayan_toplam_ve_sacma_sayi_yazilmaz():
    d = B.derle((2026, 6), {"solo": kitaplar(20.), "konsolide": kitaplar(15.)})
    assert d["banka"]["GARAN.IS"]["syr"] == .15
    assert "tga" not in B.derle((2026, 6), {"konsolide": kitaplar(bozuk=True)})["banka"]["GARAN.IS"]
    assert "syr" not in B.derle((2026, 6), {"konsolide": kitaplar(syr=400.)})["banka"]["GARAN.IS"]
    k = kitaplar()
    k[0]["Sermaye Std. Oranı"].r[4] = ["", "", "", "Başka"]
    with pytest.raises(ValueError):
        B.derle((2026, 6), {"konsolide": k})


def test_rapor_sayfasindan_dogru_dosyalar():
    h = '<a href="/download/node/1/x/10">K1.Mali bünye</a><a href="/download/node/1/x/11">K2.Aktifler</a><a href="/download/node/1/x/12">K3.Pasifler</a>'
    assert B._dosyalar(h) == (B.SITE + "/download/node/1/x/10", B.SITE + "/download/node/1/x/11") and B._dosyalar("<a href='/x'>y</a>") is None


def test_kaynak_gereksiz_yorulmaz(monkeypatch):
    sor = []
    monkeypatch.setattr(B, "cek", lambda d: sor.append(d))
    monkeypatch.setattr(B, "_yaz", lambda d: sor.append("yaz"))
    monkeypatch.setattr(B, "oku", lambda: dict(cekim="2026-12-20", donem=[2026, 6], banka={"GARAN.IS": {}}))
    assert B.tazele(date(2026, 12, 24)) == "güncel" and sor == []                           # bir hafta dolmadı
    B.tazele(date(2026, 12, 28))
    assert sor == [(2026, 9), "yaz"]                                                        # yalnız yeni dönem sorulur; elde olan yeniden inmez
    monkeypatch.setattr(B, "oku", lambda: dict(cekim="2026-12-01", donem=[2026, 9], banka={"GARAN.IS": {}}))
    sor.clear()
    assert B.tazele(date(2027, 1, 10)) == "güncel" and sor == []                            # dönem biteli 30 gün olmadı


def test_gercek_dosyalar_denetimden_gecer():
    for ad in ("banka_oran.json", "holding_nad.json"):
        p = B.DOSYA.with_name(ad)
        assert p.exists() and denetim.dosya_denetle(p) == []


# ---------------------------------------------------------------- karnede
def _x(**m):
    return dict(bist=True, para="TL", kol="Banka", medyan=m, akran={f"B{i}": dict(tur="banka", syr=.12 + i / 100, tga=.02 + i / 100, karsilik_orani=.02, ozkaynak_aktif=.08) for i in range(5)}, akran_ad="Banka", greenblatt=None)


def test_karne_banka_sorulari_dogrudan_olcuyle_cevaplanir():
    o = dict(tur="banka", ozkaynak_aktif=.09, karsilik_orani=.025, syr=.141, tga=.035, tga_karsilik=.6, net=1.)
    b, g = K._borc(o, _x(syr=.15, tga=.04, ozkaynak_aktif=.08)), K._gercek_kar(o, _x(syr=.15, tga=.04))
    assert b["sayi"] == "%14,1" and b["durum"] == K.ORTA and "14,1 lira" in b["cumle"] and "Bankalar Birliği" in b["cumle"]
    assert g["sayi"] == "%3,5" and g["durum"] == K.IYI and "takibe" in g["cumle"] and "%60" in g["cumle"]
    assert K._gercek_kar({**o, "tga": .03504}, _x(tga=.03498))["durum"] == K.IYI                 # ISCTR 27.12.2026: ikisi de %3,5 yazarken "Orta" deniyordu
    assert K._borc({**o, "syr": .10}, _x(syr=.15))["durum"] == K.ZAYIF and K._gercek_kar({**o, "tga": .08}, _x(tga=.04))["durum"] == K.ZAYIF


def test_verisi_olmayan_bankada_eski_okuma_surer():
    o = dict(tur="banka", ozkaynak_aktif=.09, karsilik_orani=.025, net=1.)
    assert K._borc(o, _x(ozkaynak_aktif=.08))["sayi"] == "%9,0" and K._gercek_kar(o, _x(karsilik_orani=.03))["sayi"] == "%2,5"
    p = lambda q: {a: n for a, _, n, _ in K.temel_puan(q, {}, _x())["parca"]}
    assert p(o)["Sermaye"] == pytest.approx(K._olcek(.09, .05, .12))                          # Bankalar Birliği verisi yoksa not değişmez
    assert p({**o, "syr": .20})["Sermaye"] > p({**o, "syr": .10})["Sermaye"] and p({**o, "tga": .01})["Kredi kalitesi"] > p({**o, "tga": .09})["Kredi kalitesi"]
    assert len([q for q in usta.banka(o, {}, _x()) if q]) == len(usta.banka({**o, "syr": .15, "tga": .03}, {}, _x()))


# ---------------------------------------------------------------- holding
def _sahol(nad=1000.0):
    r = lambda ad, pay=None, v=None: [None, "x", ad, None, pay, None, None, v, None]
    return [r("Sabancı"), [None] * 7 + [46356.0, None], r("Şirketler")] + [r(a, .4, 100.) for a in ("Akbank", "Enerjisa Enerji", "Aksigorta", "Agesa", "Çimsa")] + [r("Halka Açık Şirketler Toplamı", None, 500.), r("Halka Açık Olmayan Şirketler Toplamı", None, 400.),
                                                                                                                                                               r("Sabancı Holding Net Nakit", None, 100.), r("Sabancı Holding Net Aktif Değeri", None, nad)]


def test_sabanci_tablosu_ve_toplam_denetimi():
    d = H.sahol_coz(_sahol())
    assert d["tarih"] == "2026-11-30" and d["pay"]["AKBNK"] == .4 and (d["diger"], d["nakit"]) == (400., 100.)
    with pytest.raises(ValueError):
        H.sahol_coz(_sahol(1200.))
    bos = _sahol()
    bos[3][2] = "Bilinmeyen AŞ"
    with pytest.raises(ValueError):
        H.sahol_coz(bos)


def test_net_aktif_deger_elle(monkeypatch):
    monkeypatch.setattr(H, "oku", lambda: dict(SAHOL=dict(tarih="2026-11-30", kaynak="k", pay={"AKBNK": .4, "CIMSA": .5}, diger=100., nakit=-20., nad=1.)))
    deg = {"AKBNK.IS": 1000e9, "CIMSA.IS": 100e9}
    h = H.hesap("SAHOL.IS", 227e9, deg, 50.)
    assert h["borsa"] == 450e9 and h["nad"] == pytest.approx(450e9 + 5e9 - 1e9) and h["oran"] == pytest.approx(.5) and h["tam"] and h["pay"][0][0] == "AKBNK"
    assert H.hesap("SAHOL.IS", 1e9, {"AKBNK.IS": 1e9}, 50.) is None and H.hesap("SAHOL.IS", 1e9, deg, None) is None and H.hesap("THYAO.IS", 1e9, deg, 50.) is None      # eksik iştirakle toplam yazılmaz
    k = H.hesap("KCHOL.IS", 100e9, {q + ".IS": 100e9 for q in H.KOC["pay"]}, None)
    assert not k["tam"] and k["diger"] is None and k["nad"] == pytest.approx(100e9 * sum(H.KOC["pay"].values())) and all(0 < v < 1 for v in H.KOC["pay"].values())


# ---------------------------------------------------------------- olaylar
G = date(2026, 12, 27)


def _h(b, gun=22, kaynak="X"):
    return dict(baslik=b, link="https://x", kaynak=kaynak, zaman=datetime(2026, 12, gun, 9))


def test_haber_turu_gurultu_ve_tekrar():
    l = [_h("İş Bankası’ndan 15 milyar TL’lik pay geri alım kararı"), _h("İş Bankası (ISCTR) geri alım programı", 23), _h("BofA'dan ISCTR'de yüklü alım"), _h("ISCTR hedef fiyat: temettü beklentisi"), _h("33 şirket geri alım yaptı ISCTR"),
         _h("***KLYPV*** (Payların Geri Alınmasına İlişkin Bildirim) İş Bankası"), _h("Garanti'den geri alım"), _h("ISCTR 2 milyar dolarlık sözleşme imzaladı", 26), _h("ISCTRX sipariş aldı")]
    z = O.haberden(l, "ISCTR", ("iş bankası",), G)
    assert [(q["kod"], q["n"]) for q in z] == [("is", 1), ("geri_alim", 2)] and z[1]["tutar"] == (15e9, "TL") and z[1]["tarih"] == date(2026, 12, 22)
    assert "%5,0" in O.kiyas(z[1], 300e9, 1e12, {}) and "satışının %10,0" in O.kiyas(z[0], 300e9, 1e12, {"USD": 50.}) and O.kiyas(z[0], 1e9, 1e12, {"USD": None}) == ""
    assert O.tur("İş Bankası, EBRD ile 151,5 milyon euroluk kredi sözleşmesi imzaladı")[0] == "borc" and O.tur("Aselsan 1,1 milyar dolarlık sözleşme imzaladı")[0] == "is"
    assert O.haberden([_h("ISCTR geri alım", 1)], "ISCTR", (), G, gun=10) == [] and O.tutar("2 milyar TL ve 3 milyon dolar") is None


def test_sermaye_olaylari():
    t = lambda y, a, g: datetime(y, a, g, 12).timestamp() * 1000
    l = [dict(SHHE_HS_KODU="AAA", SHHE_TARIH=t(2026, 4, 1), SHHE_NAKIT_TM_TUTAR=13.5e9, SHHE_NAKIT_TM_ORAN=54.), dict(SHHE_HS_KODU="AAA", SHHE_TARIH=t(2025, 2, 27), SHHE_BDSZ_IK_ORAN=150., HSP_BOLUNME_ONCESI_SERMAYE=1e9),
         dict(SHHE_HS_KODU="AAA", SHHE_TARIH=t(2025, 6, 1), SHHE_BDLI_ORAN=100., SHHE_BDLI_TUTAR=1e9), dict(SHHE_HS_KODU="AAA", SHHE_TARIH=t(2025, 7, 1), SHHE_RHK_ORAN=11.6, SHHE_ACIKLAMA="Tahvil"), dict(SHHE_HS_KODU="AAA", SHHE_TARIH=t(2015, 1, 1), SHHE_BDLI_ORAN=5.),
         dict(SHHE_HS_KODU="BBB", SHHE_TARIH=t(2026, 4, 1), SHHE_BDLI_ORAN=5.)]
    z = O.sermayeden(l, "AAA", G)
    assert [q["kod"] for q in z] == ["temettu", "tahsisli", "bedelli", "bedelsiz"]
    assert "13,5 milyar TL" in z[0]["metin"] and "0,54 TL" in z[0]["metin"] and "250 pay" in z[3]["metin"]


def test_haber_coz():
    x = "<rss><channel><item><title>A geri alım - Kaynak</title><source>Kaynak</source><link>https://a</link><pubDate>Tue, 22 Dec 2026 06:00:00 GMT</pubDate></item></channel></rss>".encode()
    z = O.haber_coz(x)[0]
    assert z["baslik"] == "A geri alım" and z["zaman"].date() == date(2026, 12, 22)


# ---------------------------------------------------------------- ekran
def _fiyat_ekrani():
    import streamlit as st
    from bilanco import ekran
    ekran._kur = lambda: dict(USD=51., EUR=55.)
    ekran._net_deger(st.session_state["_a"])


@pytest.mark.parametrize("sembol,kol,soz", [("SAHOL.IS", "Holding", "kasası toplam"), ("KCHOL.IS", "Holding", "Borsada olmayan şirketleri"), ("EKGYO.IS", "Gayrimenkul", "Stok maliyetiyle"), ("ZRGYO.IS", "Gayrimenkul", "ekspertiz"), ("THYAO.IS", "Havacılık", None)])
def test_net_deger_karti(sembol, kol, soz):
    from streamlit.testing.v1 import AppTest

    from bilanco import ekran
    o = evren.oku()["sirket"].get(sembol)
    if not o:
        pytest.skip("temel liste yok")
    stok = .7 if sembol == "EKGYO.IS" else .05
    a = dict(sembol=sembol, bist=True, kol=kol, o=dict(aktif=100e9, ozkaynak=60e9, gm_pay=.84), c=dict(piyasa=o["piyasa"], pddd=.6), t=dict(son=(2026, 9), donem={(2026, 9): dict(stok=stok * 100e9)}))
    eski = ekran._kur
    try:
        at = AppTest.from_function(_fiyat_ekrani, default_timeout=60)
        at.session_state["_a"] = a
        at.run()
    finally:
        ekran._kur = eski
    assert not at.exception, at.exception
    m = " ".join(q.proto.body for q in at.get("html"))
    assert (soz in m) if soz else not m


def test_olaylar_kaynak_gelmezse_yok_demez(monkeypatch):
    from streamlit.testing.v1 import AppTest

    from bilanco import ekran

    def e():
        import streamlit as st
        from bilanco import ekran
        ekran._olaylar(st.session_state["_a"])
    for z, soz in ((dict(haber=None, sermaye=None), "ulaşılamadı"), (dict(haber=[], sermaye=[]), "bulunamadı"), (dict(haber=O.haberden([_h("ISCTR 15 milyar TL geri alım <b>x</b>")], "ISCTR", (), G), sermaye=[]), "&lt;b&gt;")):
        monkeypatch.setattr(ekran, "_olay_al", lambda a, z=z: z)
        monkeypatch.setattr(ekran, "_kur", lambda: {})
        at = AppTest.from_function(e, default_timeout=60)
        at.session_state["_a"] = dict(sembol="ISCTR.IS", c=dict(piyasa=340e9), o=dict(satis=1e12))
        at.run()
        assert not at.exception and soz in " ".join([q.value for t in ("markdown", "info", "caption") for q in at.get(t)] + [q.proto.body for q in at.get("html")])
