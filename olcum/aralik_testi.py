"""Karttaki "Kısa trade aralığı" kazandırıyor mu (T24)? İlk destekten al, ilk dirençte sat, destek altında kapanırsa çık. PLAN.md 63, ön kayıtlı (801f4c0) -> RAPOR_54.

python -m olcum.aralik_testi --indir     emtia fiyatlarını toplar
python -m olcum.aralik_testi [--hizli]   ölçer; --hizli yazmaz
"""
from __future__ import annotations

import json
import sys
import warnings
import zlib
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

import olcum.kurum_testi as KT
from kurum import anlam, pazar, seviye
from kurum import teknik as T
from olcum import maliyet
from olcum.altyapi import supheli_gunler
from olcum.evren import OLCUM_BAS, donem

warnings.filterwarnings("ignore")
CIKTI, RAPOR = KT.SONUC.with_name("aralik.json"), KT.KOK / "RAPOR_54_ARALIK.md"
EMTIA, EMTIA_DOSYA = ("GC=F", "CL=F", "BZ=F", "NG=F"), KT.TEMEL / "emtia.pkl"
EMIR_GUN, SURE, KONTROL_N, FARK, GERI = 5, 10, 10, .0010, 800
AD = {"bist": "BIST", "abd": "ABD hisseleri", "emtia": "Altın, petrol, doğalgaz", "kripto": "Kripto"}
FIYAT_KOL = ("Open", "High", "Low", "Close", "S20", "S50", "S100", "S200", "K21", "BBU", "BBL", "MACD", "MACDS", "MACDH", "ATR", "ZIRVE", "DIP")


def indir():
    import yfinance as yf
    out = {}
    for s in EMTIA:
        d = yf.Ticker(s).history(start="2016-06-01", auto_adjust=False)
        d.index = pd.DatetimeIndex(d.index).tz_localize(None).normalize()
        out[s] = d[~d.index.duplicated(keep="last")].sort_index()[["Open", "High", "Low", "Close", "Volume"]].dropna().iloc[:-1]
    pd.to_pickle(out, EMTIA_DOSYA)
    print({s: (len(d), f"{d.index[-1]:%Y-%m-%d}") for s, d in out.items()})


def aralik(x: pd.DataFrame, i: int, car: float = 1.0) -> dict | None:
    """i. günün kapanışında kartın yazacağı aralık (anlam._aralik). car: o günün gerçek fiyat çarpanı; bölünme düzeltmesi fiyat adımını bozmasın."""
    g = x.iloc[max(0, i - GERI):i + 1].copy()
    if car != 1.0:
        g[list(FIYAT_KOL)] *= car
    h = seviye.harita(g)
    q = anlam._aralik(dict(fiyat=float(g["Close"].iloc[-1]), okuma=dict(atr=float(g["ATR"].iloc[-1])), seviyeler=h), h["destek"][0] if h["destek"] else None, h["direnc"][0] if h["direnc"] else None)
    return None if q is None or q["dar"] else dict(ust=q["alis"]["ust"] / car, alt=q["alis"]["alt"] / car, hedef=q["satis"]["alt"] / car)


def dolum(o, l, c, i: int, q: dict) -> tuple[int, float] | None:
    """(gün, fiyat): alış tarafının üst kenarına limit emir. Altında açılış ya da kapanış emri bitirir."""
    for j in range(i + 1, min(i + 1 + EMIR_GUN, len(o))):
        if o[j] < q["alt"]:
            return None
        if l[j] <= q["ust"]:
            return j, min(o[j], q["ust"])
        if c[j] < q["alt"]:
            return None
    return None


def cikis(o, h, c, j: int, hedef: float, boz: float) -> tuple[int, float] | None:
    """(gün, fiyat). Alındığı gün satış sayılmaz; bozulma günlük kapanışla görülür, ertesi açılışta çıkılır."""
    if j + SURE >= len(o):
        return None
    for k in range(j, j + SURE):
        if k > j and h[k] >= hedef:
            return k, max(o[k], hedef)
        if c[k] < boz:
            return k + 1, o[k + 1]
    return j + SURE - 1, c[j + SURE - 1]


def _is(arg):
    pz, s, d, car, kotu, uye, e = arg
    T.SURUM = 2
    pazar.ayarla({"emtia": "ons"}.get(pz, pz))
    x = T.hazirla(d)
    o, h, l, c = (x[k].to_numpy() for k in ("Open", "High", "Low", "Close"))
    car = np.ones(len(x)) if car is None else car.to_numpy(float)
    net = (lambda a, b, i, j: float(maliyet.net_getiri(a, b, car[i], car[j]))) if pz == "bist" else (lambda a, b, i, j: pazar.net_getiri(a, b))
    eo, ec = (e[k].reindex(x.index, method="ffill").to_numpy() for k in ("Open", "Close")) if e is not None else (None, None)
    ay = pd.Series(range(len(x)), index=x.index).groupby(x.index.to_period("W-SUN")).last().to_numpy()
    hafta = np.array([i for i in ay if i >= 260 and i < len(x) - EMIR_GUN - SURE - 1 and uye[i] and x.index[i] >= OLCUM_BAS and not kotu[i]])
    dn = np.array([donem(t) for t in x.index])
    rng, out, dolu, emir = np.random.default_rng(zlib.crc32(s.encode())), [], -1, 0

    def islem(j, giris, hedef, boz):
        z = cikis(o, h, c, j, hedef, boz)
        return None if z is None or giris <= 0 or z[1] <= 0 or kotu[j:z[0] + 1].any() else (z[0], net(giris, z[1], j, z[0]))
    for i in hafta:
        if i < dolu:
            continue
        q = aralik(x, i, car[i])
        if q is None or l[i] <= 0:
            continue
        emir += 1
        g = dolum(o, l, c, i, q)
        r = g and islem(*g, q["hedef"], q["alt"])
        if not r:
            continue
        dolu, kr = r[0], []
        aday = hafta[(dn[hafta] == dn[i]) & (abs(hafta - i) > SURE)]
        for w in rng.choice(aday, min(KONTROL_N, len(aday)), replace=False) if len(aday) else []:
            z = islem(w + 1, o[w + 1], o[w + 1] * q["hedef"] / g[1], o[w + 1] * q["alt"] / g[1])
            if z:
                kr.append(z[1])
        out.append(dict(pazar=pz, sembol=s, tarih=x.index[i], donem=dn[i], net=r[1], kontrol=np.mean(kr) if kr else np.nan, fazla=r[1] - (ec[r[0]] / eo[g[0]] - 1) if eo is not None else np.nan, ana=T.yon(x, i)[0], gun=r[0] - g[0]))
    return pz, emir, out


def isler():
    V = KT.Veri()
    ay = pd.DatetimeIndex(sorted(V.ev))
    for s, d in V.d.items():
        yer = ay.searchsorted(d.index, side="left") - 1
        uye = np.array([j >= 0 and s in V.ev[ay[j]] for j in yer])
        if uye.any():
            yield "bist", s, d, V.k[s].reindex(d.index), V.sup[s].to_numpy(), uye, V.xu
    from olcum import kurum_abd_testi as KA
    e = KA.oku("_GSPC")
    for s in sorted(p.name[:-11] for p in KA.ONB.glob("*_1d.parquet") if "_IS_" not in p.name and not p.name.startswith("_") and p.name[:-11].replace("-", "").isalpha() and p.name[:-11] not in KA.FON):
        d = KA.oku(s)
        if len(d) >= 400:
            yield "abd", s, d, None, supheli_gunler(d, s), np.ones(len(d), bool), e
    for s, d in pd.read_pickle(EMTIA_DOSYA).items():
        yield "emtia", s, d, None, supheli_gunler(d, s) | (d["Low"].to_numpy() <= 0), np.ones(len(d), bool), None
    from olcum.kurum_kripto_testi import DOSYA, temiz_gun
    for s, d in pd.read_pickle(DOSYA).items():
        yield "kripto", s, d, None, ~temiz_gun(d), np.ones(len(d), bool), None


def _tablo(t: pd.DataFrame, endeksli: bool) -> dict:
    out = {}
    for d in KT.DN:
        q = t[(t["donem"] == d) & t["kontrol"].notna()]
        if not len(q):
            out[d] = dict(n=0)
            continue
        kz, ky = q["net"][q["net"] > 0], q["net"][q["net"] <= 0]
        out[d] = dict(**KT.ozet(q["net"], q["tarih"]), kontrol=float(q["kontrol"].mean()), fazla=float(q["fazla"].mean()) if endeksli else None, isabet=float((q["net"] > 0).mean()), kazanc=float(kz.mean()) if len(kz) else None,
                      kayip=float(ky.mean()) if len(ky) else None, gun=float(q["gun"].mean()))
    return out


def hukum(r: dict, endeksli: bool) -> str:
    """PLAN.md 63'teki şartın kendisi."""
    if not all(r[d]["n"] >= 30 for d in KT.DN):
        return "KARAR VERİLEMEZ"
    if not all(r[d]["ort"] > 0 and r[d]["ort"] >= r[d]["kontrol"] + FARK and (not endeksli or r[d]["fazla"] > 0) for d in KT.DN):
        return "GEÇMEDİ"
    return "GEÇTİ" if all(r[d]["alt"] > 0 for d in KT.DN) else "ZAYIF GEÇTİ"


def rapor(out: dict) -> str:
    y = lambda v: "—" if v is None or not np.isfinite(v) else f"%{100 * v:+.2f}".replace(".", ",").replace("-", "−")
    m = ["# RAPOR 54 · Karttaki kısa trade aralığı (T24)", "", "Kural: ilk destekten al, ilk dirençte sat, destek altında kapanırsa ertesi açılışta çık, en çok 10 gün. Ön kayıt: PLAN.md 63 (801f4c0). Sayılar masraf sonrasıdır.", ""]
    for pz, r in out.items():
        m += [f"## {AD[pz]}: {r['hukum']}", "", f"{r['varlik']} varlık, {r['emir']} aralık yazıldı, {r['islem']} emir işleme dönüştü.", "",
              "| Dönem | İşlem | Ortalama | %90 aralık | Rastgele gün | Endekse göre | Kazanan | Ort. kazanç | Ort. kayıp |", "|---|---|---|---|---|---|---|---|---|"]
        for d in KT.DN:
            q = r["donem"][d]
            if q["n"]:
                m.append(f"| {d} | {q['n']} | {y(q['ort'])} | {y(q['alt'])} … {y(q['ust'])} | {y(q['kontrol'])} | {y(q['fazla'])} | %{100 * q['isabet']:.0f} | {y(q['kazanc'])} | {y(q['kayip'])} |")
        m += ["", "Tarif (şarta girmez), ana yöne göre ortalama: " + "; ".join(f"{ad} " + " / ".join(f"{y(r[k][d].get('ort'))} (n {r[k][d]['n']})" for d in KT.DN) for k, ad in (("yukari", "yukarı"), ("asagi", "aşağı"))) + ".", ""]
    return "\n".join(m + ["Sınırlar: borsadan çıkmış şirketler ABD ve BIST verisinde eksiktir (sonuç olduğundan iyi görünebilir). Limit emrin o fiyattan dolduğu varsayılır. Hacim profili katılmadı. Yatırım tavsiyesi değildir.", ""])


def main(hizli: bool = False):
    L = list(isler())
    if hizli:
        L = [a for pz in AD for a in [q for q in L if q[0] == pz][:3]]
    with ProcessPoolExecutor(8) as ex:
        R = list(ex.map(_is, sorted(L, key=lambda a: -int(a[5].sum())), chunksize=2))
    t = pd.DataFrame([e for _, _, q in R for e in q])
    out = {}
    for pz in AD:
        q, en = t[t["pazar"] == pz], pz in ("bist", "abd")
        r = _tablo(q, en)
        out[pz] = dict(hukum=hukum(r, en), varlik=int(q["sembol"].nunique()), emir=sum(n for p, n, _ in R if p == pz), islem=len(q), donem=r, yukari=_tablo(q[q["ana"] > 0], en), asagi=_tablo(q[q["ana"] < 0], en))
    m = rapor(out)
    print(m)
    if not hizli:
        CIKTI.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        RAPOR.write_text(m, encoding="utf-8")
        t.to_parquet(KT.TEMEL / "aralik.parquet")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    indir() if "--indir" in sys.argv else main("--hizli" in sys.argv)
