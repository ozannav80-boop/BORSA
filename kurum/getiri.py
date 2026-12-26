"""Vadeye göre getiri: 1 hafta, 1 ay ... 5 yıl. Tek yer: grafik ve Karşılaştır sayfası aynı hesabı gösterir. Streamlit'siz.

Getiri = şimdiki fiyat ÷ o tarihteki (o gün işlem yoksa ondan önceki son) kapanış − 1. Temettü ve enflasyon hesaba katılmaz; geçmişi anlatır, tahmin değildir.
"""
from __future__ import annotations

import pandas as pd

VADE = (("1 hafta", pd.DateOffset(days=7)), ("1 ay", pd.DateOffset(months=1)), ("3 ay", pd.DateOffset(months=3)), ("6 ay", pd.DateOffset(months=6)), ("Yılbaşı", None),
        ("1 yıl", pd.DateOffset(years=1)), ("3 yıl", pd.DateOffset(years=3)), ("5 yıl", pd.DateOffset(years=5)))
PAY = pd.Timedelta(days=7)                                                         # Karşılaştır: ortak geçmiş vadeden en çok bu kadar geç başlıyorsa "kısa" sayılmaz


def bas_gunu(son: pd.Timestamp, vade: str) -> pd.Timestamp:
    """Vadenin başladığı takvim günü. Yılbaşı: geçen yılın son günü."""
    o = dict(VADE)[vade]
    return pd.Timestamp(son.year - 1, 12, 31) if o is None else son - o


def _duz(k: pd.Series) -> pd.Series:
    k = k.dropna()
    k = k[k > 0]
    return k.tz_localize(None) if len(k) and k.index.tz is not None else k         # Yahoo borsanın kendi saat dilimiyle verir


def uzat(kisa: pd.Series, uzun: pd.Series | None) -> pd.Series:
    """Grafiğin beş yıllık tablosu tam beş yıl önceki günden birkaç gün sonra başlar; öncesi uzun geçmişten eklenir ki "5 yıl" her ekranda aynı çıksın (THYAO 27.12.2026: 1.523 ve 1.497).
    İki tablo ortak ilk günde aynı fiyatı göstermiyorsa (birinde bölünme işlenmemiş) eklenmez."""
    k = _duz(kisa)
    if uzun is None or not len(k):
        return k
    u = _duz(uzun)
    ilk = k.index[0]
    if ilk not in u.index or abs(float(u[u.index == ilk].iloc[-1]) / float(k.iloc[0]) - 1) > .01:
        return k
    return pd.concat([u[u.index < ilk], k])


def vadeler(kapanis: pd.Series) -> list[dict]:
    """[{ad, getiri, tarih, fiyat}]: serinin son değerine göre. Geçmişi yetmeyen vade yazılmaz; eksik dönem tam dönem gibi gösterilmez."""
    k = _duz(kapanis)
    out = []
    for ad, _ in VADE:
        o = k[k.index <= bas_gunu(k.index[-1], ad)] if len(k) else k
        if len(o):
            out.append(dict(ad=ad, getiri=float(k.iloc[-1] / o.iloc[-1]) - 1, tarih=o.index[-1], fiyat=float(o.iloc[-1])))
    return out
