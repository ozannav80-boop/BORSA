"""KURUM seviye motoru v2 ölçümü (PLAN.md 50, ön kayıtlı). python -m olcum.kurum_v2 -> olcum/sonuclar/kurum_v2.json

T3, T4, T5 kodu kurum_testi ile aynıdır; yalnız teknik.SURUM = 2. T1, T2, T6 seviyeye bağlı değildir, v1 dosyasından taşınır.
"""
from __future__ import annotations

import json
import sys
import zlib
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

import olcum.kurum_testi as KT
from kurum import teknik as T

CIKTI = KT.SONUC.with_name("kurum_v2.json")


def _izle(h, l, c, i, yn, yakin, uzak, a):
    """seviye_olaylari ile aynı kural. 0 döndü, 1 kırıldı, 2 kararsız, -1 değmedi."""
    deg = next((j for j in range(i + 1, i + KT.SURE + 1) if (h[j] >= yakin if yn > 0 else l[j] <= yakin)), None)
    if deg is None or deg + 9 >= len(c):
        return -1
    for j in range(deg, deg + 10):
        if yn * (c[j] - uzak) > 0.25 * a:
            return 1
        if yn * (yakin - c[j]) >= a:
            return 0
    return 2


def _is(arg):
    surum, a = arg
    T.SURUM = surum
    r = KT.hisse_isi(a)
    s, d, _, sup, uye, *_ = a
    x = T.hazirla(d)
    h, l, c, at, sp = (*(x[k].to_numpy() for k in ("High", "Low", "Close", "ATR")), sup.to_numpy())
    rng = np.random.default_rng(zlib.crc32(s.encode()))
    gun, bol = [], {}
    for i in range(260, len(x) - KT.SURE - 1):
        if uye[i] and i % 5 == 0 and not sp[i + 1:i + KT.SURE + 1].any():
            dr, ds, _ = T.seviyeler(x, i, T.ESIK[surum][0])
            gun.append(i)
            bol[i] = [(yn, *((yn * (b["alt" if yn > 0 else "ust"] - c[i]) / at[i], yn * (b["ust" if yn > 0 else "alt"] - c[i]) / at[i])), KT.guc_sinifi(b["puan"])) for yn, bs in ((1, dr[:5]), (-1, ds[:5])) for b in bs]
    dn = np.array([KT.donem(x.index[i]) for i in gun])
    sahte = []
    for n, i in enumerate(gun):
        j = gun[rng.choice(np.flatnonzero(dn == dn[n]))]
        for ad, kay in (("gercek", bol[i]), ("sahte", bol[j])):
            for yn, u, w, g in kay:
                z = _izle(h, l, c, i, yn, c[i] + yn * u * at[i], c[i] + yn * w * at[i], at[i])
                if z >= 0:
                    sahte.append(dict(donem=dn[n], ad=ad, guc=g, dondu=z == 0))
    return (*r[:4], sahte)


def main():
    surum = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    v1 = json.loads(KT.SONUC.read_text(encoding="utf-8"))
    V = KT.Veri()
    L = sorted(KT.isler(V, V.puanlar(), v1["t2"]["gecti"]), key=lambda a: -int(a[4].sum()))              # uzun işler önce
    with ProcessPoolExecutor() as ex:
        r = list(ex.map(_is, [(surum, a) for a in L]))
    al, hafta, sen, sev, sahte = (pd.DataFrame([e for q in r for e in q[k]]) for k in range(5))
    out = dict(surum=surum, t1=v1["t1"], t2=v1["t2"], t6=v1["t6"], t3=KT.t3(al, hafta, V.xu), t4=KT.t4(sen), t5=KT.t5(sev))
    p = sahte.groupby(["donem", "ad"])["dondu"].agg(["mean", "size"])
    f = {d: dict(gercek=float(p.loc[(d, "gercek"), "mean"]), sahte=float(p.loc[(d, "sahte"), "mean"]), n=int(p.loc[(d, "gercek"), "size"])) for d in KT.DN}
    out["t8c"] = dict(donemler=f, sinif={f"{d}_{g}_{a}": round(float(m), 4) for (d, g, a), m in sahte.groupby(["donem", "guc", "ad"])["dondu"].mean().items()}, gecti=bool(all(z["gercek"] - z["sahte"] >= .02 for z in f.values())))
    eski = json.loads(CIKTI.read_text(encoding="utf-8")) if CIKTI.exists() else {}
    yaz = {**out, **{k: v for k, v in eski.items() if k == "t8c_v1"}} if surum == 2 else {**eski, "t8c_v1": out["t8c"]}       # v1 yalnız kıyas için
    CIKTI.write_text(json.dumps(yaz, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    t3, t5 = out["t3"], out["t5"]
    print("SÜRÜM", surum)
    print("T3 AL", {d: {k: round(t3["donemler"][d]["AL"][k], 3) for k in ("n", "ort", "alt", "ust", "kontrol")} for d in KT.DN}, t3["al_gecti"], "UZAK", {d: round(t3["donemler"][d]["hafta"]["UZAK DUR"]["ort"], 4) for d in KT.DN}, t3["uzak_gecti"])
    print("T4", {k: {a: round(b, 4) for a, b in v.items() if a != "kutular"} for k, v in out["t4"]["donemler"].items()}, out["t4"]["gecti"])
    print("T5", {d: {k: v for k, v in t5["donemler"][d].items() if k != "ayrinti"} for d in KT.DN}, "deg", t5["degme_gecti"], "T8a", t5["sonuc_gecti"], "T8b", t5["guclu_daha_cok_doner"], t5["guclu_farki"], t5["sonuc"])
    print("T8c", json.dumps(out["t8c"]))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
