"""Seviye haritasından çıkan planların (seviye_haritasi.planlar) ölçümü. Ön kayıt: kural sonuca bakılmadan yazıldı.

Plan t-1'e kadarki veriyle. tepki: t günü bölgeye değip üstünde yeşil kapanış. tetik: girişin üstünde, 1,2 kat hacimle kapanış; giriş t+1 açılışı; yarısı hedef1, yarısı hedef2, en çok 10 gün, maliyet
dahil. Kontrol, dönemler ve GEÇME şartı kontrol_listesi_testi ile aynı (iki dönemde n>=30, ort R>0, rastgeleden >=0,10 R iyi).
Ana sınav: derecesi 'degmez' olmayan planlar. Çalıştır: python -m olcum.seviye_plan_testi
"""
import json
import sys
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))
import analiz_motoru as M  # noqa: E402
import seviye_haritasi as H  # noqa: E402
from olcum.evren import DOGRULAMA_SON, OLCUM_BAS, donem  # noqa: E402
from olcum.kontrol_listesi_testi import FARK, KONTROL_N, MIN_N, SURE, ozet, sim  # noqa: E402

CIKTI = KOK / "olcum" / "sonuclar" / "seviye_plan.json"


def hisse(s):
    d = M.onbellek_yukle(s)
    if d is None or len(d) < 400:
        return []
    d = M.naif(d)
    d = d[d.index <= DOGRULAMA_SON + pd.Timedelta(days=20)]
    o, h, l, c = (d[k].astype(float).values for k in ("Open", "High", "Low", "Close"))
    v = d["Volume"].astype(float).values
    vo = pd.Series(v).shift(1).rolling(20).mean().values
    idx, atr = d.index, M._atr(d).values
    rng = np.random.default_rng(zlib.crc32(s.encode()))
    gunler = np.arange(max(idx.searchsorted(OLCUM_BAS), 260), len(d) - SURE - 1)
    dn, out = np.array([donem(g) for g in idx]), []
    for t in gunler:
        a = float(atr[t - 1])
        if idx[t] > DOGRULAMA_SON:
            break
        yesil, guclu = c[t] > o[t] and l[t] < c[t - 1], c[t] > c[t - 1] and v[t] >= 1.2 * vo[t]
        if not (yesil or guclu):
            continue
        x = d.iloc[max(0, t - 400):t]
        try:
            pl = H.planlar(H.harita(x, a, M.seviyeler(x, a)))
        except Exception:
            continue
        for kod, p in pl.items():
            if not ((kod == "tepki" and yesil and l[t] <= p["bolge"]["ust"] < c[t]) or (kod == "tetik" and guclu and c[t] > p["giris"])):
                continue
            r, g = sim(o, h, l, c, t + 1, p["zarar_kes"], p["hedef1"], p["hedef2"]), o[t + 1]
            if r is None:
                continue
            u = [(z - g) / a for z in (p["zarar_kes"], p["hedef1"], p["hedef2"])]
            ayni = gunler[(dn[gunler] == dn[t]) & (abs(gunler - t) > SURE)]
            kr = [sim(o, h, l, c, k, *(o[k] + z * atr[k - 1] for z in u)) for k in rng.choice(ayni, min(KONTROL_N, len(ayni)), replace=False)]
            kr = [z for z in kr if z is not None]
            out.append(dict(sembol=s, donem=dn[t], kod=kod, derece=p["derece"], R=r, kontrol_R=float(np.mean(kr)) if kr else np.nan))
    return out


def main():
    with ProcessPoolExecutor() as ex:
        df = pd.DataFrame([e for r in ex.map(hisse, M.bist50()) for e in r])
    ana = df[df["derece"] != "degmez"]
    dnm = {d: {"ana": ozet(ana[ana["donem"] == d]), **{k: ozet(ana[(ana["donem"] == d) & (ana["kod"] == k)]) for k in ("tepki", "tetik")},
               **{k: ozet(df[(df["donem"] == d) & (df["derece"] == k)]) for k in ("uygun", "zayif", "degmez")}}
           for d in ("gelistirme", "dogrulama")}
    gecti = all(z["ana"]["n"] >= MIN_N and z["ana"]["ort_R"] > 0 and z["ana"]["ort_R"] - z["ana"]["kontrol_R"] >= FARK for z in dnm.values())
    out = dict(gecti=bool(gecti), olay=len(df), hisse=int(df["sembol"].nunique()), donemler=dnm)
    CIKTI.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()
