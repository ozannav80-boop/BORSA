"""Zaman dilimleri: aylık ve haftalık ana yönü, günlük senaryoyu, 4 saatlik ve saatlik zamanlamayı söyler."""
from __future__ import annotations

import pandas as pd

import gostergeler as G
from piyasa_yapisi import _diziler, _gecis, haftalik_veri, yedi_gun

AD = {"aylik": "aylık", "haftalik": "haftalık", "gunluk": "günlük", "dort_saat": "4 saatlik", "saatlik": "saatlik"}


def _yon(d: pd.DataFrame, hizli: int, yavas: int, n: int) -> dict | None:
    """Yön: fiyat ve hızlı ortalama yavaşın hangi yanında; son salınım dizisi doğruluyor mu."""
    if len(d) < yavas + 3:
        return None
    c = d["Close"]
    a, b = G.ema(c, hizli), G.ema(c, yavas)
    p = 1 if c.iloc[-1] > b.iloc[-1] and a.iloc[-1] > b.iloc[-1] else -1 if c.iloc[-1] < b.iloc[-1] and a.iloc[-1] < b.iloc[-1] else 0
    yp = _gecis(*_diziler(d), n)[1]["yapi"] if len(d) > 10 else None
    return dict(yon=p, yapi=yp, rsi=float(G.rsi(c).iloc[-1]) if len(d) > 15 else None)


def aylik_veri(x: pd.DataFrame) -> pd.DataFrame:
    """Yalnız tamamlanmış aylar. 7/24 piyasada ay son takvim gününde biter."""
    son = pd.offsets.MonthEnd(0) if yedi_gun(x.index) else pd.offsets.BMonthEnd(0)
    ay = x.index.to_period("M")
    g = x.groupby(ay).agg({"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"})
    return g.iloc[:-1] if len(g) and x.index[-1] < x.index[-1] + son else g


def oku(x: pd.DataFrame, saatlik: pd.DataFrame | None = None) -> dict:
    out = {"aylik": _yon(aylik_veri(x), 6, 12, 2), "haftalik": _yon(haftalik_veri(x), 10, 30, 2), "gunluk": _yon(x, 20, 50, 3), "dort_saat": None, "saatlik": None}
    if saatlik is not None and len(saatlik) >= 60:
        s = saatlik[["Open", "High", "Low", "Close", "Volume"]].dropna()
        gun, sira = s.index.normalize(), s.groupby(s.index.normalize()).cumcount()
        d4 = s.groupby([gun, sira // 4]).agg({"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"})
        out["saatlik"], out["dort_saat"] = _yon(s, 20, 50, 3), _yon(d4, 20, 50, 3)
    ust = [out[k]["yon"] for k in ("aylik", "haftalik") if out[k]]
    alt = [out[k]["yon"] for k in ("dort_saat", "saatlik") if out[k]]
    g = out["gunluk"]["yon"] if out["gunluk"] else 0
    u = 1 if ust and min(ust) >= 0 and max(ust) > 0 else -1 if ust and max(ust) <= 0 and min(ust) < 0 else 0
    a = 1 if alt and min(alt) >= 0 and max(alt) > 0 else -1 if alt and max(alt) <= 0 and min(alt) < 0 else 0
    if u > 0 and g < 0:
        c = "Büyük resim yukarı, günlük aşağı: şimdilik düzeltme gibi okunur; haftalık yapı bozulursa düzeltme olmaktan çıkar."
    elif u < 0 and g > 0:
        c = "Büyük resim aşağı, günlük yukarı: bu yükseliş şimdilik tepki sayılır."
    elif u and u == g:
        c = "Büyük resim ile günlük aynı yönde" + (", saatlik ise ters: zamanlama için dönmesini beklemek daha rahat." if a == -g else ".")
    elif u and g == 0:
        c = f"Büyük resim {'yukarı' if u > 0 else 'aşağı'}, günlük henüz karar vermemiş" + (f"; kısa dilimler {'yukarı' if a > 0 else 'aşağı'} dönmüş." if a else ".")
    else:
        c = "Zaman dilimleri net bir yönde birleşmiyor."
    return dict(dilimler=out, ust=u, orta=g, alt=a, celiski=bool(u * g < 0), cumle=c)
