"""Analist yorumu planları son bir yılda ne kadar tuttu? Kaba SAYIM (ön kayıtlı test değil, geçme şartı yok; asıl kanıt canlı defter).

Son ~250 işlem gününde 10 günde bir, BIST 50'nin her hissesi için plan o günkü veriyle (o günkü gerçek fiyat ölçeğinde) yeniden yazılır;
sonuç kuralı canlı defterle aynı (analist_defteri.sonuc). Karşılaştırma: her plan için aynı hissede 20 rastgele gün, aynı oransal uzaklık.
Sınır: tek yıl, bugünkü BIST 50 listesi, planlar üst üste biniyor. Kullanım: python -m olcum.analist_sayim
"""
import json
import sys
import zlib
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from pathlib import Path

import numpy as np

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))
CIKTI = KOK / "olcum" / "sonuclar" / "analist_sayim.json"
ADIM, GERI, RASTGELE = 10, 250, 20
_V = None


def _kur(v):
    global _V
    _V = v


def o_gunku(ham, d, t):
    """t'ye kadarki düzeltilmiş veri, t günündeki gerçek fiyat ölçeğinde (sonraki temettü/bedelsiz geri alınır)."""
    x = d.loc[:t].copy()
    x[["Open", "High", "Low", "Close"]] *= float(ham["Close"].loc[t]) / float(x["Close"].iloc[-1])
    return x


def gun(t):
    import analist_yorum as Y
    import analiz_motoru as M
    from olcum.analist_defteri import ENDEKS, sonuc
    e = _V[ENDEKS][1]
    ev = {s: o_gunku(r, d, t) for s, (r, d) in _V.items() if s != ENDEKS and t in d.index and t in r.index and len(d.loc[:t]) > 60}
    plan, rast = [], []
    for s, x in ev.items():
        a = M.analiz_et(s, x, e.loc[:t], ev, benzer=False)
        y = Y.olustur(a, _V[s][0].loc[:t]) if a else None
        p = (y or {}).get("plan")
        if not p:
            continue
        d = _V[s][1]
        c = d["Close"]
        r = lambda g, k: dict(veri_gunu=g, fiyat=a.fiyat * k, giris=p["giris"] * k, zarar_kes=p["stop"] * k, hedef=p["hedef"] * k)
        plan.append(sonuc(r(t, 1.0), d)["durum"])
        rng = np.random.default_rng(zlib.crc32(f"{s}{t}".encode()))
        for b in rng.choice(np.arange(max(60, len(d) - GERI - 25), len(d) - 20), RASTGELE, replace=False):
            rast.append(sonuc(r(d.index[b], float(c.iloc[b]) / a.fiyat), d)["durum"])
    return plan, rast


def ozet(durumlar):
    b = [z for z in durumlar if z in ("hedef", "zarar_kes", "sure")]
    return {"n": len(b), **{k: round(b.count(k) / len(b), 3) if b else None for k in ("hedef", "zarar_kes", "sure")}}


def main():
    from olcum.analist_defteri import ENDEKS, taze_veri
    from olcum.gunluk_defter import _simdi
    v = taze_veri(_simdi())
    if ENDEKS not in v:
        print("Taze veri alınamadı; dosya değiştirilmedi.")
        return
    i = v[ENDEKS][1].index
    gunler = list(i[range(len(i) - 21, len(i) - 21 - GERI, -ADIM)])
    with ProcessPoolExecutor(8, initializer=_kur, initargs=(v,)) as p:
        z = list(p.map(gun, gunler))
    out = {"ilk": f"{min(gunler):%Y-%m-%d}", "son": f"{max(gunler):%Y-%m-%d}", "gun": len(gunler),
           "plan": ozet([x for a, _ in z for x in a]), "rastgele": ozet([x for _, b in z for x in b]),
           "uretim": f"{datetime.now():%Y-%m-%d}", "not": "Kaba sayım, ön kayıtlı test değil. Yatırım tavsiyesi değildir."}
    CIKTI.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()
