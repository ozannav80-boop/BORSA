"""Alım sebepleri trend şartı olmadan işe yarıyor mu? (PLAN.md 64: T25, T26, T27) -> RAPOR_55. python -m olcum.sebep_testi [--hizli]"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

import olcum.kurum_testi as KT
from kurum import sebep as SB
from kurum import teknik as T
from olcum.maliyet import net_getiri

CIKTI, RAPOR = KT.SONUC.with_name("sebep.json"), KT.KOK / "RAPOR_55_SEBEP.md"
EN_AZ_SEBEP, ONCE, GUN, UZUN, FARK = 4, 5, 10, 20, .005
EN_AZ = dict(gelistirme=100, dogrulama=30, son_sinav=30)
ENDEKS_DONEM = (("1998-2008", "1998-01-01", "2008-12-31"), ("2009-2017", "2009-01-01", "2017-12-31"), ("2018-2026", "2018-01-01", "2026-12-11"))


def ilk_gunler(v: np.ndarray, once: int) -> np.ndarray:
    """Önceki `once` günde hiç yokken gelen günler."""
    return np.array([bool(v[i]) and not v[max(0, i - once):i].any() for i in range(len(v))])


def _is(arg) -> list[dict]:
    s, d, car, sup, uye, xu = arg
    x = T.hazirla(d)
    o, c, sp, k_ = x["Open"].to_numpy(), x["Close"].to_numpy(), sup.to_numpy(), car.to_numpy()
    BAS = 260
    if len(x) <= BAS + UZUN + 1:
        return []
    t = SB.tablo(x, xu["Close"], BAS)
    var = ((t["n"] >= EN_AZ_SEBEP) & t["firsat_yeri"]).to_numpy()
    ilk, r = ilk_gunler(var, ONCE), []
    for j in range(len(t) - UZUN - 1):
        i = BAS + j
        ornek = i % 5 == 0
        if not uye[i] or not (ilk[j] or ornek) or sp[i + 1:i + UZUN + 1].any():
            continue
        z = dict(s=s, t=x.index[i], donem=KT.donem(x.index[i]), ana=T.yon(x, i)[0], ilk=bool(ilk[j]), var=bool(var[j]), ornek=ornek, n=int(t["n"].iat[j]), **{k: bool(t[k].iat[j]) for k in SB.KOD})
        for g in (5, GUN, UZUN):
            n = float(net_getiri(o[i + 1], c[i + g], k_[i + 1], k_[i + g]))
            z[f"net{g}"], z[f"fazla{g}"] = n, n - KT.xu_getiri(xu, x.index[i + 1], x.index[i + g])
        r.append(z)
    return r


def ozetle(z: pd.DataFrame) -> dict:
    q = {}
    for d in KT.DN:
        t, k = z[z["ilk"] & (z["donem"] == d)], z[z["ornek"] & ~z["var"] & (z["donem"] == d)]
        if not len(t) or not len(k):
            continue
        b, u = KT.ozet(t[f"fazla{GUN}"], t["t"]), KT.ozet(t[f"fazla{UZUN}"], t["t"])
        q[d] = dict(n=len(t), n_kontrol=len(k), net=float(t[f"net{GUN}"].mean()), fazla=b["ort"], alt=b["alt"], ust=b["ust"], kontrol=float(k[f"fazla{GUN}"].mean()), kontrol_net=float(k[f"net{GUN}"].mean()), kazanan=float((t[f"net{GUN}"] > 0).mean()),
                    ort_kazanc=float(t[f"net{GUN}"][t[f"net{GUN}"] > 0].mean()), ort_kayip=float(t[f"net{GUN}"][t[f"net{GUN}"] <= 0].mean()), net5=float(t["net5"].mean()), fazla5=float(t["fazla5"].mean()),
                    net20=float(t["net20"].mean()), fazla20=u["ort"], alt20=u["alt"], ust20=u["ust"], kontrol20=float(k[f"fazla{UZUN}"].mean()))
    return q


def gecti(q: dict) -> bool:
    return len(q) == 3 and all(v["n"] >= EN_AZ[d] and v["net"] > 0 and v["fazla"] > 0 and v["fazla"] - v["kontrol"] >= FARK for d, v in q.items())


def uzak_dur_dayanaksiz(q: dict) -> bool:
    return len(q) == 3 and all(v["fazla20"] >= 0 and v["fazla20"] - v["kontrol20"] >= FARK for v in q.values())


def hukum(q: dict) -> str:
    if len(q) < 3 or any(v["n"] < EN_AZ[d] for d, v in q.items()):
        return "KARAR VERİLEMEZ"
    return "GEÇMEDİ" if not gecti(q) else "GEÇTİ" if all(v["alt"] > 0 for v in q.values()) else "ZAYIF GEÇTİ"


def endeks_sinavi(h: pd.DataFrame, esik: float = SB.PIYASA_GUN) -> dict:
    """T27: endeks 200 günlük ortalamasının altındayken sert yükselen gün ve sonrası."""
    c, o = h["Close"].to_numpy(float), h["Open"].to_numpy(float)
    alti = c < pd.Series(c).rolling(200).mean().to_numpy()
    gun = np.r_[False, c[1:] / c[:-1] - 1 >= esik]
    ol = alti & ilk_gunler(gun, GUN)
    son = np.array([c[i + GUN] / o[i + 1] - 1 if i + GUN < len(c) else np.nan for i in range(len(c))])
    q = {}
    for ad, b, e in ENDEKS_DONEM:
        m = (h.index >= b) & (h.index <= e) & np.isfinite(son)
        v, k = son[m & ol], son[m & alti & ~gun]
        q[ad] = dict(n=int(len(v)), ort=float(v.mean()) if len(v) else None, kontrol=float(k.mean()), kazanan=float((v > 0).mean()) if len(v) else None, ortanca=float(np.median(v)) if len(v) else None, en_kotu=float(v.min()) if len(v) else None)
    return dict(donem=q, gecti=all(v["n"] >= 20 and v["ort"] > 0 and v["ort"] - v["kontrol"] >= FARK for v in q.values()), yeterli=all(v["n"] >= 20 for v in q.values()))


def _y(v) -> str:
    return "—" if v is None or not np.isfinite(v) else f"%{100 * v:+.2f}".replace(".", ",").replace("-", "−")


def rapor(out: dict) -> str:
    m = ["# RAPOR 55 · Alım sebepleri, trend şartı olmadan (T25, T26, T27)", "", "Ön kayıt: PLAN.md 64. Fırsat günü: sekiz sebepten en az dördü. Ertesi açılışta al, 10. gün kapanışında sat; masraf sonrası.", ""]
    for k, ad in (("T25", "Bütün hisseler"), ("T26", "Ana yönü aşağı hisseler")):
        m += [f"## {k} · {ad}: {out[k]['hukum']}", "", "| Dönem | Gün sayısı | Getiri | Endekse göre | %90 aralık | Fırsat olmayan gün (endekse göre) | Kazanan | 20 gün endekse göre | 20 gün kontrol |", "|---|---|---|---|---|---|---|---|---|"]
        m += [f"| {d} | {v['n']} | {_y(v['net'])} | {_y(v['fazla'])} | {_y(v['alt'])} … {_y(v['ust'])} | {_y(v['kontrol'])} | %{100 * v['kazanan']:.0f} | {_y(v['fazla20'])} | {_y(v['kontrol20'])} |" for d, v in out[k]["donem"].items()] + [""]
    m += [f"UZAK DUR uyarısı bu günlerde dayanaksız mı: {'EVET' if out['uzak_dayanaksiz'] else 'HAYIR'}.", ""]
    for k, ad in (("T27", "en az %2"), ("T27_3", "en az %3 (tarif)")):
        r = out[k]
        m += [f"## {k} · Borsa düşüş dönemindeyken bir günde {ad} yükselince" + ("" if k != "T27" else ": " + ("GEÇTİ" if r["gecti"] else "GEÇMEDİ" if r["yeterli"] else "KARAR VERİLEMEZ")), "", "| Dönem | Gün | Sonraki 10 gün | Öteki günler | Yükselen | En kötü |", "|---|---|---|---|---|---|"]
        m += [f"| {d} | {v['n']} | {_y(v['ort'])} | {_y(v['kontrol'])} | {'—' if v['kazanan'] is None else '%' + format(100 * v['kazanan'], '.0f')} | {_y(v['en_kotu'])} |" for d, v in r["donem"].items()] + [""]
    m += ["## Tarif: sebep sayısına göre 10 gün, endekse göre", "", "| Sebep sayısı | " + " | ".join(KT.DN) + " |", "|---|---|---|---|"] + [f"| {n} | " + " | ".join(f"{_y(v[d]['ort'])} (n {v[d]['n']})" if d in v else "—" for d in KT.DN) + " |" for n, v in out["sayi"].items()]
    m += ["", "## Tarif: sebepler tek tek, varken eksi yokken (10 gün, endekse göre)", "", "| Sebep | " + " | ".join(KT.DN) + " |", "|---|---|---|---|"] + [f"| {SB.AD[k]} | " + " | ".join(_y(v[d]) for d in KT.DN) + " |" for k, v in out["tek"].items()]
    return "\n".join(m + ["", "Sınırlar: borsadan çıkmış şirketler eksiktir (sonuç olduğundan iyi görünebilir). Tarif tabloları kurala çevrilmez. Yatırım tavsiyesi değildir.", ""])


def main(hizli: bool = False):
    V = KT.Veri()
    ay = pd.DatetimeIndex(sorted(V.ev))
    L = []
    for s, d in V.d.items():
        yer = ay.searchsorted(d.index, side="left") - 1
        uye = np.array([j >= 0 and s in V.ev[ay[j]] for j in yer])
        if uye.any():
            L.append((s, d, V.k[s].reindex(d.index), V.sup[s], uye, V.xu))
    L.sort(key=lambda a: -int(a[4].sum()))
    with ProcessPoolExecutor(8) as ex:
        z = pd.DataFrame([e for q in ex.map(_is, L[:5] if hizli else L, chunksize=2) for e in q])
    z = z[z["donem"].isin(KT.DN)]
    if hizli:
        print("hızlı deneme:", z.groupby(["ilk", "donem"]).size().to_dict())
        return
    import yfinance as yf
    h = yf.Ticker("XU100.IS").history(period="max", auto_adjust=False).dropna(subset=["Close"])
    h.index = h.index.tz_localize(None).normalize()
    out = {}
    for k, q in (("T25", z), ("T26", z[z["ana"] < 0])):
        r = ozetle(q)
        out[k] = dict(hukum=hukum(r), donem=r)
    out["uzak_dayanaksiz"] = uzak_dur_dayanaksiz(out["T26"]["donem"])
    out["T27"], out["T27_3"] = endeks_sinavi(h), endeks_sinavi(h, .03)
    g = z[z["ornek"]]
    out["sayi"] = {str(n) + ("+" if n == 6 else ""): {d: dict(n=int(len(t)), ort=float(t[f"fazla{GUN}"].mean())) for d in KT.DN if len(t := g[(g["donem"] == d) & ((g["n"] >= 6) if n == 6 else (g["n"] == n))])} for n in range(7)}
    out["tek"] = {k: {d: float(g[(g["donem"] == d) & g[k]][f"fazla{GUN}"].mean() - g[(g["donem"] == d) & ~g[k]][f"fazla{GUN}"].mean()) for d in KT.DN} for k in SB.KOD}
    CIKTI.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    m = rapor(out)
    RAPOR.write_text(m, encoding="utf-8")
    z.to_parquet(KT.TEMEL / "sebep.parquet")
    print(m)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main("--hizli" in sys.argv)
