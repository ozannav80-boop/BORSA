"""KURUM'un UZAK DUR kararı ve yön sözleri ABD hisselerinde tutuyor mu? (PLAN.md 53, ön kayıtlı) python -m olcum.kurum_abd_testi"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from kurum import gucler, pazar, yapi
from kurum import teknik as T
from olcum.evren import OLCUM_BAS, donem

ONB = Path(__file__).resolve().parent / "onbellek"
CIKTI = Path(__file__).resolve().parent / "sonuclar" / "kurum_abd.json"
FON = {"XLB", "XLC", "XLE", "XLF", "XLI", "XLK", "XLP", "XLRE", "XLU", "XLV", "XLY", "SPY", "QQQ", "GLD", "SLV", "IWM", "DIA"}
SOZ = {"ana": "ana yön", "kisa": "kısa yön", "momentum": "momentum", "hacim": "hacim", "goreli": "endekse göre güç", "yapi": "günlük tepe ve dipler"}
DN, GUN = ("gelistirme", "dogrulama", "son_sinav"), 20


def oku(ad: str) -> pd.DataFrame:
    d = pd.read_parquet(ONB / f"{ad}_1d.parquet")
    ix = pd.DatetimeIndex(d.index)
    d.index = (ix.tz_localize(None) if ix.tz is not None else ix).normalize()
    return d[~d.index.duplicated(keep="last")].sort_index().dropna(subset=["Close"])[["Open", "High", "Low", "Close", "Volume"]].astype(float)


def _is(s: str) -> list[dict]:
    pazar.ayarla("abd")
    x, e = T.hazirla(oku(s)), oku("_GSPC")
    if len(x) < 400:
        return []
    ec, eo = e["Close"].reindex(x.index, method="ffill").to_numpy(), e["Open"].reindex(x.index, method="ffill").to_numpy()
    o, c, out = x["Open"].to_numpy(), x["Close"].to_numpy(), []
    for i in range(max(260, int(x.index.searchsorted(pd.Timestamp(OLCUM_BAS)))), len(x) - GUN - 1, 5):
        g = x.iloc[max(0, i - 400):i + 1]
        ana, kisa = T.yon(x, i)
        f = {n: c[i] / c[i - n] - ec[i] / ec[i - n] for n in (20, 60)}
        out.append(dict(sembol=s, tarih=x.index[i], donem=donem(x.index[i]), fazla=pazar.net_getiri(o[i + 1], c[i + GUN]) - (ec[i + GUN] / eo[i + 1] - 1), ana=ana, kisa=kisa,
                        momentum=gucler.momentum(g, ana)["oy"], hacim=gucler.hacim(g)["oy"], goreli=float(np.clip(f[20] / .10, -1, 1) * .4 + np.clip(f[60] / .20, -1, 1) * .6),
                        yapi=yapi.oku(g[["Open", "High", "Low", "Close", "Volume"]])["gunluk"]["yon"]))
    return out


def main():
    L = sorted(p.name[:-11] for p in ONB.glob("*_1d.parquet") if "_IS_" not in p.name and not p.name.startswith("_") and p.name[:-11].replace("-", "").isalpha() and p.name[:-11] not in FON)
    with ProcessPoolExecutor() as ex:
        z = pd.DataFrame([r for q in ex.map(_is, L) for r in q])
    out: dict = dict(hisse=int(z["sembol"].nunique()), uzak={}, soz={})
    for d, t in z.groupby("donem"):
        u = t[t["ana"] < 0]["fazla"]
        out["uzak"][d] = dict(n=len(u), ort=float(u.mean()), hepsi=float(t["fazla"].mean()))
    out["uzak_gecti"] = bool(all(v["ort"] < min(0, v["hepsi"]) for v in out["uzak"].values()) and len(out["uzak"]) == 3)
    for k, ad in SOZ.items():
        q = {}
        for d, t in z.groupby("donem"):
            al, sa = t[t[k] >= .25]["fazla"], t[t[k] <= -.25]["fazla"]
            q[d] = dict(n_al=len(al), n_sat=len(sa), al=float(al.mean()), sat=float(sa.mean()), fark=float(al.mean() - sa.mean()))
        out["soz"][k] = dict(ad=ad, donem=q, gecti=bool(all(v["fark"] >= .005 for v in q.values())))
    CIKTI.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(out["hisse"], "hisse; UZAK DUR", "GEÇTİ" if out["uzak_gecti"] else "GEÇMEDİ", {d: (out["uzak"][d]["n"], round(100 * out["uzak"][d]["ort"], 2), round(100 * out["uzak"][d]["hepsi"], 2)) for d in DN})
    for v in out["soz"].values():
        print(f"{v['ad']:24s}", "GEÇTİ" if v["gecti"] else "     ", "  ".join(f"{100 * v['donem'][d]['al']:+.2f}/{100 * v['donem'][d]['sat']:+.2f} fark {100 * v['donem'][d]['fark']:+.2f}" for d in DN))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
