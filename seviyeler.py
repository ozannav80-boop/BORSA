"""Destek / direnç seviyeleri (PLAN.md 2.4).

Seviye, birkaç bağımsız kaynağın çakıştığı yerdir:
  swing dip/tepeler, hacim profili (en çok işlem gören fiyat bölgeleri), yuvarlak sayılar,
  önceki gün ve önceki hafta yüksek-düşük, SMA200.
Her seviyeye güç puanı verilir: kaç kaynak çakışıyor, kaç kez test edilmiş, ne kadar hacim görmüş.
Her yönde sadece en güçlü 2 seviye döner.

Canlı kullanım: seviyeler(d)  → son gün için
Ölçüm:          seviye_serisi(d) → her gün için (aynı çekirdek fonksiyon, sadece o güne kadarki veri)
"""
import math

import numpy as np
import pandas as pd

from gostergeler import atr, sma
from zaman_dilimi import haftalik_yuksek_dusuk

PIVOT_N = 5          # swing: sağında ve solunda 5 mum
BAKIS = 250          # seviyeler için geriye bakış (gün)
PROFIL_BAKIS = 120   # hacim profili için geriye bakış
PROFIL_KUTU = 30
MAKS_UZAKLIK_ATR = 5.0

KAYNAK_AD = {"swing": "tepe/dip", "hacim": "hacim yoğunluğu", "yuvarlak": "yuvarlak sayı",
             "gun": "önceki gün yüksek/düşük", "hafta": "önceki hafta yüksek/düşük", "sma200": "200 günlük ortalama"}


def yuvarlak_adim(fiyat):
    if not fiyat or fiyat <= 0 or not math.isfinite(fiyat):
        return None
    mag = 10 ** math.floor(math.log10(fiyat))
    return mag / 2 if fiyat / mag < 5 else mag


def _pivotlar(h, l, n=PIVOT_N):
    """Teyitli tepe/dip indeksleri (i'nin pivot olduğu i+n. günde bilinir)."""
    N = len(h)
    if N < 2 * n + 1:
        return np.array([], int), np.array([], int)
    from numpy.lib.stride_tricks import sliding_window_view
    hm = sliding_window_view(h, 2 * n + 1).max(axis=1)
    lm = sliding_window_view(l, 2 * n + 1).min(axis=1)
    ph = np.where(h[n:N - n] == hm)[0] + n
    pl = np.where(l[n:N - n] == lm)[0] + n
    return ph, pl


class _Hazir:
    """Bir hisse için tüm günlerde ortak kullanılan diziler."""

    def __init__(self, d):
        self.h = d["High"].to_numpy(float)
        self.l = d["Low"].to_numpy(float)
        self.c = d["Close"].to_numpy(float)
        self.v = d["Volume"].to_numpy(float) if "Volume" in d else np.zeros(len(d))
        self.a = atr(d).to_numpy(float)
        self.s200 = sma(d["Close"], 200).to_numpy(float)
        hh, ll = haftalik_yuksek_dusuk(d)
        self.whi, self.wlo = hh.to_numpy(float), ll.to_numpy(float)
        self.ph, self.pl = _pivotlar(self.h, self.l)
        self.tp = (self.h + self.l + self.c) / 3


def _cekirdek(z, t, bakis=BAKIS):
    """t gününün kapanışından sonra bilinen seviyeler. Dönüş: (destekler, dirençler, atr) veya None."""
    a, c = z.a[t], z.c[t]
    if not np.isfinite(a) or a <= 0 or t < 30:
        return None
    bas = max(0, t - bakis + 1)
    aday = []   # (fiyat, kaynak, test, hacim_payi)

    for dizi, fiy in ((z.ph, z.h), (z.pl, z.l)):
        i0, i1 = np.searchsorted(dizi, bas), np.searchsorted(dizi, t - PIVOT_N, side="right")
        for i in dizi[i0:i1]:
            aday.append((fiy[i], "swing", 1, 0.0))

    pb = max(0, t - PROFIL_BAKIS + 1)
    v = z.v[pb:t + 1]
    if v.sum() > 0:
        lo, hi = z.l[pb:t + 1].min(), z.h[pb:t + 1].max()
        if hi > lo:
            w, kenar = np.histogram(z.tp[pb:t + 1], bins=PROFIL_KUTU, range=(lo, hi), weights=v)
            pay = w / w.sum()
            ort = pay.mean()
            for k in range(PROFIL_KUTU):
                sol = pay[k - 1] if k > 0 else -1
                sag = pay[k + 1] if k < PROFIL_KUTU - 1 else -1
                if pay[k] >= 1.3 * ort and pay[k] >= sol and pay[k] >= sag:
                    aday.append(((kenar[k] + kenar[k + 1]) / 2, "hacim", 0, float(pay[k])))

    adim = yuvarlak_adim(c)
    if adim:
        alt = math.floor(c / adim) * adim
        for p in (alt, alt + adim):
            if p > 0:
                aday.append((p, "yuvarlak", 0, 0.0))
    if t >= 1:
        aday += [(z.h[t - 1], "gun", 0, 0.0), (z.l[t - 1], "gun", 0, 0.0)]
    if np.isfinite(z.whi[t]):
        aday += [(z.whi[t], "hafta", 0, 0.0), (z.wlo[t], "hafta", 0, 0.0)]
    if np.isfinite(z.s200[t]):
        aday.append((z.s200[t], "sma200", 0, 0.0))

    aday = [x for x in aday if np.isfinite(x[0]) and abs(x[0] - c) <= MAKS_UZAKLIK_ATR * a]
    if not aday:
        return [], [], a
    aday.sort(key=lambda x: x[0])
    tol = 0.5 * a
    kumeler = []
    for p, k, test, hac in aday:
        if kumeler and p - kumeler[-1]["_son"] <= tol:
            m = kumeler[-1]
            m["_t"].append(p)
            m["_son"] = p
            m["kaynak"].add(k)
            m["test"] += test
            m["hacim"] += hac
        else:
            kumeler.append({"_t": [p], "_son": p, "kaynak": {k}, "test": test, "hacim": hac})
    des, dir_ = [], []
    for m in kumeler:
        p = float(np.mean(m.pop("_t")))
        m.pop("_son")
        m["p"] = p
        m["guc"] = round(2 * len(m["kaynak"]) + min(m["test"], 5) + 10 * m["hacim"], 2)
        m["kaynak"] = sorted(m["kaynak"])
        (des if p < c else dir_).append(m)
    des = sorted(sorted(des, key=lambda m: -m["guc"])[:2], key=lambda m: -m["p"])
    dir_ = sorted(sorted(dir_, key=lambda m: -m["guc"])[:2], key=lambda m: m["p"])
    return des, dir_, a


def seviyeler(d, bakis=BAKIS):
    """Son gün için en güçlü 2 destek ve 2 direnç (yakından uzağa)."""
    z = _Hazir(d)
    s = _cekirdek(z, len(d) - 1, bakis)
    if s is None:
        return {"destek": [], "direnc": [], "atr": None, "fiyat": float(d["Close"].iloc[-1])}
    des, dir_, a = s
    return {"destek": des, "direnc": dir_, "atr": float(a), "fiyat": float(d["Close"].iloc[-1])}


def seviye_serisi(d, bakis=BAKIS, bas=0):
    """Her gün için en yakın güçlü destek (S1) ve direnç (R1) ile güç puanları.
    bas: yalnızca bas. satırdan sonrası hesaplanır (öncesi NaN). t günü yalnızca t'ye kadarki veriye bağlı olduğundan
    hesaplanan günlerin değeri bas'tan bağımsızdır; panel son günleri isteyerek hızlanır (tests/test_hiz.py doğrular)."""
    z = _Hazir(d)
    n = len(d)
    S1, SG, R1, RG = (np.full(n, np.nan) for _ in range(4))
    for t in range(max(0, int(bas)), n):
        s = _cekirdek(z, t, bakis)
        if not s:
            continue
        des, dir_, _ = s
        if des:
            S1[t], SG[t] = des[0]["p"], des[0]["guc"]
        if dir_:
            R1[t], RG[t] = dir_[0]["p"], dir_[0]["guc"]
    return pd.DataFrame({"S1": S1, "S1_GUC": SG, "R1": R1, "R1_GUC": RG}, index=d.index)


def seviye_metni(m):
    return ", ".join(KAYNAK_AD.get(k, k) for k in m["kaynak"])


# ---------------------------------------------------------------- trend çizgileri (yatirim_paneli.py'den taşındı)
def swing_noktalari(d, n=5):
    """Sağında ve solunda n mum boyunca en yüksek/en düşük olan teyitli tepe ve dipler."""
    h, l = d["High"], d["Low"]
    ph = h[h == h.rolling(2 * n + 1, center=True).max()].dropna()
    pl = l[l == l.rolling(2 * n + 1, center=True).min()].dropna()
    return ph, pl


def trend_cizgileri(d, bakis=250, n=6):
    """Çapraz trend çizgileri: büyük tepeleri birleştiren DÜŞEN direnç ve büyük dipleri birleştiren YÜKSELEN destek.
    Model: tepe i ve j'den geçen doğru y(t) = y_i + (y_j − y_i)·(t − i)/(j − i). Geçerli sayılması için i'den bugüne kadar
    hiçbir kapanış doğrunun 0,3 ATR'den fazla öbür tarafına geçmemeli (son 10 mum hariç: kırılım olabilir).
    Puan = doğruya 0,5 ATR yakın tepe/dip sayısı (temas), eşitlikte daha uzun çizgi. Dönüş: [{ad, bugun, temas, kirildi, t0, y0, t1, y1}]"""
    x = d.tail(bakis)
    if len(x) < 80:
        return []
    a = float(x["ATR"].iloc[-1]) if pd.notna(x["ATR"].iloc[-1]) else float(x["Close"].iloc[-1]) * 0.02
    ph, pl = swing_noktalari(x, n)
    c = x["Close"].values.astype(float)
    son = len(x) - 1
    out = []
    for seri, yon, ad in ((ph, -1, "düşen trend çizgisi (direnç)"), (pl, 1, "yükselen trend çizgisi (destek)")):
        nok = [(x.index.get_loc(t), float(v)) for t, v in seri.items() if x.index.get_loc(t) <= son - 10]
        en = None
        for i in range(len(nok)):
            for j in range(i + 1, len(nok)):
                (xi, yi), (xj, yj) = nok[i], nok[j]
                if xj - xi < 15 or (yon < 0 and yj >= yi) or (yon > 0 and yj <= yi):
                    continue
                eg = (yj - yi) / (xj - xi)
                cizgi = yi + eg * (np.arange(xi, son + 1) - xi)
                ara = c[xi:son + 1 - 10] - cizgi[:len(c[xi:son + 1 - 10])]
                if (yon < 0 and (ara > 0.3 * a).any()) or (yon > 0 and (ara < -0.3 * a).any()):
                    continue
                temas = sum(1 for xk, yk in nok if xk >= xi and abs(yk - (yi + eg * (xk - xi))) <= 0.5 * a)
                skor = (temas, xj - xi)
                if en is None or skor > en[0]:
                    en = (skor, xi, yi, eg)
        if en and en[0][0] >= 2:
            _, xi, yi, eg = en
            bugun = yi + eg * (son - xi)
            kir = (c[-1] > bugun + 0.3 * a) if yon < 0 else (c[-1] < bugun - 0.3 * a)
            out.append({"ad": ad, "yon": yon, "bugun": float(bugun), "temas": en[0][0], "kirildi": bool(kir),
                        "t0": x.index[xi], "y0": float(yi), "t1": x.index[son], "y1": float(bugun)})
    return out
