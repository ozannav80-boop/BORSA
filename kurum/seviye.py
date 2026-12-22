"""Seviye kartı: teknik.py'nin bulduğu bölgelere bir analistin soracağı soruların cevabını ekler.

Bölge ve puan burada DEĞİŞMEZ (ölçülen hal korunur). Eklenenler: güç adı, uzaklık, dokunuş ve tepki, rol değişimi, fiyatın bölgede
geçirdiği süre, hacim, haftalık karşılığı, tazelik, geçerlilik ve ölçülmüş olasılık (varsa).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from kurum import teknik as T
from kurum.veri_motoru import adima_yuvarla
from piyasa_yapisi import haftalik_veri

GUC = ("zayıf", "orta", "güçlü")
EN_COK = 5


def guc_sinifi(p: float) -> int:
    return int(np.searchsorted(T.ESIK[T.SURUM][1:], p, side="right"))


def _dokunus(x: pd.DataFrame, alt: float, ust: float, a: float) -> dict:
    """Son bir yılda bölgeye ayrı ayrı gelişler ve sonraki 5 günde en az 1 ATR tepki."""
    h, l, c, v = (x[k].to_numpy(float) for k in ("High", "Low", "Close", "Volume"))
    ic = (l <= ust) & (h >= alt)
    bas = np.flatnonzero(ic & ~np.r_[False, ic[:-1]])
    n = tut = yukari = asagi = 0
    son = None
    for i in bas:
        if i == 0 or i + 5 >= len(c):
            continue
        n += 1
        son = x.index[i]
        ustten = c[i - 1] > ust
        ileri = c[i:i + 6]
        if (ustten and ileri.max() >= ust + a and not (ileri < alt - .25 * a).any()) or (not ustten and ileri.min() <= alt - a and not (ileri > ust + .25 * a).any()):
            tut += 1
            yukari, asagi = yukari + ustten, asagi + (not ustten)
    ort = v.mean()
    return dict(gelis=n, tepki=tut, son=son, rol_degisti=bool(yukari and asagi), kalma=int(((c >= alt) & (c <= ust)).sum()), hacim=float(v[ic].mean() / ort) if ic.any() and ort > 0 else None)


def kart(x: pd.DataFrame, i: int, b: dict, yn: int, haftalik: list[float], prof: dict | None, yuvarla: bool = True) -> dict:
    r = x.iloc[i]
    c, a = float(r["Close"]), float(r["ATR"])
    g = x.iloc[max(0, i - T.PENCERE):i + 1]
    d = _dokunus(g, b["alt"], b["ust"], a)
    yakin = b["alt"] if yn > 0 else b["ust"]
    neden = list(b["neden"])
    hft = any(b["alt"] - .5 * a <= z <= b["ust"] + .5 * a for z in haftalik)
    if hft:
        neden.append("haftalık grafikte de dönüş yeri")
    if prof:
        for ad, z in (("en çok işlem gören fiyat", prof["poc"]), ("yoğun işlem alanının üst sınırı", prof["vah"]), ("yoğun işlem alanının alt sınırı", prof["val"])):
            if b["alt"] - .25 * a <= z <= b["ust"] + .25 * a:
                neden.append(ad)
    s = guc_sinifi(b["puan"])
    al, us = (adima_yuvarla(b["alt"], -1), adima_yuvarla(b["ust"], 1)) if yuvarla else (b["alt"], b["ust"])
    if yuvarla and yn > 0 and al <= c:                                          # yuvarlama bölgeyi fiyatın öbür yanına taşımasın
        al = adima_yuvarla(b["alt"], 1)
    if yuvarla and yn < 0 and us > c:
        us = adima_yuvarla(b["ust"], -1)
    al, us = min(al, us), max(al, us)
    return dict(alt=al, ust=us, merkez=(al + us) / 2, yon=yn, uzaklik=yakin / c - 1, atr_uzaklik=abs(yakin - c) / a, puan=b["puan"], sinif=s, guc=GUC[s], neden=list(dict.fromkeys(neden)), haftalik=hft, **d,
                gecerli="taze" if d["son"] is not None and (x.index[i] - d["son"]).days <= 90 else "eski" if d["son"] is not None else "henüz sınanmadı")


def harita(x: pd.DataFrame, i: int | None = None, prof: dict | None = None, yuvarla: bool = True) -> dict:
    """Bütün destek ve dirençler, yakından uzağa; her yanda en çok 5."""
    i = len(x) - 1 if i is None else i
    dr, ds, _ = T.seviyeler(x, i, T.ESIK[T.SURUM][0])
    w = haftalik_veri(x.iloc[:i + 1][["Open", "High", "Low", "Close", "Volume"]]).tail(104)
    hz = []
    for v, y in ((w["High"], 1), (w["Low"], -1)):
        s = v * y
        hz += v[(s == s.rolling(5, center=True).max())].tolist()
    return dict(direnc=[kart(x, i, b, 1, hz, prof, yuvarla) for b in dr[:EN_COK]], destek=[kart(x, i, b, -1, hz, prof, yuvarla) for b in ds[:EN_COK]])
