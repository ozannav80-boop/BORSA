"""Hacim profili, çapalı VWAP, olası likidite yerleri ve akıllı para kavramları (FVG, emir bloğu, kırıcı blok, denge).

Kaynak yalnız OHLCV'dir. Gerçek emir defteri, stop emirlerinin yeri ya da kurumun işlemi BİLİNMEZ; hepsi "olası" bölgedir.
Bu projede FVG zayıf, süpürme ve emir bloğu kanıtsız çıktı: karara girmez, yalnız grafikte ve ayrıntıda gösterilir.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

PROFIL_GUN, KUTU, DEGER_ALANI = 120, 60, 0.70


def profil(x: pd.DataFrame, gun: int = PROFIL_GUN, saatlik: pd.DataFrame | None = None) -> dict | None:
    """Yaklaşık hacim profili: her mumun hacmi alt-üst aralığına eşit dağıtılır. 60 dakikalık mum varsa o kullanılır."""
    g = x.tail(gun)
    kaynak, yontem = g, "günlük mumlardan yaklaşık"
    if saatlik is not None and len(saatlik):
        s = saatlik[saatlik.index.normalize() >= g.index[0]]
        if len(np.unique(s.index.normalize())) >= 0.9 * len(g):
            kaynak, yontem = s, "60 dakikalık mumlardan yaklaşık"
    h, l, v = (kaynak[k].to_numpy(float) for k in ("High", "Low", "Volume"))
    if not len(v) or v.sum() <= 0 or h.max() <= l.min():
        return None
    k = np.linspace(l.min(), h.max(), KUTU + 1)
    ust, alt = np.minimum(h[:, None], k[None, 1:]), np.maximum(l[:, None], k[None, :-1])
    ort = np.clip(ust - alt, 0, None)
    boy = (h - l)[:, None]
    pay = np.where(boy > 0, ort / np.where(boy > 0, boy, 1), ((k[None, :-1] <= l[:, None]) & (l[:, None] < k[None, 1:])).astype(float))
    p = (pay * v[:, None]).sum(axis=0)
    m = (k[:-1] + k[1:]) / 2
    i = int(p.argmax())
    a = b = i
    while p[a:b + 1].sum() < DEGER_ALANI * p.sum():
        sol, sag = p[a - 1] if a > 0 else -1, p[b + 1] if b < len(p) - 1 else -1
        a, b = (a - 1, b) if sol >= sag else (a, b + 1)
    d = np.convolve(p, [.25, .5, .25], mode="same")
    tepe = [j for j in range(1, KUTU - 1) if d[j] > d[j - 1] and d[j] >= d[j + 1] and d[j] > 1.25 * d.mean()]
    cukur = [j for j in range(1, KUTU - 1) if d[j] < d[j - 1] and d[j] <= d[j + 1] and d[j] < 0.6 * d.mean()]
    return dict(poc=float(m[i]), vah=float(k[b + 1]), val=float(k[a]), hvn=[float(m[j]) for j in tepe], lvn=[float(m[j]) for j in cukur], fiyat=m.tolist(), hacim=(p / p.max()).tolist(),
                gun=len(g), yontem=yontem)


def capali_vwap(x: pd.DataFrame, bas: pd.Timestamp) -> dict | None:
    """Verilen günden bugüne hacim ağırlıklı ortalama fiyat ve sapması."""
    g = x[x.index >= bas]
    v = g["Volume"].to_numpy(float)
    if not len(g) or v.sum() <= 0:
        return None
    tp = ((g["High"] + g["Low"] + g["Close"]) / 3).to_numpy(float)
    cv = np.cumsum(v)
    w = np.cumsum(tp * v) / np.where(cv > 0, cv, np.nan)
    s = float(np.sqrt(np.average((tp - w[-1]) ** 2, weights=v)))
    yay = np.sqrt(np.clip(np.cumsum(tp ** 2 * v) / np.where(cv > 0, cv, np.nan) - w ** 2, 0, None))              # her günün, o güne kadarki sapması
    return dict(bas=g.index[0], deger=float(w[-1]), sapma=s, uzak=float((g["Close"].iloc[-1] - w[-1]) / s) if s > 0 else 0.0, seri=pd.Series(w, index=g.index),
                ust=pd.Series(w + yay, index=g.index), alt=pd.Series(w - yay, index=g.index))


def likidite(x: pd.DataFrame, atr: float, n: int = 5, gun: int = 120) -> dict:
    """Eşit tepe/dip kümeleri (kırılmamış) ve son 10 günde olası süpürme (iğne aştı, kapanış geri döndü)."""
    g = x.tail(gun)
    h, l, c = g["High"].to_numpy(), g["Low"].to_numpy(), g["Close"].to_numpy()
    out = dict(ust=[], alt=[], supurme=None)
    for v, y, ad in ((h, 1, "ust"), (l, -1, "alt")):
        s = pd.Series(v * y)
        p = np.flatnonzero((s == s.rolling(2 * n + 1, center=True).max()).to_numpy())
        kul = set()
        for a in p:
            if a in kul:
                continue
            kume = [b for b in p if b >= a and abs(v[b] - v[a]) <= 0.25 * atr]
            if len(kume) >= 2 and kume[-1] - kume[0] >= 5:
                kul |= set(kume)
                uc = max(v[b] * y for b in kume) * y
                if not (y * (c[kume[-1] + 1:] - uc) > 0).any():
                    out[ad].append(dict(fiyat=float(uc), adet=len(kume), ilk=g.index[kume[0]], son=g.index[kume[-1]]))
        for j in range(len(g) - 1, max(len(g) - 11, 0), -1):
            on = [b for b in p if b + n < j]
            kir = [b for b in on if y * (v[j] - v[b]) > 0 and y * (c[j] - v[b]) < 0 and not (y * (v[b + 1:j] - v[b]) > 0).any()]
            if kir:
                e = dict(tarih=g.index[j], fiyat=float(v[kir[-1]]), yon=-y)
                if out["supurme"] is None or e["tarih"] > out["supurme"]["tarih"]:
                    out["supurme"] = e
                break
    return out


def akilli_para(x: pd.DataFrame, atr_s: pd.Series, olaylar: list[dict], gun: int = 120) -> dict:
    """FVG: 1. ve 3. mum arasında en az 0,3 ATR boşluk; dolmamış kalanı. Emir bloğu: yapıyı kıran güçlü hareketten (>= 1,5 ATR)
    önceki son ters mum; kapanışla geçilirse kırıcı blok olur (rol değişir). Denge: son ana salınımın ortası."""
    g = x.tail(gun)
    o, h, l, c = (g[k].to_numpy(float) for k in ("Open", "High", "Low", "Close"))
    a = atr_s.reindex(g.index).to_numpy(float)
    N = len(g)
    fvg = []
    for i in range(2, N):
        for y, alt, ust in ((1, h[i - 2], l[i]), (-1, h[i], l[i - 2])):
            if ust - alt < 0.3 * a[i]:
                continue
            if y > 0:
                kal = min(ust, l[i + 1:].min()) if i + 1 < N else ust
                b = (alt, kal)
            else:
                kal = max(alt, h[i + 1:].max()) if i + 1 < N else alt
                b = (kal, ust)
            if b[1] - b[0] > 0.1 * a[i]:
                fvg.append(dict(alt=float(b[0]), ust=float(b[1]), yon=y, tarih=g.index[i], dolan=float(1 - (b[1] - b[0]) / (ust - alt))))
    blok = []
    for e in olaylar:
        if e["tarih"] not in g.index:
            continue
        t, y = g.index.get_loc(e["tarih"]), e["yon"]
        for j in range(t, max(t - 8, 0), -1):
            if y * (c[j] - o[j]) < 0:
                if y * (c[t] - c[j]) >= 1.5 * a[t]:
                    al, us = float(l[j]), float(h[j])
                    gec = (c[t + 1:] < al).any() if y > 0 else (c[t + 1:] > us).any()
                    deg = ((l[t + 1:] <= us) if y > 0 else (h[t + 1:] >= al)).any()
                    blok.append(dict(alt=al, ust=us, yon=-y if gec else y, tur="kırıcı blok" if gec else "emir bloğu", sinandi=bool(deg), tarih=g.index[j]))
                break
    tz, dz = float(h[-60:].max()), float(l[-60:].min())
    yer = (c[-1] - dz) / (tz - dz) if tz > dz else .5
    son = c[-1] - o[-1]
    return dict(fvg=sorted(fvg, key=lambda z: abs((z["alt"] + z["ust"]) / 2 - c[-1]))[:4], blok=blok[-3:], denge=(tz + dz) / 2, yer=float(yer),
                yer_ad="pahalı yarısında (premium)" if yer > .55 else "ucuz yarısında (discount)" if yer < .45 else "ortasında (denge)", itki=bool(abs(son) > 1.5 * a[-1]))
