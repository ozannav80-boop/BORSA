"""Açılış ekranı ve arama kutusu (23.12.2026, kullanıcı isteği: "direk altın emtia hisse kripto seçenekleri, yanda arama çubuğu; hisseyi yazayım analiz yüklensin")."""
from pathlib import Path

import pytest

import arama as A

KOK = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("yazi,sembol,tur", [
    ("thyao", "THYAO.IS", A.HISSE), ("İSCTR", "ISCTR.IS", A.HISSE), ("ısctr", "ISCTR.IS", A.HISSE), ("Tüpraş", "TUPRS.IS", A.HISSE), ("iş bankası", "ISCTR.IS", A.HISSE), (" aselsan ", "ASELS.IS", A.HISSE),
    ("şişecam", "SISE.IS", A.HISSE), ("borusan", "BRSAN.IS", A.HISSE), ("garan.is", "GARAN.IS", A.HISSE), ("aapl", "AAPL", A.HISSE), ("Apple", "AAPL", A.HISSE), ("brk.b", "BRK-B", A.HISSE), ("T", "T", A.HISSE),
    ("gram altın", "GRAM-ALTIN", A.ALTIN), ("ALTIN", "GRAM-ALTIN", A.ALTIN), ("ons", "GC=F", A.ALTIN), ("gümüş", "GRAM-GUMUS", A.ALTIN), ("petrol", "BZ=F", A.EMTIA), ("Ham petrol (WTI)", "CL=F", A.EMTIA), ("bakır", "HG=F", A.EMTIA),
    ("bitcoin", "BTC-USD", A.KRIPTO), ("BTC", "BTC-USD", A.KRIPTO), ("pepe-usd", "PEPE-USD", A.KRIPTO), ("dolar", "USDTRY=X", A.DOVIZ), ("Euro/Dolar", "EURUSD=X", A.DOVIZ), ("S&P 500", "^GSPC", A.ENDEKS), ("bist 100", "XU100.IS", A.ENDEKS)])
def test_yazilan_dogru_sembole_gider(yazi, sembol, tur):
    assert A.coz(yazi) == sembol and A.turu(sembol) == tur


def test_kripto_sekmesinde_kod_coindir_hisse_sekmesinde_hisse():
    assert A.coz("LINK") == "LINK.IS" and A.coz("LINK", A.KRIPTO) == "LINK-USD" and A.coz("pepe", A.KRIPTO) == "PEPE-USD"
    assert [A.coz(k, A.KRIPTO) for k in ("XOM", "JPM", "THYAO", "asels")] == ["XOM", "JPM", "THYAO.IS", "ASELS.IS"]      # bilinen hisse, aynı kısaltmalı küçük coine gitmez
    assert [A.coz(k, A.KRIPTO) for k in ("DOGE", "PEPE", "LINK", "NEAR")] == ["DOGE-USD", "PEPE-USD", "LINK-USD", "NEAR-USD"]
    assert A.coz("aselsan", A.KRIPTO) == "ASELS.IS"                              # yanlış sekmede şirket adı yine bulunur


def test_anlamsiz_yazi_sembol_olmaz():
    assert [A.coz(m) for m in ("", "   ", None, "!!", "<script>", "a" * 60, "../../x", "x;y")] == [None] * 6 + [A.coz("../../x"), None]
    assert A.coz("../../x") is None


def test_her_hizli_secenek_kendi_adindan_bulunur():
    for t, l in A.HIZLI.items():
        for ad, s in l:
            assert A.coz(ad, t) == s and A.coz(ad) == s and A.turu(s) == t and A.adi(s) == ad, (ad, s)


def test_butun_bist_kodlari_bist_hissesine_gider():
    k = A.bist_kodlari()
    assert len(k) > 400 and all(A.coz(s.lower()) == s + ".IS" for s in k)


def test_emtia_yeni_motorda():
    import yatirim_paneli as P
    for _, s in A.HIZLI[A.ALTIN] + A.HIZLI[A.EMTIA]:
        assert P.kurum_kapsar(s, "emtia"), s
    assert P.kurum_kapsar("USDTRY=X", "doviz") and P.kurum_kapsar("XU100.IS", "endeks") and P.kurum_kapsar("BTC-USD", "kripto")      # tek motor


# ---------------------------------------------------------------- ekran (ağsız)
def _acilis():
    import analiz_motoru as M
    import kurum.ekran as KE
    import yatirim_paneli as P
    istek = []

    def veri(s):
        istek.append(s)
        d = M.onbellek_yukle(s, canli=False)
        return d, None
    P.yukle_varlik = veri
    P.benchmark_yukle = lambda s: M.onbellek_yukle("XU100.IS", canli=False)
    P.haberleri_yukle = lambda s: []
    P.google_haber = lambda *a, **k: []
    P.saatlik_yukle = lambda s: None
    P.canli_gun = lambda s: None
    P.ham_fiyat = lambda s: M.onbellek_yukle(s, canli=False)
    KE._saatlik = lambda s: None
    P.main()
    import streamlit as st
    st.session_state["_istek"] = list(istek)


@pytest.fixture
def at():
    import kurum.ekran as KE
    import yatirim_paneli as P
    from streamlit.testing.v1 import AppTest
    eski = [(m, k, getattr(m, k)) for m, k in ((P, "yukle_varlik"), (P, "benchmark_yukle"), (P, "haberleri_yukle"), (P, "google_haber"), (P, "saatlik_yukle"), (P, "canli_gun"), (P, "ham_fiyat"), (KE, "_saatlik"))]
    yield AppTest.from_function(_acilis, default_timeout=300)
    for m, k, v in eski:
        setattr(m, k, v)


def test_acilista_secenekler_ve_arama_var_veri_istenmez(at):
    at.run()
    assert not at.exception, at.exception
    g = at.get("button_group")
    assert [o.content for o in g[0].proto.options] == list(A.TURLER) and [o.content for o in g[1].proto.options] == [a for a, _ in A.HIZLI[A.HISSE]]
    assert at.text_input(key="sembol_girdi").value == "" and "_istek" not in at.session_state                                      # sayfa st.stop ile biter, hiç veri istenmedi
    assert any("analiz hemen açılır" in m.value for m in at.markdown) and at.button(key="acilis_bugun")


def test_ad_yazinca_analiz_acilir_tur_degisince_kapanir(at):
    import analiz_motoru as M
    if M.onbellek_yukle("TUPRS.IS", canli=False) is None:
        pytest.skip("önbellek yok")
    at.run()
    at.text_input(key="sembol_girdi").set_value("tüpraş").run()
    assert not at.exception, at.exception
    assert at.session_state["_istek"][0] == "TUPRS.IS" and any("Flaş haberler" in m.value for m in at.markdown)
    assert at.session_state["son_sembol"] == "tüpraş"
    at.session_state["tur_sec"] = A.KRIPTO
    at.session_state["sembol_girdi"] = ""
    at.run()
    assert not any("Flaş haberler" in m.value for m in at.markdown) and [o.content for o in at.get("button_group")[1].proto.options][0] == "Bitcoin"
    at.text_input(key="sembol_girdi").set_value("!!").run()
    assert not at.exception and any("anlaşılamadı" in w.value for w in at.warning)


def test_site_arama_sayfasiyla_acilir():
    k = (KOK / "yatirim_paneli.py").read_text(encoding="utf-8-sig")
    assert 'st.Page(main, title="Analiz"' in k and 'return {"ana": analiz_sayfasi(), "bugun": bugun_sayfa_nesnesi(),' in k      # 26.12.2026: menüye dört sayfa eklendi; sıra ve içerik test_arayuz.py'de
    assert "st.navigation(list(sayfalar.values())" in k and k.index("_arayuz.alt_menu(sayfalar") < k.index("secili.run()")      # telefon menüsü sayfadan önce çizilir
    g = k[k.index("def analiz_sayfasi"):k.index("def _bugun_ac")]
    assert g.count("default=True") == 1 and g.index("default=True") < g.index("def bugun_sayfa_nesnesi")
