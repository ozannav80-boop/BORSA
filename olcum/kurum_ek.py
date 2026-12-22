"""KURUM ek ölçümleri (PLAN.md 49, ön kayıtlı): T7 benzer günler + iki tarif (haftalık mum ve tutma süresi; yıl yıl R).

python -m olcum.kurum_ek   ->  olcum/sonuclar/kurum_ek.json. Tariflerden motora ayar alınmaz.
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
from olcum.evren import donem
from olcum.maliyet import net_getiri

CIKTI = KT.SONUC.with_name("kurum_ek.json")
OLCU = ["s200", "uzama", "rsi", "atr", "goreli", "hacim", "yer"]
SURELER = (10, 20, 40)
KOMSU, SINAV = 200, ("dogrulama", "son_sinav")


def olculer(x: pd.DataFrame, xu: pd.Series) -> pd.DataFrame:
    """Yedi ölçü; her satır yalnız o güne kadarki veriyi kullanır."""
    c = x["Close"]
    e = xu.reindex(x.index, method="ffill")
    tz, dz = x["High"].rolling(60).max(), x["Low"].rolling(60).min()
    return pd.DataFrame({"s200": c / x["S200"] - 1, "uzama": (c - x["S20"]) / x["ATR"], "rsi": x["RSI"], "atr": x["ATR"] / c, "goreli": c / c.shift(60) - e / e.shift(60),
                         "hacim": np.log(x["Volume"].replace(0, np.nan) / x["Volume"].shift(1).rolling(20).mean()), "yer": (c - dz) / (tz - dz)})


def _benzer_satir(arg):
    s, d, car, sup, uye, xu = arg
    x = T.hazirla(d)
    f = olculer(x, xu["Close"])
    o, c, k, sp = x["Open"].to_numpy(), x["Close"].to_numpy(), car.to_numpy(), sup.to_numpy()
    out = []
    for i in range(260, len(x) - KT.SURE - 1, 5):
        if uye[i] and not sp[i + 1:i + KT.SURE + 1].any():
            g = float(net_getiri(o[i + 1], c[i + KT.SURE], k[i + 1], k[i + KT.SURE])) - KT.xu_getiri(xu, x.index[i + 1], x.index[i + KT.SURE])
            out.append({"sembol": s, "tarih": x.index[i], "donem": donem(x.index[i]), "y": float(g > 0), **f.iloc[i].to_dict()})
    return out


def benzer(d: pd.DataFrame) -> dict:
    d = d.replace([np.inf, -np.inf], np.nan).dropna()
    g = d[d["donem"] == "gelistirme"]
    m, s = g[OLCU].mean(), g[OLCU].std()
    A, ya = ((g[OLCU] - m) / s).to_numpy(), g["y"].to_numpy()
    taban, out = float(ya.mean()), {}
    for dn in SINAV:
        z = d[d["donem"] == dn]
        B, y = ((z[OLCU] - m) / s).to_numpy(), z["y"].to_numpy()
        p = np.concatenate([ya[np.argpartition(((b[:, None, :] - A[None]) ** 2).sum(axis=2), KOMSU, axis=1)[:, :KOMSU]].mean(axis=1) for b in np.array_split(B, max(1, len(B) // 200))])
        q = pd.qcut(p, 10, labels=False, duplicates="drop")
        t = pd.DataFrame(dict(q=q, p=p, y=y)).groupby("q").agg(n=("p", "size"), p=("p", "mean"), y=("y", "mean"))
        out[dn] = dict(n=len(z), brier=float(((p - y) ** 2).mean()), brier_taban=float(((taban - y) ** 2).mean()), sapma=float((abs(t["p"] - t["y"]) * t["n"]).sum() / t["n"].sum()),
                       kutular=t.round(3).values.tolist())
    return dict(gelistirme_n=len(g), taban=taban, donemler=out, gecti=bool(all(v["brier"] < v["brier_taban"] and v["sapma"] <= .05 for v in out.values())))


def _sureli(a):
    """hisse_isi'nin AL kısmı, kararlar bir kez hesaplanıp üç tutma süresinde. 20 gün, kayıtlı sonuçla aynı çıkmalıdır (denetlenir)."""
    s, d, car, sup, uye, pn, _ = a
    x = T.hazirla(d)
    o, h, l, c, car, sup = x["Open"].to_numpy(), x["High"].to_numpy(), x["Low"].to_numpy(), x["Close"].to_numpy(), car.to_numpy(), sup.to_numpy()
    at, idx = x["ATR"].to_numpy(), x.index
    dn, kar, once = np.array([donem(t) for t in idx]), {}, (None, None)
    for i in range(260, len(x) - min(SURELER) - 1):
        if uye[i]:
            ok = T.oku(x, i)
            dun = once[1] if once[0] == i - 1 else T.oku(x, i - 1)
            once = (i, ok)
            k = KR.karar(ok, dun, pn[i])
            if k["karar"] == "AL":
                kar[i] = k["plan"]
    out = []
    for sure in SURELER:
        KT.SURE = sure
        rng = np.random.default_rng(zlib.crc32(s.encode()))
        olabilir = np.array([i for i in range(260, len(x) - sure - 1) if uye[i]])
        for i, p in kar.items():
            if i >= len(x) - sure - 1 or sup[i + 1:i + sure + 1].any():
                continue
            r = KT.sim(o, h, l, c, car, i + 1, p["stop"], p["h1"], p["h2"])
            if r:
                u = [(z - o[i + 1]) / at[i] for z in (p["stop"], p["h1"], p["h2"])]
                aday = olabilir[(dn[olabilir] == dn[i]) & (abs(olabilir - i) > sure)]
                kr = []
                for q in rng.choice(aday, min(KT.KONTROL_N, len(aday)), replace=False) if len(aday) else []:
                    if not sup[q + 1:q + sure + 1].any():
                        z = KT.sim(o, h, l, c, car, q + 1, *(o[q + 1] + w * at[q] for w in u))
                        if z:
                            kr.append(z[1])
                out.append(dict(sure=sure, sembol=s, tarih=idx[i], donem=dn[i], R=r[1], kontrol=np.mean(kr) if kr else np.nan))
    KT.SURE = 20
    return out


def haftalik(a):
    """Aynı girdinin haftalık hali: hafta kapanışı, o haftanın son günündeki üyelik ve puan."""
    s, d, car, sup, uye, pn, _ = a
    h = d.index.to_period("W-FRI")
    w = d.groupby(h).agg({"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"})
    son = pd.Series(np.arange(len(d)), index=h).groupby(level=0).last().to_numpy()
    w.index = d.index[son]
    return s, w, pd.Series(car.to_numpy()[son], index=w.index), pd.Series(pd.Series(sup.to_numpy(), index=h).groupby(level=0).any().to_numpy(), index=w.index), np.asarray(uye)[son], [pn[i] for i in son], None


def ozet(al: pd.DataFrame) -> dict:
    return {d: dict(n=int((al["donem"] == d).sum()), R=float(al.loc[al["donem"] == d, "R"].mean()), kontrol=float(al.loc[al["donem"] == d, "kontrol"].mean())) for d in KT.DN}


def main():
    V = KT.Veri()
    puan = V.puanlar()
    L = list(KT.isler(V, puan, json.loads(KT.SONUC.read_text(encoding="utf-8"))["t2"]["gecti"]))
    out: dict = {}
    with ProcessPoolExecutor(initializer=KT.v1) as ex:
        b = pd.DataFrame([r for q in ex.map(_benzer_satir, [(a[0], a[1], a[2], a[3], a[4], V.xu) for a in L]) for r in q])
        out["t7"] = benzer(b)
        print("T7", json.dumps(out["t7"]), flush=True)
        al = {"haftalık mum": pd.DataFrame([r for q in ex.map(KT.hisse_isi, [haftalik(a) for a in L]) for r in q[0]])}
        sr = pd.DataFrame([r for q in ex.map(_sureli, L) for r in q])
    e = pd.read_parquet(KT.TEMEL / "kurum_al.parquet")
    yeni, esk = (z.sort_values(["sembol", "tarih"]).reset_index(drop=True) for z in (sr[sr["sure"] == 20], e))
    assert len(yeni) == len(esk) and np.allclose(yeni["R"], esk["R"]) and np.allclose(yeni["kontrol"], esk["kontrol"], equal_nan=True), "20 günlük sonuç kayıtla aynı değil"
    al |= {f"en çok {n} gün": sr[sr["sure"] == n] for n in (10, 40)}
    out["tarif"] = {k: ozet(v) for k, v in al.items()}
    out["yil"] = {str(y): dict(n=len(g), R=float(g["R"].mean()), kontrol=float(g["kontrol"].mean())) for y, g in e.groupby(e["tarih"].dt.year)}
    CIKTI.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "t7"}, ensure_ascii=False))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
