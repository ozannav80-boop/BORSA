"""24.12.2026: Olasılık ve TRADER sekmeleri kaldırıldı; TRADER'daki kişisel kayıt formları Araçlar → Analist karnesi'nde durur."""
from pathlib import Path

import pandas as pd
import pytest

KOK = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def thyao():
    import analiz_motoru as M
    d = M.onbellek_yukle("THYAO.IS", canli=False)
    if d is None:
        pytest.skip("önbellek yok")
    d = d.copy()
    ix = pd.DatetimeIndex(d.index)
    d.index = (ix.tz_localize(None) if ix.tz is not None else ix).normalize()
    return d


def test_panel_iki_sekmeyi_cagirmaz():
    s = (KOK / "yatirim_paneli.py").read_text(encoding="utf-8-sig")
    assert "olasilik_ekrani(" not in s and "trader_ekrani" not in s and "_tre.kayit_ekrani" in s


def test_analist_cagrisi_o_gunku_teknikle_kiyaslanir(thyao):
    from kurum import motor
    from kurum.kiyas import analist_cagrisi
    n = len(thyao) - 40
    gun, kes = thyao.index[n - 1], thyao.iloc[:n]
    a = motor.analiz(kes, sembol="THYAO.IS", simdi=gun.to_pydatetime().replace(hour=20))
    tut = 0
    for yan in ("destek", "direnc"):
        for b in a["seviyeler"][yan]:
            assert analist_cagrisi(thyao, gun, (b["alt"] + b["ust"]) / 2, "THYAO.IS")["eslesme"] in ("tepki", "tetik", "destek", "direnc")
            tut += 1
    assert tut >= 2
    for g in (a["fiyat"], a["fiyat"] * .5, a["fiyat"] * 3):                        # gelecek mumlar sonucu değiştirmez
        assert analist_cagrisi(thyao, gun, g, "THYAO.IS") == analist_cagrisi(kes, gun, g, "THYAO.IS")
    assert analist_cagrisi(thyao, gun, a["fiyat"] * 3, "THYAO.IS")["eslesme"] == "farkli"
    assert analist_cagrisi(thyao.iloc[:50], gun, 100, "THYAO.IS")["eslesme"] == "veri yok"


def _ekran(veri, cagri, sanal):
    import pandas as pd

    import trader_ekran as T
    T._veri = lambda g: veri
    tablo = {T.CAGRI: cagri, T.SANAL: sanal}
    T._oku = lambda tur, alan: pd.DataFrame(tablo.get(tur) or [], columns=alan)
    T.kayit_ekrani()


@pytest.mark.parametrize("veri_var,sanal_var", [(True, False), (False, False), (True, True)])
def test_kayit_ekrani_acilir(thyao, veri_var, sanal_var, monkeypatch):
    from streamlit.testing.v1 import AppTest

    import trader_ekran as T
    monkeypatch.setattr(T, "_veri", T._veri)
    monkeypatch.setattr(T, "_oku", T._oku)
    monkeypatch.setattr(T, "_tek_fiyat", lambda s, g: None)
    gun = thyao.index[-60]
    f = float(thyao["Close"].iloc[-60])
    cagri = [[f"{gun:%Y-%m-%d}", "THYAO", "deneme", f, f * .95, f * 1.05, None]]
    sanal = [["2026-01-01 10:00", "THYAO.IS", "K1", f"{gun:%Y-%m-%d}", f * .95, f * 1.05, None, .01, 10, 100000.]] if sanal_var else []
    veri = {"THYAO.IS": thyao, "XU100.IS": thyao} if veri_var else {}
    at = AppTest.from_function(_ekran, args=(veri, cagri, sanal), default_timeout=120).run()
    assert not at.exception, at.exception
    sec = at.get("button_group")[0]
    ad = [o.content for o in sec.proto.options]
    assert ad == ["Analist çağrıları", "Gerçek işlemlerim"] + (["Sanal işlemler"] if sanal_var else [])
    m = " ".join(str(x.value) for t in ("markdown", "caption") for x in at.get(t))
    assert "Yatırım tavsiyesi değildir" in m and "ŞİMDİ AL" not in m and "Bugün tetiklenenler" not in m
    for b in ad[1:]:
        at.session_state["kayit_bolum"] = b
        at.run()
        assert not at.exception, (b, at.exception)
