"""İstatistik araçları (Aşama 1): Deflated Sharpe Ratio, Benjamini–Hochberg, Brier beceri skoru, güvenilirlik tablosu,
R beklentisi, en büyük düşüş, en uzun kayıp serisi, kümelenmiş bootstrap p değeri.

Kaynaklar: Bailey & López de Prado (2014) "The Deflated Sharpe Ratio"; Benjamini & Hochberg (1995).
"""
import math

import numpy as np
import pandas as pd

from olcum.altyapi import tarih_bootstrap

EULER = 0.5772156649015329


def _phi(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def _phi_ters(p):
    from scipy.stats import norm
    return float(norm.ppf(p))


def sharpe(r):
    """İşlem (ya da dönem) başı Sharpe: ortalama / standart sapma (yıllıklandırılmaz)."""
    r = np.asarray(r, float)
    r = r[np.isfinite(r)]
    if len(r) < 3 or r.std(ddof=1) == 0:
        return np.nan
    return float(r.mean() / r.std(ddof=1))


def beklenen_en_iyi_sharpe(deneme_sayisi, sharpe_varyans):
    """N bağımsız denemede, gerçek beceri sıfırken beklenen en yüksek Sharpe (SR0)."""
    N = max(int(deneme_sayisi), 2)
    v = max(float(sharpe_varyans), 1e-12)
    return math.sqrt(v) * ((1 - EULER) * _phi_ters(1 - 1 / N) + EULER * _phi_ters(1 - 1 / (N * math.e)))


def deflated_sharpe(r, deneme_sayisi, sharpe_varyans):
    """DSR: gözlenen Sharpe'ın, N denemenin en iyisinden şans eseri beklenen Sharpe'ı (SR0) aşma olasılığı.
    Çarpıklık ve basıklık (normal = 3) düzeltmesiyle. Dönüş: {dsr, sr, sr0, n}."""
    r = np.asarray(r, float)
    r = r[np.isfinite(r)]
    T = len(r)
    if T < 10 or r.std(ddof=1) == 0:
        return {"dsr": np.nan, "sr": np.nan, "sr0": np.nan, "n": T}
    sr = float(r.mean() / r.std(ddof=1))
    z = (r - r.mean()) / r.std(ddof=0)
    g3, g4 = float((z ** 3).mean()), float((z ** 4).mean())
    sr0 = beklenen_en_iyi_sharpe(deneme_sayisi, sharpe_varyans)
    payda = 1 - g3 * sr + (g4 - 1) / 4 * sr ** 2
    if payda <= 0:
        return {"dsr": np.nan, "sr": sr, "sr0": sr0, "n": T}
    return {"dsr": _phi((sr - sr0) * math.sqrt(T - 1) / math.sqrt(payda)), "sr": sr, "sr0": sr0, "n": T}


def bh_q(p):
    """Benjamini–Hochberg düzeltilmiş p değerleri (q). q ≤ 0,10 → yanlış keşif oranı %10'da anlamlı."""
    p = np.asarray(p, float)
    n = len(p)
    if n == 0:
        return np.array([])
    sira = np.argsort(p)
    q = p[sira] * n / np.arange(1, n + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    out = np.empty(n)
    out[sira] = np.minimum(q, 1.0)
    return out


def bootstrap_p(getiri, tarih, n=2000, tohum=0):
    """Tek yönlü p (ortalama > 0): haftaya göre kümelenmiş bootstrap'ta ortalamanın ≤ 0 çıkma oranı."""
    if len(getiri) < 5:
        return 1.0
    b = tarih_bootstrap(getiri, tarih, n=n, kume="W", tohum=tohum)
    return float(1 - b["pozitif_olasilik"]) if np.isfinite(b["pozitif_olasilik"]) else 1.0


def brier(p, y):
    p, y = np.asarray(p, float), np.asarray(y, float)
    return float(np.mean((p - y) ** 2)) if len(p) else np.nan


def brier_beceri(p, y, taban_oran):
    """Brier beceri skoru: 1 − Brier(model) / Brier(sabit taban oran). > 0 → tabandan iyi."""
    y = np.asarray(y, float)
    b0 = brier(np.full(len(y), float(taban_oran)), y)
    return 1 - brier(p, y) / b0 if b0 > 0 else np.nan


def guvenilirlik_tablosu(p, y, kutu=10):
    """Olasılığa göre eşit sayılı kutular: [(kutu, n, ortalama tahmin, gerçekleşen oran)]."""
    p, y = np.asarray(p, float), np.asarray(y, float)
    if len(p) < kutu:
        return []
    sinir = np.quantile(p, np.linspace(0, 1, kutu + 1))
    k = np.clip(np.searchsorted(sinir[1:-1], p, side="right"), 0, kutu - 1)
    return [(int(i + 1), int((k == i).sum()), float(p[k == i].mean()), float(y[k == i].mean()))
            for i in range(kutu) if (k == i).any()]


def maks_dusus(getiri_dizisi):
    """İşlem getirileri sırayla eklenirse (toplamsal, her işlem sabit tutarla) en büyük düşüş. Negatif sayı."""
    r = np.asarray(getiri_dizisi, float)
    r = r[np.isfinite(r)]
    if not len(r):
        return 0.0
    egri = np.concatenate([[0.0], np.cumsum(r)])
    return float((egri - np.maximum.accumulate(egri)).min())


def en_uzun_kayip_serisi(getiri_dizisi):
    r = np.asarray(getiri_dizisi, float)
    en, su = 0, 0
    for x in r:
        su = su + 1 if x <= 0 else 0
        en = max(en, su)
    return int(en)


def ozet(df, getiri="getiri", fazla="fazla", R="R", tarih="cikis_tarih"):
    """İşlem tablosu özeti: n, isabet, beklenti R, ortalama getiri, endekse göre fazla, en büyük düşüş, kayıp serisi."""
    if df is None or len(df) == 0:
        return {"n": 0}
    d = df.sort_values(tarih) if tarih in df else df
    r = d[getiri].to_numpy(float)
    o = {"n": int(len(d)), "isabet": float((r > 0).mean()), "ort_getiri": float(r.mean()),
         "medyan_getiri": float(np.median(r)), "maks_dusus": maks_dusus(r), "kayip_serisi": en_uzun_kayip_serisi(r)}
    if fazla in d:
        f = d[fazla].to_numpy(float)
        o["ort_fazla"] = float(np.nanmean(f))
        o["isabet_fazla"] = float((f > 0).mean())
    if R in d:
        rr = d[R].to_numpy(float)
        rr = rr[np.isfinite(rr)]
        o["beklenti_R"] = float(rr.mean()) if len(rr) else np.nan
        o["ort_kazanc_R"] = float(rr[rr > 0].mean()) if (rr > 0).any() else np.nan
        o["ort_kayip_R"] = float(rr[rr <= 0].mean()) if (rr <= 0).any() else np.nan
    return o
