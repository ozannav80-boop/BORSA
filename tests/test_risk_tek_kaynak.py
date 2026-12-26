"""26.12.2026, kullanıcı isteği ("tüm bunları düzelt, kökten çöz"): "kaç lot" hesabı, açık işlemler, kayıp freni ve para tek kaynaktan gelir.

Teknik (kurum/pozisyon.py), Araçlar > Risk (risk/boyut.risk_hesabi) ve VİOP aynı sınırları okur; ekranlar gerçek arayüzle (AppTest) denenir."""
import copy
import math
import re

import pandas as pd
import pytest

import arama
import degisim
from kurum import pozisyon
from kurum.pazar import fiyat_adimi
from risk import boyut as B
from risk import gunluk as GN
from test_kurum_tutarlilik import coz, seri

KOLON = "tarih,sembol,yon,giris,stop,hedef,adet,cikis_tarihi,cikis,hata_etiketi,not"


def gunluk(tmp_path, *satir):
    p = tmp_path / "g.csv"
    p.write_text("\n".join([KOLON, *satir]), encoding="utf-8")
    return GN.oku(p)


@pytest.fixture(scope="module")
def planli():
    l = [coz(seri(t, tohum=k), guc=80.) for t in ("yukselen", "oynak") for k in range(1, 13)]
    l = [a for a in l if a["gecerli"] and any(p["lot"] for p in a["anlam"]["planlar"])]
    assert len(l) >= 5
    return l


# ---------------------------------------------------------------- 1) eksik alan hesabı durdurmaz
@pytest.mark.parametrize("eksik", [dict(lot=None), dict(lot=float("nan")), dict(stop=None), dict(giris=None), dict(stop=float("nan"))])
def test_eksik_alanli_acik_islem_hesabi_durdurmaz(eksik):
    z = {**dict(sembol="ASELS.IS", giris=100., stop=90., lot=10., yon=1), **eksik}
    r = B.risk_hesabi(100_000, 50, 48, acik=[z])
    assert r["lot"] == B.risk_hesabi(100_000, 50, 48)["lot"] == 225
    assert any("riski hesaba katılamadı" in n for n in r["uyarilar"])             # sessizce atlanmaz
    assert B.toplam_acik_risk([z]) == 0


def test_aciga_satisin_riski_ters_yondendir():
    assert B.toplam_acik_risk([dict(sembol="X", giris=10., stop=11., lot=100., yon=-1)]) == 100
    assert B.toplam_acik_risk([dict(sembol="X", giris=10., stop=9., lot=100., yon=-1)]) == 0      # kâra çekilmiş
    assert B.toplam_acik_risk([dict(sembol="X", giris=10., stop=9., lot=100.)]) == 100            # yön yazılmamışsa alım


# ---------------------------------------------------------------- 2) para birimleri karışmaz
def test_dolar_islemi_tl_toplamina_girmez(tmp_path):
    g = gunluk(tmp_path, "01.12.2026,BTC-USD,long,60000,50000,,1,,,,", "01.12.2026,THYAO,long,300,290,,10,,,,", "01.12.2026,GRAM-ALTIN,long,6000,5900,,2,,,,")
    h = GN.hesap(g, arama.coz)
    bizim, diger = B.paraya_ayir(h["acik"], "TL")
    assert [z["sembol"] for z in bizim] == ["THYAO.IS", "GRAM-ALTIN"] and diger == 1
    assert B.toplam_acik_risk(bizim) == pytest.approx(300)
    assert [z["sembol"] for z in B.paraya_ayir(h["acik"], "dolar")[0]] == ["BTC-USD"]


def test_kapanan_islemler_para_birimine_gore_toplanir(tmp_path):
    g = gunluk(tmp_path, "01.12.2026,AAPL,long,100,90,,10,02.12.2026,120,,", "01.12.2026,THYAO,long,300,290,,10,03.12.2026,280,,", "01.12.2026,THYAO,long,300,290,,10,04.12.2026,310,,",
               "01.12.2026,ASELS,long,300,290,,,05.12.2026,200,,", "01.12.2026,ASELS,long,,290,,5,05.12.2026,200,,")
    k = GN.hesap(g, arama.coz)["kapanan"]
    assert k["dolar"] == dict(toplam=200., zirve=200., eksik=0, tarihsiz=0)
    assert k["TL"] == dict(toplam=-100., zirve=0., eksik=2, tarihsiz=0)                         # adedi ya da girişi yazılmamış iki işlem sayılmaz, söylenir
    assert GN.sermaye_egrisi(g[g["sembol"] == "ASELS"], 1000) == (1000., 1000.)      # eskiden NaN oluyordu


# ---------------------------------------------------------------- 3) aynı plan, aynı adet
def _risk_araci(a, p, hesap):
    """Araçlar > Risk'in "planı doldur" ile yaptığı hesap."""
    top = hesap["kapanan"].get("TL", dict(toplam=0, zirve=0))
    bizim, _ = B.paraya_ayir(hesap["acik"], "TL")
    return B.risk_hesabi(a["sermaye"], p["giris_ust"], p["stop"], p["h1"], risk="0.01", zirve=a["sermaye"] - top["toplam"] + top["zirve"], acik=bizim, sembol=a["sembol"], fren=hesap["fren"], poz_sinir=B.POZ_SINIR)


def _bagimsiz(a, p, acik_risk, sektor_dolu, ayni, carpan):
    """Üçüncü, ayrı hesap: ne Teknik'in ne Risk aracının kodunu kullanır."""
    if sektor_dolu or not carpan:
        return 0
    g, s, S = p["giris_ust"], p["stop"], a["sermaye"]
    k = (g + fiyat_adimi(g)) * 1.0015 - (s - fiyat_adimi(s)) * .9985
    risk_payi, yer = max(0, min(S * .01 * carpan, S * .04 - acik_risk)), max(0, S * .2 - ayni)
    return min(math.floor(risk_payi / k + 1e-9), math.floor(yer / g + 1e-9))


DURUM = [([], 0, False, 0, 1), (["01.12.2026,EREGL,long,10,9,,3500,,,,"], 3500, False, 0, 1), (["01.12.2026,EREGL,long,10,9,,4000,,,,"], 4000, False, 0, 1),
         (["01.12.2026,PGSUS,long,10,9,,10,,,,", "01.12.2026,tavhl,long,10,9,,10,,,,"], 20, True, 0, 1), (["01.12.2026,THYAO,long,100,99.9,,150,,,,"], 15, False, 15000, 1),
         (["01.12.2026,BTC-USD,long,60000,50000,,1,,,,", "01.12.2026,EREGL,long,10,9,,,,,,"], 0, False, 0, 1),
         ([f"01.11.2026,EREGL,long,10,9,,1,0{i}.12.2026,9.5,," for i in (1, 2, 3)], 0, False, 0, .5)]


@pytest.mark.parametrize("satir,acik_risk,sektor_dolu,ayni,carpan", DURUM)
def test_teknik_ve_risk_araci_ayni_adedi_yazar(planli, tmp_path, satir, acik_risk, sektor_dolu, ayni, carpan):
    h = GN.hesap(gunluk(tmp_path, *satir), arama.coz, bugun="2026-12-26")
    n = 0
    for a in planli:
        a = copy.deepcopy(a)
        a["sembol"] = "THYAO.IS"
        b = pozisyon.uygula(a, h["acik"], h["fren"], kapanan=h["kapanan"])
        for p in b["anlam"]["planlar"]:
            r = _risk_araci(b, p, h)
            assert int(r["lot"]) == p["lot"] == _bagimsiz(b, p, acik_risk, sektor_dolu, ayni, carpan), (p["ad"], r["engel"], p.get("lot_neden"))
            assert float(r["stop_kayip"]) == pytest.approx(p["en_cok_kayip"], abs=.02)
            n += 1
    assert n >= 5


def test_teknikin_uygun_buldugu_plana_araclar_pas_demez(planli):
    """TUPRS 26.12.2026: Teknik iki satışın ortalamasına, Risk ve VİOP yalnız ilk satışa bakıyordu; aynı plana biri uygun, öteki "Pas" diyordu."""
    from risk.viop import viop_risk_hesabi
    eski = 0
    for a in planli:
        for p in a["anlam"]["planlar"]:
            kw = dict(hedef=p["h1"], hedef2=p["h2"], risk="0.01")
            r = B.risk_hesabi(1_000_000, p["giris"], p["stop"], yari=True, **kw)
            assert r["kalite"] == "yeterli" and float(r["rr_ort"]) == pytest.approx(p["ro"], abs=1e-6) and not any("Hedef riske" in u for u in r["uyarilar"])
            v = viop_risk_hesabi(10_000_000, p["tetik"], p["stop"], yari=True, **kw)
            assert v["engel"] or v["kalite"] == "yeterli"
            eski += B.risk_hesabi(1_000_000, p["giris"], p["stop"], **kw)["kalite"] == "dusuk"
    assert eski >= 1                                                               # eski ölçü bu planlara "pas" diyordu


# ---------------------------------------------------------------- 4) fren her yerde aynı
def test_fren_risk_aracinda_da_calisir():
    dur, yarim = (dict(durum=d, neden="son 3 işlemin üst üste zararla kapandı") for d in ("dur", "yarim"))
    r = B.risk_hesabi(100_000, 50, 48, risk="0.01", fren=dur)
    assert r["lot"] == 0 and "ayıp freni" in r["engel"]
    r = B.risk_hesabi(100_000, 50, 48, risk="0.01", fren=yarim)
    assert r["lot"] == 225 and any("ayıp freni" in n for n in r["notlar"])
    assert B.risk_hesabi(100_000, 50, 48, risk="0.01", fren=dict(durum=None))["lot"] == 451


def test_dusus_freni_teknikte_de_calisir(planli):
    for toplam, carpan in ((-9_000, 1), (-11_112, .5), (-20_000, 0)):              # 100.000 → 91.000 (%9), 88.888 (%11), 80.000 (%20)
        a = copy.deepcopy(planli[0])
        S = a["sermaye"]
        b = pozisyon.uygula(a, [], None, kapanan={"TL": dict(toplam=toplam * S / (100_000 + toplam), zirve=0., eksik=0)})
        for p in b["anlam"]["planlar"]:
            assert p["lot"] == _bagimsiz(b, p, 0, False, 0, carpan)
            if carpan < 1 and p.get("lot_tam"):
                assert "düşüş freni" in p["lot_neden"]


# ---------------------------------------------------------------- 5) kişisel kayıtlarda Türkçe tarih, virgüllü fiyat, yön
def test_takip_virgullu_fiyati_ve_turkce_tarihi_kaybetmez():
    """'10,5' okunmuyor, satır kaydederken siliniyordu; 05.12.2026 ise 12 Mayıs oluyordu."""
    d = degisim.takip_temizle(pd.DataFrame([dict(tarih="05.12.2026", sembol="THYAO", islem="Al", adet="1.000,5", fiyat="10,5", masraf=""), dict(tarih="2026-12-04", sembol="ASELS.IS", islem="al", adet=3, fiyat=7.25, masraf=1)]))
    assert d["tarih"].dt.strftime("%Y-%m-%d").tolist() == ["2026-12-04", "2026-12-05"]
    assert d["fiyat"].tolist() == [7.25, 10.5] and d["adet"].tolist() == [3, 1000.5]


@pytest.mark.parametrize("y,b", [("short", -1), ("Short", -1), ("açığa", -1), ("kısa", -1), ("KISA", -1), ("sat", -1), ("-1", -1), ("-1.0", -1), ("long", 1), ("", 1), (None, 1), ("uzun", 1)])
def test_yon_tek_yerden_okunur(y, b):
    assert GN.yon_oku(y) == b


# ---------------------------------------------------------------- gerçek arayüz
def _ekran(satir, sembol, kripto):
    import pandas as pd
    import yatirim_paneli as P
    import streamlit as st
    P._kayit.oku = lambda tur, d=None: P._kayit.df_satirlar(satir if tur == "islem_gunlugu" else [], tur)
    P._kayit.yetkili = lambda: True
    P.kurum_nesne = lambda *a, **k: st.session_state.get("_deneme_nesne")
    P.risk_goster(None, sembol, sembol.endswith(".IS"), kripto)


@pytest.fixture
def ac():
    import yatirim_paneli as P
    eski = (P._kayit.oku, P._kayit.yetkili, P.kurum_nesne)

    def f(satir=(), sembol="THYAO.IS", kripto=False, nesne=None):
        from streamlit.testing.v1 import AppTest
        at = AppTest.from_function(_ekran, args=([dict(zip(KOLON.split(","), z.split(","))) for z in satir], sembol, kripto), default_timeout=120)
        at.session_state["_deneme_nesne"] = nesne
        at.run()
        assert not at.exception, at.exception
        return at
    yield f
    P._kayit.oku, P._kayit.yetkili, P.kurum_nesne = eski


def yaz(at, giris, stop):
    n = {x.label.split(" (")[0]: x for x in at.number_input}
    n["Giriş"].set_value(giris)
    n["Zarar kes"].set_value(stop)
    at.run()
    assert not at.exception, at.exception
    return " ".join(str(x.value) for t in ("markdown", "caption", "warning", "info", "error") for x in at.get(t))


def test_ekranda_yuzde_bir_varsayilan_ve_teknikle_ayni_adet(ac, planli):
    a = copy.deepcopy(planli[0])
    a["sembol"] = "THYAO.IS"
    at = ac(nesne=a)
    next(b for b in at.button if "planını doldur" in b.label).click().run()
    m = " ".join(str(x.value) for x in at.markdown)
    p = a["anlam"]["planlar"][0]
    assert f"### {p['lot']:,} lot".replace(",", ".") in m, m
    assert "Pas – düşük kalite" not in m


def test_ekranda_adetsiz_islem_ve_bitcoin(ac):
    m = yaz(ac(["01.12.2026,ASELS,long,100,90,,,,,,", "01.12.2026,BTC-USD,long,60000,50000,,1,,,,"]), 100., 95.)
    assert "### 183 lot" in m and "riski hesaba katılamadı" in m and "Başka para birimindeki 1" in m


def test_ekranda_tarihsiz_zarar_ve_biten_para_soylenir(ac):
    """Çıkış tarihi yazılmamış zarar freni sessizce atlatıyordu; para bitince de "Sermaye girilmedi" deniyordu."""
    m = yaz(ac(["01.12.2026,EREGL,long,10,9,,100,,9,,"] * 3), 100., 95.)
    assert "3 kapanan işlemde çıkış tarihi yok" in m and "−300 TL" in m and "99.700 TL" in m
    m = yaz(ac(["01.12.2026,EREGL,long,100,95,,5000,05.12.2026,1,,"]), 100., 95.)
    assert "zararlardan önceki paranı yaz" in m and "### " not in m.replace("#### ", "") and "Sermaye girilmedi" not in m


def test_ekranda_kayip_freni(ac, monkeypatch):
    m = yaz(ac([f"01.11.2026,EREGL,long,10,9,,1,0{i}.12.2025,9.5,," for i in (1, 2, 3)]), 100., 95.)
    assert "sonraki işlemde risk yarıya iner" in m and "### 91 lot" in m


def test_dolarli_varlikta_tl_yazmaz(ac):
    at = ac(sembol="BTC-USD", kripto=True)
    m = yaz(at, 60_000., 57_000.) + " ".join(x.label for x in at.number_input)
    assert "dolar" in m and not re.search(r"\bTL\b|liraya", m), m


def test_para_kutusu_butun_hisselerde_ve_araclarda_ayni():
    """Teknik'te 50.000 yazılınca başka hissede ve Araçlar'da yine 100.000 görünüyordu: iki farklı adet çıkıyordu."""
    from streamlit.testing.v1 import AppTest

    def sayfa():
        import streamlit as st
        import para_kutusu as K
        s = st.radio("sayfa", ["a", "b", "yok", "dolar"], key="s")
        if s in "ab":
            K.kutu("Para", "TL", f"kutu_{s}")
        elif s == "dolar":
            K.kutu("Para", "dolar", "kutu_d")
        st.markdown(f"oku={K.oku('TL'):.0f}/{K.oku('dolar'):.0f}")
    at = AppTest.from_function(sayfa).run()
    at.number_input[0].set_value(50_000).run()
    for s in ("b", "yok", "dolar", "a"):
        at.radio[0].set_value(s).run()
        assert not at.exception and "oku=50000/100000" in at.markdown[0].value, s
        if s != "yok":
            assert at.number_input[0].value == (100_000 if s == "dolar" else 50_000)
