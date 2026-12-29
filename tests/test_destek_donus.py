"""Güçlü destekten dönüş (kurum/destek_donus.py, PLAN.md 65): geleceği görmez, stop ve satış elle hesapla aynı, hüküm ön kayıttaki gibi."""
import numpy as np
import pandas as pd

from kurum import destek_donus as D
from kurum import teknik as T
from olcum import destek_donus_testi as DT
from test_kurum_tutarlilik import seri


def test_gelecegi_gormez():
    T.SURUM, n = 2, 0
    for tur in ("yatay", "oynak", "yukselen"):
        d = seri(tur, tohum=3)
        x, e = T.hazirla(d), pd.Series(1000 * np.exp(np.cumsum(np.random.default_rng(1).normal(0, .01, len(d)))), index=d.index)
        s = D.sisme(x, e)
        for i in range(len(d) - 40, len(d), 7):
            k = T.hazirla(d.iloc[:i + 1])
            p, q = D.plan(x, i), D.plan(k, i)
            assert (p is None) == (q is None) and (p is None or [p[z] for z in ("giris", "stop", "h1", "h2")] == [q[z] for z in ("giris", "stop", "h1", "h2")]) and s[i] == D.sisme(k, e.iloc[:i + 1])[i]
            n += p is not None
            assert p is None or p["stop"] < p["giris"] < p["h1"] <= p["h2"] and p["bolge"]["puan"] >= T.ESIK[2][2] and p["giris"] <= x["Close"].iloc[i]
    assert n >= 4


def test_sisme_elle():
    c = np.r_[np.full(300, 100.), 141.]
    x = pd.DataFrame(dict(Close=c, S200=np.full(301, 100.)), index=pd.bdate_range("2025-01-01", periods=301))
    assert D.sisme(x, None)[-1] and not D.sisme(x, None)[-2]
    x["Close"] = np.r_[np.full(300, 100.), 131.]
    e = pd.Series(1000., index=x.index)
    assert D.sisme(x, e)[-1] and not D.sisme(x, e * np.r_[np.ones(300), 1.05])[-1]                # endeks de yükseldiyse fark 30 puanın altında


def test_ustte_kalan_destek_dirence_donusur():
    b = lambda u, v: dict(alt=u, ust=v, puan=5.)
    p = D.kur(b(90., 92.), [b(110., 111.)], [b(97., 98.), b(90., 92.)], 3.)
    assert p["giris"] == 92. and p["stop"] == 90. - 1.2 and p["h1"] == 97. and p["h2"] == min(110., 92. + 15.)


def test_cikis_stop_once_ve_ayni_gun():
    n = 25
    o, h, l, c = np.full(n, 100.), np.full(n, 101.), np.full(n, 99.), np.full(n, 100.)
    assert DT.cikis(o, h, l, c, 1, 95., 105., False) == (20, 100., "süre") and DT.cikis(o, h, l, c, 10, 95., 105., False) is None
    h2, l2 = h.copy(), l.copy()
    h2[1], l2[4], h2[4] = 106., 94., 106.
    assert DT.cikis(o, h2, l, c, 1, 95., 105., False) == (1, 105., "hedef") and DT.cikis(o, h2, l2, c, 1, 95., 105., True) == (4, 95., "stop")      # aynı gün hedef sayılmaz; ikisi de değdiyse stop
    o2 = o.copy(); o2[4] = 93.
    assert DT.cikis(o2, h, l2, c, 1, 95., 105., False) == (4, 93., "stop")                        # stopun altında açılış: açılıştan çıkılır


def test_hukum_on_kayittaki_sarttir():
    q = lambda **k: {d: {**dict(n=100, ort=.01, alt=.001, kontrol=0., fazla=.01), **k} for d in DT.KT.DN}
    assert DT.hukum(q()) == "GEÇTİ" and DT.hukum(q(alt=-.01)) == "ZAYIF GEÇTİ" and DT.hukum(q(n=20)) == "KARAR VERİLEMEZ" and {DT.hukum(q(**k)) for k in (dict(ort=-.01), dict(fazla=-.01), dict(kontrol=.0095))} == {"GEÇMEDİ"}
    s = lambda v: {k: dict(guclu=q(), guclu_sis=q(ort=v)) for k in DT.KOL}
    assert DT.sisen_calismiyor(s(.004)) and not DT.sisen_calismiyor(s(.006))


# ---------------------------------------------------------------- ekran
def test_en_cok_alis_orani_korur():
    p = dict(giris=100., stop=95., h1=110., h2=116.)
    v = D.en_cok(p)
    assert v > 100. and abs(D.oran(p, v) - D.RO) < 1e-9 and D.oran(p, 100.) > D.RO


def test_kart_satiri_ham_fiyatla_tutar_sismis_hissede_cikmaz():
    from kurum import cumle, kutu
    from test_kurum_tutarlilik import coz
    n = {"yakin": 0, "dondu": 0}
    for tur in ("yukselen", "dusen", "yatay", "oynak"):
        for k in range(1, 40):
            a = coz(seri(tur, tohum=k))
            if not a["gecerli"]:
                continue
            q, m = a["guclu"], kutu.guclu_destek(a)
            assert not a.get("cumle_hatasi"), a["cumle_hatasi"]
            assert q["hal"] is None or not q["sis"] and q["stop"] < q["giris"] <= q["en_cok"] and q["giris"] < q["h1"] <= q["h2"] and q["oran"] >= 1.4
            assert bool(m) == bool(a["anlam"]["guclu"]) and (not m or "Gözlemdir" in m and " AL" not in m)
            if m:
                n[q["hal"]] += 1
                assert "güçlü destek planı" in [z for z, _ in cumle.hatalar(m.replace("desteğinden", "9 desteğinden", 1).replace(m.split("**")[2].split()[0] + " 9", "9.999"), a)]
    assert n["yakin"] >= 2, n


def test_liste_ve_gecmis_sozu():
    import json
    z = lambda k, **g: dict(sembol=k + ".IS", fiyat=10., etiket="BEKLE", guclu=dict(dict(hal="yakin", sis=False, giris=9.9, en_cok=10., stop=9.5, h1=10.5, h2=11., oran=1.9, uzak=-.01), **g))
    d = dict(kararlar=[z("AAA", uzak=-.02), z("BBB"), z("CCC", hal="dondu"), z("DDD", hal=None, sis=True)])
    assert [q["kod"] for q in D.satirlar(d)] == ["CCC", "BBB", "AAA"] and D.sismis(d) == ["DDD"] and D.var_mi(d) and not D.var_mi(dict(kararlar=[dict(etiket="BEKLE")]))
    j = json.loads(DT.CIKTI.read_text(encoding="utf-8"))
    assert all(DT.hukum(j[k]["guclu"]) == j[k]["hukum"] for k in DT.KOL) and j["sisen_calismiyor"] == DT.sisen_calismiyor(j) and "10 alımın 2–5 tanesi" in D.gecmis() and "borsanın gerisinde" in D.gecmis()
    assert (D.RO, D.YAKIN) == (DT.RO, 1.0)


def test_ana_sayfa_kutusu():
    from streamlit.testing.v1 import AppTest

    def e():
        import streamlit as st

        from sayfalar import ana
        g = dict(hal="yakin", sis=False, giris=9.9, en_cok=10., stop=9.5, h1=10.5, h2=11., oran=1.9, uzak=-.01)
        p = dict(kod="yukari", ad="Çalışan alım yeri", tetik=20., ust=20.5, stop=19., h1=22., h2=23., uzak=0., yakin=True, orada=False, geldi=True)
        ana.alim_yerleri(dict(kararlar=[dict(sembol="AAA.IS", fiyat=10., etiket="BEKLE", neden="x", planlar=[], guclu=g), dict(sembol="BBB.IS", fiyat=20., etiket="GÖZLEM", neden="x", planlar=[p], guclu=g)]), lambda k: st.session_state.update(_ac=k), "29.12")
    at = AppTest.from_function(e, default_timeout=60).run()
    assert not at.exception, at.exception
    assert [b.key for b in at.button] == ["an_ac_alim_BBB", "an_ac_alim_AAA"] and "şart geldi" in at.button[0].label and "9,90 desteğine yakın" in at.button[1].label and "En çok alış 20,50 · stop 19 · satış 22 / 23" == at.caption[0].value
    assert "Geçmişte böyle 10 alımın" in at.caption[-1].value
    at.button[1].click().run()
    assert at.session_state["_ac"] == "AAA"
