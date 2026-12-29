"""Güçlü destekten dönüş, stoplu ve şişmemiş hissede (PLAN.md 65: T28, T29, T30) -> RAPOR_56. python -m olcum.destek_donus_testi [--hizli]"""
from __future__ import annotations

import json
import sys
import zlib
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

import olcum.kurum_testi as KT
from kurum import destek_donus as D
from kurum import teknik as T
from olcum.maliyet import net_getiri

CIKTI, RAPOR = KT.SONUC.with_name("destek_donus.json"), KT.KOK / "RAPOR_56_DESTEK_DONUS.md"
SURE, RO, KONTROL_N, FARK, SISME_PUAN = 20, 1.5, 5, .0010, .005
EN_AZ = dict(gelistirme=100, dogrulama=30, son_sinav=30)
KOL = {"donus": "T28 · Dönüş görülünce ertesi açılışta al", "emir": "T29 · Destekte bekleyen emirle al"}


def cikis(o, h, l, c, j: int, stop: float, hedef: float, ayni_gun: bool) -> tuple[int, float, str] | None:
    """(gün, fiyat, neden). j: alındığı gün. ayni_gun: gün içinde alındı; o gün yalnız stop çalışabilir (hangisi önce bilinmez, kötüsü sayılır). Stop hep hedeften önce bakılır."""
    if j + SURE > len(o):
        return None
    for k in range(j, j + SURE):
        ilk = ayni_gun and k == j
        if l[k] <= stop:
            return k, stop if ilk else min(o[k], stop), "stop"
        if h[k] >= hedef and not ilk:
            return k, max(o[k], hedef), "hedef"
    return j + SURE - 1, c[j + SURE - 1], "süre"


def islem(o, h, l, c, car, j: int, g: float, stop: float, h1: float, h2: float, ayni_gun: bool) -> dict | None:
    if not 0 < stop < g < h1:
        return None
    b = [cikis(o, h, l, c, j, stop, z, ayni_gun) for z in (h1, h2)]
    if None in b:
        return None
    return dict(net=float(np.mean([net_getiri(g, f, car[j], car[k]) for k, f, _ in b])), son=max(k for k, *_ in b), stop=float(np.mean([n == "stop" for *_, n in b])))


def _is(arg) -> list[dict]:
    s, d, car, sup, uye, xu = arg
    x = T.hazirla(d)
    o, h, l, c, a = (x[k].to_numpy(float) for k in ("Open", "High", "Low", "Close", "ATR"))
    car, sp = car.to_numpy(float), sup.to_numpy()
    sis, dn = D.sisme(x, xu["Close"]), np.array([KT.donem(t) for t in x.index])
    eo, ec = (xu[k].reindex(x.index, method="ffill").to_numpy(float) for k in ("Open", "Close"))
    N, guclu, orta = len(x), T.ESIK[T.SURUM][2], T.ESIK[T.SURUM][1]
    olabilir = np.array([i for i in range(261, N - SURE - 1) if uye[i] and dn[i] in KT.DN and not sp[i - 1:i + SURE + 1].any()])
    rng, r, dolu = np.random.default_rng(zlib.crc32(s.encode())), [], {}

    def kaydet(kol, tur, i, j, g, p, ayni):
        if j <= dolu.get((kol, tur), -1) or D.oran(p, g) < RO:
            return
        z = islem(o, h, l, c, car, j, g, p["stop"], p["h1"], p["h2"], ayni)
        if not z:
            return
        dolu[kol, tur] = z["son"]
        q = olabilir[(dn[olabilir] == dn[i]) & (abs(olabilir - i) > SURE)]
        kr = []
        for w in rng.choice(q, min(KONTROL_N, len(q)), replace=False) if len(q) else []:
            m = w + 1
            y = islem(o, h, l, c, car, m, o[m], *(o[m] + (v - g) / p["atr"] * a[w] for v in (p["stop"], p["h1"], p["h2"])), False)
            if y:
                kr.append(y["net"])
        r.append(dict(s=s, t=x.index[i], donem=dn[i], kol=kol, tur=tur, sis=bool(sis[i - 1]), ana=T.yon(x, i - 1)[0], net=z["net"], fazla=z["net"] - (ec[z["son"]] / eo[j] - 1), kontrol=np.mean(kr) if kr else np.nan, stop=z["stop"], gun=z["son"] - j + 1))
    for i in olabilir:
        dr, ds, _ = T.seviyeler(x, i - 1)
        for tur, b in (("guclu", next((z for z in ds if z["puan"] >= guclu), None)), ("zayif", next((z for z in ds if orta <= z["puan"] < guclu), None))):
            if b is None or l[i] > b["ust"] or not a[i - 1] > 0:
                continue
            p = D.kur(b, dr, ds, a[i - 1])
            tk = tur + ("_sis" if sis[i - 1] else "")
            if o[i] > p["stop"]:
                kaydet("emir", tk, i, i, min(o[i], p["giris"]), p, True)
            if D.dondu(p, dict(Low=l[i], Close=c[i], Open=o[i])):
                kaydet("donus", tk, i, i + 1, o[i + 1], p, False)
    return r


def tablo(z: pd.DataFrame) -> dict:
    out = {}
    for d in KT.DN:
        q = z[(z["donem"] == d) & z["kontrol"].notna()]
        if not len(q):
            out[d] = dict(n=0)
            continue
        kz = q["net"] > 0
        out[d] = dict(**KT.ozet(q["net"], q["t"]), fazla=float(q["fazla"].mean()), kontrol=float(q["kontrol"].mean()), kazanan=float(kz.mean()), kazanc=float(q["net"][kz].mean()) if kz.any() else None, kayip=float(q["net"][~kz].mean()) if (~kz).any() else None,
                      stop=float(q["stop"].mean()), gun=float(q["gun"].mean()))
    return out


def hukum(r: dict) -> str:
    """PLAN.md 65'teki şartın kendisi."""
    if any(r[d]["n"] < EN_AZ[d] for d in KT.DN):
        return "KARAR VERİLEMEZ"
    if not all(r[d]["ort"] > 0 and r[d]["fazla"] > 0 and r[d]["ort"] - r[d]["kontrol"] >= FARK for d in KT.DN):
        return "GEÇMEDİ"
    return "GEÇTİ" if all(r[d]["alt"] > 0 for d in KT.DN) else "ZAYIF GEÇTİ"


def sisen_calismiyor(out: dict) -> bool:
    return all(out[k][t][d]["n"] > 0 for k in KOL for t in ("guclu", "guclu_sis") for d in KT.DN) and all(out[k]["guclu"][d]["ort"] - out[k]["guclu_sis"][d]["ort"] >= SISME_PUAN for k in KOL for d in KT.DN)


def rapor(out: dict) -> str:
    y = lambda v: "—" if v is None or not np.isfinite(v) else f"%{100 * v:+.2f}".replace(".", ",").replace("-", "−")
    m = ["# RAPOR 56 · Güçlü destekten dönüş, stoplu ve şişmemiş hissede (T28, T29, T30)", "", "Ön kayıt: PLAN.md 65. BIST, her ayın en likit 100 hissesi. Sayılar masraf sonrası, işlem başınadır.", ""]
    for k, ad in KOL.items():
        m += [f"## {ad}: {out[k]['hukum']}", ""]
        for t, tad in (("guclu", "Güçlü destek, şişmemiş hisse (kuralın kendisi)"), ("guclu_sis", "Güçlü destek, şişmiş hisse"), ("zayif", "Tarif: zayıf destek, şişmemiş hisse"), ("asagi", "Tarif: kural, ana yönü aşağı"), ("yukari", "Tarif: kural, ana yönü yukarı")):
            m += [f"**{tad}**", "", "| Dönem | İşlem | Ortalama | %90 aralık | Endekse göre | Rastgele gün | Kazanan | Ort. kazanç | Ort. kayıp | Stopla çıkan |", "|---|---|---|---|---|---|---|---|---|---|"]
            m += [f"| {d} | {q['n']} | {y(q['ort'])} | {y(q['alt'])} … {y(q['ust'])} | {y(q['fazla'])} | {y(q['kontrol'])} | %{100 * q['kazanan']:.0f} | {y(q['kazanc'])} | {y(q['kayip'])} | %{100 * q['stop']:.0f} |" for d, q in out[k][t].items() if q["n"]] + [""]
    m += [f"## T30 · Şişmiş hissede destek daha az mı çalışıyor: {'EVET' if out['sisen_calismiyor'] else 'KANITLANMADI'}", "", "Sınırlar: borsadan çıkmış şirketler eksiktir (sonuç olduğundan iyi görünebilir); limit emrin o fiyattan dolduğu varsayılır. Tarif tabloları kurala çevrilmez. Yatırım tavsiyesi değildir.", ""]
    return "\n".join(m)


def main(hizli: bool = False):
    V = KT.Veri()
    ay, L = pd.DatetimeIndex(sorted(V.ev)), []
    for s, d in V.d.items():
        yer = ay.searchsorted(d.index, side="left") - 1
        uye = np.array([j >= 0 and s in V.ev[ay[j]] for j in yer])
        if uye.any():
            L.append((s, d, V.k[s].reindex(d.index), V.sup[s], uye, V.xu))
    L.sort(key=lambda a: -int(a[4].sum()))
    with ProcessPoolExecutor(12) as ex:
        z = pd.DataFrame([e for q in ex.map(_is, L[:6] if hizli else L, chunksize=1) for e in q])
    if hizli:
        print("hızlı deneme (yalnız sayı):", z.groupby(["kol", "tur", "donem"]).size().to_dict())
        return
    out = {}
    for k in KOL:
        q = z[z["kol"] == k]
        g = q[q["tur"] == "guclu"]
        out[k] = dict(guclu=tablo(g), guclu_sis=tablo(q[q["tur"] == "guclu_sis"]), zayif=tablo(q[q["tur"] == "zayif"]), asagi=tablo(g[g["ana"] < 0]), yukari=tablo(g[g["ana"] > 0]))
        out[k]["hukum"] = hukum(out[k]["guclu"])
    out["sisen_calismiyor"] = sisen_calismiyor(out)
    CIKTI.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    m = rapor(out)
    RAPOR.write_text(m, encoding="utf-8")
    z.to_parquet(KT.TEMEL / "destek_donus.parquet")
    print(m)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main("--hizli" in sys.argv)
