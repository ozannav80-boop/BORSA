"""Codex-1 grafiği ve TradingView formülleri: gösterge eşitliği, ayrık bantlar, hedef sırası, karar aynılığı."""
import json

import numpy as np
import pytest

import analiz_motoru as M
import gostergeler as G
import grafik_analizi as ga
import tepki_motoru as T
import trader_grafik as tv
import vade_ekran as V


@pytest.fixture(scope="module")
def arsiv():
    e, ev = M.onbellek_yukle("XU100.IS"), M.evren_yukle()
    if e is None or not ev:
        pytest.skip("Yerel arşiv yok")
    out = {}
    for s in M.bist50():
        d = M.onbellek_yukle(s)
        a = M.analiz_et(s, d, e, ev, benzer=False) if d is not None else None
        if a is not None:
            out[s] = (d, e, a, ga.hazirla(a, d, e))
    assert len(out) >= 45
    return out


def _tohumlu(v, n, al):
    """TradingView ema/rma: ilk değer n günlük basit ortalama."""
    r = v[:n].mean()
    for z in v[n:]:
        r = al * z + (1 - al) * r
    return r


def test_gostergeler_tradingview_formulu(arsiv):
    for s, (d, _, _, _) in arsiv.items():
        c = d["Close"].to_numpy(float)
        if len(c) < 400:
            continue
        g, w = G.gostergeler(d).iloc[-1], c[-20:]
        f = np.diff(c)
        rs = _tohumlu(np.maximum(f, 0), 14, 1 / 14) / _tohumlu(np.maximum(-f, 0), 14, 1 / 14)
        tv_ = {"SMA20": w.mean(), "SMA50": c[-50:].mean(), "SMA200": c[-200:].mean(), "BBu": w.mean() + 2 * w.std(),
               "BBl": w.mean() - 2 * w.std(), "MACD": _tohumlu(c, 12, 2 / 13) - _tohumlu(c, 26, 2 / 27)}
        for k, v in tv_.items():
            assert abs(g[k] - v) < 5e-4 * c[-1], (s, k, g[k], v)
        assert abs(g["RSI"] - (100 - 100 / (1 + rs))) < 0.05, s


def test_bollinger_eski_dev_fiyattan_etkilenmez():
    import pandas as pd
    c = pd.Series(np.r_[np.linspace(9e9, 1e9, 60), 20 + np.sin(np.arange(300))])
    _, u, _ = G.bollinger(c)
    w = c.to_numpy()[-20:]
    assert u.iloc[-1] == pytest.approx(w.mean() + 2 * w.std(), abs=1e-9)
    assert np.isnan(u.iloc[18]) and not np.isnan(u.iloc[19])


def test_bantlar_ayrik_ve_hedefler_sirali(arsiv):
    for s, (d, _, a, _) in arsiv.items():
        for n in (None, -20, -60):
            x = M.kurusla(M.naif(d)).iloc[:n]
            kv = a.kisa_vade if n is None else T.kisa_vade(x, olcum={})
            b = kv["bolgeler"]
            hepsi = sorted(b["alt"] + b["ust"] + ([b["icinde"]] if b["icinde"] else []), key=lambda z: z["alt"])
            assert all(p["ust"] < q["alt"] for p, q in zip(hepsi, hepsi[1:])), (s, n)
            assert all(z["ust"] < b["fiyat"] for z in b["alt"]) and all(z["alt"] > b["fiyat"] for z in b["ust"])
            for p in kv["planlar"]:
                assert p["zarar_kes"] < p["giris"] < p["hedef1"] <= p["hedef2"], (s, n, p["kod"])


def test_sade_grafik_en_yakin_direnci_atlamaz(arsiv):
    for s, (_, _, a, _) in arsiv.items():
        ust = a.kisa_vade["bolgeler"]["ust"]
        if ust:
            assert any(abs(p - ust[0]["alt"]) < 0.36 * a.atr + ust[0]["ust"] - ust[0]["alt"] for p, e, _ in V.grafik_sade(a) if e), s


def test_grafik_motorla_ayni(arsiv):
    for s, (d, e, a, v) in arsiv.items():
        json.dumps(v, allow_nan=False)
        assert v["karar"] == a.karar["giris"] == v["ozet"]["karar"], s
        assert v["fiyat"] == ga.fiyat(a.fiyat) and v["mum"][-1]["time"] == ga.gun(a.tarih)
        iptal = [z["p"] for z in v["ciz"] if z["kod"] == "iptal"]
        assert iptal == [ga.fiyat(a.karar["iptal_kisa"])], s
        w = M.kurusla(M.naif(d))["Close"].tail(20).to_numpy()
        assert v["hatlar"]["BB üst"][-1]["value"] == ga.fiyat(w.mean() + 2 * w.std()), s
        for p in v["senaryolar"].values():
            assert p["stop"] < p["giris"] < p["ilk"] <= p["h1"] < p["h2"], s
            assert p["lot"] * (p["giris"] - p["stop"]) <= p["risk"] and p["lot"] * p["giris"] <= p["sermaye"], s


def test_grafik_gelecegi_gormez(arsiv):
    d, e, _, _ = arsiv["BIMAS.IS"]
    t = d.index[-16]
    a = M.analiz_et("BIMAS.IS", d, e, tarih=t, benzer=False)
    assert ga.hazirla(a, d, e) == ga.hazirla(a, d.loc[:t], e.loc[:t])


def test_sayfa_cevrimdisi_ve_lisansli(arsiv):
    s = tv.html(arsiv["TUPRS.IS"][3])
    assert 'src="http' not in s and "/*DATA*/" not in s and "/*LIB*/" not in s
    assert ".map(fmt)" not in s                            # sıra numarası ondalık sayısı sanılıyordu: 366,50 yerine 367
    assert "Yatırım tavsiyesi değildir" in s and "TradingView Lightweight Charts" in s
    assert (tv.KOK / "tv_LICENSE").exists() and (tv.KOK / "tv_NOTICE").exists()


def test_ozet_yakin_bolgeyi_atlamaz(arsiv):
    """Grafiğin üstündeki özet ile analist özeti çelişmesin: iki listede de fiyata en yakın bölge aynı yerde olmalı."""
    for s, (_, _, a, v) in arsiv.items():
        for yon, ad in (("alt", "destekler"), ("ust", "direncler")):
            kv = a.kisa_vade["bolgeler"][yon]
            for b in kv[:2]:
                yazilan = v["ozet"][ad]
                if len(yazilan) < 4:
                    assert any(z["alt"] <= b["ust"] and z["ust"] >= b["alt"] for z in yazilan), (s, yon, b["alt"])


def test_analist_gorunumu(arsiv):
    import analist_grafik as A
    h = arsiv["TUPRS.IS"][0]
    x, g = A.hesapla(h)
    w = x["Close"].to_numpy()
    assert g["SMA 100"].iloc[-1] == pytest.approx(w[-100:].mean())
    k = g["Kaufman 21"]
    assert k.iloc[:21].isna().all() and w[-60:].min() < k.iloc[-1] < w[-60:].max()
    t = x.index[-10]                                      # geleceği görmez
    for ad, s in A.hesapla(h, t)[1].items():
        assert s.iloc[-1] == pytest.approx(g[ad].loc[t], rel=1e-9), ad
    s = A.html("TUPRS", h)
    assert "/*DATA*/" not in s and "/*LIB*/" not in s and "Yatırım tavsiyesi değildir" in s


def test_ortalama_yorumu(arsiv):
    import re
    import analist_grafik as A
    for s, (d, _, a, _) in arsiv.items():
        m = A.yorum(d, a.tarih, a.atr)
        assert m, s
        x, g = A.hesapla(d, a.tarih)
        c = x["Close"].iloc[-1]
        alt, ust = m.split(" · ")
        assert all(float(v.replace(",", ".")) <= c + 0.01 for v in re.findall(r"\((\d+,\d\d)\)", alt)), (s, m)
        assert all(float(v.replace(",", ".")) >= c - 0.01 for v in re.findall(r"\((\d+,\d\d)\)", ust)), (s, m)
        k = a.karar.copy()
        assert "Ortalamalar:" in V.analist_html(a, m) and "Ortalamalar:" not in V.analist_html(a)
        assert a.karar == k                                   # yorum kararı değiştirmez
    d, a = arsiv["TUPRS.IS"][0], arsiv["TUPRS.IS"][2]
    assert A.yorum(d.iloc[:-1], a.tarih, a.atr) is None       # veri günü tutmuyorsa yazmaz


def test_analist_yorumu_50_hisse(arsiv):
    import copy
    import re
    import analist_yorum as Y
    planli = 0
    for s, (d, _, a, _) in arsiv.items():
        once = copy.deepcopy(a.karar)
        y = Y.olustur(a, d)
        if not y:
            continue
        assert a.karar == once and a.karar["giris"] in y["net"], s
        h = Y.html(a, d)
        assert "{" not in " ".join(y["cumle"]) and "  " not in " ".join(y["cumle"]), s
        assert "Yatırım tavsiyesi değildir" in h and "nan" not in re.sub("<[^>]+>", " ", h).lower().split(), s
        assert not re.search(r"\b(AL|SAT)\b", re.sub("<[^>]+>", " ", h)), s
        p = y["plan"]
        bz = a.kisa_vade["bolgeler"]
        if not any(b["guclu"] for b in bz["alt"] + ([bz["icinde"]] if bz.get("icinde") else [])):
            assert p is None and "Altta güçlü bir destek yok" in h, s      # güçlü destek yoksa plan uydurulmaz
        assert "testi geçmedi" in y["kanit"] and "ölçüldü" in y["kanit"], s
        sen = dict(y["senaryo"])
        t = next((z for z in a.kisa_vade["planlar"] if z["kod"] == "tetik"), None)
        assert ("Yukarı kırarsa" in sen) == bool(t) and ("Geri çekilirse" in sen) == ("Aşağı kırarsa" in sen) == bool(p), s
        assert "CHoCH" not in h and "Haftalık yapı" in y["resim"] and y["dis"] in __import__("html").unescape(h), s
        if p:
            tv = M.en_fazla_giris(p["stop"], p["hedef"])
            assert tv is None or tv <= p["stop"] or M.net_ro(tv, p["stop"], p["hedef"]) >= M.RO_MIN - 0.02, (s, tv, p)
            planli += 1
            assert p["stop"] < p["alt"] <= p["giris"] <= M.yuvarla(a.fiyat), (s, p)
            assert p["giris"] < p["ilk"] <= p["hedef"], (s, p)
            assert p["oran"] == M.net_ro(p["giris"], p["stop"], p["hedef"]) and p["oran_ilk"] <= p["oran"], s
        if len(d) > 400:                                  # geleceği görmez
            t = a.tarih
            assert Y.olustur(a, d.loc[:t]) == y, s
    assert planli
    d, a = arsiv["TUPRS.IS"][0], arsiv["TUPRS.IS"][2]
    assert Y.html(a, d.iloc[:-1]) is None
