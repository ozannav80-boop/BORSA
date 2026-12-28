"""SARTNAME 6: OZELLIKLER.json'daki her özellik panelde (AppTest, TUPRS önbellek verisi, ağsız) ekranda bulunmalı.
Eksik olan özellik bu testi düşürür; test gevşetilmez, özellik geri getirilir."""
import json
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[1]
LISTE = json.loads((KOK / "OZELLIKLER.json").read_text(encoding="utf-8"))
OZ, ESKI = LISTE["ozellikler"], LISTE["kaldirilan"]


def _ekran(sembol):
    import streamlit as st

    import analiz_motoru as M
    import yatirim_paneli as P
    d = M.onbellek_yukle(sembol, canli=False)
    e = M.onbellek_yukle("XU100.IS", canli=False)
    P.yukle_varlik = lambda s: (d, None)
    P.benchmark_yukle = lambda s: e
    P.haberleri_yukle = lambda s: []
    P.google_haber = lambda *a, **k: []
    P.saatlik_yukle = lambda s: None
    P.canli_gun = lambda s: None
    P.ham_fiyat = lambda s: M.onbellek_yukle(s, canli=False)
    import kurum.ekran as KE
    KE._saatlik = lambda s: None
    son = d.index[-1].to_pydatetime().replace(tzinfo=None, hour=20)              # önbellek günü "bugün" sayılır
    import kurum.veri_motoru as VM
    VM.simdi_tr = lambda: son
    st.cache_data.clear()
    st.session_state.setdefault("sembol_girdi", sembol.replace(".IS", ""))
    P.main()


def _metin(at):
    parca = []
    for kind in ("markdown", "caption", "info", "warning", "success", "error", "subheader", "header", "title"):
        parca += [str(getattr(x, "value", "")) for x in at.get(kind)]
    parca += [str(getattr(x, "label", "")) for x in at.get("expander")]
    parca += [str(getattr(x, "label", "")) for x in at.get("toggle")]
    return " ".join(parca)


@pytest.fixture(scope="module")
def ekran():
    import analiz_motoru as M
    import kurum.ekran as KE
    import kurum.veri_motoru as VM
    import yatirim_paneli as P
    if M.onbellek_yukle("TUPRS.IS", canli=False) is None:
        pytest.skip("önbellek yok")
    from streamlit.testing.v1 import AppTest
    eski = [(m, k, getattr(m, k)) for m, k in ((P, "yukle_varlik"), (P, "benchmark_yukle"), (P, "haberleri_yukle"), (P, "google_haber"), (P, "saatlik_yukle"), (P, "canli_gun"), (P, "ham_fiyat"), (KE, "_saatlik"), (VM, "simdi_tr"))]
    at = AppTest.from_function(_ekran, args=("TUPRS.IS",), default_timeout=600)
    at.run()
    for m, k, v in eski:
        setattr(m, k, v)
    assert not at.exception, at.exception
    return at, _metin(at) + " ".join(str(x.value) for x in at.get("badge"))


@pytest.mark.parametrize("oz", OZ, ids=[o["ad"] for o in OZ])
def test_ozellik_ekranda(ekran, oz):
    eksik = [a for a in oz["ara"] if not any(q in ekran[1] for q in a.split("|"))]
    assert not eksik, f"{oz['ad']} ekranda yok: {eksik}"


def test_eski_motor_ekranda_yok(ekran):
    """23.12.2026, kullanıcı isteği: önceki motorun hiçbir parçası hisse sayfasında görünmez; tek karar vardır."""
    at, m = ekran
    assert len(ESKI) == 21
    kalan = [o["ad"] for o in ESKI if all(a in m for a in o["ara"])]
    assert not kalan and "Eski Özet" not in m and "Derin analiz" not in m and "eski motor" not in m.lower()
    assert len([x for x in at.number_input if x.label.startswith("Borsaya ayırdığın")]) <= 1


def test_ilk_sayfa_sade_kaldi(ekran):
    """26.12.2026, kullanıcı isteği: özü kalsın, tekrar ve bilanço kalksın. 28.12.2026: takvimdeki "Bilanço günü" (yalnız tarih) kullanıcı isteğiyle geldi, bilançonun kendisi yine yok."""
    m = ekran[1].replace("Bilanço günü", "")
    for k in ("Analist anlatıyor", "Kısa plan", "İşlem planı", "Alım ve satım yerleri", "Dikkat fiyatları", "Sorular ve kısa cevaplar", "Bilanço", "Ayrıntılı analiz"):
        assert k not in m, k


@pytest.mark.parametrize("ad", list(LISTE["fazlasi"]))
def test_daha_fazlasi_bolumleri_acilir(ad):
    """Sadeleşmede düğmelere taşınan bölümler: hiçbiri kaybolmadı."""
    import analiz_motoru as M
    import kurum.ekran as KE
    import kurum.veri_motoru as VM
    import yatirim_paneli as P
    if M.onbellek_yukle("TUPRS.IS", canli=False) is None:
        pytest.skip("önbellek yok")
    from streamlit.testing.v1 import AppTest
    eski = [(m, k, getattr(m, k)) for m, k in ((P, "yukle_varlik"), (P, "benchmark_yukle"), (P, "haberleri_yukle"), (P, "google_haber"), (P, "saatlik_yukle"), (P, "canli_gun"), (P, "ham_fiyat"), (KE, "_saatlik"), (VM, "simdi_tr"))]
    at = AppTest.from_function(_ekran, args=("TUPRS.IS",), default_timeout=600)
    at.session_state["kurum_fazla"] = ad
    at.run()
    for m, k, v in eski:
        setattr(m, k, v)
    assert not at.exception, at.exception
    t = _metin(at)
    assert not [a for a in LISTE["fazlasi"][ad] if not any(q in t for q in a.split("|"))]


def test_plan_grafigin_hemen_altinda():
    e = (KOK / "kurum" / "ekran.py").read_text(encoding="utf-8")
    g = e[e.index("def teknik_ekrani"):]
    assert g.index("st.iframe(grafik.html(") < g.index('key="kurum_kutu"') < g.index("_fazlasi(a, sembol")
    assert "st." not in g[g.index("grafiği: mumlar"):g.index('with st.container(border=True, key="kurum_kutu"')].split("\n", 1)[1]      # arada başka öğe yok
