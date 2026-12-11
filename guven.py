"""Güven puanı ve "işlem yok" kuralı (PLAN.md 2.5).

Güven iki parçadan oluşur:
  1) Aynı yönü gösteren bağımsız işaret sayısı (6 işaret): rejim, haftalık yön, seviye, hacim, endeks, göreceli güç.
  2) Kurulumun geliştirme dönemindeki ölçülmüş isabeti (olcum/sonuclar/kurulum_istatistik.json).
Olasılığın kalibrasyonu motorda (Aşama 3) yapılır.
"""
import numpy as np
import pandas as pd

from rejim import DUSEN, OYNAK

ISARETLER = {
    "rejim": "Hisse rejimi bu kurulum için uygun",
    "haftalik": "Haftalık trend aynı yönde",
    "seviye": "Güçlü bir seviyenin hemen yanında",
    "hacim": "Hacim ortalamanın üstünde (teyit)",
    "endeks": "Endeks aynı yönü destekliyor",
    "goreceli": "Endekse göre güçlü/zayıf (aynı yönde)",
}


def isaretler(x, yon, uygun_rejimler):
    """Her gün için 6 işaretin 0/1 tablosu (yon: +1 / -1)."""
    c, a = x["Close"], x["ATR"]
    rejim = x["REJIM"].isin(list(uygun_rejimler or []))
    haf = (x["HAF_YON"] * yon) > 0
    if yon > 0:
        seviye = (c - x["S1"]).between(0, a) if "S1" in x else pd.Series(False, index=x.index)
        endeks = x["ENDEKS_REJIM"].notna() & ~x["ENDEKS_REJIM"].isin([DUSEN, OYNAK])
    else:
        seviye = (x["R1"] - c).between(0, a) if "R1" in x else pd.Series(False, index=x.index)
        endeks = x["ENDEKS_REJIM"].isin([DUSEN, OYNAK])
    hacim = x["HACIM_ORAN"] > 1.2
    gor = (x["RS20"] * yon) > 0
    return pd.DataFrame({"rejim": rejim, "haftalik": haf, "seviye": seviye, "hacim": hacim,
                         "endeks": endeks, "goreceli": gor}, index=x.index).fillna(False).astype(int)


def guven_puani(n_isaret, isabet, toplam=len(ISARETLER)):
    """0-100. Yarısı işaret uyumu, yarısı kurulumun geçmiş isabeti (%30 → 0, %70 → tam puan)."""
    uyum = np.clip(np.asarray(n_isaret, float) / toplam, 0, 1)
    gecmis = np.clip((np.asarray(isabet, float) - 0.30) / 0.40, 0, 1)
    gecmis = np.where(np.isnan(gecmis), 0.0, gecmis)
    return np.round(100 * (0.5 * uyum + 0.5 * gecmis))
