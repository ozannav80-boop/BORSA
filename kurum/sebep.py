"""Alım sebepleri: 200 günlük ortalamaya BAKMADAN, sekiz farklı aileden "neden alınabilir" sorusu (29.12.2026, kullanıcı isteği: "sadece yükselirken mi alacağız, sebepleri çeşitlendir").

Ekran ve ölçüm (olcum/sebep_testi.py, PLAN.md 64) aynı kodu okur. Karar, plan ya da fiyat ÜRETMEZ; her gün yalnız o güne kadarki mumlarla hesaplanır. Yatırım tavsiyesi değildir.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from kurum import teknik as T
from rejim import hizala

FIRSAT = 4                 # en az bu kadar sebep bir aradaysa "fırsat gözlemi" (PLAN.md 64; sonuçtan sonra oynatılmaz)
TAZE = 3                   # olay bu kadar gün (bugün dahil) sebep sayılır
ALICI_ATR, ALICI_YER = 1.0, 2 / 3        # güçlü alıcı günü: en az 1 günlük olağan oynama kadar yükseliş, kapanış günün üst üçte birinde
PIYASA_GUN = .02           # borsa genelinde güçlü gün
GORELI = .05               # 20 günde endeksten bu kadar iyi
RSI_DIP, RSI_DONUS = 35, 40
YAPI_ATR = .15
ONCE = 5                   # kısa yön en az bu kadar gündür yukarı değilken döndüyse "yeni döndü"
OLAY = ("destek", "kirilim", "alici", "donus")      # fiyatın kendi olayı; bunlardan biri yoksa ötekiler tek başına fırsat sayılmaz
KOD = ("destek", "kirilim", "alici", "donus", "momentum", "yapi", "goreli", "piyasa")
AD = {"destek": "destekten döndü", "kirilim": "direnci hacimle kırdı", "alici": "güçlü alıcı günü geldi", "donus": "kısa vadede yön yukarı döndü", "momentum": "satış baskısı yoruldu",
      "yapi": "dipler yükseliyor", "goreli": "endeksten güçlü", "piyasa": "borsanın geneli güçlü"}


def bugun(x: pd.DataFrame, endeks: pd.DataFrame | None) -> dict:
    """Son günün sebepleri ve kartta yazılacak ham sayıları. x: teknik.hazirla çıktısı."""
    q = tablo(x, None if endeks is None else endeks["Close"]).iloc[-1].to_dict()
    c, hk, son = x["Close"], x["HK"], len(x) - 1
    e = None if endeks is None or not len(endeks) else hizala(endeks["Close"], x.index)
    gun = {k: int(q[f"gun_{k}"]) for k in ("destek", "kirilim", "alici", "donus", "piyasa") if q[k]}
    dip = _cukurlar(x)[-1]
    return dict(var=[k for k in KOD if q[k]], n=int(q["n"]), firsat=bool(q["n"] >= FIRSAT and q["firsat_yeri"]), olay=any(q[k] for k in OLAY), gun={k: x.index[i] for k, i in gun.items()}, bugun=[k for k, i in gun.items() if i == son],
                yer={k: float(q[f"yer_{k}"]) for k in ("destek", "kirilim") if q[k]}, kat={k: float(hk.iloc[gun[k]]) for k in ("kirilim", "alici") if k in gun}, artis=float(c.iloc[gun["alici"]] / c.iloc[gun["alici"] - 1] - 1) if "alici" in gun else None,
                rsi=(float(x["RSI"].tail(10).min()), float(x["RSI"].iloc[-1])), dipler=dip, fark=None if e is None or len(c) < 22 else float(c.iloc[-1] / c.iloc[-21] - e.iloc[-1] / e.iloc[-21]),
                piyasa=float(e.iloc[gun["piyasa"]] / e.iloc[gun["piyasa"] - 1] - 1) if "piyasa" in gun else None)


ALAN = {"n", "firsat", "var"}


def ozet(a: dict) -> dict | None:
    """Liste dosyasına yazılan kısa hali."""
    q = a.get("sebep")
    return q and dict(n=q["n"], firsat=q["firsat"], var=q["var"])


def satirlar(d: dict | None) -> list[dict]:
    """Fırsat gözlemi olan hisseler, sebebi çok olandan aza; eşitlikte UZAK DUR sona. İzleme listesidir (RAPOR_55: geçmedi)."""
    l = [dict(kod=z["sembol"].removesuffix(".IS"), fiyat=z["fiyat"], etiket=z["etiket"], n=z["sebep"]["n"], var=[AD[k] for k in z["sebep"]["var"]]) for z in (d or {}).get("kararlar") or [] if z.get("sebep") and z["sebep"]["firsat"]]
    return sorted(l, key=lambda q: (-q["n"], q["etiket"] == "UZAK DUR", q["kod"]))


def var_mi(d: dict | None) -> bool:
    """Kayıt bu alanı içeriyor mu? Eski kayıtta yoktur; "hiç yok" denmesin."""
    return any(z.get("sebep") for z in (d or {}).get("kararlar") or [])


def _taze(v: np.ndarray) -> np.ndarray:
    """Olay son TAZE günde oldu mu? Dönüş: olayın günü (yoksa -1)."""
    out, son = np.full(len(v), -1), -10 ** 6
    for i, q in enumerate(v):
        son = i if q else son
        out[i] = son if i - son < TAZE else -1
    return out


def _cukurlar(x: pd.DataFrame) -> list[tuple[float, float]]:
    """Her gün için bilinen son iki dönüş dibi (önceki, son); dip ancak PIVOT gün sonra bilinir."""
    l, k, out, son = x["Low"].to_numpy(), x["CUKUR"].to_numpy(), [], [np.nan, np.nan]
    for i in range(len(x)):
        j = i - T.PIVOT
        if j >= 0 and k[j]:
            son = [son[1], float(l[j])]
        out.append(tuple(son))
    return out


def tablo(x: pd.DataFrame, endeks: pd.Series | None, bas: int | None = None) -> pd.DataFrame:
    """x: teknik.hazirla çıktısı, endeks: XU100 kapanışı. bas. günden sona kadar her gün için sekiz sebep (doğru/yanlış), 'gun_*' olayın günü, 'yer_*' olayın fiyatı, 'n' sebep sayısı, 'firsat_yeri' (en az bir fiyat olayı var ve fiyat kovalanmıyor)."""
    N = len(x)
    bas = max(N - 1 if bas is None else bas, T.PIVOT + TAZE + 21)
    ilk = bas - TAZE + 1
    o, h, l, c, a, hk = (x[k].to_numpy(float) for k in ("Open", "High", "Low", "Close", "ATR", "HK"))
    hk = np.nan_to_num(hk)
    des, kir, yd, yk = np.zeros(N, bool), np.zeros(N, bool), np.full(N, np.nan), np.full(N, np.nan)
    for i in range(ilk, N):                                                      # seviyeler DÜNÜN haritasından: günün mumu kendi seviyesini oluşturamaz
        dr, ds, _ = T.seviyeler(x, i - 1)
        if ds and l[i] <= ds[0]["ust"] < c[i] and c[i] > o[i]:
            des[i], yd[i] = True, ds[0]["ust"]
        if dr and c[i - 1] <= dr[0]["ust"] < c[i] and hk[i] >= T.HACIM_KAT:
            kir[i], yk[i] = True, dr[0]["ust"]
    dc = np.r_[np.nan, np.diff(c)]
    with np.errstate(invalid="ignore", divide="ignore"):
        alici = (dc >= ALICI_ATR * np.r_[np.nan, a[:-1]]) & (hk >= T.HACIM_KAT) & ((c - l) >= ALICI_YER * (h - l))
        kisa = np.all([c > x[k].to_numpy(float) for k in ("S20", "K21", "S50")], axis=0)
    donus = np.array([kisa[i] and i >= ONCE and not kisa[i - ONCE:i].any() for i in range(N)])
    rsi, mh = x["RSI"], x["MACDH"]
    yorgun = ((rsi.rolling(10).min() <= RSI_DIP) & (rsi >= RSI_DONUS) & (mh > mh.shift(3))).to_numpy()
    ck = _cukurlar(x)
    yapi = np.array([np.isfinite(p) and q - p > YAPI_ATR * a[i] and c[i] > q for i, (p, q) in enumerate(ck)])
    goreli, pg = np.zeros(N, bool), np.full(N, -1)
    if endeks is not None and len(endeks):
        e = hizala(endeks, x.index).to_numpy(float)
        r20 = lambda v: v / np.r_[np.full(20, np.nan), v[:-20]] - 1
        with np.errstate(invalid="ignore"):
            goreli = r20(c) - r20(e) >= GORELI
            pg = _taze(np.r_[False, e[1:] / e[:-1] - 1 >= PIYASA_GUN])
        pg = np.array([j if j > 0 and e[i] > e[j - 1] else -1 for i, j in enumerate(pg)])           # yükseliş geri verildiyse sayılmaz
    gd, gk, ga, gy = _taze(des), _taze(kir), _taze(alici), _taze(donus)
    r = []
    for i in range(bas, N):
        z = dict(destek=gd[i] >= 0 and c[i] > yd[gd[i]], kirilim=gk[i] >= 0 and c[i] > yk[gk[i]], alici=ga[i] >= 0 and c[i] > c[ga[i] - 1], donus=gy[i] >= 0 and kisa[i],
                 momentum=yorgun[i], yapi=yapi[i], goreli=goreli[i], piyasa=pg[i] >= 0)
        z = {k: bool(v) for k, v in z.items()}
        uz = (c[i] - x["S20"].iat[i]) / a[i] if a[i] > 0 else np.nan
        r.append({**z, "n": sum(z.values()), "firsat_yeri": any(z[k] for k in OLAY) and bool(uz <= T.UZAMA_ATR), "yer_destek": yd[gd[i]] if z["destek"] else np.nan, "yer_kirilim": yk[gk[i]] if z["kirilim"] else np.nan,
                  "yer_dip": ck[i][1], "gun_destek": gd[i], "gun_kirilim": gk[i], "gun_alici": ga[i], "gun_donus": gy[i], "gun_piyasa": pg[i]})
    return pd.DataFrame(r, index=x.index[bas:])
