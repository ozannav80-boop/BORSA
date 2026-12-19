"""DUZELTME.md E tablosu: gösterilen seviye ve alım yerlerinin kalitesi (31 hisse × son 250 gün, ölçüm önbelleği).

Kullanım: python -m olcum.seviye_karnesi [--ad yeni]  → olcum/sonuclar/seviye_karnesi_<ad>.json
Ölçülen: en geniş bölge ve uzaklık ihlalleri, alım yerine 10 iş gününde gelme, seviyeye değince 5 günde 1 ATR dönme
(aynı gün, aynı uzaklıkta rastgele seviyeyle yan yana). Sonuca bakılarak eşik ayarlanmaz.
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))
_EV = _E = None


def tepki(h, l, i, p, yon, atr, pencere=10, sure=5):
    """i gününden sonra pencere içinde p'ye değerse, o günden itibaren sure günde lehte 1 ATR mi önce, aleyhte 1 ATR mi?
    yon=+1 destek. Dönüş: None (değmedi) / 1 / 0. Değme günü yalnız aleyhte sayılır (temkinli)."""
    n = len(h)
    for j in range(i + 1, min(i + 1 + pencere, n)):
        if (l[j] <= p) if yon > 0 else (h[j] >= p):
            for k in range(j, min(j + sure + 1, n)):
                if (l[k] <= p - atr) if yon > 0 else (h[k] >= p + atr):
                    return 0
                if k > j and ((h[k] >= p + atr) if yon > 0 else (l[k] <= p - atr)):
                    return 1
            return 0 if j + sure < n else None
    return None


def hisse(args):
    global _EV, _E
    sembol, gun = args
    import analiz_motoru as AM
    if _EV is None:
        _EV, _E = AM.evren_yukle(canli=False), AM.onbellek_yukle("XU100.IS", canli=False)
    d = _EV[sembol]
    h, l = d["High"].to_numpy(float), d["Low"].to_numpy(float)
    rng = np.random.default_rng(sum(map(ord, sembol)))
    s = dict(analiz=0, seviye=0, genis=0, uzak=0, alim=0, alim_uzak=0, dayanaksiz=0, alim_pencere=0, alim_geldi=0, tepki_n=0,
             tepki=0, ras_n=0, ras=0, net_ro_alti=0, iptal_ustte=0, destek_yok=0, direnc_yok=0, iki_kapi_yok=0)
    karar = {}
    uzakliklar = []
    for i in range(len(d) - gun, len(d)):
        a = AM.analiz_et(sembol, d, _E, _EV, tarih=d.index[i], benzer=False)
        if a is None:
            continue
        s["analiz"] += 1
        k = a.karar
        karar[k["giris"]] = karar.get(k["giris"], 0) + 1
        sv, c, at = a.seviyeler, a.fiyat, a.atr
        s["destek_yok"] += not sv["destekler"]
        s["direnc_yok"] += not sv["direncler"]
        s["iptal_ustte"] += bool(k.get("iptal_uzun") and k["iptal_uzun"] >= c)
        for yon, liste in ((1, sv["destekler"]), (-1, sv["direncler"])):
            for b in liste:
                p = b.get("ana", b["ust"] if yon > 0 else b["alt"])
                s["seviye"] += 1
                s["genis"] += b["ust"] - b["alt"] > 0.6 * at + 0.011 * max(1, c / 100)
                s["uzak"] += abs(p - c) > min(3 * at, 0.10 * c) + 1e-6
                r = tepki(h, l, i, p, yon, at)
                if r is not None:
                    s["tepki_n"] += 1
                    s["tepki"] += r
                p2 = c - yon * abs(p - c) * rng.uniform(0.6, 1.4)
                r = tepki(h, l, i, p2, yon, at)
                if r is not None:
                    s["ras_n"] += 1
                    s["ras"] += r
        kp = sv.get("kapilar")
        alim = []
        if kp is not None:
            for ad in ("geri_cekilme", "kirilim"):
                if kp[ad]["uygun"]:
                    alim.append((kp[ad]["giris"], ad))
                    s["net_ro_alti"] += kp[ad]["net_ro"] < AM.RO_MIN
                    s["dayanaksiz"] += kp[ad].get("bolge") is None or not kp[ad]["bolge"]["guclu"]
            s["iki_kapi_yok"] += not alim
        elif k["giris"] == "BEKLE" and k.get("beklenen_fiyat"):
            p = k["beklenen_fiyat"]
            alim.append((p, "geri_cekilme" if p <= c else "kirilim"))
            s["dayanaksiz"] += not any(b["alt"] - 0.1 * at <= p <= b["ust"] + 0.3 * at for b in sv["hepsi"])
        for p, ad in alim:
            s["alim"] += 1
            uzakliklar.append(abs(p - c) / at)
            s["alim_uzak"] += ad == "geri_cekilme" and c - p > 1.5 * at + 1e-6
            if i + 10 < len(d):
                s["alim_pencere"] += 1
                s["alim_geldi"] += bool(l[i + 1:i + 11].min() <= p if p <= c else h[i + 1:i + 11].max() >= p)
    return s, karar, uzakliklar


def main(ad="yeni", gun=250, isci=5):
    from olcum.evren import BIST
    top, karar, uz = {}, {}, []
    with ProcessPoolExecutor(isci) as ex:
        for s, k, u in ex.map(hisse, [(b, gun) for b in BIST]):
            for a, v in s.items():
                top[a] = top.get(a, 0) + int(v)
            for a, v in k.items():
                karar[a] = karar.get(a, 0) + v
            uz += u
    top.update(karar=karar, alim_medyan_uzaklik_atr=float(np.median(uz)) if uz else None,
               gelme_orani=top["alim_geldi"] / max(top["alim_pencere"], 1), tepki_orani=top["tepki"] / max(top["tepki_n"], 1),
               rastgele_orani=top["ras"] / max(top["ras_n"], 1))
    (KOK / "olcum" / "sonuclar" / f"seviye_karnesi_{ad}.json").write_text(json.dumps(top, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(top, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--ad") + 1] if "--ad" in sys.argv else "yeni")
