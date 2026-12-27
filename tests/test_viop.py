"""27.12.2026: VİOP ekranı (kullanıcı isteği: "ben VİOP'tan anlamıyorum"). Bülten okuma, hisse–VİOP kıyası, cümleler ve ekran. Ağsız."""
import re
import urllib.error
from datetime import date

import pytest

from kurum import pazar
from risk import viop_bulten as B
from risk import viop_kiyas as V
from risk.viop import viop_risk_hesabi

BAS = ("TARIH;SOZLESME KODU;SOZLESME ADI;PAZAR;PAZAR SEGMENTI;SOZLESME TIPI;SOZLESME SINIFI;DAYANAK VARLIK;VADE TARIHI;UZLASMA FIYATI;ONCEKI UZLASMA FIYATI;UZLASMA FIYATI DEGISIMI (%);ACILIS FIYATI;"
       "EN DUSUK FIYAT;EN YUKSEK FIYAT;KAPANIS FIYATI; AGIRLIKLI ORTALAMA FIYAT;ISLEM HACMI;PRIM HACMI;ISLEM MIKTARI;ISLEM SAYISI;ACIK POZISYON")
CUMA, PZT, OCAK = date(2026, 12, 25), date(2026, 12, 28), date(2027, 1, 29)


def satir(kod, vade, fiyat, ort, hacim, n, seg="SSF", tip="D_EQ_FPD"):
    return f"2026-12-25;F_{kod};x;D_EQ;{seg};{tip};s;{kod[:-4]}.E;{vade};{fiyat};1;0;;;;;{ort};{hacim};0;{n};1;10"


def metin(*l):
    return "\ufeff" + "\r\n".join([BAS, "TRADE DATE;INSTRUMENT SERIES", *l])


BIM = metin(satir("BIMAS0127", "2027-01-29", "405.9", "405.95", "393974230", "9705"), satir("BIMAS1226", "2026-12-31", "396", "395.83", "628455045", "15877"), satir("BIMAS0227", "2027-02-26", "416.1", "416.09", "624130", "15"),
            satir("SASA0127", "2027-01-29", "3", "", "0", "0"), satir("ESKI0127", "2027-01-29", "50", "50", "1250000", "100"), satir("THYAO0127", "2027-01-29", "9", "9", "900", "1", seg="SSO", tip="D_EQ_ECP"))


def soz(vade=OCAK, miktar=9705, carpan=100, fiyat=103.0):
    return dict(kod="F_DENEME0127", vade=vade, fiyat=fiyat, miktar=miktar, acik=1, carpan=carpan)


PLAN = dict(kod="cekilme", ad="Geri çekilme", tetik=100.0, giris=100.0, giris_ust=101.0, stop=96.0, h1=108.0, h2=114.0)


@pytest.fixture(autouse=True)
def _bist():
    pazar.ayarla("bist")


# ---------------------------------------------------------------- bülten
def test_bulten_yalniz_pay_vadeliyi_ve_gercek_buyuklugu_okur():
    d = B.coz(BIM)
    assert d["tarih"] == CUMA and set(d["pay"]) == {"BIMAS", "SASA", "ESKI"}               # opsiyon girmez
    assert [c["kod"] for c in d["pay"]["BIMAS"]] == ["F_BIMAS1226", "F_BIMAS0127", "F_BIMAS0227"]
    assert d["pay"]["BIMAS"][1]["carpan"] == 100 and d["pay"]["ESKI"][0]["carpan"] == 250 and d["pay"]["SASA"][0]["carpan"] is None


def test_bulten_bozuksa_sessizce_yanlis_okumaz():
    for m in ("", "a;b;c", metin()):
        with pytest.raises(ValueError):
            B.coz(m)


def test_hafta_sonu_ve_tatilde_onceki_bulten():
    istenen = []

    def al(g):
        istenen.append(g)
        return "d" if g == date(2026, 12, 23) else None
    assert B.son(date(2026, 12, 27), al=al) == "d" and istenen == [CUMA, date(2026, 12, 24), date(2026, 12, 23)]
    assert B.son(date(2026, 12, 27), al=lambda g: None) is None


def test_yalniz_404_bulten_yok_sayilir(monkeypatch):
    def hata(kod):
        def f(*a, **k):
            raise urllib.error.HTTPError("x", kod, "", {}, None)
        return f
    monkeypatch.setattr(B.urllib.request, "urlopen", hata(404))
    assert B.indir(CUMA) is None
    monkeypatch.setattr(B.urllib.request, "urlopen", hata(503))
    with pytest.raises(urllib.error.HTTPError):
        B.indir(CUMA)


# ---------------------------------------------------------------- sözleşme seçimi ve vade farkı
def test_plandan_once_biten_sozlesme_secilmez():
    """Eski ekran 4 gün sonra biten sözleşmeyle 20 iş günlük plan hesaplıyordu."""
    l = B.coz(BIM)["pay"]["BIMAS"]
    assert V.sec(l, PZT)["kod"] == "F_BIMAS0127"
    assert V.sec(l, date(2027, 1, 11))["kod"] == "F_BIMAS0127"                              # şubat yalnız 15 sözleşme: ocak kalır, ekranda vade uyarısı çıkar
    assert V.sec(l, date(2027, 1, 27))["kod"] == "F_BIMAS0227" and V.sec(l, date(2027, 2, 25)) is None and V.sec([], PZT) is None


def test_vade_farki_erir_ve_aykiri_fiyat_kullanilmaz():
    c = soz()
    assert V.fark(c, 100., CUMA, CUMA) == pytest.approx(1.03) and V.fark(c, 100., CUMA, OCAK) == 1
    assert 1.02 < V.fark(c, 100., CUMA, PZT) < 1.03
    assert V.fark(c, 50., CUMA, PZT) is None and V.fark(c, None, CUMA, PZT) is None         # işlenmemiş bölünme


# ---------------------------------------------------------------- hesap
def test_hesap_elle():
    """Vadeli/hisse 1,03; 32 gün, plan 28 gün: planın son günü oran 1 + 0,03 × 4/32 = 1,00375."""
    h = V.hesap(PLAN, 1.03, soz(), PZT, 1_000_000)
    kom = lambda g: 2 * .0003 * g * 1.03
    gec = 1 + .03 * 4 / 32
    kayip = (101 * 1.03 - 96 * gec + kom(101)) * 100
    n = int(10_000 // kayip)
    assert h["bekle"] == 28 and h["sigar"] and h["n"] == n == 12 and h["viop"]["kayip_gec"] == pytest.approx(kayip * n) and kayip * n <= 10_000
    assert h["viop"]["kayip"] == pytest.approx(((101 - 96) * 1.03 + kom(101)) * 100 * n)
    assert h["viop"]["kazanc"] == pytest.approx((((108 + 114) / 2 - 100) * 1.03 - kom(100)) * 100 * n)
    assert h["viop"]["kazanc_gec"] == pytest.approx(((108 + 114) / 2 * gec - 103 - kom(100)) * 100 * n)
    assert h["viop"]["bagli"] == pytest.approx(101 * 1.03 * 100 * .15 * n) and h["hisse"]["bagli"] == pytest.approx(101 * 100 * n)
    assert h["enaz"] == pytest.approx(kayip * 100)


def test_viop_hissenin_kazancini_buyutmez():
    """Aynı sayıda payda VİOP'un tek üstünlüğü az para bağlamasıdır; geç sonuçta hissenin gerisindedir."""
    for oran in (1.0, 1.01, 1.03, 1.06):
        h = V.hesap(PLAN, oran, soz(), PZT, 1_000_000)
        a, b = h["hisse"], h["viop"]
        assert abs(b["kazanc"] / a["kazanc"] - 1) < .15 and b["bagli"] < a["bagli"] / 5 and b["kayip"] / b["bagli"] > 4 * a["kayip"] / a["bagli"]
        if oran > 1.01:
            assert b["kazanc_gec"] < a["kazanc"] and b["kayip_gec"] > a["kayip"]


def test_kucuk_para_tek_sozlesmeye_yetmez():
    h = V.hesap(PLAN, 1.01, soz(), PZT, 20_000)
    assert not h["sigar"] and V.hukum(h)[0] == "sigmaz" and h["n"] == 1 and h["tek_satis"]
    m = " ".join(V.engeller(h) + V.neden(h) + V.adimlar(h))
    assert "Paran 1 sözleşmeye yetmiyor" in m and "adet yazılmadı" in m and "ikiye bölünmez" in m and "en çok **1** sözleşme" not in m
    assert V.hesap(PLAN, 1.01, soz(), PZT, h["enaz"] * 1.001)["sigar"] and not V.hesap(PLAN, 1.01, soz(), PZT, h["enaz"] * .98)["sigar"]      # "en az para" sözü tutar


def test_hukum_basamaklari():
    kod = lambda **k: V.hukum(V.hesap(PLAN, k.pop("oran", 1.005), soz(miktar=k.pop("miktar", 9705)), PZT, 1_000_000, **k))[0]
    assert kod() == "gozlem" and kod(oran=1.09) == "hisse" and kod(miktar=5) == "ince" and kod(engel="kayıp freni açık, bugün yeni işlem yok") == "engel" and V.hukum(None)[0] == "yok"
    h = V.hesap(PLAN, 1.005, soz(), PZT, 1_000_000)
    assert "kanıtlı değil" in V.hukum(h)[1] and V.engeller(h) == []


def test_acik_islemler_ve_fren_sayiyi_kucultur():
    tam = V.hesap(PLAN, 1.005, soz(), PZT, 1_000_000)
    assert V.hesap(PLAN, 1.005, soz(), PZT, 1_000_000, carpan=.5)["n"] == pytest.approx(tam["n"] / 2, abs=1)
    az = V.hesap(PLAN, 1.005, soz(), PZT, 1_000_000, kalan=2_000)
    assert az["n"] < tam["n"] / 4 and az["viop"]["kayip_gec"] <= 2_000 and not V.hesap(PLAN, 1.005, soz(), PZT, 1_000_000, kalan=0)["sigar"]


def test_standart_olmayan_buyukluk():
    h = V.hesap(PLAN, 1.005, soz(carpan=250), PZT, 1_000_000)
    assert h["adet"] == h["n"] * 250 and V.hesap(PLAN, 1.005, soz(carpan=None), PZT, 1_000_000)["buyukluk"] == 100


def test_eski_hesap_degismedi():
    a = viop_risk_hesabi(100_000, "50", "48", "56", "60")
    b = viop_risk_hesabi(100_000, "50", "48", "56", "60", giris_ust="50", gec_fark="1")
    assert a == b and a["sozlesme"] == 4


def test_dil_kesin_kazanc_soylemez():
    for oran, para in ((1.005, 1_000_000), (1.09, 1_000_000), (1.03, 20_000), (.99, 1_000_000)):
        h = V.hesap(PLAN, oran, soz(), PZT, para)
        m = " ".join([V.ongoru("X", 101., h, "şart"), *V.engeller(h), *V.neden(h), *V.adimlar(h), V.hukum(h)[1]] + [q for z in V.tablo(h) for q in z])
        assert not any(k in m.lower() for k in ("kesin kazan", "garanti", "kazanırsın", " al ver")) and not re.search(r"\b(nan|none)\b", m.lower())
    assert "geçemedi" in V.KANITSIZ and "tavsiyesi değildir" in V.TAVSIYE


# ---------------------------------------------------------------- liste ve ekran
def _liste(**k):
    p = dict(kod="cekilme", ad="Geri çekilme", tetik=100., ust=101., stop=96., h1=108., h2=114., uzak=-.01, yakin=True, orada=False, geldi=False)
    z = lambda kod, etiket="BEKLE", **q: dict(sembol=kod + ".IS", fiyat=101., etiket=etiket, neden="x", planlar=[{**p, **q}])
    return dict(tarih="2026-12-25", kararlar=[z("AAA"), z("BBB", "UZAK DUR"), z("CCC", yakin=False), z("DDD"), z("EEE", stop=99.)], **k)


def test_liste_yalniz_yakin_planli_ve_sozlesmeli_hisseler():
    b = dict(tarih=CUMA, pay={k: [soz(fiyat=103.)] for k in ("AAA", "BBB", "CCC", "EEE")})
    s = V.satirlar(_liste(), b, PZT, 1_000_000)
    assert {q["kod"] for q in s} == {"AAA", "EEE"}                                          # DDD'nin sözleşmesi yok, BBB uzak dur, CCC uzak
    assert V.satirlar(None, b, PZT, 1e6) == [] == V.satirlar(_liste(), None, PZT, 1e6)


def test_bulten_baska_gundense_hissenin_o_gunku_kapanisi_okunur():
    """Akşam liste yenilenir, bülten gecikebilir; seans içinde liste canlıdır. Bugünkü fiyat dünkü vadeliyle bölünmez."""
    b = dict(tarih=CUMA, pay={"AAA": [soz(fiyat=103.)]})
    for l in ({**_liste(), "tarih": "2026-12-28"}, _liste(canli="14:32")):
        assert V.satirlar(l, b, PZT, 1e6) == []                                             # o günün kapanışı bilinmiyorsa tahmin yok
        s = V.satirlar(l, b, PZT, 1e6, kapanis=lambda sembol, gun: {("AAA.IS", CUMA): 100.}.get((sembol, gun)))
        assert s[0]["h"]["oran"] == pytest.approx(V.fark(soz(fiyat=103.), 100., CUMA, PZT))


# ---------------------------------------------------------------- fırsat var mı?
UYGUN = [soz(fiyat=101.5)]                                                                  # hisse 101: vadeli yalnız %0,5 pahalı


def _firsat(para=1e6, pay=UYGUN, canli=None, sinir=None, **p):
    l = _liste(**({"canli": canli} if canli else {}))
    l["kararlar"] = l["kararlar"][:1]
    l["kararlar"][0]["planlar"][0].update(p)
    return V.satirlar(l, dict(tarih=CUMA, pay={"AAA": pay}), PZT, para, kapanis=lambda *_: 101., sinir=sinir)


def test_firsat_yalniz_sart_kapanista_geldiyse_ve_viopa_uyuyorsa():
    k = lambda **q: _firsat(**q)[0]["firsat"][0]
    assert k(geldi=True) == "var" and k() == "bekle" and k(geldi=True, canli="14:32") == "kapanis"
    assert k(geldi=True, para=20_000) == "yok" and k(geldi=True, pay=[soz(fiyat=110.)]) == "yok" and k(geldi=True, pay=[soz(fiyat=101.5, miktar=5)]) == "yok"
    assert k(geldi=True, sinir=lambda s: dict(carpan=0, kalan=1e5, engel="kayıp freni açık, bugün yeni işlem yok")) == "yok"
    assert V.firsat(None)[0] == "yok" and "gözlem" in V.firsat(_firsat(geldi=True)[0]["h"], True)[1]


def test_emir_satiri_planin_sayilarini_yazar():
    h = _firsat(geldi=True)[0]["h"]
    m = V.emir(h)
    assert "F_DENEME0127" in m and f"en çok {h['n']} sözleşme" in m and "108 ve 114" in m and "stop 96" in m and V.tl(h["viop"]["kayip_gec"]) in m


def _sayfa():
    import streamlit as st
    from sayfalar import viop
    viop.bulten = lambda: st.session_state["_b"]
    viop.bugun = lambda: st.session_state["_g"]
    viop.liste(lambda: st.session_state["_l"], lambda kod: st.session_state.update(acilan=kod), lambda: st.session_state["_p"], kapanis=lambda *_: 101.)


@pytest.fixture
def ac():
    from sayfalar import viop
    eski = viop.bulten, viop.bugun

    def f(b, l, para=1e6):
        from streamlit.testing.v1 import AppTest
        at = AppTest.from_function(_sayfa, default_timeout=60)
        for k, v in dict(_b=b, _g=PZT, _l=l, _p=para).items():
            at.session_state[k] = v
        at.run()
        assert not at.exception, at.exception
        return at
    yield f
    viop.bulten, viop.bugun = eski


def test_liste_ekrani_tek_net_cevap_verir(ac):
    b = dict(tarih=CUMA, pay={"AAA": UYGUN, "EEE": [soz(fiyat=110.)], "DISARIDA": UYGUN})
    l = _liste()
    at = ac(b, l)
    assert "beklenenler var" in at.info[0].proto.title and "AAA" in at.info[0].value and not at.success
    assert any("DISARIDA" in c.value for c in at.caption) and set(at.dataframe[0].value["Hisse"]) == {"AAA", "EEE"}
    next(q for q in at.button if q.label == "EEE").click().run()
    assert at.session_state["acilan"] == "EEE"
    l["kararlar"][0]["planlar"][0]["geldi"] = True
    at = ac(b, l)
    assert "FIRSAT VAR (gözlem): AAA" in at.success[0].proto.title and "geçemedi" in at.success[0].value                     # kanıtsız olduğu aynı kutuda yazar
    at = ac(b, {**l, "canli": "14:32"})
    assert not at.success and "KAPANIŞI BEKLE" in at.info[0].proto.title
    at = ac(b, l, para=20_000)
    assert not at.success and "fırsat yok" in at.warning[0].proto.title and "1 sözleşmeye küçük" in at.warning[0].value
    assert "okunamadı" in ac(None, l).info[0].value and "Günlükteki" in ac(b, l, para=0).warning[0].value
    assert "Beklemek de bir karardır" in ac(dict(tarih=CUMA, pay={"ZZZ": UYGUN}), l).warning[0].value


def test_kart_her_durumda_acilir():
    from streamlit.testing.v1 import AppTest

    def e():
        import streamlit as st
        from sayfalar import viop
        viop.kart("DENEME", 101., st.session_state["_h"], "şart gelirse", neden="Teknik kararı UZAK DUR: x.", tanit="1 sözleşme.", senaryo=[("Yukarı", "olur")], geldi=st.session_state["_d"])
    uy = V.hesap(PLAN, 1.005, soz(), PZT, 1e6)
    for h, d, tur, bas, soz_ in ((None, False, "warning", "FIRSAT YOK", "Bundan sonra ne olabilir"), (uy, False, "info", "ŞART BEKLENİYOR", "Bu tablo ne diyor"), (uy, True, "success", "FIRSAT VAR (gözlem)", "Bu tablo ne diyor"),
                                 (V.hesap(PLAN, 1.03, soz(), PZT, 2e4), True, "warning", "VİOP'TA FIRSAT YOK", "yetmiyor"), (V.hesap(PLAN, 1.005, soz(), PZT, 1e6, engel="fren açık"), True, "warning", "fren açık", "Fren açık")):
        at = AppTest.from_function(e, default_timeout=60)
        at.session_state["_h"], at.session_state["_d"] = h, d
        at.run()
        assert not at.exception and any(soz_ in m.value for m in at.markdown) and bas in getattr(at, tur)[0].proto.title


# ---------------------------------------------------------------- altın, gümüş, dolar, endeks (27.12.2026, kullanıcı: "VİOP'u tara, gerek altın gerek BIST")
def _dsatir(kod, tip, vade, fiyat, ort, hacim, n):
    return f"2026-12-25;F_{kod};x;D_PM;PMF;{tip};s;D_X;{vade};{fiyat};1;0;;;;;{ort};{hacim};0;{n};1;10"


DIGERLI = metin(satir("BIMAS0127", "2027-01-29", "405.9", "405.95", "393974230", "9705"), _dsatir("XAUTRYM1226", "D_PM_FUT", "2026-12-31", "6033.1", "6030", "1", "17399"), _dsatir("XAUTRYM0227", "D_PM_FUT", "2027-02-26", "6370.3", "6381.5", "44147189.2", "6918"),
                _dsatir("XAUUSD0227", "D_PM_FUT", "2027-02-26", "3655.2", "3663.83", "321743101", "1708"), _dsatir("XAUUSD0227", "D_PM_ECP", "2027-02-26", "9", "9", "9", "9"), _dsatir("USDTRY0127", "D_CR_FUT", "2027-01-29", "52.98", "52.9706", "2937270620", "55451"))


def _analizli(fiyat, karar="UZAK DUR", planlar=(), kod="gram"):
    return dict(gecerli=True, pazar=kod, fiyat=fiyat, karar=dict(neden="ana yön aşağı", karar=karar), anlam=dict(planlar=list(planlar)))


def test_bulten_altin_ve_dolari_da_okur_opsiyonu_okumaz():
    d = B.coz(DIGERLI)
    assert set(d["pay"]) == {"BIMAS"} and set(d["diger"]) == {"XAUTRYM", "XAUUSD", "USDTRY"} and len(d["diger"]["XAUUSD"]) == 1
    c = V.sec(d["diger"]["XAUTRYM"], PZT)
    assert c["kod"] == "F_XAUTRYM0227" and c["carpan"] == 1                              # 3 gün sonra biten seçilmez
    assert B.coz(BIM)["diger"] == {}


def test_gram_altin_sozlesmesi_elle():
    c = V.sec(B.coz(DIGERLI)["diger"]["XAUTRYM"], PZT)
    h = V.diger("XAUTRYM", c, _analizli(6059.73), None, PZT)
    assert h["deger"] == pytest.approx(6370.3) and h["teminat"] == pytest.approx(955.545) and h["yuzde1"] == pytest.approx(63.703) and h["bekleme"] == pytest.approx(310.57) and h["kod"] == "yok"
    m = " ".join(V.diger_soz(h))
    assert "(1 gram)" in m and "6.370 TL" in m and "%5,1 daha pahalı" in m and "311 TL kaybedersin" in m and "ana yön aşağı" in m
    assert V.diger_tablo([h])[0]["Fırsat"] == "Yok"


def test_dolarli_sozlesme_kurla_cevrilir_ve_plan_gozlemdir():
    c = V.sec(B.coz(DIGERLI)["diger"]["XAUUSD"], PZT)
    p = dict(ad="Kırılım", tetik=3700., giris=3700., stop=3640., h1=3800., yakin=True)
    h = V.diger("XAUUSD", c, _analizli(3651.5, "BEKLE", [p], "ons"), 51.61, PZT)
    assert h["deger"] == pytest.approx(3655.2 * 51.61) and h["kod"] == "bekle" and h["plan"]["kazanc"] == pytest.approx(100 * 51.61 * 3655.2 / 3651.5) and h["plan"]["kayip"] < 0
    g = V.diger("XAUUSD", c, _analizli(3651.5, "BEKLE", [{**p, "calisti": True}], "ons"), 51.61, PZT)
    assert g["kod"] == "geldi" and "gözlem" in g["baslik"] and "FIRSAT VAR" not in g["baslik"]
    assert V.diger("XAUUSD", c, _analizli(3651.5), None, PZT) is None and V.diger("XAUUSD", c, _analizli(1000.), 51.61, PZT) is None and V.diger("XAUUSD", c, None, 51.61, PZT) is None      # kur yok, fiyat aykırı, analiz yok


def test_listede_altin_ve_bist50_disi_hisse_gorunur():
    from streamlit.testing.v1 import AppTest

    from sayfalar import viop
    from test_kurum_tutarlilik import coz, seri
    eski = viop.bulten, viop.bugun

    def e():
        import streamlit as st
        from sayfalar import viop
        viop.bulten, viop.bugun = (lambda: st.session_state["_b"]), (lambda: st.session_state["_g"])
        an = st.session_state["_an"]
        viop.liste(lambda: st.session_state["_l"], lambda k: None, lambda: 1e6, kapanis=lambda *_: 101., analiz=lambda s: an.get(s), hazirla=lambda l: st.session_state.update(istenen=l))
    try:
        d = B.coz(DIGERLI)
        at = AppTest.from_function(e, default_timeout=60)
        for k, v in dict(_b=dict(tarih=CUMA, pay={"AAA": UYGUN, "DISARIDA": UYGUN}, diger=d["diger"]), _g=PZT, _l=_liste(), _an={"DISARIDA.IS": {**coz(seri("yatay", tohum=1)), "sembol": "DISARIDA.IS"}, "GRAM-ALTIN": _analizli(6059.73), "GC=F": _analizli(3651.5, kod="ons"), "USDTRY=X": _analizli(51.61, kod="kur")}).items():
            at.session_state[k] = v
        at.run()
        assert not at.exception, at.exception
        t = next(q.value for q in at.dataframe if "Sözleşme" in q.value.columns)
        assert list(t["Sözleşme"]) == ["Gram altın", "Ons altın", "Dolar/TL"] and "DISARIDA.IS" in at.session_state["istenen"] and "GRAM-ALTIN" in at.session_state["istenen"]
        assert not any("DISARIDA" in c.value or "okunuyor" in c.value for c in at.caption) and any("sınanmadı" in c.value for c in at.caption)
    finally:
        viop.bulten, viop.bugun = eski


def test_altin_sayfasindaki_arac_yalniz_hisse_demez():
    from sayfalar import viop
    assert viop.diger_kart("NVDA", lambda s: None) is False
    s = (__import__("pathlib").Path(__file__).resolve().parents[1] / "yatirim_paneli.py").read_text(encoding="utf-8")
    assert "yalnızca BIST hisseleri için geçerlidir" not in s and "_vd.diger_kart(sembol, viop_analiz)" in s
