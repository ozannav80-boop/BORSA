"""Güç sınıfları gerçekten daha iyi mi tutuyor? Ön kayıt: sınıflar, ağırlıklar ve kural sonuçtan önce yazıldı.

Her hissede 5 günde bir harita çıkarılır. 0,15-1,5 ATR uzaktaki her bölge için: 10 gün içinde değerse, değdiği günden sonra 10 gün içinde
1 ATR ters yöne giderse TUTTU, bölgenin 0,25 ATR ötesinde kapanırsa KIRILDI, ikisi de olmazsa sayılmaz. Rastgele: aynı gün, aynı genişlikte, rastgele
uzaklıkta uydurma bölge. GEÇME: 'Çok güçlü' sınıf iki dönemde de rastgeleden en az 5 puan fazla tutmalı. Son sınav dönemine bakılmaz.
Çalıştır: python -m olcum.seviye_haritasi_testi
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

CIKTI = KOK / "olcum" / "sonuclar" / "seviye_haritasi.json"
ADIM, SURE = 5, 10


def sonuc(h, l, c, t, alt, ust, destek, a):
    """True tuttu, False kırıldı, None değmedi ya da sonuçsuz."""
    if not destek:                                        # direnç: fiyatı aynala
        h, l, c, alt, ust = -l, -h, -c, -ust, -alt
    i = next((i for i in range(t + 1, t + 1 + SURE) if l[i] <= ust), None)
    if i is None:
        return None
    if c[i] < alt - 0.25 * a:
        return False
    for j in range(i + 1, i + 1 + SURE):
        if h[j] >= ust + a:
            return True
        if c[j] < alt - 0.25 * a:
            return False
    return None


def hisse(s):
    d = M.onbellek_yukle(s)
    if d is None or len(d) < 400:
        return []
    d = M.naif(d)
    d = d[d.index <= DOGRULAMA_SON + pd.Timedelta(days=40)]
    h, l, c = (d[k].astype(float).values for k in ("High", "Low", "Close"))
    atr, rng, out = M._atr(d).values, np.random.default_rng(zlib.crc32(s.encode())), []
    for t in range(max(d.index.searchsorted(OLCUM_BAS), 260), len(d) - 2 * SURE - 2, ADIM):
        if d.index[t] > DOGRULAMA_SON:
            break
        x, a = d.iloc[max(0, t - 399):t + 1], float(atr[t])
        try:
            m = H.harita(x, a, M.seviyeler(x, a))
        except Exception:
            continue
        dn = donem(d.index[t])
        for yon in ("destek", "direnc"):
            for b in m[yon]:
                if not 0.15 <= b["uzak"] <= 1.5:
                    continue
                r = sonuc(h, l, c, t, b["alt"], b["ust"], yon == "destek", a)
                u, g = rng.uniform(0.15, 1.5) * a, b["ust"] - b["alt"]
                q = (c[t] - u - g, c[t] - u) if yon == "destek" else (c[t] + u, c[t] + u + g)
                out.append((dn, yon, b["tur"], b["guc"], r, sonuc(h, l, c, t, *q, yon == "destek", a)))
    return out


def main():
    with ProcessPoolExecutor() as ex:
        df = pd.DataFrame([e for r in ex.map(hisse, M.bist50()) for e in r], columns=["donem", "yon", "tur", "guc", "r", "k"])
    ob = lambda z: {"n": int(z["r"].notna().sum()), "tuttu": round(float(z["r"].dropna().astype(float).mean()), 3),
                    "rastgele": round(float(z["k"].dropna().astype(float).mean()), 3)}
    dnm = {d: {**{g: ob(df[(df.donem == d) & (df.guc == g)]) for _, g in H.SINIF}, **{t: ob(df[(df.donem == d) & (df.tur == t)]) for t in ("ANA", "ARA")},
               **{y: ob(df[(df.donem == d) & (df.yon == y)]) for y in ("destek", "direnc")}} for d in ("gelistirme", "dogrulama")}
    gecti = all(z["Çok güçlü"]["tuttu"] - z["Çok güçlü"]["rastgele"] >= 0.05 for z in dnm.values())
    out = dict(gecti=bool(gecti), donemler=dnm)
    CIKTI.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()
