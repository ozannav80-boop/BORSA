"""Piyasa yapısı: tepe/dip dizisi, yapı kırılımı (BOS), yön değişimi (CHoCH / MSS), başarısız kırılım, geri test.

Kırılım hesabı tek yerdedir (piyasa_yapisi.py, testli). Burada yalnız anlam eklenir:
ana yapı = haftalık, iç yapı = günlük; MSS = güçlü mumla gelen yön değişimi.
Bu etiketler tariftir: tek başına kazandırdığı bu projede kanıtlanamadı (RAPOR_33). Yatırım tavsiyesi değildir.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import piyasa_yapisi as PY

GERI_TEST_GUN = 15
AD = {"BOS": "yapı kırılımı (BOS): günlük yapının yönünde yeni adım", "CHoCH": "yön değişimi (CHoCH): günlük yapıya ters ilk kırılım",
      "MSS": "sert yön değişimi (MSS): günlük yapıya ters ve güçlü mumla kırılım", "KIRILIM": "kırılım"}
KISA = {"BOS": "BOS", "CHoCH": "CHoCH", "MSS": "MSS", "KIRILIM": "Kırılım"}


def dizi(x: pd.DataFrame, du: dict, adet: int = 8, atr: float = 0.0) -> list[dict]:
    """Onaylı tepe ve dipler, sınıflarıyla: HH/LH (yüksek/alçak tepe), HL/LL (yüksek/alçak dip). Fark 0,15 ATR'den küçükse EŞİT."""
    out = []
    for ps, y, u, a in ((du["tepeler"], 1, "HH", "LH"), (du["dipler"], -1, "HL", "LL")):
        for (i0, p0), (i1, p1) in zip(ps, ps[1:]):
            out.append(dict(i=i1, tarih=x.index[i1], fiyat=p1, yon=y, sinif="EŞİT" if abs(p1 - p0) <= .15 * atr else u if p1 > p0 else a))
    return sorted(out, key=lambda z: z["i"])[-adet:]


def cumle(dz: list[dict]) -> str:
    """Son tepe ve son dip etiketinden sade okuma; 'aynı yerde' olan tepe 'yükseliyor' diye yazılmaz."""
    t, d = (next((q["sinif"] for q in reversed(dz) if q["yon"] == y), None) for y in (1, -1))
    return {("HH", "HL"): "Günlük tepe ve dipler yükseliyor.", ("LH", "LL"): "Günlük tepe ve dipler alçalıyor.", ("HH", "LL"): "Günlük tepeler yükselirken dipler alçalıyor: aralık genişliyor, yön net değil.",
            ("LH", "HL"): "Günlük tepeler alçalırken dipler yükseliyor: fiyat sıkışıyor.", ("EŞİT", "HL"): "Günlük dipler yükseliyor ama tepeler hep aynı yerde takılıyor.",
            ("EŞİT", "LL"): "Günlük dipler alçalıyor, tepeler aynı yerde.", ("HH", "EŞİT"): "Günlük tepeler yükseliyor, dipler aynı yerde tutunuyor.",
            ("LH", "EŞİT"): "Günlük tepeler alçalıyor, dipler ise aynı yerde tutunuyor.", ("EŞİT", "EŞİT"): "Günlük tepe ve dipler aynı yerlerde: yatay aralık."}.get((t, d), "")


def olusan(x: pd.DataFrame, du: dict, n: int = PY.GUN_N) -> dict | None:
    """Henüz onaylanmamış (son n günde oluşan) tepe ya da dip adayı."""
    son = x.iloc[-n:]
    gec = x.iloc[-2 * n - 1:]
    if son["High"].max() >= gec["High"].max():
        return dict(yon=1, fiyat=float(son["High"].max()), tarih=son["High"].idxmax())
    if son["Low"].min() <= gec["Low"].min():
        return dict(yon=-1, fiyat=float(son["Low"].min()), tarih=son["Low"].idxmin())
    return None


def _zengin(x: pd.DataFrame, ol: list[dict], atr: np.ndarray, vade: str) -> list[dict]:
    o, h, l, c = (x[k].to_numpy(float) for k in ("Open", "High", "Low", "Close"))
    out = []
    for e in ol:
        i, p, y = e["i"], e["seviye"], e["yon"]
        govde = abs(c[i] - o[i]) / atr[i] if np.isfinite(atr[i]) and atr[i] > 0 else 0
        tur = "MSS" if e["tur"] == "CHoCH" and govde >= 1.0 else e["tur"]
        sonra = c[i + 1:]
        basarisiz = bool(e["geri_dondu"])
        gt = None                                    # geri test: seviyeye yeniden değip kırılım yönünde kapanan ilk gün
        for j in range(i + 1, min(i + 1 + GERI_TEST_GUN, len(c))):
            if y * (c[j] - p) < 0:
                break
            if (l[j] <= p + 0.25 * atr[i]) if y > 0 else (h[j] >= p - 0.25 * atr[i]):
                gt = x.index[j]
                break
        out.append(dict(tarih=e["tarih"], pivot_tarih=e["pivot_tarih"], seviye=p, yon=y, tur=tur, vade=vade, hacim=e["hacim_orani"], govde_atr=float(govde),
                        basarisiz=basarisiz, gecerli=e["gecerli"], geri_test=gt, gun_once=len(c) - 1 - i, kesin=len(sonra) >= PY.GERI_DONUS_GUN))
    return out


def oku(x: pd.DataFrame) -> dict:
    """Günlük (iç) ve haftalık (ana) yapı birlikte. x: kapanmış günlük mumlar."""
    x = x.tail(750)
    out = {}
    for vade in ("gunluk", "haftalik"):
        ol, du, w = PY.olaylar(x, vade)
        atr = PY._atr(*(w[k].to_numpy(float) for k in ("High", "Low", "Close"))) if len(w) else np.array([])
        ev = _zengin(w, ol, atr, vade)
        d = PY.vade_durumu(x, vade)
        out[vade] = dict(yapi=du["yapi"], yon={"yukselis": 1, "dusus": -1}.get(d["yon"], 0), olaylar=ev, son=ev[-1] if ev else None,
                         dizi=dizi(w, du, atr=float(atr[-1]) if len(atr) and np.isfinite(atr[-1]) else 0.0) if len(w) > 9 else [], bozan=d["bozan_fiyat"], tetik_yukari=d["tetik_yukari"], tetik_asagi=d["tetik_asagi"],
                         olusan=olusan(w, du) if vade == "gunluk" and len(w) > 9 else None)
    return out
