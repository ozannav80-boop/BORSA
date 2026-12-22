"""Hangi seviye kaynağı gerçekten tutuyor? (PLAN.md 51, ön kayıtlı) python -m olcum.kaynak_testi -> olcum/sonuclar/kaynak.json"""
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

CIKTI = KT.SONUC.with_name("kaynak.json")
AD = {"S20": "20 günlük ortalama", "S50": "50 günlük ortalama", "S100": "100 günlük ortalama", "S200": "200 günlük ortalama", "K21": "Kaufman 21", "BBU": "Bollinger üst bandı", "BBL": "Bollinger alt bandı",
      "DONUS": "büyük dönüş (5 mum)", "ARA": "ara dönüş (2 mum)", "HAFTA": "haftalık dönüş", "POC": "en çok işlem gören fiyat", "YIGIN": "hacim yığılması", "YIL": "bir yılın zirvesi / dibi", "TREND": "trend çizgisi",
      "GUN": "son günün en yükseği / düşüğü", "GHAFTA": "geçen haftanın en yükseği / düşüğü", "GAY": "geçen ayın en yükseği / düşüğü", "YUVARLAK": "yuvarlak sayı", "GERI": "geri alma oranı (%38 / 50 / 62)"}
UZAK, YAKIN = 3.0, 0.25


def yuvarlak(p: float) -> list[float]:
    """Gerçek fiyatın iki yanındaki yuvarlak sayılar: 351 -> 350, 400; 34 -> 30, 35; 1.240 -> 1.000, 1.500."""
    a = 10.0 ** np.floor(np.log10(p)) / 2
    return [np.floor(p / a) * a, np.floor(p / a) * a + a]


def adaylar(x: pd.DataFrame, i: int, H: dict, car: float) -> dict[str, list[float]]:
    """i gününün kapanışında bilinen seviyeler, kaynağına göre."""
    r, bas = x.iloc[i], max(0, i - T.PENCERE)
    out = {k: [float(r[k])] for k in ("S20", "S50", "S100", "S200", "K21", "BBU", "BBL")}
    hi, lo = x["High"].to_numpy(), x["Low"].to_numpy()
    for ad, n, (u, a) in (("DONUS", T.PIVOT, ("TEPE", "CUKUR")), ("ARA", T.KUCUK, ("ATEPE", "ACUKUR"))):
        out[ad] = [float(v[k]) for kol, v in ((u, hi), (a, lo)) for k in np.flatnonzero(x[kol].to_numpy()[bas:i - n + 1]) + bas]
    y = T.hacim_yerleri(x, i)
    out["POC"], out["YIGIN"] = [q[0] for q in y if q[2] == "POC"], [q[0] for q in y if q[2] == "YIGIN"]
    out["YIL"] = [float(r["ZIRVE"]), float(r["DIP"])]
    out["TREND"] = [t[0] for t in (T._trend(x, i, "TEPE"), T._trend(x, i, "CUKUR")) if t]
    out["GUN"] = [float(hi[i]), float(lo[i])]
    for ad, (uc, son) in H.items():                                              # tamamlanmış hafta / ay: son satırı i'den büyük olmayan
        k = int(np.searchsorted(son, i, side="right")) - 1
        if ad == "HAFTA":
            w = uc[max(0, k - 103):k + 1]
            m = [j for j in range(2, len(w) - 2)]
            out["HAFTA"] = [float(w[j, 0]) for j in m if w[j, 0] == w[j - 2:j + 3, 0].max()] + [float(w[j, 1]) for j in m if w[j, 1] == w[j - 2:j + 3, 1].min()]
        elif k >= 0:
            out[ad] = [float(uc[k, 0]), float(uc[k, 1])]
    out["YUVARLAK"] = [v / car for v in yuvarlak(float(r["Close"]) * car)]
    z, d = hi[max(0, i - 59):i + 1].max(), lo[max(0, i - 59):i + 1].min()
    out["GERI"] = [float(z - (z - d) * o) for o in (.382, .5, .618)]
    return out


def _is(a) -> list[dict]:
    s, d, car, sup, uye, *_ = a
    x = T.hazirla(d)
    h, l, c, at, sp, ca = (*(x[k].to_numpy() for k in ("High", "Low", "Close", "ATR")), sup.to_numpy(), car.to_numpy())
    H = {}
    for ad, p in (("HAFTA", "W-FRI"), ("GHAFTA", "W-FRI"), ("GAY", "M")):
        g = pd.Series(np.arange(len(x)), index=x.index.to_period(p)).groupby(level=0).agg(["min", "max"]).to_numpy()
        H[ad] = (np.array([[h[a_:b_ + 1].max(), l[a_:b_ + 1].min()] for a_, b_ in g]), g[:, 1])
        H[ad] = (H[ad][0][:-1], H[ad][1][:-1])                                    # son dönem bitmemiş olabilir
    rng = np.random.default_rng(zlib.crc32(s.encode()))
    gun, sev = [], {}
    for i in range(260, len(x) - KT.SURE - 1, 5):
        if uye[i] and not sp[i + 1:i + KT.SURE + 1].any():
            gun.append(i)
            sev[i] = {}
            for ad, v in adaylar(x, i, H, ca[i]).items():
                u = np.array([q for q in v if np.isfinite(q)]) - c[i]
                for yn in (1, -1):
                    m = yn * u / at[i]
                    m = m[(m >= YAKIN) & (m <= UZAK)]
                    if len(m):
                        sev[i][ad, yn] = float(m.min())
    dn = np.array([KT.donem(x.index[i]) for i in gun])
    out, dizin = [], {}
    for n, i in enumerate(gun):
        for k in sev[i]:
            dizin.setdefault((dn[n], k), []).append(i)
    for n, i in enumerate(gun):
        for (ad, yn), u in sev[i].items():
            hav = dizin[dn[n], (ad, yn)]
            for tur, m in (("gercek", u), ("sahte", sev[hav[rng.integers(len(hav))]][ad, yn])):
                f = c[i] + yn * m * at[i]
                z = _izle(h, l, c, i, yn, f, f, at[i])
                if z >= 0:
                    out.append(dict(kaynak=ad, donem=dn[n], tur=tur, dondu=z == 0))
    return out


def main():
    V = KT.Veri()
    L = sorted(KT.isler(V, V.puanlar(), False), key=lambda a: -int(a[4].sum()))
    with ProcessPoolExecutor() as ex:
        d = pd.DataFrame([e for q in ex.map(_is, L) for e in q])
    g = d.groupby(["kaynak", "donem", "tur"])["dondu"].agg(["mean", "size"])
    out = {}
    for k in AD:
        q = {dn: dict(gercek=float(g.loc[(k, dn, "gercek"), "mean"]), sahte=float(g.loc[(k, dn, "sahte"), "mean"]), n=int(g.loc[(k, dn, "gercek"), "size"])) for dn in KT.DN if (k, dn, "gercek") in g.index and (k, dn, "sahte") in g.index}
        out[k] = dict(ad=AD[k], donem=q, gecti=bool(len(q) == 3 and all(z["n"] >= 300 and z["gercek"] - z["sahte"] >= .02 for z in q.values())))
    CIKTI.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for k, v in sorted(out.items(), key=lambda q: -min((z["gercek"] - z["sahte"] for z in q[1]["donem"].values()), default=-1)):
        print(f"{v['ad']:38s}", "GEÇTİ " if v["gecti"] else "      ", "  ".join(f"{100 * z['gercek']:.1f}/{100 * z['sahte']:.1f} ({100 * (z['gercek'] - z['sahte']):+.1f}) n={z['n']}" for z in v["donem"].values()))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
