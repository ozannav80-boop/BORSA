"""Yorumdaki cümleler geçmişte tuttu mu? (PLAN.md 52, ön kayıtlı) python -m olcum.yorum_testi -> olcum/sonuclar/yorum.json"""
from __future__ import annotations

import json
import sys
import zlib
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

import olcum.kurum_testi as KT
from kurum import gucler, yapi
from kurum import teknik as T
from olcum.maliyet import net_getiri

CIKTI = KT.SONUC.with_name("yorum.json")
SOZ = {"ana": "ana yön", "kisa": "kısa yön", "momentum": "momentum", "hacim": "hacim", "goreli": "endekse göre güç", "yapi": "günlük tepe ve dipler"}
GUN = KT.SURE


def _yolu(h, l, c, i, yn, hedef, iptal) -> int:
    """i gününün kapanışından sonra 20 gün: 1 hedef önce, 0 iptal önce ya da süre doldu."""
    for j in range(i + 1, min(i + GUN + 1, len(c))):
        if (h[j] >= hedef) if yn > 0 else (l[j] <= hedef):
            return 1
        if yn * (c[j] - iptal) < 0:
            return 0
    return 0


def _is(arg) -> tuple[list, list]:
    (s, d, car, sup, uye, *_), xu = arg
    x = T.hazirla(d)
    o, h, l, c, a, hk = (x[k].to_numpy() for k in ("Open", "High", "Low", "Close", "ATR", "HK"))
    sp, k_ = sup.to_numpy(), car.to_numpy()
    e = xu["Close"].reindex(x.index, method="ffill").to_numpy()
    gun = [i for i in range(260, len(x) - 2 * GUN - 1, 5) if uye[i] and not sp[i + 1:i + 2 * GUN + 1].any()]
    dn = {i: KT.donem(x.index[i]) for i in gun}
    hav: dict = {}
    for i in gun:
        hav.setdefault(dn[i], []).append(i)
    rng = np.random.default_rng(zlib.crc32(s.encode()))
    yol, soz, gor = [], [], set()
    for i in gun:
        ok = T.oku(x, i)
        for ad, yn in (("yukari", 1), ("asagi", -1)):
            p = ok["plan"].get(ad)
            if not p or not p["bolge"]:
                continue
            iptal = p["stop"] if yn > 0 else p["bolge"]["ust"]
            for sart in (("hacimli", 1.2), ("hacimsiz", 0.0)) if yn > 0 else (("kapanis", 0.0),):
                j = next((q for q in range(i + 1, i + GUN + 1) if yn * (c[q] - p["giris"]) > 0 and (hk[q] >= sart[1] if sart[1] else True)), None)
                if j is None or (ad, sart[0], j) in gor or yn * (p["h1"] - c[j]) <= 0 or yn * (c[j] - iptal) <= 0:
                    continue                                                      # tetiklenmedi, sayıldı ya da hedef zaten geçildi
                gor.add((ad, sart[0], j))
                u, w = (p["h1"] - c[j]) / a[j], (iptal - c[j]) / a[j]
                kn = [_yolu(h, l, c, q, yn, c[q] + u * a[q], c[q] + w * a[q]) for q in rng.choice(hav[dn[i]], min(10, len(hav[dn[i]])), replace=False)]
                yol.append(dict(ad=f"{ad}_{sart[0]}", donem=dn[i], gercek=_yolu(h, l, c, j, yn, p["h1"], iptal), kontrol=float(np.mean(kn))))
        g = x.iloc[max(0, i - 400):i + 1]
        yp = yapi.oku(g[["Open", "High", "Low", "Close", "Volume"]])["gunluk"]["yon"]
        f = {n: (c[i] / c[i - n]) - (e[i] / e[i - n]) for n in (20, 60)}
        v = dict(ana=ok["ana"], kisa=ok["kisa"], momentum=gucler.momentum(g, ok["ana"])["oy"], hacim=gucler.hacim(g)["oy"],
                 goreli=float(np.clip(f[20] / .10, -1, 1) * .4 + np.clip(f[60] / .20, -1, 1) * .6), yapi=yp)
        fz = float(net_getiri(o[i + 1], c[i + GUN], k_[i + 1], k_[i + GUN])) - KT.xu_getiri(xu, x.index[i + 1], x.index[i + GUN])
        soz.append(dict(donem=dn[i], fazla=fz, **v))
    return yol, soz


def main():
    V = KT.Veri()
    L = sorted(KT.isler(V, V.puanlar(), False), key=lambda a: -int(a[4].sum()))
    with ProcessPoolExecutor() as ex:
        r = list(ex.map(_is, [(a, V.xu) for a in L]))
    y, z = (pd.DataFrame([e for q in r for e in q[k]]) for k in (0, 1))
    out: dict = {"yol": {}, "soz": {}}
    for ad, g in y.groupby("ad"):
        q = {d: dict(n=int(len(t)), gercek=float(t["gercek"].mean()), kontrol=float(t["kontrol"].mean())) for d, t in g.groupby("donem")}
        out["yol"][ad] = dict(donem=q, gecti=bool(len(q) == 3 and all(t["n"] >= 100 and t["gercek"] - t["kontrol"] >= .03 for t in q.values())))
    for k, ad in SOZ.items():
        q = {}
        for d, t in z.groupby("donem"):
            al, sa = t[t[k] >= .25]["fazla"], t[t[k] <= -.25]["fazla"]
            q[d] = dict(n_al=len(al), n_sat=len(sa), al=float(al.mean()), sat=float(sa.mean()), fark=float(al.mean() - sa.mean()))
        out["soz"][k] = dict(ad=ad, donem=q, gecti=bool(all(t["fark"] >= .005 for t in q.values())))
    CIKTI.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for ad, v in out["yol"].items():
        print(f"{ad:20s}", "GEÇTİ" if v["gecti"] else "     ", "  ".join(f"{d[:5]} {100 * v['donem'][d]['gercek']:.1f}/{100 * v['donem'][d]['kontrol']:.1f} n={v['donem'][d]['n']}" for d in KT.DN))
    for v in out["soz"].values():
        print(f"{v['ad']:24s}", "GEÇTİ" if v["gecti"] else "     ", "  ".join(f"{d[:5]} al {100 * v['donem'][d]['al']:+.2f} sat {100 * v['donem'][d]['sat']:+.2f} fark {100 * v['donem'][d]['fark']:+.2f}" for d in KT.DN))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
