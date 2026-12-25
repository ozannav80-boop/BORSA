"""Erken uyarı: ana yön henüz yukarıyken bozulma (PLAN.md 59, T17, ön kayıt 461e0c2). python -m olcum.erken_uyari_testi -> olcum/sonuclar/erken_uyari.json"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

import olcum.kurum_testi as KT
from kurum import teknik as T
from olcum.maliyet import net_getiri

CIKTI = KT.SONUC.with_name("erken_uyari.json")
AD = {"E1": "kısa yön aşağı", "E2": "ATR iz çizgisi aşağı"}
GUN, IZ_GUN, IZ_KAT, ALARM = KT.SURE, 10, 3.0, 60


def iz_yonu(x: pd.DataFrame, n: int = IZ_GUN, k: float = IZ_KAT) -> np.ndarray:
    """ATR iz çizgisi (Supertrend) yönü: 1 fiyat çizginin üstünde, -1 altında. Yalnız o güne kadarki mumlarla."""
    h, l, c = (x[q].to_numpy(float) for q in ("High", "Low", "Close"))
    pc = np.r_[c[0], c[:-1]]
    a = pd.Series(np.maximum(h - l, np.maximum(abs(h - pc), abs(l - pc)))).ewm(alpha=1 / n, adjust=False).mean().to_numpy()
    ust, alt = (h + l) / 2 + k * a, (h + l) / 2 - k * a
    y = np.ones(len(c), int)
    for i in range(1, len(c)):
        if c[i - 1] <= ust[i - 1]:
            ust[i] = min(ust[i], ust[i - 1])
        if c[i - 1] >= alt[i - 1]:
            alt[i] = max(alt[i], alt[i - 1])
        y[i] = 1 if c[i] > ust[i - 1] else -1 if c[i] < alt[i - 1] else y[i - 1]
    return y


def yonler(x: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """teknik.yon'un gün gün hali: (ana, kısa)."""
    q = [T.yon(x, i) for i in range(len(x))]
    return np.array([v[0] for v in q]), np.array([v[1] for v in q])


def _is(arg) -> tuple[list, list]:
    (s, d, car, sup, uye, *_), xu = arg
    x = T.hazirla(d)
    o, c, sp, k_ = x["Open"].to_numpy(), x["Close"].to_numpy(), sup.to_numpy(), car.to_numpy()
    (ana, kisa), iz = yonler(x), iz_yonu(x)
    uy = {"E1": kisa < 0, "E2": iz < 0}
    r, ilk = [], []
    for i in range(260, len(x) - 2 * GUN - 1, 5):
        if ana[i] != 1 or not uye[i] or sp[i + 1:i + 2 * GUN + 1].any():
            continue
        fz = float(net_getiri(o[i + 1], c[i + GUN], k_[i + 1], k_[i + GUN])) - KT.xu_getiri(xu, x.index[i + 1], x.index[i + GUN])
        r.append(dict(s=s, t=x.index[i], donem=KT.donem(x.index[i]), fazla=fz, **{k: bool(v[i]) for k, v in uy.items()}))
    for k, v in uy.items():                                                    # tarif: uyarının ilk günü, sonrasında 60 günde ana yön aşağı döndü mü
        son = -99
        for i in range(260, len(x) - ALARM - 1):
            if v[i] and not v[i - 1] and ana[i] == 1 and uye[i] and i - son > GUN and not sp[i:i + ALARM + 1].any():
                son = i
                j = next((q for q in range(i + 1, i + ALARM + 1) if ana[q] < 0), None)
                ilk.append(dict(k=k, donem=KT.donem(x.index[i]), dondu=j is not None, gun=j and j - i, fark=j and float(c[i] / c[j] - 1)))
    return r, ilk


def ozetle(z: pd.DataFrame, k: str) -> dict:
    q = {}
    for d, t in z.groupby("donem"):
        u, n = t[t[k]], t[~t[k]]
        h = t["t"].dt.to_period("W").astype(str).to_numpy()
        ad, ix = np.unique(h, return_inverse=True)
        f, w = t["fazla"].to_numpy(), t[k].to_numpy()
        top = lambda v: np.bincount(ix, v, len(ad))
        su, nu, sn, nn = top(f * w), top(w.astype(float)), top(f * ~w), top((~w).astype(float))
        sec = np.random.default_rng(17).integers(0, len(ad), (4000, len(ad)))
        b = su[sec].sum(1) / nu[sec].sum(1) - sn[sec].sum(1) / nn[sec].sum(1)
        q[d] = dict(n=len(u), n_kontrol=len(n), uyari=float(u["fazla"].mean()), kontrol=float(n["fazla"].mean()), fark=float(u["fazla"].mean() - n["fazla"].mean()), alt=float(np.quantile(b, .05)), ust=float(np.quantile(b, .95)))
    gecti = len(q) == 3 and all(v["n"] >= 100 and v["uyari"] < 0 and v["fark"] <= -.005 for v in q.values())
    return dict(ad=AD[k], donem=q, gecti=bool(gecti), zayif=bool(gecti and any(v["ust"] >= 0 for v in q.values())))


def main():
    V = KT.Veri()
    L = sorted(KT.isler(V, V.puanlar(), False), key=lambda a: -int(a[4].sum()))
    with ProcessPoolExecutor(8) as ex:
        r = list(ex.map(_is, [(a, V.xu) for a in L]))
    z, g = (pd.DataFrame([e for q in r for e in q[k]]) for k in (0, 1))
    out = {k: ozetle(z, k) for k in AD}
    for k in AD:
        t = g[g["k"] == k]
        out[k]["tarif"] = {d: dict(n=len(v), dondu=float(v["dondu"].mean()), gun=float(v.loc[v["dondu"], "gun"].median()), fark=float(v.loc[v["dondu"], "fark"].median())) for d, v in t.groupby("donem")}
    CIKTI.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for k, v in out.items():
        print(k, v["ad"], "GEÇTİ" + (" (zayıf)" if v["zayif"] else "") if v["gecti"] else "GEÇMEDİ")
        for d in KT.DN:
            q, w = v["donem"][d], v["tarif"][d]
            print(f"  {d:11s} uyarı {100 * q['uyari']:+.2f} (n={q['n']}) kontrol {100 * q['kontrol']:+.2f} (n={q['n_kontrol']}) fark {100 * q['fark']:+.2f} [{100 * q['alt']:+.2f}, {100 * q['ust']:+.2f}] | ilk uyarı {w['n']}, döndü %{100 * w['dondu']:.0f}, {w['gun']:.0f} gün önce, %{100 * w['fark']:.1f} yukarıda")
    return z, g


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
