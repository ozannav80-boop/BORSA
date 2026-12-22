"""KURUM okumaları kriptoda tutuyor mu (T16)? PLAN.md 58, ön kayıtlı -> RAPOR_47.

python -m olcum.kurum_kripto_testi --indir    veriyi toplar
python -m olcum.kurum_kripto_testi            ölçer
"""
from __future__ import annotations

import json
import sys
import zlib
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

import olcum.kurum_testi as KT
from kurum import gucler, pazar
from kurum import karar as KR
from kurum import teknik as T
from olcum.evren import OLCUM_BAS, donem
from olcum.plan_deneme_testi import dunku, tetik

EVREN = "BTC ETH XRP BCH ADA LTC XEM XLM IOTA DASH NEO XMR TRX EOS ETC QTUM BTG LSK ICX XVG BNB STEEM ZEC SC OMG WAVES DOGE DCR ZRX BAT SOL LINK AVAX".split()
DOSYA = KT.TEMEL / "kripto.pkl"
CIKTI = KT.SONUC.with_name("kurum_kripto.json")
SOZ = {"ana": "ana yön", "kisa": "kısa yön", "momentum": "momentum"}
GUN, EN_AZ_COIN = 20, 8


def indir():
    import yfinance as yf
    out = {}
    for s in EVREN:
        d = yf.Ticker(f"{s}-USD").history(start="2016-06-01", auto_adjust=False)
        if d is None or not len(d):
            print(s, "veri yok")
            continue
        d.index = pd.DatetimeIndex(d.index).tz_localize(None).normalize()
        d = d[~d.index.duplicated(keep="last")].sort_index()[["Open", "High", "Low", "Close", "Volume"]].dropna().iloc[:-1]      # son mum açık olabilir
        if len(d) < 500:
            print(s, "kısa", len(d))
            continue
        out[s] = d
    pd.to_pickle(out, DOSYA)
    print(len(out), {s: (f"{d.index[0]:%Y-%m}", f"{d.index[-1]:%Y-%m-%d}", len(d)) for s, d in out.items()})


def temiz_gun(d: pd.DataFrame) -> np.ndarray:
    """Okumanın ve sonucun güvenilir olduğu günler: kaynak fiyatı yuvarlamıyor, gün atlanmamış, bozuk mum yok."""
    c = d["Close"]
    farkli = c.rolling(60).apply(lambda v: len(np.unique(v)), raw=True).fillna(0)
    bosluk = pd.Series(d.index).diff().dt.days.fillna(1).to_numpy() > 1
    bozuk = ((d["High"] / d["Low"] > 5) | (c / c.shift(1) > 3) | (c / c.shift(1) < 1 / 3) | (d["Low"] <= 0) | (d["High"] < d[["Open", "Close"]].max(axis=1) * .999) | (d["Low"] > d[["Open", "Close"]].min(axis=1) * 1.001)).to_numpy()
    kotu = pd.Series(bosluk | bozuk).rolling(60, min_periods=1).max().to_numpy() > 0
    return (farkli.to_numpy() >= 30) & ~kotu


def _is(arg):
    s, d = arg
    T.SURUM = 2
    pazar.ayarla("kripto")
    x, tz = T.hazirla(d), temiz_gun(d)
    kotu = ~tz
    o, h, l, c, a, s20, rsi = (x[k].to_numpy() for k in ("Open", "High", "Low", "Close", "ATR", "S20", "RSI"))
    dn = np.array([donem(t) for t in x.index])
    ol = np.array([i for i in range(260, len(x) - GUN - 1) if x.index[i] >= OLCUM_BAS and tz[i]])
    gunler, al = [], []
    for i in ol:
        ana, kisa = T.yon(x, i)
        if (x.index[i] - pd.Timestamp("2018-01-01")).days % 5 == 0 and not kotu[i + 1:i + GUN + 1].any():
            gunler.append(dict(sembol=s, tarih=x.index[i], donem=dn[i], net=pazar.net_getiri(o[i + 1], c[i + GUN]), ana=ana, kisa=kisa, momentum=gucler.momentum(x.iloc[max(0, i - 400):i + 1], ana)["oy"]))
        if ana < 1 or (c[i] - s20[i]) / a[i] > KR.UZAMA_ATR or rsi[i] >= KR.RSI_SICAK or kotu[i + 1:i + GUN + 1].any():
            continue
        p = tetik(x, i, dunku(x, i - 1)["mevcut"])
        r = p and _sim(o, h, l, c, i + 1, p["stop"], p["h1"], p["h2"])
        if not r:
            continue
        u, kr = [(z - o[i + 1]) / a[i] for z in (p["stop"], p["h1"], p["h2"])], []
        aday = ol[(dn[ol] == dn[i]) & (abs(ol - i) > GUN)]
        for q in np.random.default_rng(zlib.crc32(f"{s}{i}".encode())).choice(aday, min(KT.KONTROL_N, len(aday)), replace=False) if len(aday) else []:
            if not kotu[q + 1:q + GUN + 1].any():
                z = _sim(o, h, l, c, q + 1, *(o[q + 1] + w * a[q] for w in u))
                if z:
                    kr.append(z[1])
        al.append(dict(sembol=s, tarih=x.index[i], donem=dn[i], net=r[0], R=r[1], kontrol=np.mean(kr) if kr else np.nan))
    return gunler, al


def _sim(o, h, l, c, i, zk, h1, h2):
    """kurum_testi.sim'in kripto masrafıyla hali."""
    g = o[i]
    if not 0 < zk < g < h1:
        return None
    r = [pazar.net_getiri(g, f) for f, _ in (KT._bacak(o, h, l, c, i, zk, z) for z in (h1, h2))]
    return float(np.mean(r)), float(np.mean(r) / ((g - zk) / g))


def main():
    V = pd.read_pickle(DOSYA)
    with ProcessPoolExecutor(12) as ex:
        R = list(ex.map(_is, V.items()))
    g, al = pd.DataFrame([e for q in R for e in q[0]]), pd.DataFrame([e for q in R for e in q[1]])
    n = g.groupby("tarih")["net"].transform("size")
    g = g[n >= EN_AZ_COIN].copy()
    g["fazla"] = g["net"] - g.groupby("tarih")["net"].transform("mean")
    out: dict = dict(coin=sorted(g["sembol"].unique()), uzak={}, soz={}, al={})
    for d in KT.DN:
        t = g[g["donem"] == d]
        u = t[t["ana"] < 0]
        out["uzak"][d] = dict(**KT.ozet(u["fazla"], u["tarih"]), hepsi=float(t["fazla"].mean()), ham=float(u["net"].mean()), ham_hepsi=float(t["net"].mean()), ortanca=float(u["fazla"].median()))
        q = al[(al["donem"] == d) & al["kontrol"].notna()]
        out["al"][d] = dict(**KT.ozet(q["R"], q["tarih"]), kontrol=float(q["kontrol"].mean()), isabet=float((q["net"] > 0).mean())) if len(q) else dict(n=0)
    out["uzak_gecti"] = bool(all(v["n"] >= 100 and v["ort"] < min(0, v["hepsi"]) for v in out["uzak"].values()))
    out["al_gecti"] = bool(all(v["n"] >= 30 and v["ort"] > 0 and v["ort"] - v["kontrol"] >= .10 for v in out["al"].values()))
    for k, ad in SOZ.items():
        q = {}
        for d in KT.DN:
            t = g[g["donem"] == d]
            a, s = t[t[k] >= .25]["fazla"], t[t[k] <= -.25]["fazla"]
            q[d] = dict(n_al=len(a), n_sat=len(s), al=float(a.mean()), sat=float(s.mean()), fark=float(a.mean() - s.mean()))
        out["soz"][k] = dict(ad=ad, donem=q, gecti=bool(all(v["fark"] >= .005 for v in q.values())))
    CIKTI.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print(len(out["coin"]), "coin", " ".join(out["coin"])); f = lambda v: {a: round(b, 4) if isinstance(b, float) else b for a, b in v.items()}
    for d in KT.DN:
        print("UZAK", d, f(out["uzak"][d])); print("AL  ", d, f(out["al"][d]))
    print("uzak", out["uzak_gecti"], "al", out["al_gecti"])
    for v in out["soz"].values():
        print(v["ad"], v["gecti"], {d: round(100 * v["donem"][d]["fark"], 2) for d in KT.DN})


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    indir() if "--indir" in sys.argv else main()
