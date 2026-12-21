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
