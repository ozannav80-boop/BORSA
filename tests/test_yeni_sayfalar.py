"""27.12.2026: grafikte vadeye göre getiri, Favorilerim, Karşılaştır, Sektör haritası. Ağsız."""
import json

import pandas as pd
import pytest

import kayitlar as K
from bilanco import evren
from kurum import getiri as G


def _seri(bas, son, **deger):
    k = pd.Series(100.0, index=pd.bdate_range(bas, son))
    for t, v in deger.items():
        k[pd.Timestamp(t.strip("g").replace("_", "-"))] = v
    return k


# ---------------------------------------------------------------- getiri
def test_getiri_elle_hesapla_ayni():
    k = _seri("2020-01-01", "2026-12-25", g2026_12_25=150., g2026_12_18=120., g2026_11_25=75., g2025_12_31=200., g2025_12_25=50.)
    v = {q["ad"]: q for q in G.vadeler(k)}
    assert list(v) == [a for a, _ in G.VADE]
    assert v["1 hafta"]["getiri"] == pytest.approx(.25) and v["1 ay"]["getiri"] == pytest.approx(1.) and v["Yılbaşı"]["getiri"] == pytest.approx(-.25) and v["1 yıl"]["getiri"] == pytest.approx(2.)
    assert v["1 yıl"]["tarih"] == pd.Timestamp("2025-12-25") and v["3 yıl"]["getiri"] == pytest.approx(.5)


def test_getiri_tatilde_onceki_kapanis_ve_kisa_gecmis():
    k = _seri("2026-06-01", "2026-12-28", g2026_11_27=80., g2026_12_28=100.)              # 28 Kasım cumartesi: 27'sinin kapanışı
    v = {q["ad"]: q for q in G.vadeler(k)}
    assert v["1 ay"]["tarih"] == pd.Timestamp("2026-11-27") and v["1 ay"]["getiri"] == pytest.approx(.25)
    assert set(v) == {"1 hafta", "1 ay", "3 ay", "6 ay"}                                  # yarım yıllık hissede "1 yıl" yazılmaz
    assert G.vadeler(pd.Series(dtype=float)) == [] and G.vadeler(k.tz_localize("Europe/Istanbul"))[0]["tarih"].tz is None


def test_bes_yillik_getiri_grafikte_ve_karsilastirmada_ayni():
    """27.12.2026: grafiğin tablosu beş yıldan birkaç gün eksikti; aynı hissede iki ekran iki ayrı "5 yıl" yazıyordu."""
    u = _seri("2015-01-01", "2026-12-25", g2021_12_24=50., g2021_12_27=80., g2026_12_25=200.)
    k = u[u.index >= "2021-12-27"]
    b = lambda s: {q["ad"]: q["getiri"] for q in G.vadeler(s)}
    assert "5 yıl" not in b(k) and b(G.uzat(k, u)) == b(u) and b(u)["5 yıl"] == pytest.approx(3.)
    assert G.uzat(k, u / 2).equals(k) and G.uzat(k, None).equals(k) and b(G.uzat(k, u.tz_localize("Europe/Istanbul"))) == b(u)      # ölçeği farklı geçmiş eklenmez


def test_grafikte_getiri_satiri():
    from kurum import grafik
    from test_kurum_tutarlilik import coz, seri
    a = coz(seri("yukselen", tohum=1), guc=80.)
    v = grafik.veri(a)
    b = {q["ad"]: q for q in G.vadeler(a["x"]["Close"])}
    assert v["getiri"] and all(q["g"] == pytest.approx(100 * b[q["ad"]]["getiri"], abs=.006) for q in v["getiri"])
    for q in v["getiri"]:
        assert q["i"] is None or (v["t"][q["i"]] == q["t"] and v["c"][q["i"]] == pytest.approx(q["f"], abs=.01))
    h = grafik.html(a)
    json.dumps(v["getiri"])
    assert 'id="get"' in h and "Temettü ve enflasyon hariç" in h


# ---------------------------------------------------------------- favoriler
def test_favori_ekle_cikar_ve_baska_cihazin_kaydi(tmp_path, monkeypatch):
    from sayfalar import favori as F
    d = K.CsvDepo(tmp_path)
    monkeypatch.setattr(K, "depo", lambda *a: d)
    monkeypatch.setattr(F.st, "session_state", {})
    assert F.liste() == [] and "eklendi" in F.degistir("THYAO.IS") and F.liste() == ["THYAO.IS"]
    K.yaz("favori", pd.DataFrame({"sembol": ["THYAO.IS", "BTC-USD"]}), d)                  # bu arada telefondan eklendi
    F.degistir("GRAM-ALTIN")
    assert F.liste() == ["THYAO.IS", "BTC-USD", "GRAM-ALTIN"] == list(K.oku("favori", d)["sembol"])
    assert "çıkarıldı" in F.degistir("THYAO.IS") and F.liste() == ["BTC-USD", "GRAM-ALTIN"]
    K.yaz("favori", pd.DataFrame({"sembol": [f"X{i}" for i in range(F.EN_COK)]}), d)
    assert "En çok" in F.degistir("AAPL") and len(K.oku("favori", d)) == F.EN_COK


def test_favori_girissiz_ziyaretciye_gorunmez(monkeypatch):
    from sayfalar import favori as F

    def yok(*a):
        raise K.GirisGerekli()
    monkeypatch.setattr(K, "depo", yok)
    monkeypatch.setattr(F.st, "session_state", {})
    assert F.liste() is None and F.dugme("THYAO.IS") is None and F.bolum(None, None, None, None) is None


def test_favori_depoya_gonderilmez_ve_semada_var():
    from pathlib import Path

    from olcum import aksam_gorevi as AG
    kok = Path(K.KOK)
    assert "favori" in AG.ASLA and "favoriler*.csv" in (kok / ".gitignore").read_text(encoding="utf-8")
    s = (kok / "kayit_semasi.sql").read_text(encoding="utf-8")
    assert all(s.count(f"'{t}'") == 2 for t in K.TURLER)                                  # hem yeni tabloda hem eski tabloyu genişleten satırda


# ---------------------------------------------------------------- sektör
def test_sektor_agirlikli_degisim_ve_eleme():
    from sayfalar import sektor as S
    kol = {"A": "Banka", "B": "Banka", "C": "Banka", "D": "Gıda", "E": "Gıda", "F": "Banka"}.get
    kot = {"A": dict(fiyat=1, degisim=10., piyasa=1100.), "B": dict(fiyat=1, degisim=0., piyasa=1000.), "C": dict(fiyat=1, degisim=-10., piyasa=900.), "D": dict(fiyat=1, degisim=5., piyasa=1.), "E": dict(fiyat=1, degisim=5., piyasa=1.),
           "F": dict(fiyat=1, degisim=-80., piyasa=9e9), "G": dict(fiyat=1, degisim=3., piyasa=5.), "H": dict(fiyat=1, degisim=None, piyasa=5.)}
    d = S.tablo(kot, kol)
    o = S.ozet(d)
    assert sorted(d["sembol"]) == list("ABCDE") and list(o.index) == ["Banka"]             # %80 düşüş: işlenmemiş bölünme; Gıda: iki şirket
    assert o.loc["Banka", "degisim"] == pytest.approx(0) and (o.loc["Banka", "artan"], o.loc["Banka", "azalan"]) == (1, 1)
    assert [S.renk(v) for v in (6, 1.2, .3, 0, -.3, -1.2, -6)] == ["a3", "a2", "a1", "s0", "e1", "e2", "e3"]


def test_askida_kalan_istek_yeniden_gonderilir():
    """27.12.2026: Yahoo arada bir isteği 30 saniye bekletip düşürüyordu; Sektörler sayfası o kadar bekleyip hata veriyordu."""
    import threading
    import time
    say, kilit, bitir = {}, threading.Lock(), threading.Event()

    def is_(q):
        with kilit:
            n = say[q] = say.get(q, 0) + 1
        if q == "asili" and n == 1:
            bitir.wait(20)
        if q == "hatali" and n == 1:
            raise OSError("düştü")
        if q == "bozuk":
            raise OSError("hep düşer")
        return q.upper()
    t = time.monotonic()
    assert evren.inatci(is_, ["a", "asili", "hatali", "b"], sabir=.2) == ["A", "ASILI", "HATALI", "B"] and time.monotonic() - t < 3
    assert say["a"] == say["b"] == 1                                                     # gelen istek ikinci kez gönderilmez
    with pytest.raises(OSError):
        evren.inatci(is_, ["a", "bozuk"], sabir=.1)                                      # eksik liste tam gibi dönmez
    bitir.set()


def _sektor():
    import streamlit as st

    from bilanco import evren
    from sayfalar import sektor
    k = list(evren.oku()["sirket"])
    sektor.sayfa(lambda q: st.session_state.update(_ac=q), lambda: {s: dict(ad=s, fiyat=10., degisim=(i % 7) - 3., piyasa=1e9 + i) for i, s in enumerate(k)})


def test_sektor_sayfasi_acilir_kutuya_basinca_sirketler_gelir():
    from streamlit.testing.v1 import AppTest
    if not evren.oku()["cekim"]:
        pytest.skip("temel liste yok")
    at = AppTest.from_function(_sektor, default_timeout=60).run()
    assert not at.exception, at.exception
    b = [q for q in at.button if q.key.startswith("sk_")]
    assert len(b) >= 25 and not at.dataframe
    b[3].click().run()                                                          # 27.12.2026: liste haritanın altında değil, önünde açılır; en çok artan başta
    l = [q for q in at.button if q.key.startswith("an_ac_sk_")]
    assert not at.exception and len(l) >= 3 and all("%" in q.label for q in l)
    from bilanco import evren as V
    kod = l[0].key.removeprefix("an_ac_sk_")
    assert {V.kol(q.key.removeprefix("an_ac_sk_") + ".IS") for q in l} == {V.kol(kod + ".IS")} and V.kol(kod + ".IS") in b[3].label

    def pencere():                                                             # sınama aracı pencerenin içindeki basışı yeniden çizemez; içi ayrıca denenir
        import pandas as pd
        import streamlit as st
        from sayfalar import sektor
        d = pd.DataFrame([dict(kod="AAA", ad="A [x]", fiyat=10., degisim=1., piyasa=1.), dict(kod="BBB", ad="B" * 60, fiyat=10., degisim=3., piyasa=9.), dict(kod="CCC", ad="C", fiyat=10., degisim=-2., piyasa=5.)])
        sektor._liste("Banka", pd.Series(dict(degisim=1., n=3, artan=2, azalan=1)), d, lambda q: st.session_state.update(_ac=q))
    at = AppTest.from_function(pencere, default_timeout=60).run()
    sira = lambda: [q.key.removeprefix("an_ac_sk_") for q in at.button]
    assert not at.exception and sira() == ["BBB", "AAA", "CCC"]
    at.button[0].click().run()
    assert at.session_state["_ac"] == "BBB"


# ---------------------------------------------------------------- karşılaştır
def test_onde_olan_yone_gore():
    from sayfalar import karsilastir as C
    assert C.onde(5, 10, -1) == 0 and C.onde(5, 10, 1) == 1 and C.onde(10, 10.1, 1) is None and C.onde(None, 3, 1) is None and C.onde(-2, 1, -1) == 0
    bl = {"Fiyat": [("F/K", "k", "", 5, 10, 0)], "Borç": [("x", "k", "", 1, 2, 1), ("y", "k", "", 1, 2, 0)], "Büyüme": [("z", "y", "", 1, 2, 1)]}
    assert C.cumle(bl, ("AAA", "BBB")) == "AAA fiyatının ucuzluğunda önde; BBB büyümede önde."


def test_banka_ile_sanayi_yalniz_ortak_olculer():
    from sayfalar import karsilastir as C
    b = {g: [q[0] for q in l] for g, l in C.bolumler(dict(tur="sanayi", fk=5, roe_gercek=.1, net_borc_favok=1, satis_buyume=.1), dict(tur="banka", fk=4, roe_gercek=.2, satis_buyume=.2)).items()}
    assert b == {"Kârlılık": ["Özkaynak kârlılığı"], "Büyüme": ["Gerçek satış büyümesi"], "Fiyat": ["F/K"]}


def test_iki_fiyat_ayni_gunden_baslar():
    from sayfalar import karsilastir as C
    a, b = _seri("2020-01-01", "2026-12-25", g2026_12_25=150.), _seri("2026-08-03", "2026-12-25", g2026_12_25=50.)
    x, y_, kisa = C.seriler(a.tz_localize("Europe/Istanbul"), b.tz_localize("America/New_York"), "1 yıl")
    assert kisa and x.index[0] == y_.index[0] == pd.Timestamp("2026-08-03") and (x.iloc[0], y_.iloc[0]) == (0, 0) and x.iloc[-1] == pytest.approx(50) and y_.iloc[-1] == pytest.approx(-50)
    x, _, kisa = C.seriler(a, b, "1 ay")
    assert not kisa and x.index[0] == pd.Timestamp("2026-11-25")


def _karsilastir(a, b, borsa):
    import pandas as pd
    import streamlit as st

    from sayfalar import karsilastir as C
    C._fiyatlar = lambda s: (pd.Series([50. + i / 10 for i in range(1500)], index=pd.bdate_range(end="2026-12-25", periods=1500)), None)
    st.session_state.setdefault("ks_borsa", borsa)
    st.session_state.setdefault(f"ks_a_{borsa}", a)
    st.session_state.setdefault(f"ks_b_{borsa}", b)
    C.sayfa(lambda q: st.session_state.update(_ac=q))


@pytest.mark.parametrize("a,b,borsa", [("THYAO.IS", "PGSUS.IS", "Borsa İstanbul"), ("GARAN.IS", "BIMAS.IS", "Borsa İstanbul"), ("AAPL", "MSFT", "ABD"), ("THYAO.IS", "THYAO.IS", "Borsa İstanbul")])
def test_karsilastir_sayfasi_hatasiz(a, b, borsa):
    from streamlit.testing.v1 import AppTest

    from sayfalar import karsilastir as C
    if not evren.oku()["cekim"]:
        pytest.skip("temel liste yok")
    eski = C._fiyatlar
    try:
        at = AppTest.from_function(_karsilastir, args=(a, b, borsa), default_timeout=120).run()
    finally:
        C._fiyatlar = eski
    assert not at.exception, at.exception
    if a == b:
        assert any("İki farklı hisse" in i.value for i in at.info)
        return
    h = " ".join(str(q.proto.body) for q in at.get("html"))
    assert "F/K" in h and "1 hafta" in h and ("yalnız ikisinde de anlamlı" in h) == (a == "GARAN.IS") and any("atırım tavsiyesi değildir" in c.value for c in at.caption)
