"""Kıyas tabanları (Aşama 1).

(a) Rastgele giriş: kuralın işlem yaptığı dönemde, kuralın UYGUN olduğu hisse-günlerinden (aynı evren maskesi) rastgele
    n gün; elde tutma süreleri kuralın gerçek sürelerinden çekilir; t+1 açılış al, süre sonu kapanış sat, aynı maliyet;
    XU100'e göre fazla getiri. 1000 tekrar → ortalamaların dağılımı, %95 dilimi.
(b) XU100'ü tutmak: işlem başına "XU100'e göre fazla getiri" zaten bu tabana göredir; dönem yıllık getirisi ayrıca.
(c) Momentum ilk-5: her ay sonu ilk-5'i eşit ağırlıkla alıp bir ay tutmak (aynı maliyet modeli: yalnız değişen
    hisselere alış/satış maliyeti). İşlem karşılaştırması için günlük seri (kapanıştan kapanışa, eşit ağırlık) ve
    işlem penceresindeki getirisi.
"""
import numpy as np
import pandas as pd

from olcum.maliyet import KOMISYON, alis_fiyati, net_getiri, satis_fiyati
from olcum.veri_paneli import ilk5_maskesi


class Havuz:
    """Bütün hisselerin dizileri uç uca: hızlı rastgele işlem hesabı için."""

    def __init__(self, p):
        self.sem, parca, bas = [], [], 0
        o, c, k, xo, xc, sup, son = [], [], [], [], [], [], []
        self.ofset = {}
        for s, x in p.items():
            n = len(x)
            self.ofset[s] = bas
            o.append(x["Open"].to_numpy(float)); c.append(x["Close"].to_numpy(float))
            k.append(x["CARPAN"].to_numpy(float)); xo.append(x["XU_ACILIS"].to_numpy(float))
            xc.append(x["XU_KAPANIS"].to_numpy(float)); sup.append(x["SUPHELI"].to_numpy(bool))
            son.append(np.full(n, bas + n - 1))
            bas += n
        self.o, self.c, self.k = np.concatenate(o), np.concatenate(c), np.concatenate(k)
        self.xo, self.xc = np.concatenate(xo), np.concatenate(xc)
        self.son = np.concatenate(son)
        self.supk = np.concatenate([[0], np.cumsum(np.concatenate(sup).astype(int))])

    def konumlar(self, p, maske, bas, bit):
        """maske {sembol: bool Series} için dönemdeki (t) küresel konumlar."""
        out = []
        for s, m in maske.items():
            idx = p[s].index
            ok = m.to_numpy(bool) & (idx >= bas) & (idx <= bit)
            out.append(self.ofset[s] + np.flatnonzero(ok))
        return np.concatenate(out) if out else np.array([], int)

    def islem(self, t, h):
        """t konumunda sinyal, h gün tut: (geçerli mi, net getiri, XU100'e göre fazla)."""
        g, j = t + 1, t + h
        ok = (j <= self.son[t]) & (self.supk[j + 1] - self.supk[t] == 0)
        g, j = np.where(ok, g, t), np.where(ok, j, t)
        net = net_getiri(self.o[g], self.c[j], self.k[g], self.k[j])
        fazla = net - (self.xc[j] / self.xo[g] - 1)
        return ok, net, fazla


def rastgele_taban(havuz, konum, sureler, n, tekrar=1000, tohum=0):
    """Dönüş: {ort: tekrar ortalamalarının ortalaması, p95, dagilim (dizi)} — XU100'e göre fazla getiri."""
    if n == 0 or len(konum) == 0 or len(sureler) == 0:
        return {"ort": np.nan, "p95": np.nan, "dagilim": np.array([])}
    rng = np.random.default_rng(tohum)
    sureler = np.asarray(sureler, int)
    ort = np.empty(tekrar)
    for k in range(tekrar):
        t = rng.choice(konum, size=3 * n)
        h = rng.choice(sureler, size=3 * n)
        ok, _, f = havuz.islem(t, h)
        f = f[ok][:n]
        ort[k] = f.mean() if len(f) else np.nan
    return {"ort": float(np.nanmean(ort)), "p95": float(np.nanquantile(ort, 0.95)), "dagilim": ort}


def yuzdelik(deger, dagilim):
    d = np.asarray(dagilim, float)
    d = d[np.isfinite(d)]
    return float((d < deger).mean()) if len(d) else np.nan


def momentum_portfoy(p, listeler, xu):
    """Aylık portföy (maliyet sonrası) ve günlük eşit ağırlıklı seri.
    Dönüş: (aylik DataFrame[ay, getiri, xu100], gunluk Series)."""
    aylar = pd.DatetimeIndex(sorted(listeler))
    satir, onceki = [], set()
    for i in range(len(aylar) - 1):
        a, b = aylar[i], aylar[i + 1]
        sec = [s for s in listeler[a] if s in p]
        sonraki = set(listeler[b])
        r = []
        for s in sec:
            x = p[s]
            gir, cik = x.index[x.index > a], x.index[x.index > b]
            if not len(gir) or not len(cik):
                continue
            gi, ci = x.index.get_loc(gir[0]), x.index.get_loc(cik[0])
            if x["SUPHELI"].iloc[gi:ci + 1].any():
                continue
            o0, o1, k0, k1 = (float(x["Open"].iloc[gi]), float(x["Open"].iloc[ci]), float(x["CARPAN"].iloc[gi]),
                              float(x["CARPAN"].iloc[ci]))
            al = alis_fiyati(o0, k0) * (1 + KOMISYON) if s not in onceki else o0
            sat = satis_fiyati(o1, k1) * (1 - KOMISYON) if s not in sonraki else o1
            r.append(sat / al - 1)
        xg, xc_ = xu.index[xu.index > a], xu.index[xu.index > b]
        xr = float(xu["Open"].loc[xc_[0]] / xu["Open"].loc[xg[0]] - 1) if len(xg) and len(xc_) else np.nan
        satir.append({"ay": a, "getiri": float(np.mean(r)) if r else np.nan, "xu100": xr})
        onceki = set(sec)
    aylik = pd.DataFrame(satir).set_index("ay")
    m = ilk5_maskesi(p, listeler)
    gun = pd.DataFrame({s: p[s]["Close"].pct_change().where(m[s].shift(1, fill_value=False)) for s in p})
    gunluk = gun.mean(axis=1).fillna(0.0)
    return aylik, gunluk


def pencere_getirisi(gunluk, giris_tarih, cikis_tarih):
    """Günlük seride (giris, cikis] arası bileşik getiri; giriş günü açılıştan alındığı için giriş günü dahil edilir."""
    lg = np.log1p(gunluk.astype(float)).cumsum()
    idx = lg.index
    g = np.searchsorted(idx.values, pd.DatetimeIndex(giris_tarih).values, side="left") - 1
    c = np.searchsorted(idx.values, pd.DatetimeIndex(cikis_tarih).values, side="right") - 1
    a = np.where(g >= 0, lg.to_numpy()[np.clip(g, 0, None)], 0.0)
    b = lg.to_numpy()[np.clip(c, 0, None)]
    return np.expm1(b - a)


def yillik(aylik_getiri):
    r = pd.Series(aylik_getiri).dropna()
    if len(r) < 3:
        return np.nan
    return float((1 + r).prod() ** (12 / len(r)) - 1)
