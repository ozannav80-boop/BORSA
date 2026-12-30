"""Formasyonlar: kesin geometri kuralı; 'oluşuyor' ile 'tamamlandı' (boyun çizgisi kapanışla kırıldı) ayrıdır.

Uymayanı zorla etiketlemez: çoğu gün sonuç boştur. Formasyonların bu projede kazandırdığı kanıtlanmadı; karara girmez.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

AD = {"cift_tepe": "çift tepe", "cift_dip": "çift dip", "obo": "omuz baş omuz", "tobo": "ters omuz baş omuz", "yukselen_ucgen": "yükselen üçgen", "alcalan_ucgen": "alçalan üçgen",
      "simetrik_ucgen": "simetrik üçgen", "yukselen_kanal": "yükselen kanal", "dusen_kanal": "düşen kanal", "yatay_kanal": "yatay kanal", "yukselen_takoz": "yükselen takoz",
      "dusen_takoz": "düşen takoz", "boga_bayragi": "yükseliş bayrağı", "ayi_bayragi": "düşüş bayrağı", "fincan_kulp": "fincan kulp",
      "boga_flamasi": "yükseliş flaması", "ayi_flamasi": "düşüş flaması"}
YON = {"cift_tepe": -1, "cift_dip": 1, "obo": -1, "tobo": 1, "yukselen_ucgen": 1, "alcalan_ucgen": -1, "simetrik_ucgen": 0, "yukselen_kanal": 0, "dusen_kanal": 0, "yatay_kanal": 0,
       "yukselen_takoz": -1, "dusen_takoz": 1, "boga_bayragi": 1, "ayi_bayragi": -1, "fincan_kulp": 1, "boga_flamasi": 1, "ayi_flamasi": -1}

GERI_ALMA = .382


def _uclar(v: np.ndarray, y: int, n: int) -> list[int]:
    s = pd.Series(v * y)
    p = np.flatnonzero((s == s.rolling(2 * n + 1, center=True).max()).to_numpy())
    return [int(i) for k, i in enumerate(p) if k == 0 or i - p[k - 1] > 1]


def _durum(c: np.ndarray, i: int, boyun, y: int, ters: float) -> str | None:
    """i'den sonra: boyun kapanışla geçildiyse 'tamamlandı', ters uç geçildiyse None (bozuldu), yoksa 'oluşuyor'. boyun: sabit fiyat ya da mum sırasından fiyat veren işlev (eğik boyun çizgisi)."""
    b = boyun if callable(boyun) else lambda j: boyun
    for j in range(i + 1, len(c)):
        if y * (c[j] - b(j)) > 0:
            return "tamamlandı" if len(c) - 1 - j <= 15 and y * (c[-1] - b(len(c) - 1)) > 0 else None
        if y * (c[j] - ters) < 0:
            return None
    return "oluşuyor"


def bul(x: pd.DataFrame, atr: float, n: int = 5) -> list[dict]:
    g = x.tail(160)
    h, l, c, v = (g[k].to_numpy(float) for k in ("High", "Low", "Close", "Volume"))
    T, D = _uclar(h, 1, n), _uclar(l, -1, n)
    N, out = len(g), []

    def ekle(kod, durum, boyun, hedef, i0, i1, noktalar, neden):
        if durum:
            hc = None
            if v[i0:i1].sum() > 0:
                yr = (i0 + i1) // 2
                hc = bool(v[yr:i1 + 1].mean() < v[i0:yr].mean())
            gor = False
            if hedef and boyun and durum != "oluşuyor":                              # kırılımdan sonra hedef fiyat zaten görüldü mü
                s_ = 1 if hedef > boyun else -1
                gor = bool((s_ * (h if s_ > 0 else l)[i1 + 1:] >= s_ * hedef).any())
            out.append(dict(kod=kod, ad=AD[kod], yon=YON[kod], durum=durum, hedef_goruldu=gor, boyun=float(boyun) if boyun else None, hedef=float(hedef) if hedef else None, bas=g.index[i0], bit=g.index[i1],
                            noktalar=[(g.index[i], float(p)) for i, p in noktalar], hacim_daraldi=hc, neden=neden))

    for P, Q, u, a, y, kod in ((T, D, h, l, 1, "cift_tepe"), (D, T, l, h, -1, "cift_dip")):
        if len(P) >= 2:
            i, j = P[-2], P[-1]
            ara = [q for q in Q if i < q < j]
            if ara and 10 <= j - i <= 80 and N - j <= 40 and abs(u[i] - u[j]) <= 0.6 * atr:
                k = min(ara, key=lambda q: y * a[q])
                der = y * (min(y * u[i], y * u[j]) * y - a[k])
                once = y * (u[i] - c[max(0, i - 30)])
                if der >= 2 * atr and once >= 2 * atr:
                    b = a[k]
                    ekle(kod, _durum(c, j, b, -y, max(y * u[i], y * u[j]) * y), b, b - y * der, i, j, [(i, u[i]), (k, b), (j, u[j])], "iki uç aynı fiyatta, arada belirgin dönüş")
    for P, Q, u, a, y, kod in ((T, D, h, l, 1, "obo"), (D, T, l, h, -1, "tobo")):
        if len(P) >= 3:
            s1, bs, s2 = P[-3:]
            q1, q2 = [q for q in Q if s1 < q < bs], [q for q in Q if bs < q < s2]
            if q1 and q2 and N - s2 <= 30 and y * (u[bs] - u[s1]) >= atr and y * (u[bs] - u[s2]) >= atr and abs(u[s1] - u[s2]) <= 1.2 * atr and 0.5 <= (s2 - bs) / max(bs - s1, 1) <= 2:
                k1, k2 = min(q1, key=lambda q: y * a[q]), min(q2, key=lambda q: y * a[q])
                if abs(a[k1] - a[k2]) <= 1.5 * atr and y * (u[s1] - c[max(0, s1 - 30)]) >= 2 * atr:   # dönüş formasyonu: öncesinde trend olmalı (çift tepe/dip ile aynı şart)
                    eg = (a[k2] - a[k1]) / (k2 - k1)                             # boyun iki ara dönüşten geçen ÇİZGİdir; yalnız ikincisinin fiyatı alınınca eğik boyunda yer yanlış çıkıyordu (30.12.2026)
                    hat = lambda j, eg=eg, k2=k2: a[k2] + eg * (j - k2)
                    kr = next((j for j in range(s2 + 1, N) if -y * (c[j] - hat(j)) > 0), N - 1)
                    b = hat(kr)
                    ekle(kod, _durum(c, s2, hat, -y, u[s2]), b, b - y * abs(u[bs] - hat(bs)), s1, s2, [(s1, u[s1]), (k1, a[k1]), (bs, u[bs]), (k2, a[k2]), (s2, u[s2])], "baş iki omuzdan belirgin uzak, omuzlar benzer")
    tt, dd = [i for i in T if i >= N - 90][-4:], [i for i in D if i >= N - 90][-4:]
    if len(tt) >= 2 and len(dd) >= 2 and len(tt) + len(dd) >= 5:
        i0, i1 = min(tt[0], dd[0]), max(tt[-1], dd[-1])
        eu, bu = np.polyfit(tt, h[tt], 1)
        ea, ba = np.polyfit(dd, l[dd], 1)
        ic = np.arange(i0, i1 + 1)
        sapma = max(np.abs(h[tt] - (eu * np.array(tt) + bu)).max(), np.abs(l[dd] - (ea * np.array(dd) + ba)).max())
        disari = ((c[ic] > eu * ic + bu + 0.3 * atr) | (c[ic] < ea * ic + ba - 0.3 * atr)).any()
        g0, g1 = (eu - ea) * i0 + bu - ba, (eu - ea) * i1 + bu - ba
        if i1 - i0 >= 25 and sapma <= 0.6 * atr and not disari and g1 > atr:
            es = min(0.03 * atr, 0.25 * g0 / (i1 - i0))                              # yatay: günlük eğim küçük VE çizgi boyunca toplam kayma kanal yüksekliğinin dörtte birini geçmiyor
            su, sa = (0 if abs(eu) < es else np.sign(eu)), (0 if abs(ea) < es else np.sign(ea))
            dar = g1 / g0 < 0.7
            kod = ("yukselen_ucgen" if su == 0 and sa > 0 else "alcalan_ucgen" if su < 0 and sa == 0 else "simetrik_ucgen" if su < 0 < sa else "yukselen_takoz" if su > 0 and sa > 0
                   else "dusen_takoz" if su < 0 and sa < 0 else None) if dar else ("yukselen_kanal" if su > 0 and sa > 0 else "dusen_kanal" if su < 0 and sa < 0 else "yatay_kanal" if su == 0 and sa == 0 else None)
            if kod:
                t = N - 1
                U, A = eu * t + bu, ea * t + ba
                drm = "yukarı kırıldı" if c[-1] > U + 0.1 * atr else "aşağı kırıldı" if c[-1] < A - 0.1 * atr else "oluşuyor"
                if drm != "oluşuyor":                                                # eski kırılım haber değildir
                    ts = np.arange(i1 + 1, N)
                    dis = np.flatnonzero((c[ts] > eu * ts + bu + 0.1 * atr) | (c[ts] < ea * ts + ba - 0.1 * atr))
                    drm = None if len(dis) and N - 1 - ts[dis[0]] > 15 else drm
                b = U if YON[kod] >= 0 else A
                hd = None if "kanal" in kod or drm is None else (U + g0 if drm.startswith("yukarı") else A - g0 if drm.startswith("aşağı") else None)
                ekle(kod, drm, b, hd, i0, i1, [(i0, eu * i0 + bu), (t, U), (i0, ea * i0 + ba), (t, A)], f"{len(tt)} tepe ve {len(dd)} dip iki düz çizgiye oturuyor")
    for y, kod in ((1, "boga_bayragi"), (-1, "ayi_bayragi")):                        # direk: 10 günde >= 5 ATR; bayrak: 5-15 gün, geri alma <= %38 (Fibonacci 0,382) ve dar; %50'ye kadar izin verilince sert düşüş sonrası V tepkileri "bayrak" sayılıyordu (30.12.2026: 45 hisse, AFL, USB)
        for son in range(5, 16):
            i = N - 1 - son
            if i < 12:
                break
            dr = y * (c[i] - c[i - 10])
            by = c[i + 1:]
            if dr >= 5 * atr and y * (c[i] - (y * (y * by).min())) <= GERI_ALMA * dr and np.ptp(by) <= GERI_ALMA * dr and y * (by[-1] - c[i]) <= 0.2 * atr and y * c[i] >= (y * c[i - 10:i + 1]).max():
                b = (h if y > 0 else l)[i:].max() if y > 0 else l[i:].min()
                if son >= 6:                                                          # flama: tepeler alçalır, dipler yükselir, aralık en az üçte bir daralır
                    t = np.arange(son)
                    (eu, bu), (ea, ba) = np.polyfit(t, h[i + 1:], 1), np.polyfit(t, l[i + 1:], 1)
                    if eu < 0 < ea and bu > ba and (eu - ea) * (son - 1) + bu - ba <= 0.67 * (bu - ba):
                        kod = "boga_flamasi" if y > 0 else "ayi_flamasi"
                ekle(kod, "oluşuyor", b, b + y * dr, i - 10, N - 1, [(i - 10, c[i - 10]), (i, c[i]), (N - 1, c[-1])], "sert hareket ardından dar dinlenme")
                break
    if len(T) >= 2:                                                                 # fincan kulp
        for a_ in reversed(T[:-1]):
            b_ = T[-1]
            if 40 <= b_ - a_ <= 130 and abs(h[a_] - h[b_]) <= atr and 3 <= N - 1 - b_ <= 25:
                k = a_ + int(l[a_:b_].argmin())
                der = min(h[a_], h[b_]) - l[k]
                t = np.arange(a_, b_ + 1)
                q = np.polyfit(t, c[a_:b_ + 1], 2)
                uy = 1 - ((c[a_:b_ + 1] - np.polyval(q, t)) ** 2).sum() / ((c[a_:b_ + 1] - c[a_:b_ + 1].mean()) ** 2).sum()
                if der >= 5 * atr and 0.25 <= (k - a_) / (b_ - a_) <= 0.75 and q[0] > 0 and uy >= 0.7 and h[b_] - l[b_:].min() <= 0.4 * der:
                    ekle("fincan_kulp", _durum(c, b_, h[b_], 1, h[b_] - 0.5 * der), h[b_], h[b_] + der, a_, b_, [(a_, h[a_]), (k, l[k]), (b_, h[b_])], "yuvarlak dip ve sığ kulp")
                    break
    sira = {"tamamlandı": 0, "yukarı kırıldı": 0, "aşağı kırıldı": 0, "oluşuyor": 1}
    return sorted(out, key=lambda z: (sira[z["durum"]], -z["bit"].value))


def mum(x: pd.DataFrame, atr: float) -> dict | None:
    """Son mumun tek ya da ikili formasyonu; yalnız olağandan büyük mumlarda ve yer bilgisiyle anlamlıdır."""
    o, h, l, c = (x[k].to_numpy(float)[-2:] for k in ("Open", "High", "Low", "Close"))
    b, r = abs(c[1] - o[1]), h[1] - l[1]
    if r < 0.6 * atr:
        return None
    au, uu = min(o[1], c[1]) - l[1], h[1] - max(o[1], c[1])
    on = float(x["Close"].iloc[-2] - x["Close"].iloc[-7])
    if c[0] < o[0] and c[1] > o[1] and c[1] >= o[0] and o[1] <= c[0] and b > abs(c[0] - o[0]) and on < 0:
        return dict(ad="yutan boğa", yon=1, anlam="önceki günün satışını alıcılar tamamen geri aldı")
    if c[0] > o[0] and c[1] < o[1] and c[1] <= o[0] and o[1] >= c[0] and b > abs(c[0] - o[0]) and on > 0:
        return dict(ad="yutan ayı", yon=-1, anlam="önceki günün alımını satıcılar tamamen geri aldı")
    if au >= 2 * b and au >= 0.6 * r and on < 0:
        return dict(ad="çekiç", yon=1, anlam="gün içindeki satış kapanışa kadar geri alındı")
    if uu >= 2 * b and uu >= 0.6 * r and on > 0:
        return dict(ad="kayan yıldız", yon=-1, anlam="gün içindeki yükseliş kapanışa kadar geri verildi")
    if b <= 0.1 * r:
        return dict(ad="doji", yon=0, anlam="alıcı ve satıcı dengede, kararsız gün")
    return None
