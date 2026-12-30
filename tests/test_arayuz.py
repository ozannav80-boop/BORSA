"""Menü, telefon alt çubuğu, yeni sayfalar ve Temel ekranının yedi bölümü. Ağsız."""
import json
from pathlib import Path

import pytest

import arayuz
from bilanco import evren
from sayfalar import ustalar

KOK = Path(__file__).resolve().parents[1]


def test_menude_butun_sayfalar_var():
    from streamlit.testing.v1 import AppTest

    def oku():
        import streamlit as st

        import yatirim_paneli as P
        st.session_state["_menu"] = [(k, p.title, p.icon, p.url_path) for k, p in P.sayfa_nesneleri().items()]
    at = AppTest.from_function(oku, default_timeout=60).run()
    assert not at.exception, at.exception
    m = at.session_state["_menu"]
    assert [q[0] for q in m] == ["ana", "bugun", "sirketler", "sektorler", "karsilastir", "ustalar", "enflasyon", "araclar"] == [k for k, *_ in arayuz.SAYFALAR]
    for (k, baslik, sim, adres), (_, ad, kisa, simge, yol, altta, ne) in zip(m, arayuz.SAYFALAR):
        assert baslik == ad and sim == simge and ne and len(kisa) <= 10 and (k == "ana" or adres == yol), k
    assert sum(q[5] for q in arayuz.SAYFALAR) == 4                                 # telefonda dört sayfa + Menü: parmakla basılacak genişlik kalsın
    assert "@media (max-width:768px)" in arayuz.CSS and "position:fixed" in arayuz.CSS


def test_program_dosyasi_degisince_eski_moduller_birakilir(tmp_path):
    """27.12.2026: site yeni ana dosyayı eski yardımcı dosyalarla çalıştırıp hata verdi. Kütüphaneler ve ana dosya bellekte kalmalı."""
    import os
    import types

    import yatirim_paneli as P
    (tmp_path / "kurum").mkdir()
    (tmp_path / "eski").mkdir()
    for a in ("a.py", "kurum/b.py", "eski/c.py", "veri.json"):
        (tmp_path / a).write_text("x = 1", encoding="utf-8")

    def m(ad, yol, paket=False):
        z = types.ModuleType(ad)
        z.__dict__.update({"__path__": [str(yol)]} if paket else {"__file__": str(yol)})
        return z
    mod = {"__main__": m("__main__", tmp_path / "a.py"), "a": m("a", tmp_path / "a.py"), "kurum": m("kurum", tmp_path / "kurum", True), "kurum.b": m("kurum.b", tmp_path / "kurum" / "b.py"),
           "pandas": m("pandas", tmp_path.parent / "lib" / "pandas.py"), "ic": m("ic", tmp_path / "venv" / "site-packages" / "ic.py"), "bos": None, "sys": types.ModuleType("sys")}
    assert P._eski_modulleri_birak(tmp_path, mod) == ["a", "kurum", "kurum.b"] and set(mod) == {"__main__", "pandas", "ic", "bos", "sys"}
    d = P._program_damgasi(tmp_path)
    (tmp_path / "veri.json").write_text("2", encoding="utf-8")
    (tmp_path / "eski" / "c.py").write_text("x = 22", encoding="utf-8")
    assert P._program_damgasi(tmp_path) == d                                             # veri dosyası her akşam değişir: program değişmiş sayılmaz
    os.utime(tmp_path / "kurum" / "b.py", ns=(1, 1))
    assert P._program_damgasi(tmp_path) != d


def test_rapor_ile_sayfa_ayni_bolumleri_kullanir():
    b = ustalar.bolumler()
    assert all(b.get(v) for v in ustalar.BOLUM.values() if v) and all(b.get(a) for a in ustalar.USTA)
    m = ustalar.RAPOR.read_text(encoding="utf-8")
    assert "Yatırım tavsiyesi değildir" in m and "ölçmedik" in m and m.count("](http") >= 20


def _uygulama():
    import streamlit as st

    import yatirim_paneli as P
    from sayfalar import ana
    ana.serit = lambda *a: False
    P.uygulama()
    st.session_state["_bitti"] = True


def test_uygulama_acilir_alt_menu_ve_kisa_yollar():
    from sayfalar import ana
    from streamlit.testing.v1 import AppTest
    eski = ana.serit
    at = AppTest.from_function(_uygulama, default_timeout=120).run()
    ana.serit = eski
    assert not at.exception, at.exception
    assert any("Ne yapmak istersin" in m.value for m in at.markdown)
    ad = {getattr(p.proto, "label", "") for p in at.get("page_link")}
    assert {"Analiz", "Bugün", "Şirketler", "Ustalar", "**Buffett neye bakar?**"} <= ad and sum("Araçlarım" in a for a in ad) == 1


def _ana_sayfa():
    import streamlit as st

    from arama import b50
    from sayfalar import ana
    kod = sorted(b50())
    ana._kotasyon = lambda: {f"{k}.IS": dict(fiyat=10.0 + i, degisim=float(i - 25)) for i, k in enumerate(kod)}
    ana.durum_karti(dict(var=True, renk="red", cumle="Piyasa <kırmızı>", anlam="Endeks altında. Hisse kararları aşağıda."), dict(kararlar=[dict(etiket="BEKLE")] * 2 + [dict(etiket="UZAK DUR")] * 3), ("AL", "BEKLE", "UZAK DUR"), "25.12.2026")
    ana.hareketli(lambda q: st.session_state.update(_acilan=q), [st.empty(), st.empty()])


def test_ana_sayfa_durum_karti_ve_hareketli_satirlari():
    """Kart yalnız var olan kararları sayar; hareketli satırının kendisi düğmedir ve o hisseyi açar."""
    from streamlit.testing.v1 import AppTest

    from arama import b50
    from sayfalar import ana
    eski, kod = ana._kotasyon, sorted(b50())
    try:
        at = AppTest.from_function(_ana_sayfa, default_timeout=60).run()
        assert not at.exception, at.exception
        h = " ".join(str(x.proto.body) for x in at.get("html"))
        assert "Piyasa &lt;kırmızı&gt;" in h and "<b>2</b> BEKLE" in h and "<b>3</b> UZAK DUR" in h and "</b> AL" not in h and "Hisse kararları" not in h
        assert [b.key for b in at.button] == [f"an_ac_yuk_{k}" for k in kod[::-1][:5]] + [f"an_ac_dus_{k}" for k in kod[:5]]
        assert ":green[" in at.button[0].label and ":red[" in at.button[5].label
        at.button(key=f"an_ac_dus_{kod[1]}").click().run()
        assert not at.exception and at.session_state["_acilan"] == kod[1]
    finally:
        ana._kotasyon = eski


@pytest.mark.parametrize("ad", ["sirketler", "ustalar", "enflasyon"])
def test_yeni_sayfalar_hatasiz(ad):
    from streamlit.testing.v1 import AppTest
    if ad == "sirketler" and not evren.oku()["cekim"]:
        pytest.skip("temel liste yok")

    def ciz(ad):
        import importlib
        importlib.import_module(f"sayfalar.{ad}").sayfa(lambda k: None)
    at = AppTest.from_function(ciz, args=(ad,), default_timeout=120).run()
    assert not at.exception, at.exception
    assert any("atırım tavsiyesi değildir" in c.value for c in at.caption)
    dug = "si_gor" if ad == "sirketler" else "us_bolum" if ad == "ustalar" else "en_sec"
    for s in {"sirketler": ("Sektörler", "Usta listeleri"), "ustalar": tuple(ustalar.BOLUM), "enflasyon": ("Yıllık getirim gerçek mi?",)}[ad]:
        at.session_state[dug] = s
        at.run()
        assert not at.exception, (s, at.exception)


def _temel(sembol, fiyat, bolum):
    import json as _j
    from pathlib import Path as _P

    import pandas as pd
    import streamlit as st

    from bilanco import ekran as E, tablo as T
    v = _j.loads((_P("tests") / "veri" / "temel_ornek.json").read_text(encoding="utf-8"))
    g = pd.Series([50.0 + i / 10 for i in range(3000)], index=pd.bdate_range(end=pd.Timestamp.now().normalize(), periods=3000))
    E._tablo = lambda s: T.hazirla(T.oku(v[s[:-3]]))
    E._fiyatlar = lambda s: (g, pd.Series(dtype=float))
    E._dolar_kuru = lambda: g
    E._beklenti = lambda s: None
    E._olay_al = lambda a: dict(haber=[], sermaye=[])
    st.session_state["bl_bolum"] = bolum
    st.session_state["_cizdi"] = E.temel_ekrani(sembol, fiyat)


@pytest.mark.parametrize("sembol,fiyat", [("BIMAS.IS", 393.0), ("GARAN.IS", 139.9), ("THYAO.IS", 337.0)])
def test_temel_ekraninin_butun_bolumleri_hatasiz(sembol, fiyat):
    """Bir bölüm ekrandan düşerse ya da hata verirse kalır."""
    from streamlit.testing.v1 import AppTest

    from bilanco import ekran as E
    if not evren.oku()["cekim"]:
        pytest.skip("temel liste yok")
    eski = {k: getattr(E, k) for k in ("_tablo", "_fiyatlar", "_dolar_kuru", "_beklenti", "_olay_al")}
    aranan = {"Karne": "Usta yatırımcılar bu şirkete ne derdi?", "Ustalar": "senin düşünmen gerekenler", "Bilanço": "Bilançoyu birlikte okuyalım", "Fiyatı": "Benzerlerine göre fiyatı", "Sektörü": "Bütün rakipler", "Olaylar": "günün duyuruları", "Enflasyon": "enflasyonu yendi mi?", "Notlar": "Bu rakamlar nereden geliyor?"}
    assert tuple(aranan) == E.BOLUM
    try:
        for b, m in aranan.items():
            at = AppTest.from_function(_temel, args=(sembol, fiyat, b), default_timeout=120).run()
            assert not at.exception, (b, at.exception)
            metin = " ".join(str(getattr(x, "value", "")) for t in ("markdown", "caption", "info") for x in at.get(t)) + " ".join(str(getattr(x.proto, "body", "")) for x in at.get("html"))
            assert at.session_state["_cizdi"] and m in metin and "Şirket karnesi" in metin, b
    finally:
        for k, v in eski.items():
            setattr(E, k, v)


def test_ornek_tablo_kisisel_veri_icermez():
    v = json.loads((KOK / "tests" / "veri" / "temel_ornek.json").read_text(encoding="utf-8"))
    assert set(v) == {"BIMAS", "GARAN", "THYAO"} and all(set(t) == {"kod", "tur", "son", "donem", "cekim", "para", "kaynak"} for t in v.values())


def test_ana_dosya_bellekten_bosaltilir(monkeypatch):
    """29.12.2026: siteye biri bağlıyken gönderilen ana dosya eski kalıyordu; damga değişince derlenmiş hali boşaltılır. İç yapı değişirse site yine çalışır."""
    import streamlit.runtime as R

    import yatirim_paneli as P
    n = []
    monkeypatch.setattr(R, "get_instance", lambda: type("X", (), {"_script_cache": type("C", (), {"clear": lambda s: n.append(1)})()})())
    assert P._ana_dosyayi_tazele() and n == [1]
    monkeypatch.setattr(R, "get_instance", lambda: object())
    assert not P._ana_dosyayi_tazele()
    from streamlit.runtime.runtime import Runtime
    import inspect
    assert "_script_cache" in inspect.getsource(Runtime.__init__)                      # Streamlit güncellenince bu ad kaybolursa haber versin
