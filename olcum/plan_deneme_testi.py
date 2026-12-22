"""Plan kuralında iki deneme: zayıf direnci orana katmak (T14) ve stopu bölgenin dışına almak (T15). PLAN.md 56-57, ön kayıtlı -> RAPOR_46.

python -m olcum.plan_deneme_testi [--hizli]
Bugünkü kural da aynı betikte yeniden ölçülür; RAPOR_40 ile aynı işlem sayısını ve sonucu vermelidir (betiğin sağlaması).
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

CIKTI = KT.SONUC.with_name("plan_deneme.json")
AD = {"mevcut": "Bugünkü kural", "ara": "T14: zayıf direnç orana katılır", "disi": "T15: stop bölgenin dışında"}
PAY, EN_UZAK = 0.25, 3.0


def stop_disari(stop: float, giris: float, a: float, bolgeler: list[dict]) -> float | None:
    """Stop bir bölgenin içindeyse alt kenarın 0,25 ATR altına iner (en çok iki kez). 3 ATR'den uzaksa None: plan yok."""
    for _ in range(2):
        b = next((z for z in bolgeler if z["alt"] < stop <= z["ust"] < giris), None)
        if b is None:
            break
        stop = b["alt"] - PAY * a
    return stop if giris - stop <= EN_UZAK * a else None


def dunku(x: pd.DataFrame, i: int) -> dict:
    """i. günün kapanışında bilinen haritadan üç kuralın planları: {kural: {yukari, cekilme}}."""
    dr, ds, _ = T.seviyeler(x, i, T.ESIK[T.SURUM][0])
    orta = T.ESIK[T.SURUM][1]
    a = float(x["ATR"].iloc[i])
    p = T.planlar(x, i, [b for b in dr if b["puan"] >= orta], [b for b in ds if b["puan"] >= orta])
    p.pop("asagi", None)
    if p["yukari"]["bolge"] is None:
        p.pop("yukari")
    ara, disi = {}, {}
    for k, q in p.items():
        h1, h2, _ = T._hedefler(q["giris"], a, dr)
        ara[k] = {**q, "h1": h1, "h2": h2}
        z = stop_disari(q["stop"], q["giris"], a, dr + ds)
        if z is not None:
            disi[k] = {**q, "stop": z, "degisti": z != q["stop"]}
    return dict(mevcut=p, ara=ara, disi=disi)


def tetik(x: pd.DataFrame, i: int, planlar: dict) -> dict | None:
    """i. gün, dünkü planlardan biri çalıştı ve oranı yeterli mi (karar.tetik ve karar.karar ile aynı koşullar)."""
    r, c0 = x.iloc[i], float(x["Close"].iloc[i - 1])
    g = float(r["Close"])
    hk = float(r["HK"]) if np.isfinite(r["HK"]) else 0.0
    kod = "yukari" if "yukari" in planlar and c0 <= planlar["yukari"]["giris"] < g and hk >= T.HACIM_KAT else \
        "cekilme" if "cekilme" in planlar and r["Low"] <= planlar["cekilme"]["giris"] < g and g > r["Open"] else None
    if kod is None:
        return None
    p, m = planlar[kod], .004 * g
    if p["h1"] <= g or (.5 * (p["h1"] + p["h2"]) - g - m) / (g - p["stop"] + m) < T.RO_MIN:
        return None
    return {**p, "kod": kod}


def _is(arg):
    T.SURUM = 2
    s, d, car, sup, uye, pn, _ = arg
    x = T.hazirla(d)
    o, h, l, c, a, s20, rsi = (x[k].to_numpy() for k in ("Open", "High", "Low", "Close", "ATR", "S20", "RSI"))
    car, sup = car.to_numpy(), sup.to_numpy()
    dn = np.array([KT.donem(t) for t in x.index])
    ol = np.array([i for i in range(260, len(x) - KT.SURE - 1) if uye[i]])
    out = []
    for i in ol:
        if pn[i] is None or pn[i] < KR.GUCLU or (c[i] - s20[i]) / a[i] > KR.UZAMA_ATR or rsi[i] >= KR.RSI_SICAK or sup[i + 1:i + KT.SURE + 1].any() or T.yon(x, i)[0] < 1:
            continue
        aday = ol[(dn[ol] == dn[i]) & (abs(ol - i) > KT.SURE)]
        for ad, pl in dunku(x, i - 1).items():
            p = tetik(x, i, pl)
            r = p and KT.sim(o, h, l, c, car, i + 1, p["stop"], p["h1"], p["h2"])
            if not r:
                continue
            u, kr = [(z - o[i + 1]) / a[i] for z in (p["stop"], p["h1"], p["h2"])], []
            rng = np.random.default_rng(zlib.crc32(f"{s}{i}".encode()))           # üç kural aynı rastgele günlerle kıyaslanır
            for q in rng.choice(aday, min(KT.KONTROL_N, len(aday)), replace=False) if len(aday) else []:
                if not sup[q + 1:q + KT.SURE + 1].any():
                    z = KT.sim(o, h, l, c, car, q + 1, *(o[q + 1] + w * a[q] for w in u))
                    if z:
                        kr.append(z[1])
            out.append(dict(kural=ad, sembol=s, tarih=x.index[i], donem=dn[i], kod=p["kod"], net=r[0], R=r[1], kontrol=np.mean(kr) if kr else np.nan, degisti=bool(p.get("degisti"))))
    return out


def tablo(t: pd.DataFrame) -> dict:
    out = {}
    for d in KT.DN:
        q = t[(t["donem"] == d) & t["kontrol"].notna()]
        out[d] = dict(**KT.ozet(q["R"], q["tarih"]), kontrol=float(q["kontrol"].mean()), isabet=float((q["net"] > 0).mean()), net=float(q["net"].mean())) if len(q) else dict(n=0)
    return out


def hukum(yeni: dict, eski: dict) -> dict:
    """PLAN.md 56-57'deki şartın kendisi."""
    if not all(yeni[d]["n"] >= 30 for d in KT.DN):
        return dict(plan_degisir=False, al_yazar=False, hukum="KARAR VERİLEMEZ (işlem az)")
    plan = all(yeni[d]["ort"] >= eski[d]["ort"] + .05 and yeni[d]["ort"] >= yeni[d]["kontrol"] for d in KT.DN)
    al = all(yeni[d]["ort"] > 0 and yeni[d]["ort"] - yeni[d]["kontrol"] >= .10 for d in KT.DN)
    return dict(plan_degisir=bool(plan), al_yazar=bool(al), hukum="GEÇTİ" if plan else "GEÇMEDİ")


def main(hizli: bool = False):
    V = KT.Veri()
    L = sorted(KT.isler(V, V.puanlar(), json.loads(KT.SONUC.read_text(encoding="utf-8"))["t2"]["gecti"]), key=lambda a: -int(a[4].sum()))
    with ProcessPoolExecutor(12) as ex:
        t = pd.DataFrame([e for q in ex.map(_is, L[:5] if hizli else L) for e in q])
    out = {k: tablo(t[t["kural"] == k]) for k in AD}
    out["sonuc"] = {k: hukum(out[k], out["mevcut"]) for k in ("ara", "disi")}
    e = t[(t["kural"] == "disi") & t["degisti"]].merge(t[t["kural"] == "mevcut"], on=["sembol", "tarih"], suffixes=("", "_eski"))
    out["ayni_islem"] = {d: dict(n=int(len(q)), yeni=float(q["R"].mean()), eski=float(q["R_eski"].mean())) for d, q in e.groupby("donem")}
    for k in AD:
        for d in KT.DN:
            print(k, d, {a: round(b, 3) if isinstance(b, float) else b for a, b in out[k][d].items()})
    print(out["sonuc"], out["ayni_islem"])
    if not hizli:
        CIKTI.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        t.to_parquet(KT.TEMEL / "plan_deneme.parquet")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main("--hizli" in sys.argv)
