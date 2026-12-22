"""SARTNAME 6: OZELLIKLER.json'daki her özellik panelde (AppTest, TUPRS önbellek verisi, ağsız) ekranda bulunmalı.
Eksik olan özellik bu testi düşürür; test gevşetilmez, özellik geri getirilir."""
import json
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[1]
OZ = json.loads((KOK / "OZELLIKLER.json").read_text(encoding="utf-8"))["ozellikler"]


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
def ekranlar():
    import analiz_motoru as M
    if M.onbellek_yukle("TUPRS.IS", canli=False) is None:
        pytest.skip("önbellek yok")
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_function(_ekran, args=("TUPRS.IS",), default_timeout=600)
    at.run()
    assert not at.exception, at.exception
    kapali = _metin(at)
    assert "Eski Özet" in kapali and "Trader koçu" not in kapali                   # 22.12.2026, kullanıcı onayı: kapalı durur; açılınca aşağıdaki bütün özellikler yerinde olmalı
    at.session_state["eski_ozet"] = True
    at.run()
    assert not at.exception, at.exception
    ozet = _metin(at)
    at.toggle(key="ozet_derin").set_value(True).run()
    assert not at.exception, at.exception
    return {"ozet": ozet, "derin": _metin(at)}


@pytest.mark.parametrize("oz", OZ, ids=[o["ad"] for o in OZ])
def test_ozellik_ekranda(ekranlar, oz):
    metin = ekranlar[oz["ekran"]]
    eksik = [a for a in oz["ara"] if a not in metin]
    assert not eksik, f"{oz['ad']} ekranda yok: {eksik}"
