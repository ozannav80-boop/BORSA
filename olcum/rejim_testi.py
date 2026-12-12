"""Rejime göre bölünmüş ölçüm → RAPOR_16_REJIM.md ve sonuclar/rejim_istatistik.json

Kullanım: python -m olcum.rejim_testi            (bütün evren)
          python -m olcum.rejim_testi --hizli    (5 hisse, sıralama kısmı yok; yalnızca betiğin çalıştığını görmek için)

Geçme şartları ölçümden ÖNCE yazıldı (PLAN.md Aşama 7 madde 16, 12.12.2026; ayrı commit a5ab654):
  A. Kanıtlı iki uyarı (geritest_asagi, tuzak_yukari; trader_testi ile aynı olay, giriş, maliyet; 10 gün, endekse göre)
     hisse rejimine (kurumsal_rapor.rejim: trend / dar bant / yatay / yüksek volatilite) ve piyasa rejimine
     (kurumsal_rapor.endeks_baglami: yükseliş / düşüş / karışık) göre bölünür.
     "Daha güçlü": üç dönemde de n ≥ 30/10/10, endekse göre < 0 ve aynı bölmedeki diğer grupların toplamından düşük.
     "Bu rejimde tutmuyor": üç dönemde de n yeterli ve endekse göre ≥ 0. Diğer: "fark gösterilemedi" / "yetersiz örnek".
     14 karşılaştırma: doğrulamada BH (q = %10) yanına yazılır; BH'yi geçmeyen sonuç "zayıf".
  B. Aylık sıralama (siralama_testi ile aynı portföy), ay sonundaki XU100 piyasa rejimine göre; aylık fazla getiri
     (portföy − XU100), n ≥ 12/4/3 ay, her durumda "küçük örnek, bilgi amaçlı".
     "Endeksi geçemiyor": üç dönemde de < 0. "Daha iyi": üç dönemde de > 0 ve diğer aylardan yüksek.
  Hiçbir kural değişmez.
"""
import json
import sys
import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

import trader as T
from gostergeler import gostergeler
from ozellikler import normalize
from olcum.altyapi import (bh_duzeltme, bootstrap_p, endeks_donemi_getirisi, ileri_getiri, md_tablo, supheli_gunler,
                           tarih_bootstrap)
from olcum.evren import BIST, ENDEKS, EVREN, donem, endeks_of
from olcum.okumalar_testi import rejim_serisi
from olcum.veri_indir import yukle

warnings.filterwarnings("ignore")
KOK = Path(__file__).resolve().parent
RAPOR = KOK / "RAPOR_16_REJIM.md"
JSON = KOK / "sonuclar" / "rejim_istatistik.json"
U = 10
DON = ("gelistirme", "dogrulama", "son_sinav")
DON_AD = {"gelistirme": "Geliştirme (2018–2023)", "dogrulama": "Doğrulama (2024 – 10.12.2025)", "son_sinav": "Son 12 ay"}
MIN_N = {"gelistirme": 30, "dogrulama": 10, "son_sinav": 10}
MIN_AY = {"gelistirme": 12, "dogrulama": 4, "son_sinav": 3}
UYARILAR = {"geritest_asagi": "Aşağı kırılım sonrası geri test", "tuzak_yukari": "Başarısız yukarı kırılım"}
HISSE = {"trend": ("Trend", ("Trend (yukarı)", "Trend (aşağı)")),
         "dar": ("Dar bant", ("Sıkışma", "Sıkışmadan genişlemeye geçiş")),
         "yatay": ("Yatay / geçiş", ("Yatay / geçiş",)),
         "oynak": ("Yüksek volatilite", ("Yüksek volatilite",))}
PIYASA = {"yukselis": "Piyasa yükselişte", "dusus": "Piyasa düşüşte", "karisik": "Piyasa karışık"}
BOLME_AD = {"hisse": "Hisse rejimi (kurumsal rapor)", "piyasa": "Piyasa rejimi (endeks SMA50 / SMA200)"}
KARAR_AD = {"guclu": "daha güçlü", "tutmuyor": "bu rejimde tutmuyor", "fark_yok": "fark gösterilemedi",
            "yetersiz": "yetersiz örnek", "gecemiyor": "endeksi geçemiyor", "daha_iyi": "daha iyi"}


def hisse_grubu(etiket):
    for k, (_, etiketler) in HISSE.items():
        if etiket in etiketler:
            return k
    return None


def piyasa_rejimi(endeks_ham):
    """Her endeks günü için kurumsal_rapor.endeks_baglami'nin rejim kuralı (yalnızca o güne kadarki veri)."""
    e = gostergeler(normalize(endeks_ham))
    c, s50, s200 = e["Close"], e["SMA50"], e["SMA200"]
    out = pd.Series("karisik", index=e.index, dtype=object)
    out[(c < s200) & (c < s50)] = "dusus"
    out[(c > s200) & (c > s50)] = "yukselis"
    out[s50.isna() | s200.isna()] = None
    return out


def piyasa_gunlere(pr, gunler):
    """Endeks rejimini hisse günlerine taşı: her gün için o gün ya da öncesindeki son endeks günü."""
    return pr.reindex(pr.index.union(gunler)).ffill().reindex(gunler)


def sembol_tablosu(s, pr_cache):
    ham = yukle(s)
    if ham is None or len(ham) < 300:
        return None
    x = gostergeler(ham)                                   # trader_testi ile aynı
    ol = T.olay_serileri(x)
    sup = supheli_gunler(x, s)
    idx, N = x.index, len(x)
    ec = yukle(endeks_of(s))["Close"]
    df = pd.DataFrame(index=idx)
    df["sembol"] = s
    df["donem"] = [donem(t) for t in idx]
    df["r"] = ileri_getiri(x, U, sup)
    e = np.full(N, np.nan)
    ok = np.arange(N) + U < N
    e[ok] = endeks_donemi_getirisi(ec, idx[ok], idx[np.arange(N)[ok] + U])
    df["e"] = e
    for k in UYARILAR:
        df[k] = ol[k].to_numpy(bool)
    rj, _, _ = rejim_serisi(x[x["Close"].notna()])
    df["hisse"] = rj.reindex(idx).map(hisse_grubu).to_numpy()
    df["piyasa"] = piyasa_gunlere(pr_cache[endeks_of(s)], idx).to_numpy()
    return df[df.donem.isin(DON)]


def _ozet(fz):
    fz = fz.dropna()
    if len(fz) < 5:
        return {"n": int(len(fz)), "fazla": float(fz.mean()) if len(fz) else None, "alt": None, "ust": None}
    bs = tarih_bootstrap(fz.values, fz.index)
    return {"n": int(len(fz)), "fazla": float(fz.mean()), "alt": float(bs["alt"]), "ust": float(bs["ust"])}


def karar_uyari(g):
    if any(g[dn]["n"] < MIN_N[dn] or g[dn]["fazla"] is None or g[dn]["diger"] is None for dn in DON):
        return "yetersiz"
    if all(g[dn]["fazla"] < 0 and g[dn]["fazla"] < g[dn]["diger"] for dn in DON):
        return "guclu"
    if all(g[dn]["fazla"] >= 0 for dn in DON):
        return "tutmuyor"
    return "fark_yok"


def olc_uyari(tum):
    ist, p, anahtar = {}, [], []
    for u in UYARILAR:
        ist[u] = {}
        o = tum[tum[u]]
        for bolme, gruplar in (("hisse", HISSE), ("piyasa", PIYASA)):
            ist[u][bolme] = {}
            for gk in gruplar:
                z = {}
                for dn in DON:
                    od = o[o.donem == dn]
                    fz = od["r"] - od["e"]
                    z[dn] = _ozet(fz[od[bolme] == gk])
                    dg = fz[(od[bolme] != gk) & od[bolme].notna()].dropna()
                    z[dn]["diger"] = float(dg.mean()) if len(dg) else None
                    z[dn]["diger_n"] = int(len(dg))
                z["karar"] = karar_uyari(z)
                od = o[(o.donem == "dogrulama") & (o[bolme] == gk)]
                fz = (od["r"] - od["e"]).dropna()
                yon = 1 if z["karar"] == "tutmuyor" else -1          # p, kararın yönünde (bilgi)
                p.append(bootstrap_p(yon * fz.values, fz.index) if len(fz) >= 5 else 1.0)
                anahtar.append((u, bolme, gk))
                ist[u][bolme][gk] = z
    for (u, b, g), a, pv in zip(anahtar, bh_duzeltme(p, q=0.10), p):
        z = ist[u][b][g]
        z["p"], z["bh"] = float(pv), bool(a)
        z["zayif"] = bool(z["karar"] in ("guclu", "tutmuyor") and not a)
    for u in UYARILAR:                                          # bölünmemiş toplam (trader_testi ile karşılaştırma)
        o = tum[tum[u]]
        ist[u]["toplam"] = {dn: _ozet((o[o.donem == dn]["r"] - o[o.donem == dn]["e"])) for dn in DON}
    return ist


def olc_siralama():
    from olcum.siralama_testi import aylik_getiriler, endeks_aylik, ozellik_oku, portfoy
    oz = {s: ozellik_oku(s) for s in BIST}
    xu = yukle(ENDEKS["BIST"])
    takvim = pd.DatetimeIndex(xu.index)
    ay, G = aylik_getiriler(oz, takvim)
    xu_r = endeks_aylik(ay, xu["Open"])
    top, _ = portfoy(ay, G, oz)
    pr = piyasa_gunlere(piyasa_rejimi(xu), pd.DatetimeIndex(ay))
    df = pd.DataFrame({"fazla": (top - xu_r).to_numpy(), "rejim": pr.to_numpy(),
                       "donem": [donem(a) for a in ay]}, index=pd.DatetimeIndex(ay)).dropna(subset=["fazla"])
    ist = {}
    for gk in PIYASA:
        z = {}
        for dn in DON:
            d = df[df.donem == dn]
            g, dg = d[d.rejim == gk]["fazla"], d[(d.rejim != gk) & d.rejim.notna()]["fazla"]
            z[dn] = {"n": int(len(g)), "fazla": float(g.mean()) if len(g) else None,
                     "diger": float(dg.mean()) if len(dg) else None, "diger_n": int(len(dg))}
        if any(z[dn]["n"] < MIN_AY[dn] for dn in DON):
            z["karar"] = "yetersiz"
        elif all(z[dn]["fazla"] < 0 for dn in DON):
            z["karar"] = "gecemiyor"
        elif all(z[dn]["fazla"] > 0 and z[dn]["diger"] is not None and z[dn]["fazla"] > z[dn]["diger"] for dn in DON):
            z["karar"] = "daha_iyi"
        else:
            z["karar"] = "fark_yok"
        ist[gk] = z
    ist["_toplam"] = {dn: {"n": int((df.donem == dn).sum()), "fazla": float(df[df.donem == dn]["fazla"].mean())}
                      for dn in DON}
    return ist


def _y(x, nd=2):
    return "—" if x is None or not np.isfinite(x) else f"{'+' if x >= 0 else '−'}%{abs(x) * 100:.{nd}f}".replace(".", ",")


def rapor_yaz(ist):
    L = ["# RAPOR_16: Rejime göre bölünmüş ölçüm", "",
         f"Üretim: {ist['_tarih']} · {ist['_evren']}. Şartlar ölçümden önce yazıldı (PLAN.md Aşama 7 madde 16, commit a5ab654).",
         "Olay t kapanışında bilinir, t+1 açılışta alınır, t+10 kapanışta satılır; gidiş-dönüş %0,30 maliyet; endekse göre "
         "fazla getiri. Rejim olay günü kapanışında, yalnızca o güne kadarki veriyle belirlenir.", ""]
    for u, ad in UYARILAR.items():
        z = ist["uyari"][u]
        L += [f"## {ad} (uyarı, beklenen yön: aşağı)", "",
              "Bölünmemiş toplam (trader ölçümüyle aynı olmalı): " + " / ".join(
                  f"{_y(z['toplam'][dn]['fazla'])} (n {z['toplam'][dn]['n']})" for dn in DON), ""]
        for bolme, gruplar in (("hisse", {k: v[0] for k, v in HISSE.items()}), ("piyasa", PIYASA)):
            L += [f"### {BOLME_AD[bolme]}", ""]
            satir = []
            for gk, gad in gruplar.items():
                g = z[bolme][gk]
                satir.append([gad] + [f"{_y(g[dn]['fazla'])} (n {g[dn]['n']}; diğer {_y(g[dn]['diger'])})" for dn in DON]
                             + [KARAR_AD[g["karar"]] + (" · zayıf" if g["zayif"] else "") + f" · BH {'evet' if g['bh'] else 'hayır'}"])
            L.append(md_tablo(satir, ["Grup"] + [DON_AD[dn] for dn in DON] + ["Sonuç"]))
            L.append("")
    if ist.get("siralama"):
        s = ist["siralama"]
        L += ["## Aylık sıralama, ay sonundaki piyasa rejimine göre (küçük örnek, bilgi amaçlı)", "",
              "Aylık fazla getiri = maliyet sonrası portföy − XU100. Toplam: " + " / ".join(
                  f"{_y(s['_toplam'][dn]['fazla'])} ({s['_toplam'][dn]['n']} ay)" for dn in DON), ""]
        L.append(md_tablo([[PIYASA[gk]] + [f"{_y(s[gk][dn]['fazla'])} ({s[gk][dn]['n']} ay; diğer {_y(s[gk][dn]['diger'])})"
                                           for dn in DON] + [KARAR_AD[s[gk]["karar"]]] for gk in PIYASA],
                          ["Rejim"] + [DON_AD[dn] for dn in DON] + ["Sonuç"]))
        L.append("")
    L += ["## Sonuç", "",
          "Hiçbir kural değişmez: uyarılar her rejimde gösterilir, sıralama her rejimde aynı uygulanır. 'Daha güçlü' ya da "
          "'tutmuyor' çıkan bir grup panelde ilgili uyarının yanına not olarak yazılır; rejim filtresi ancak ayrı "
          "walk-forward ve canlı defterle denenebilir. Ters ya da beklenmeyen bulgu sonradan kurala çevrilmez.", "",
          "Not: evren bugün BIST30'da olan hisselerden oluşur (hayatta kalma yanlılığı). Yatırım tavsiyesi değildir."]
    RAPOR.write_text("\n".join(L) + "\n", encoding="utf-8")


def main():
    hizli = "--hizli" in sys.argv
    semboller = list(EVREN)[:3] + list(EVREN)[-2:] if hizli else list(EVREN)
    pr_cache = {e: piyasa_rejimi(yukle(e)) for e in set(ENDEKS.values())}
    parcalar = []
    for i, s in enumerate(semboller, 1):
        print(f"{i}/{len(semboller)} {s}", flush=True)
        d = sembol_tablosu(s, pr_cache)
        if d is not None:
            parcalar.append(d)
    tum = pd.concat(parcalar)
    ist = {"_tarih": datetime.now().strftime("%d.%m.%Y"),
           "_evren": f"{len(BIST)} BIST ve {len(EVREN) - len(BIST)} ABD hissesi",
           "uyari": olc_uyari(tum)}
    for u in UYARILAR:
        for b in ("hisse", "piyasa"):
            print(u, b, {g: (z["karar"], [None if z[dn]["fazla"] is None else round(z[dn]["fazla"] * 100, 2) for dn in DON])
                         for g, z in ist["uyari"][u][b].items()})
        print(u, "toplam", [round(ist["uyari"][u]["toplam"][dn]["fazla"] * 100, 2) for dn in DON])
    if hizli:
        print("--hizli: rapor ve JSON YAZILMADI (sonuç sayılmaz).")
        return
    ist["siralama"] = olc_siralama()
    print("siralama", {g: (z["karar"], [None if z[dn]["fazla"] is None else round(z[dn]["fazla"] * 100, 2) for dn in DON])
                       for g, z in ist["siralama"].items() if g != "_toplam"})
    JSON.parent.mkdir(parents=True, exist_ok=True)
    JSON.write_text(json.dumps(ist, ensure_ascii=False, indent=1), encoding="utf-8")
    rapor_yaz(ist)
    print("Rapor:", RAPOR)


if __name__ == "__main__":
    main()
