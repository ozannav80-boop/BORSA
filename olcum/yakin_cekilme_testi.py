"""Yakındaki ara desteğe geri çekilme planı kazandırıyor mu? (PLAN.md 54, ön kayıtlı)

python -m olcum.yakin_cekilme_testi       T12b: plan 10 işlem günü geçerli
python -m olcum.yakin_cekilme_testi 1     T12: plan yalnız ertesi gün geçerli (ilk deneme)
"""
from __future__ import annotations

import json
import sys
import zlib
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

import olcum.kurum_testi as KT
from kurum import karar as KR
from kurum import teknik as T

CIKTI = KT.SONUC.with_name("yakin_cekilme.json")
BEKLE_GUN = 10


def plan_dun(x: pd.DataFrame, i: int) -> dict | None:
    """i. günün kapanışında bilinen plan (yalnız geçmiş)."""
    dr, ds, _ = T.seviyeler(x, i, T.ESIK[T.SURUM][0])
    return T.yakin_cekilme(float(x["Close"].iloc[i]), float(x["ATR"].iloc[i]), dr, ds)


def gecerli_plan(x: pd.DataFrame, i: int, sure: int, planlar: dict) -> dict | None:
    """i. gün hâlâ geçerli olan en son plan: son `sure` günde kurulmuş, arada stop altında kapanış ya da ilk hedef görülmemiş. planlar: hesaplananları saklar."""
    h, c = x["High"].to_numpy(), x["Close"].to_numpy()
    for k in range(i - 1, max(i - 1 - sure, 0), -1):
        if k not in planlar:
            planlar[k] = plan_dun(x, k)
        p = planlar[k]
        if p and not (c[k + 1:i] <= p["stop"]).any() and not (h[k + 1:i] >= p["h1"]).any():
            return p
    return None


def _is(arg):
    T.SURUM = 2
    (s, d, car, sup, uye, pn, _), sure = arg
    x = T.hazirla(d)
    o, h, l, c, a = (x[k].to_numpy() for k in ("Open", "High", "Low", "Close", "ATR"))
    car, sup, s20, rsi = car.to_numpy(), sup.to_numpy(), x["S20"].to_numpy(), x["RSI"].to_numpy()
    dn = np.array([KT.donem(t) for t in x.index])
    rng = np.random.default_rng(zlib.crc32(s.encode()))
    ol = np.array([i for i in range(260, len(x) - KT.SURE - 1) if uye[i]])
    out, sakla = [], {}
    for i in ol:
        if not c[i] > o[i] or (c[i] - s20[i]) / a[i] > KR.UZAMA_ATR or rsi[i] >= KR.RSI_SICAK or sup[i + 1:i + KT.SURE + 1].any() or T.yon(x, i)[0] < 1:
            continue
        p = gecerli_plan(x, i, sure, sakla)
        if not p or not l[i] <= p["giris"] < c[i] or p["h1"] <= c[i]:
            continue
        m = .004 * c[i]
        if (.5 * (p["h1"] + p["h2"]) - c[i] - m) / (c[i] - p["stop"] + m) < T.RO_MIN:
            continue
        r = KT.sim(o, h, l, c, car, i + 1, p["stop"], p["h1"], p["h2"])
        if not r:
            continue
        u, kr = [(z - o[i + 1]) / a[i] for z in (p["stop"], p["h1"], p["h2"])], []
        aday = ol[(dn[ol] == dn[i]) & (abs(ol - i) > KT.SURE)]
        for q in rng.choice(aday, min(KT.KONTROL_N, len(aday)), replace=False) if len(aday) else []:
            if not sup[q + 1:q + KT.SURE + 1].any():
                z = KT.sim(o, h, l, c, car, q + 1, *(o[q + 1] + w * a[q] for w in u))
                if z:
                    kr.append(z[1])
        out.append(dict(sembol=s, tarih=x.index[i], donem=dn[i], guc=pn[i], net=r[0], R=r[1], kontrol=np.mean(kr) if kr else np.nan))
    return out


def tablo(t: pd.DataFrame) -> dict:
    out = {}
    for d in KT.DN:
        q = t[(t["donem"] == d) & t["kontrol"].notna()]
        k, z = q.loc[q["net"] > 0, "net"].sum(), -q.loc[q["net"] < 0, "net"].sum()
        out[d] = dict(**KT.ozet(q["R"], q["tarih"]), kontrol=float(q["kontrol"].mean()), isabet=float((q["net"] > 0).mean()), net=float(q["net"].mean()), kar_carpani=float(k / z) if z else None) if len(q) else dict(n=0)
    return out


def main(sure: int = BEKLE_GUN):
    V = KT.Veri()
    v1 = json.loads(KT.SONUC.read_text(encoding="utf-8"))
    L = sorted(KT.isler(V, V.puanlar(), v1["t2"]["gecti"]), key=lambda a: -int(a[4].sum()))
    with ProcessPoolExecutor() as ex:
        t = pd.DataFrame([e for q in ex.map(_is, [(a, sure) for a in L]) for e in q])
    g = t[t["guc"].astype(float) >= KR.GUCLU]
    out = dict(kapili=tablo(g), kapisiz=tablo(t))
    k = out["kapili"]
    out["yeterli"] = bool(all(k[d]["n"] >= 30 for d in KT.DN))
    out["gecti"] = bool(out["yeterli"] and all(k[d]["ort"] > 0 and k[d]["ort"] - k[d]["kontrol"] >= .10 for d in KT.DN))
    out["hukum"] = "GEÇTİ" if out["gecti"] else "GEÇMEDİ" if out["yeterli"] or any(k[d]["n"] >= 30 and (k[d]["ort"] <= 0 or k[d]["ort"] - k[d]["kontrol"] < .10) for d in KT.DN) else "KARAR VERİLEMEZ"
    eski = json.loads(CIKTI.read_text(encoding="utf-8")) if CIKTI.exists() else {}
    eski = eski if "t12" in eski or "t12b" in eski else {}
    out = {**eski, "t12" if sure == 1 else "t12b": out}
    CIKTI.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    out = out["t12" if sure == 1 else "t12b"]
    print("süre", sure, "hüküm", out["hukum"])
    for ad in ("kapili", "kapisiz"):
        for d in KT.DN:
            print(ad, d, {a: round(b, 3) if isinstance(b, float) else b for a, b in out[ad][d].items()})


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(int(sys.argv[1]) if len(sys.argv) > 1 else BEKLE_GUN)
