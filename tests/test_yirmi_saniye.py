"""20 saniyelik anlatım ve kontrol listesi: kısa mı, sayfanın kalanıyla aynı sayıları mı söylüyor, geleceği görmüyor mu."""
import re

import numpy as np
import pandas as pd
import pytest

import analiz_motoru as M
import kontrol_listesi as K
import seviye_haritasi as H
import yirmi_saniye as Y

XU = M.onbellek_yukle("XU100.IS")
pytestmark = pytest.mark.skipif(XU is None, reason="önbellek yok")


@pytest.fixture(scope="module")
def hepsi():
    ev, out = M.evren_yukle(), []
    for s in M.bist50():
        x = M.onbellek_yukle(s)
        a = M.analiz_et(s, x, XU, ev, benzer=False) if x is not None else None
        t = Y.topla(a, x, XU, ev) if a else None
        if t:
            out.append((s, a, x, ev, t))
    assert len(out) >= 40
    return out


def test_kisa_ve_karar_ile_celismez(hepsi):
    for s, a, _, _, t in hepsi:
        m = " ".join(Y.konusma(a, t))
        assert len(m.split()) <= Y.EN_COK_KELIME, (s, m)
        sen = " ".join(q["sonra"] for q in Y.senaryolar(a, t))
        if a.karar["giris"] == "UZAK DUR":
            assert Y.baslik(a, t)[0] == "UZAK DUR" and "ALIM PLANI" not in sen and "giriş için" not in m and "girilirse" not in m and "girilirse" not in sen and "GÖZLEM" not in sen, (s, m, sen)


def test_planlar_haritadan_ve_tutarli(hepsi):
    for s, a, _, _, t in hepsi:
        sv = {v for y in ("destek", "direnc") for b in t["h"][y] for v in (b["alt"], b["ust"])}
        for q in Y.senaryolar(a, t):
            if q["yon"] == "asagi":
                continue
            p = t["pl"]["tetik" if q["yon"] == "yukari" else "tepki"]
            assert q["giris"] in sv and (p["acik"] or {q["h1"], q["h2"]} <= sv), s           # uydurma fiyat yok
            assert q["stop"] < q["giris"] < q["h1"] <= q["h2"], s
            assert q["giris"] - q["stop"] >= 0.99 * a.atr, s
            assert q["kayip"] <= 1000 + 1e-6, s                                  # 100.000 TL'nin en çok %1'i


def test_seviyeler_ana_ara_guc_teknik(hepsi):
    """Kullanıcı isteği (21.12.2026): her seviyede ANA/ARA, güç ve teknikler yazar; bölgeler birbirine binmez."""
    for s, a, x, ev, t in hepsi:
        for y, ters in (("destek", -1), ("direnc", 1)):
            bs = t["h"][y]
            for b in bs:
                assert b["tur"] in ("ANA", "ARA") and b["guc"] in [z[1] for z in H.SINIF] and b["teknik"], (s, b)
                assert (b["alt"] <= a.fiyat * 1.002) if y == "destek" else (b["ust"] >= a.fiyat * 0.998), (s, b)
            for p, q in zip(bs, bs[1:]):
                assert ters * (q["alt"] - p["alt"]) > 0, (s, p, q)
        h = Y.html(a, x, XU, ev)
        assert "Hangi teknikler burada?" in h and h.count("<tr class=d") >= 1, s


def test_html_her_hissede_acilir(hepsi):
    for s, a, x, ev, _ in hepsi:
        h = Y.html(a, x, XU, ev)
        assert "Yatırım tavsiyesi değildir" in h and "Almadan önce bak" in h, s
        govde = h[h.index("<header>"):h.index("<script>")]
        assert not re.search(r"\bnan\b|None|\binf\b", govde), s


def test_gelecegi_gormez():
    x, xu = M.naif(M.onbellek_yukle("TUPRS.IS")), M.naif(XU)["Close"]
    t = x.index[-60]
    tam, kesik = K.seriler(x, xu).loc[t], K.seriler(x.loc[:t], xu.loc[:t]).iloc[-1]
    assert [str(v) for v in tam] == [str(v) for v in kesik] or np.allclose(tam.astype(float), kesik.astype(float))
    ev = M.evren_yukle()
    assert K.guc_yuzdesi(ev, None, "TUPRS.IS", x.loc[:t]) == K.guc_yuzdesi({s: M.naif(d).loc[:t] for s, d in ev.items()}, None, "TUPRS.IS", x.loc[:t])


def test_isik_ve_uyari_kurallari():
    s = pd.Series({"borsa": True, "haftalik": True, "gunluk": True, "uzak": 1.0, "hacim_kat": 1.3, "arti": True})
    assert sum(z[1] is True for z in K.isiklar(s, 0.9, 1.6)) == 7
    assert [z[1] for z in K.isiklar(s, None, None)].count(None) == 2              # veri yoksa yeşil sayılmaz
    assert K.oran_yaz(1.46) == "1,4" and K.oran_yaz(1.5) == "1,5"                 # eşiği geçmemiş oran geçmiş görünmez
    x = M.naif(M.onbellek_yukle("TUPRS.IS"))
    son = x.index[-1]
    assert K.uyarilar(x, bilanco=son + pd.Timedelta(days=4))[0][1] is False
    assert K.uyarilar(x)[0][1] is None


def test_ekrana_bagli():
    kaynak = (M.KOK / "yatirim_paneli.py").read_text(encoding="utf-8-sig")
    govde = kaynak[kaynak.index("def analiz_ilk_bakis"):kaynak.index("def ozet_ekrani")]
    assert govde.index("yirmi_saniye_karti") < govde.index("trader_grafigi")


def test_cekilme_yeri_gercekci(hepsi):
    """Kullanıcı itirazı (21.12.2026): 351'deki hisseye '324'e çekilsin' denmez. Alım yeri en çok 1,25 ATR aşağıda olur."""
    for s, a, _, _, t in hepsi:
        p = t["pl"].get("tepki")
        if p:
            assert (a.fiyat - p["giris"]) / a.atr <= H.YAKIN_ATR + 0.01, s


def test_olcumu_gecmeyen_plan_al_demez(hepsi):
    """CLAUDE.md: testi geçmeyen kural AL üretemez, yalnız gözlem olarak gösterilir."""
    gorulen = 0
    for s, a, x, ev, t in hepsi:
        h = Y.html(a, x, XU, ev)
        metin = " ".join([Y.baslik(a, t)[0], *Y.konusma(a, t), *(q["sonra"] for q in Y.senaryolar(a, t))])
        assert not re.search(r"ALIM PLANI|alım yeri|yarım alım|planı uygula", metin), (s, metin)
        if any(not (p.get("olcum") or {}).get("gecti") for p in t["pl"].values()):
            gorulen += 1
            assert "yalnız gözlemdir" in h, s
    assert gorulen


def test_eldeki_cikis_ile_yeni_stop_farki_aciklanir(hepsi):
    gorulen = 0
    for s, a, _, _, t in hepsi:
        p, ip = t["pl"].get("tepki"), a.karar.get("iptal_kisa")
        if p and ip and p["derece"] != "degmez" and a.karar["giris"] != "UZAK DUR" and p["zarar_kes"] < ip:
            gorulen += 1
            assert Y._k(p["zarar_kes"]) in Y.elinde_varsa(a, t) and "ayrıdır" in Y.elinde_varsa(a, t), s
    assert gorulen


def test_binlik_ayirici_bozulmaz(hepsi):
    """1.234,50 fiyatı hacim yazısındaki virgül düzeltmesiyle '1,234,50' olmamalı."""
    a, t = next((a, t) for _, a, _, _, t in hepsi if "tetik" in t["pl"])
    t = dict(t, pl={"tetik": dict(t["pl"]["tetik"], giris=1234.5)}, hacim_esik=12_300_000.0)
    eger = Y.senaryolar(a, t)[0]["eger"]
    assert "1.234,50" in eger and "12,3 milyon" in eger, eger
