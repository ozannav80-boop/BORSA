"""Düşen hissede tepki yükselişi: kısa trade olur mu? (PLAN.md 61, T20). python -m olcum.tepki_trade_testi -> olcum/sonuclar/tepki_trade.json"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

import olcum.kurum_testi as KT
from kurum import teknik as T
from olcum.erken_uyari_testi import yonler
from olcum.maliyet import net_getiri

CIKTI = KT.SONUC.with_name("tepki_trade.json")
AD = {"R1": "kısa yön yukarı döndü", "R2": "kısa yön hacimle yukarı döndü"}
GUN, ONCE, EN_AZ = 10, 5, dict(gelistirme=100, dogrulama=30, son_sinav=30)


def olaylar(x: pd.DataFrame) -> dict[str, np.ndarray]:
    """Günlük olaylar; yalnız o güne kadarki mumlarla. x: teknik.hazirla çıktısı."""
    ana, kisa = yonler(x)
    c, v = x["Close"].to_numpy(float), x["Volume"].astype(float)
    kat = (v / v.rolling(20).mean()).to_numpy()
    y = kisa > 0
    yeni = np.array([y[i] and i >= ONCE and not y[i - ONCE:i].any() for i in range(len(x))])
    r1 = yeni & (ana < 0)
    return {"R1": r1, "R2": r1 & (np.r_[False, c[1:] > c[:-1]]) & (np.nan_to_num(kat) >= T.HACIM_KAT), "kontrol": (ana < 0) & ~y, "kisa": y}


def _is(arg) -> list[dict]:
    (s, d, car, sup, uye, *_), xu = arg
    x = T.hazirla(d)
    o, c, sp, k_ = x["Open"].to_numpy(), x["Close"].to_numpy(), sup.to_numpy(), car.to_numpy()
    ol, r = olaylar(x), []
    def kayit(i, k):
        z = dict(s=s, t=x.index[i], k=k, donem=KT.donem(x.index[i]))
        for g in (5, GUN, 20):
            n = float(net_getiri(o[i + 1], c[i + g], k_[i + 1], k_[i + g]))
            z[f"net{g}"], z[f"fazla{g}"] = n, n - KT.xu_getiri(xu, x.index[i + 1], x.index[i + g])
        z["en_iyi"] = float(c[i + 1:i + GUN + 1].max() / o[i + 1] - 1)
        z["kayip"] = bool((~ol["kisa"][i + 1:i + GUN + 1]).any())
        r.append(z)
    uygun = lambda i: uye[i] and not sp[i + 1:i + 21].any()
    for k in ("R1", "R2"):
        son = -99
        for i in range(260, len(x) - 21):
            if ol[k][i] and i - son > GUN and uygun(i):
                son = i
                kayit(i, k)
    for i in range(260, len(x) - 21, 5):
        if ol["kontrol"][i] and uygun(i):
            kayit(i, "kontrol")
    return r


def ozetle(z: pd.DataFrame, k: str) -> dict:
    q = {}
    for d in KT.DN:
        t, n = z[(z["k"] == k) & (z["donem"] == d)], z[(z["k"] == "kontrol") & (z["donem"] == d)]
        if not len(t) or not len(n):
            continue
        a = KT.ozet(t[f"fazla{GUN}"], t["t"])
        q[d] = dict(n=len(t), n_kontrol=len(n), net=float(t[f"net{GUN}"].mean()), fazla=float(t[f"fazla{GUN}"].mean()), alt=a["alt"], ust=a["ust"], kontrol=float(n[f"fazla{GUN}"].mean()), kontrol_net=float(n[f"net{GUN}"].mean()),
                    fark=float(t[f"fazla{GUN}"].mean() - n[f"fazla{GUN}"].mean()), kazanan=float((t[f"net{GUN}"] > 0).mean()), ortanca=float(t[f"net{GUN}"].median()), kotu=float(t[f"net{GUN}"].quantile(.1)), en_iyi=float(t["en_iyi"].median()),
                    kayip=float(t["kayip"].mean()), **{f"{a_}{g}": float(t[f"{a_}{g}"].mean()) for a_ in ("net", "fazla") for g in (5, 20)})
    gecti = len(q) == 3 and all(v["n"] >= EN_AZ[d] and v["net"] > 0 and v["fazla"] > 0 and v["fark"] >= .005 for d, v in q.items())
    return dict(ad=AD[k], donem=q, gecti=bool(gecti), zayif=bool(gecti and any(v["alt"] <= 0 for v in q.values())))


def main():
    V = KT.Veri()
    L = sorted(KT.isler(V, V.puanlar(), False), key=lambda a: -int(a[4].sum()))
    if "--hizli" in sys.argv:
        L = L[:5]
    with ProcessPoolExecutor(8) as ex:
        z = pd.DataFrame([e for q in ex.map(_is, [(a, V.xu) for a in L]) for e in q])
    out = {k: ozetle(z, k) for k in AD}
    if "--hizli" in sys.argv:
        print("hızlı deneme:", z.groupby(["k", "donem"]).size().to_dict())
        return z
    CIKTI.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for k, v in out.items():
        print(k, v["ad"], "GEÇTİ" + (" (zayıf)" if v["zayif"] else "") if v["gecti"] else "GEÇMEDİ")
        for d, q in v["donem"].items():
            print(f"  {d:11s} n={q['n']} net {100*q['net']:+.2f} fazla {100*q['fazla']:+.2f} [{100*q['alt']:+.2f}, {100*q['ust']:+.2f}] kontrol {100*q['kontrol']:+.2f} (n={q['n_kontrol']}, net {100*q['kontrol_net']:+.2f}) fark {100*q['fark']:+.2f} | kazanan %{100*q['kazanan']:.0f} ortanca {100*q['ortanca']:+.2f} en kötü %10 {100*q['kotu']:+.1f} en iyi {100*q['en_iyi']:+.1f} kayıp %{100*q['kayip']:.0f} | 5g {100*q['net5']:+.2f}/{100*q['fazla5']:+.2f} 20g {100*q['net20']:+.2f}/{100*q['fazla20']:+.2f}")
    return z


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
