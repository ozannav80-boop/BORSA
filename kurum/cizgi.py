"""Grafikte çizilen trend çizgileri. Seviye haritası teknik._trend'in çizgisini kullanır (ölçülen hal korunur); burada yalnız hangi çizginin GÖSTERİLECEĞİ ve ne kadar sağlam olduğu belirlenir.

30.12.2026 denetimi (603 hisse, 825 çizgi): yarısı yalnız iki noktadan geçiyordu, yedide biri fiyattan 5 günlük oynamadan uzaktı (AGHOL 12,9 ATR), sekizde birini iğneler belirgin deliyordu.
Çizgi tek başına alım satım nedeni değildir: sınavda aynı uzaklıktaki rastgele çizgiden iyi çıkmadı (RAPOR_41).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from kurum.teknik import PIVOT

UZAK = 5.0                # ATR: bundan uzaktaki çizgi bugünün grafiğine bir şey söylemez
IGNE = .6                 # ATR: iğneler çizgiyi bundan çok deldiyse çizgi taslaktır
KAPANIS, DEGME = .25, .35 # ATR: teknik._trend ile aynı paylar


def _olc(v: np.ndarray, c: np.ndarray, p: np.ndarray, i: int, a: float, yn: int, k1: int, p1: float, k2: int, p2: float) -> dict | None:
    e = (p2 - p1) / (k2 - k1)
    hat = p1 + e * (np.arange(k1, i + 1) - k1)
    if (((c[k1:i + 1] - hat) * yn) > KAPANIS * a).any():
        return None
    dok = [int(k) for k in p if k >= k1 and abs(v[k] - (p1 + e * (k - k1))) <= DEGME * a]
    igne = float(max(((v[k1:i + 1] - hat) * yn).max(), 0) / a)
    return dict(son=float(hat[-1]), i1=int(k1), p1=float(p1), i2=int(k2), p2=float(p2), dokunus=len(dok), igne=igne, uzak=float(yn * (hat[-1] - c[i]) / a), taslak=len(dok) < 3 or igne > IGNE)


def oku(x: pd.DataFrame, cizgi: dict) -> dict:
    """{tur: {son, i1, p1, i2, p2, dokunus, igne, uzak, taslak}}. cizgi: teknik.oku çıktısındaki motor çizgileri. Motorun çizgisi fiyata yakınsa o, değilse yakındaki en çok dokunulan çizgi; yakında yoksa hiç çizilmez."""
    i, c, out = len(x) - 1, x["Close"].to_numpy(float), {}
    a, bas = float(x["ATR"].iloc[i]), max(0, i - 160)
    if not np.isfinite(a) or a <= 0:
        return out
    for tur, kol, yn in (("TEPE", "High", 1), ("CUKUR", "Low", -1)):
        v = x[kol].to_numpy(float)
        p = np.flatnonzero(x[tur].to_numpy()[bas:i - PIVOT + 1]) + bas
        if tur in cizgi:
            q = _olc(v, c, p, i, a, yn, *cizgi[tur][1:])
            if q and abs(q["uzak"]) <= UZAK:
                out[tur] = q
                continue
        l = [q for n, k1 in enumerate(p) for k2 in p[n + 1:] if k2 - k1 >= 15 and (v[k2] - v[k1]) * yn < 0
             and (q := _olc(v, c, p, i, a, yn, k1, v[k1], k2, v[k2])) and abs(q["uzak"]) <= UZAK and q["igne"] <= IGNE]
        if l:
            out[tur] = max(l, key=lambda q: (q["dokunus"], -abs(q["uzak"]), q["i2"]))
    return out
