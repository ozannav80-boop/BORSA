"""Kurum masası göstergeleri: piyasa genişliği, göreli rotasyon (RRG benzeri), beta, olağan fiyat bandı, geri çekilme."""
from __future__ import annotations

import numpy as np
import pandas as pd

from rejim import hizala

CEYREK = {(1, 1): "önde", (1, -1): "önde ama güç kaybediyor", (-1, -1): "geride", (-1, 1): "geride ama toparlanıyor"}


def sigma(c: pd.Series, yari: int = 20, pencere: int = 60) -> pd.Series:
    """Günlük oynaklık: son 60 günün üstel ağırlıklı karekök ortalaması (yarı ömür 20 gün)."""
    r2 = (np.log(c).diff() ** 2).to_numpy()
    w = 0.5 ** (np.arange(pencere)[::-1] / yari)
    w /= w.sum()
    out = np.full(len(r2), np.nan)
    if len(r2) > pencere:
        p = np.lib.stride_tricks.sliding_window_view(r2[1:], pencere)
        out[pencere:] = np.sqrt(p @ w)
    return pd.Series(out, index=c.index)


def bant(c: pd.Series, gun: int) -> tuple[float, float]:
    s = float(sigma(c.tail(130)).iloc[-1]) * np.sqrt(gun)
    f = float(c.iloc[-1])
    return f * float(np.exp(-s)), f * float(np.exp(s))


def genislik(kapanis: pd.DataFrame) -> dict | None:
    """Evrende ortalamasının üstünde olan hisselerin payı. kapanis: gün x sembol."""
    k = kapanis.dropna(axis=1, how="all").ffill()
    if k.shape[1] < 20 or len(k) < 210:
        return None
    s = {n: (k > k.rolling(n).mean()).where(k.rolling(n).mean().notna()).mean(axis=1) for n in (50, 200)}
    zirve = (k.iloc[-1] >= k.tail(250).max() * 0.98).sum()
    dip = (k.iloc[-1] <= k.tail(250).min() * 1.02).sum()
    u50, u200 = float(s[50].iloc[-1]), float(s[200].iloc[-1])
    return dict(n=int(k.shape[1]), ust50=u50, ust200=u200, ust50_once=float(s[50].iloc[-21]), zirve=int(zirve), dip=int(dip),
                durum="geniş katılım" if u50 >= .6 and u200 >= .5 else "zayıf katılım" if u50 <= .4 and u200 <= .5 else "karışık")


def rotasyon(c: pd.Series, endeks: pd.Series, iz: int = 6) -> dict | None:
    """Göreli rotasyon: güç = oranın 50 günlük ortalamasına göre yeri, ivme = o gücün 10 günlük değişimi.
    JdK formülü yayımlanmadığı için aynısı değildir; aynı fikrin açık yazılmış halidir."""
    o = c / hizala(endeks, c.index)
    g = (o / o.rolling(50).mean() - 1) * 100
    m = g - g.shift(10)
    if not np.isfinite(g.iloc[-1]) or not np.isfinite(m.iloc[-1]):
        return None
    kd = [(float(g.iloc[-1 - 5 * k]), float(m.iloc[-1 - 5 * k])) for k in range(iz) if len(g) > 5 * k + 1 and np.isfinite(m.iloc[-1 - 5 * k])]
    return dict(guc=kd[0][0], ivme=kd[0][1], iz=kd[::-1], ceyrek=CEYREK[(1 if kd[0][0] >= 0 else -1, 1 if kd[0][1] >= 0 else -1)])


def risk_ozeti(c: pd.Series, endeks: pd.Series) -> dict:
    r = pd.concat([np.log(c).diff(), np.log(hizala(endeks, c.index)).diff()], axis=1).tail(250).dropna()
    v = r.iloc[:, 1].var()
    s = c.tail(250)
    dd = s / s.cummax() - 1
    return dict(beta=float(r.cov().iloc[0, 1] / v) if v > 0 else None, korelasyon=float(r.corr().iloc[0, 1]), kotu_gun=float(np.expm1(r.iloc[:, 0].quantile(.05))),
                dusus=float(dd.min()), zirveden=float(dd.iloc[-1]))
