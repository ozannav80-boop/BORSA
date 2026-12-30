"""PLAN.md 61 (T20): düşen hissede tepki yükselişi. Ağsız."""
import re

import numpy as np
import pandas as pd
import pytest

from kurum import cumle, kutu, olasilik, pazar, teknik as T
from kurum.bicim import f
from olcum import tepki_trade_testi as Q
from test_kurum_tutarlilik import coz, seri


def _seri(n=700):
    r = np.random.default_rng(5)
    c = 100 * np.exp(np.cumsum(r.normal(-.0006, .022, n)))
    o = c * np.exp(r.normal(0, .006, n))
    return pd.DataFrame(dict(Open=o, High=np.maximum(o, c) * 1.008, Low=np.minimum(o, c) * .992, Close=c, Volume=r.uniform(1e6, 4e6, n)), index=pd.bdate_range("2022-01-03", periods=n))


def test_olay_gelecegi_gormez():
    d = _seri()
    tam = Q.olaylar(T.hazirla(d))
    assert tam["R1"].sum() >= 3
    for k in (450, 560):
        kes = Q.olaylar(T.hazirla(d.iloc[:k]))
        for a in tam:
            assert (tam[a][:k] == kes[a]).all(), a


def test_olay_tanimi_elle():
    x = T.hazirla(_seri())
    ol = Q.olaylar(x)
    for i in np.flatnonzero(ol["R1"]):
        assert T.yon(x, i) == (-1, 1) and all(T.yon(x, j)[1] < 1 for j in range(i - 5, i))
    v = x["Volume"].astype(float)
    for i in np.flatnonzero(ol["R2"]):
        assert ol["R1"][i] and v.iloc[i] >= 1.2 * v.iloc[i - 19:i + 1].mean() and x["Close"].iloc[i] > x["Close"].iloc[i - 1]
    assert not (ol["kontrol"] & ol["kisa"]).any()


def _z(net, fazla, kontrol, n=120):
    t = pd.bdate_range("2019-01-01", periods=n)
    s = lambda k, a, b: [dict(k=k, donem=d, t=g, net5=a, fazla5=b, net10=a, fazla10=b, net20=a, fazla20=b, en_iyi=.05, kayip=True) for d in Q.KT.DN for g in t]
    return pd.DataFrame(s("R1", net, fazla) + s("kontrol", 0., kontrol))


def test_gecme_sarti_plandaki_gibi():
    assert Q.ozetle(_z(.01, .01, .0), "R1")["gecti"]
    assert not Q.ozetle(_z(-.01, .01, .0), "R1")["gecti"] and not Q.ozetle(_z(.01, -.001, -.02), "R1")["gecti"] and not Q.ozetle(_z(.01, .004, .0), "R1")["gecti"]
    assert not Q.ozetle(_z(.01, .01, .0, n=60), "R1")["gecti"]                               # geliştirmede en az 100 işlem


# ---------------------------------------------------------------- karttaki satır
@pytest.fixture(scope="module")
def analizler():
    """Düşen serinin sonuna birkaç günlük yükseliş eklenir: tepki var ve yok, ikisi de çıksın."""
    pazar.ayarla("bist")
    out = []
    for n in range(1, 11):
        d = seri("dusen", tohum=n)
        out.append(coz(d, guc=20.))
        for g in (4, 7):
            q = d.copy()
            for k in range(g):
                t = q.index[-1] + pd.tseries.offsets.BDay(1)
                v = float(q["Close"].iloc[-1]) * 1.03
                q.loc[t, ["Open", "High", "Low", "Close", "Volume"]] = [v * .985, v * 1.006, v * .98, v, float(d["Volume"].tail(20).mean())]
            out.append(coz(q, guc=80.))
    return [a for a in out if a["gecerli"]] + [coz(seri(t, tohum=k), guc=80.) for t in ("yukselen", "yatay", "oynak") for k in (1, 2, 3)]


def test_kart_tepkiyi_dogru_soyler_ve_alim_yeri_vermez(analizler):
    var = yok = plan = 0
    for a in analizler:
        m, o, pl = kutu.trade(a), a["okuma"], a["anlam"]["planlar"]
        assert not a.get("cumle_hatasi"), a["cumle_hatasi"]
        if a["anlam"]["trade"]:
            plan += 1
            assert m.startswith("**Trade planı") and "Tepki" not in m
        elif pl:
            assert "Trade planı" not in m                                        # uzaktaki plan bugünün planı değildir
        elif o["ana"] < 0:
            assert ("yükselişi var" in m) == (o["kisa"] > 0) and ("yükselişi yok" in m) == (o["kisa"] <= 0)
            var, yok = var + (o["kisa"] > 0), yok + (o["kisa"] <= 0)
            if o["kisa"] > 0:
                assert ("alım yeri değil" in m or a["anlam"]["sebep"]["hal"] == "firsat") and a["anlam"]["tepki"]["gun"] >= 1 and a["anlam"]["tepki"]["esik"] < a["fiyat"]
        else:
            assert m == ""
        assert not re.search(r"\bAL\b|fırsatı kaçır|kesin kazan|garanti", m)
    assert var >= 3 and yok >= 3 and plan >= 1


def test_yanlis_tepki_sozu_yakalanir(analizler):
    for a in analizler:
        if a["okuma"]["ana"] < 0 and a["okuma"]["kisa"] <= 0 and a["fiyat"] < max(a["okuma"]["ort"][k] for k in ("S20", "S50")):
            assert "tepki var" in [k for k, _ in cumle.hatalar("**Tepki yükselişi var** (3 gündür): ana yön aşağı ama fiyat 20 ve 50 günlük ortalamasının üstünde.", a)]
            assert "tepki işareti" in [k for k, _ in cumle.hatalar(f"İlk işareti {f(a['fiyat'] * .9)} üstünde günlük kapanış olur.", a)]
            return
    raise AssertionError("örnek yok")


def test_olculmeyen_pazarda_tepki_satiri_cikmaz_dosya_yoksa_sayi_uydurulmaz(analizler, monkeypatch):
    from datetime import timedelta

    from kurum import motor
    try:
        d = seri("dusen", tohum=1)
        a = motor.analiz(d, None, None, {}, "AAPL", simdi=d.index[-1].to_pydatetime() + timedelta(days=1, hours=9), bist=False)
        assert a["gecerli"] and a["anlam"]["tepki"] is None and "Tepki" not in kutu.trade(a)
    finally:
        pazar.ayarla("bist")
    monkeypatch.setattr(olasilik, "tepki_sinavi", dict)
    m = [kutu.trade(a) for a in analizler if "yükselişi var" in kutu.trade(a)]
    assert m and not any("Geçmişte" in q for q in m)


def test_sinav_sonucu_dosyadan_okunur():
    r = olasilik.tepki_sinavi()
    assert r and not r["gecti"] and set(r["donem"]) == set(Q.KT.DN) and r["donem"]["gelistirme"]["n"] >= 100


# ---------------------------------------------------------------- elinde varsa
def test_elinde_varsa_her_hissede_yazar(analizler):
    for a in analizler:
        m = kutu.elinde(a)
        assert not a.get("cumle_hatasi") and m[0].startswith("**Zararı sınırla:**") and any(q.startswith("**Kârdaysan:**") for q in m) and m[-1].startswith("**Ekleme:**")
        t = a["anlam"]["trade"]
        assert ("şimdi yapma" in m[-1]) == (a["karar"]["karar"] == "UZAK DUR") and ("plandaki şart" in m[-1]) == bool(t and t[0]["hal"] != "geldi" and a["karar"]["karar"] != "UZAK DUR")


def test_maliyet_hesabi_elle(analizler):
    a = next(a for a in analizler if a["anlam"]["kilit"]["alt"] and a["anlam"]["ilk_direnc"] and a["anlam"]["ilk_direnc"]["alt"] > a["fiyat"])
    v = a["fiyat"]
    h = kutu.elde_hesabi(a, v / 1.25, 100)
    assert "%+25,0" in h[0] and f"+{f(round(v * .2 * 100))} TL" in h[0] and any(q.startswith("**Nerede kesersin:**") for q in h) and any(q.startswith("**Nerede satarsın:**") for q in h)
    assert "%−20,0" in kutu.elde_hesabi(a, v * 1.25, None)[0] and "TL" not in " ".join(kutu.elde_hesabi(a, v * 1.25, None))
    assert kutu.elde_hesabi(a, None, 5) == [] == kutu.elde_hesabi(a, 0, 5)


def test_elinde_ekrani_portfoyden_dolar_ve_kaydetmez(analizler):
    from streamlit.testing.v1 import AppTest

    def e():
        import streamlit as st
        from kurum import ekran
        ekran._elinde(st.session_state["_a"], "THYAO.IS", st.session_state["_e"])

    def patla():
        raise RuntimeError
    a = next(a for a in analizler if a["anlam"]["kilit"]["alt"])
    for elde, dolu in ((lambda: (100., round(a["fiyat"] / 1.25, 2)), True), (lambda: None, False), (None, False), (patla, False)):
        at = AppTest.from_function(e, default_timeout=60)
        at.session_state["_a"], at.session_state["_e"] = a, elde
        at.run()
        assert not at.exception, at.exception
        m = " ".join(q.value for q in at.markdown)
        assert "Elinde varsa" in m and ("**Şu an** (" in m) == dolu
    at.number_input[0].set_value(round(a["fiyat"] * 2, 2)).run()
    assert "%−50,0" in " ".join(q.value for q in at.markdown) and at.session_state["_elde"]["THYAO.IS"][1]


def test_portfoydeki_ortalama_maliyet(monkeypatch):
    import yatirim_paneli as P
    monkeypatch.setattr(P, "a3_portfoy_oku", lambda: pd.DataFrame([dict(sembol="ISCTR.IS", adet=100., maliyet=10.), dict(sembol="isctr", adet=300., maliyet=14.), dict(sembol="THYAO.IS", adet=np.nan, maliyet=5.)]))
    assert P.portfoydeki("ISCTR.IS") == (400., 13.) and P.portfoydeki("THYAO.IS") is None and P.portfoydeki("GARAN.IS") is None
    monkeypatch.setattr(P, "a3_portfoy_oku", lambda: None)
    assert P.portfoydeki("ISCTR.IS") is None


# ---------------------------------------------------------------- nereden al, nerede sat
def test_kisa_trade_araligi_ilk_destek_ve_ilk_direnctir(analizler):
    n = {"alis": 0, "satis": 0, "orta": 0}
    for a in analizler:
        m, q = kutu.al_sat_aralik(a), a["anlam"]["aralik"]
        assert not a.get("cumle_hatasi"), a["cumle_hatasi"]
        if not q:
            assert m == ""
            continue
        d, r = a["seviyeler"]["destek"][0], a["seviyeler"]["direnc"][0]
        assert q["alis"] is d and q["satis"] is r and d["alt"] <= a["fiyat"] + 1e-9
        n[q["yer"]] += 1
        if m:
            assert f(d["alt"]) in m and f(r["ust"]) in m and ("değmez" in m if q["dar"] else "gözlemdir" in m and "zarardı" in m) and not re.search(r"\bAL\b|garanti|kesin kazan", m)
        else:
            assert any(p["kod"] != "yukari" for p in a["anlam"]["planlar"])                  # aynı destek Plan'da yazıyor
    assert sum(n.values()) >= 5 and sum(v > 0 for v in n.values()) >= 2


def test_yanlis_aralik_yakalanir(analizler):
    a = next(a for a in analizler if a["anlam"]["aralik"] and len(a["seviyeler"]["destek"]) > 1)
    d, r = a["seviyeler"]["destek"], a["seviyeler"]["direnc"]
    k = lambda m: [q for q, _ in cumle.hatalar(m, a)]
    assert "trade aralığı" in k(f"alış tarafı **{f(d[1]['alt'])}–{f(d[1]['ust'])}**, satış tarafı **{f(r[0]['alt'])}–{f(r[0]['ust'])}**")
    assert "aralık bozulur" in k(f"{f(a['fiyat'] * 1.05)} altında kapanırsa aralık bozulur")
    yanlis = {"alis": "satış tarafında", "satis": "alış tarafında", "orta": "alış tarafında"}[a["anlam"]["aralik"]["yer"]]
    assert "aralığın yeri" in k(f"Fiyat şu an {yanlis}")


def test_aralik_getirisi_elle():
    """CCOLA 27.12.2026: 74,50'den alıp 77,40'ta satmak; her yönde binde 1,5 komisyon ve bir fiyat adımı kayma."""
    from kurum import anlam
    pazar.ayarla("bist")
    b = lambda x, y_: dict(alt=x, ust=y_)
    a = dict(fiyat=76.35, okuma=dict(atr=2.39), seviyeler=dict(destek=[b(74.5, 75.8), b(72.45, 73.5)], direnc=[b(76.4, 77.4)]))
    q = anlam._aralik(a, a["seviyeler"]["destek"][0], a["seviyeler"]["direnc"][0])
    assert q["yer"] == "orta" and q["sonra"] == 73.5 and q["kar"] == pytest.approx((77.4 - .05) * .9985 / ((74.5 + .05) * 1.0015) - 1, abs=6e-4)
    assert anlam._aralik({**a, "okuma": dict(atr=.1)}, *(a["seviyeler"][k][0] for k in ("destek", "direnc"))) is None      # çok uzaktaki seviye kısa trade sayılmaz


def test_dar_aralik_ve_uzak_plan_acikca_soylenir(analizler):
    """THYAO 27.12.2026: en dipten en tepeye %1,6 "trade aralığı" diye yazılıyordu. ENERY: plan %11 aşağıdayken kart "trade planı var" diyordu."""
    n = 0
    for a in analizler:
        q, m = a["anlam"]["aralik"], kutu.al_sat_aralik(a)
        kz, rs = (q["satis"]["alt"] - q["alis"]["ust"], q["alis"]["ust"] - q["alis"]["alt"]) if q else (0, 0)
        assert not q or q["dar"] == (q["kar"] < .02 or kz < rs - 1e-9 or pazar.net_getiri(q["alis"]["ust"], q["satis"]["alt"]) <= 0)      # 30.12.2026: kazancı riskinden küçük aralık da "değmez" (TSLA: 1,35 için 8,82)
        n += bool(m and q["dar"])
        assert not m or ("aralığı riske değmez" in m) == q["dar"]
        pl = a["anlam"]["planlar"]
        if pl and not any(p["yakin"] or p.get("calisti") or p.get("son_calisti") for p in pl):
            assert "Trade planı" not in kutu.trade(a) and (a["anlam"]["trade"] or "uzakta" in kutu.plansiz(a))
        assert not a.get("cumle_hatasi"), a["cumle_hatasi"]
    assert n >= 1


@pytest.mark.parametrize("kod", ["GC=F", "AAPL", "BTC-USD"])
def test_aralik_oteki_pazarlarda_da_yazar(kod):
    from kurum import motor
    n = 0
    try:
        for t in ("yukselen", "dusen", "yatay", "oynak"):
            for k in range(1, 5):
                a = motor.analiz(seri(t, tohum=k), None, None, {}, kod, bist=False)
                m = kutu.al_sat_aralik(a) if a["gecerli"] else ""
                n += bool(m)
                assert not m or "değmez" in m or ("Geçmişte ortalama sonucu zarardı" in m and "sınanmadı" not in m and "gözlemdir" in m)
                assert not [q for q in a.get("cumle_hatasi", []) if "aral" in q["kural"]]
        a = motor.analiz(seri("yatay", tohum=1), None, None, {}, "XU100.IS", bist=False)
        assert kutu.al_sat_aralik(a) == ""                                       # endeks doğrudan alınmaz
    finally:
        pazar.ayarla("bist")
    assert n >= 4


def test_kartta_tek_plan_ve_grafik_onu_cizer(analizler):
    """AMZN 28.12.2026: kart kırılımı yazıyor, grafik geri çekilmeyi çiziyordu. BRSAN 29.12.2026: kartta iki ayrı alış yeri vardı."""
    from kurum import ekran
    n = iki = 0
    for a in analizler:
        tr, m = a["anlam"]["trade"], kutu.trade(a)
        if not tr:
            continue
        n, iki, p = n + 1, iki + (len(tr) > 1), tr[0]
        assert m.count("stop ") == 1 and all(f(p[k]) in m for k in ("giris_ust", "stop", "h1", "h2")) and not kutu.al_sat_aralik(a) and not a.get("cumle_hatasi"), m
        sn = {q["kod"]: k_ for k_ in ("yakin", "cekilme", "kirilim") if (q := a["senaryo"].get(k_))}
        sec = ekran._cizilecek(a, sn)
        assert p["kod"] == "guclu" or (sec == sn[p["kod"]] if sec else abs(a["birincil"]["tetik"] - p["tetik"]) < 1e-9)
        assert "trade kartı" in [q for q, _ in cumle.hatalar(m.replace(f"stop {f(p['stop'])}", f"stop {f(p['stop'] * .8)}"), a)]
    assert n >= 5 and iki >= 1