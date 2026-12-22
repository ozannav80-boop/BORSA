"""Yeni oluşan taban rastgele konan banttan daha çok tutuyor mu? (PLAN.md 55, ön kayıtlı) python -m olcum.yeni_taban_testi"""
from __future__ import annotations

import json
import sys
import zlib
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

import olcum.kurum_testi as KT
from kurum import teknik as T
from olcum.kurum_v2 import _izle

CIKTI = KT.SONUC.with_name("yeni_taban.json")
ORNEK = {"TCELL.IS", "EREGL.IS", "SISE.IS"}                                      # tanım bu hisselerin 2026 Aralık günlerine bakılarak kuruldu


def _is(arg):
    T.SURUM = 2
    s, d, _, sup, uye, *_ = arg
    x = T.hazirla(d)
    h, l, c, at, sp = (*(x[k].to_numpy() for k in ("High", "Low", "Close", "ATR")), sup.to_numpy())
    rng = np.random.default_rng(zlib.crc32(s.encode()))
    gun = [i for i in range(260, len(x) - KT.SURE - 1) if uye[i] and i % 5 == 0 and not sp[i + 1:i + KT.SURE + 1].any() and not (s in ORNEK and x.index[i] >= pd.Timestamp("2026-12-01"))]
    dn = np.array([KT.donem(x.index[i]) for i in gun])
    out = []
    for n, i in enumerate(gun):
        b = T.yeni_taban(x, i, T.seviyeler(x, i, T.ESIK[2][0])[1])
        if not b:
            continue
        u, w = (c[i] - b["ust"]) / at[i], (c[i] - b["alt"]) / at[i]
        j = gun[rng.choice(np.flatnonzero(dn == dn[n]))]
        for ad, k in (("gercek", i), ("sahte", j)):
            z = _izle(h, l, c, k, -1, c[k] - u * at[k], c[k] - w * at[k], at[k])
            out.append(dict(donem=dn[n], ad=ad, z=z))
    return out, dict(zip(*np.unique(dn, return_counts=True)))


def main():
    V = KT.Veri()
    v1 = json.loads(KT.SONUC.read_text(encoding="utf-8"))
    L = sorted(KT.isler(V, V.puanlar(), v1["t2"]["gecti"]), key=lambda a: -int(a[4].sum()))
    with ProcessPoolExecutor() as ex:
        r = list(ex.map(_is, L))
    t = pd.DataFrame([e for q, _ in r for e in q])
    out = {}
    for d in KT.DN:
        g, k = (t[(t["donem"] == d) & (t["ad"] == ad)]["z"] for ad in ("gercek", "sahte"))
        gun = int(sum(q.get(d, 0) for _, q in r))
        dg, dk = g[g >= 0], k[k >= 0]
        out[d] = dict(gun=gun, taban=len(g), pay=len(g) / gun, n=len(dg), dondu=float((dg == 0).mean()), kirildi=float((dg == 1).mean()), kontrol_n=len(dk), kontrol_dondu=float((dk == 0).mean()), kontrol_kirildi=float((dk == 1).mean()))
    son = dict(donemler=out, gecti=bool(all(q["n"] >= 30 and q["dondu"] - q["kontrol_dondu"] >= .02 for q in out.values())))
    CIKTI.write_text(json.dumps(son, ensure_ascii=False, indent=1), encoding="utf-8")
    print("tuttu" if son["gecti"] else "tutmadı")
    for d, q in out.items():
        print(d, {a: round(b, 3) for a, b in q.items()})


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
