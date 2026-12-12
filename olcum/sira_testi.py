"""PLAN.md Aşama 7 madde 19: sıranın kendisi hisse başına karar olarak kullanılabilir mi? → RAPOR_19_SIRA.md

Kullanım: python -m olcum.sira_testi

Soru: aylık sıralama (siralama.py) yalnızca "ilk 5 portföyü" olarak ölçüldü (RAPOR_5). Panelin ana ekranı her BIST hissesi
için "sıralamada kaçıncı" diyecekse sıranın her seviyede bilgi taşıdığı gösterilmeli: iyi sıradaki hisseler sonraki ay
kötü sıradakilerden daha iyi gitmeli.

Yöntem: her ay sonunda 31 hisse bileşik puana göre sıralanır ve altı gruba ayrılır (1–5, 6–10, 11–15, 16–20, 21–25, 26+).
Her grubun sonraki ayki eşit ağırlıklı getirisi (açılıştan açılışa, maliyetsiz; siralama_testi ile aynı) − XU100.
Ayrıca her ay sıra ile sonraki ay getirisi arasındaki Spearman korelasyonu (negatif = iyi sıra yüksek getiri).

Geçme şartı (ölçümden önce yazıldı, commit 48c4de8): üç dönemde de ilk grup > 0 ve son grubun üstünde, ve Spearman
ortalaması < 0.
"""
import json
import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

import siralama as S
from olcum.altyapi import md_tablo, sayi, tarih_bootstrap, yuzde
from olcum.evren import BIST, ENDEKS, donem
from olcum.siralama_testi import aylik_getiriler, endeks_aylik, ozellik_oku
from olcum.veri_indir import yukle

warnings.filterwarnings("ignore")
KOK = Path(__file__).resolve().parent
SONUC = KOK / "sonuclar" / "sira.json"
DONEMLER = ("gelistirme", "dogrulama", "son_sinav")
DONEM_AD = {"gelistirme": "Geliştirme (2018–2023)", "dogrulama": "Doğrulama (2024 – 10.12.2025)",
            "son_sinav": "Son 12 ay"}
GRUP_BOY = 5
GRUPLAR = ["1–5", "6–10", "11–15", "16–20", "21–25", "26+"]


def grup_adi(sira, boy=GRUP_BOY, gruplar=GRUPLAR):
    """1'den başlayan sıradan grup adı (son grup kalan hepsini alır)."""
    return gruplar[min((sira - 1) // boy, len(gruplar) - 1)]


def aylik_siralar(oz, ay):
    """Her ay sonu için {sembol: sıra} (1 = en güçlü); puanı olmayan hisse yok."""
    out = {}
    for a in ay:
        p = S.puan_tablosu(S.gun_tablosu(oz, a)).dropna(subset=["puan"])
        out[a] = {s: i + 1 for i, s in enumerate(p.index)}
    return out


def grup_getirileri(siralar, G, xu_r):
    """Dönüş: (DataFrame[ay x grup] endekse göre fazla getiri, Series[ay] Spearman)."""
    fazla, rho = {}, {}
    for a, sr in siralar.items():
        if a not in G.index or not np.isfinite(xu_r.get(a, np.nan)):
            continue
        r = G.loc[a].dropna()
        ortak = [s for s in sr if s in r.index]
        if len(ortak) < 10:
            continue
        df = pd.DataFrame({"sira": [sr[s] for s in ortak], "r": [r[s] for s in ortak]})
        df["grup"] = df.sira.map(grup_adi)
        fazla[a] = (df.groupby("grup").r.mean() - xu_r[a]).reindex(GRUPLAR)
        rho[a] = float(df.sira.rank().corr(df.r.rank()))
    return pd.DataFrame(fazla).T.sort_index(), pd.Series(rho).sort_index()


def ozetle(F, rho):
    dn = pd.Series([donem(a) for a in F.index], index=F.index)
    out = {}
    for d in DONEMLER:
        m = dn == d
        if m.sum() < 3:
            continue
        f = F[m]
        fark = (f[GRUPLAR[0]] - f[GRUPLAR[-1]]).dropna()
        out[d] = {"ay": int(m.sum()),
                  "grup": {g: float(f[g].mean()) for g in GRUPLAR},
                  "ilk_eksi_son": float(fark.mean()),
                  "bs_fark": tarih_bootstrap(fark.values, fark.index, kume="M"),
                  "rho": float(rho[m].mean()),
                  "rho_neg_oran": float((rho[m] < 0).mean()),
                  "bs_rho": tarih_bootstrap(rho[m].values, rho[m].index, kume="M")}
    return out


def gecer_mi(o):
    """PLAN.md madde 19 şartı: üç dönemde de ilk grup > 0, ilk grup > son grup, Spearman ortalaması < 0."""
    if not all(d in o for d in DONEMLER):
        return False
    return all(o[d]["grup"][GRUPLAR[0]] > 0 and o[d]["grup"][GRUPLAR[0]] > o[d]["grup"][GRUPLAR[-1]] and o[d]["rho"] < 0
               for d in DONEMLER)


def zayif_mi(o):
    """Geçse bile: üç dönemden herhangi birinde ilk−son farkının %90 aralığı sıfırı içeriyorsa etki küçük."""
    return any(not (o[d]["bs_fark"]["alt"] > 0) for d in DONEMLER if d in o)


def rapor_yaz(o, gecti, zayif, dosya=KOK / "RAPOR_19_SIRA.md"):
    yz = lambda x: yuzde(x, 2, isaret=True)
    L = ["# RAPOR_19: Sıranın kendisi hisse başına karar olarak kullanılabilir mi?", "",
         f"Üretim: {datetime.now():%d.%m.%Y %H:%M} · PLAN.md Aşama 7 madde 19 · ön kayıt commit 48c4de8", "",
         "**Soru.** Aylık sıralama (RAPOR_5) yalnızca 'ilk 5 portföyü' olarak ölçüldü. Panelin ana ekranı her BIST hissesi "
         "için 'sıralamada kaçıncı, hangi grupta' diyecekse, sıranın her seviyede bilgi taşıması gerekir.", "",
         "**Yöntem.** Her ay sonunda 31 hisse bileşik puana göre sıralanıp altı gruba ayrıldı. Her grubun sonraki ayki "
         "eşit ağırlıklı getirisi − XU100 (açılıştan açılışa, maliyetsiz). Spearman: her ay sıra ile sonraki ay getirisi "
         "arasındaki sıra korelasyonu; negatif = iyi sıradaki hisse daha çok kazanıyor.", "",
         "**Geçme şartı (önceden yazıldı):** üç dönemde de ilk grup > 0, ilk grup > son grup ve Spearman ortalaması < 0.", "",
         f"## Sonuç: {'GEÇTİ' if gecti else 'GEÇMEDİ'}" + (" (zayıf: bir dönemde fark aralığı sıfırı içeriyor)" if gecti and zayif else ""), ""]
    satir = []
    for d in DONEMLER:
        if d not in o:
            continue
        z = o[d]
        satir.append([DONEM_AD[d], z["ay"]] + [yz(z["grup"][g]) for g in GRUPLAR] + [yz(z["ilk_eksi_son"]), sayi(z["rho"], 3)])
    L += ["Aylık ortalama, XU100'e göre fazla getiri (maliyetsiz):", "",
          md_tablo(satir, ["Dönem", "Ay"] + [f"Sıra {g}" for g in GRUPLAR] + ["İlk − son", "Spearman"]), ""]
    satir = []
    for d in DONEMLER:
        if d not in o:
            continue
        z = o[d]
        b, r = z["bs_fark"], z["bs_rho"]
        satir.append([DONEM_AD[d], f"{yz(b['alt'])} … {yz(b['ust'])}" if b else "—",
                      f"{sayi(r['alt'], 3)} … {sayi(r['ust'], 3)}" if r else "—", yuzde(z["rho_neg_oran"], 0)])
    L += ["%90 aralıklar (aya göre kümelenmiş bootstrap):", "",
          md_tablo(satir, ["Dönem", "İlk − son farkı", "Spearman", "Spearman'ın negatif olduğu ay oranı"]), "",
          "## Okuma", "",
          "- Bu ölçüm maliyetsizdir; portföy kuralının maliyet sonrası sonucu RAPOR_5'tedir.",
          "- Evren bugünün büyük BIST hisseleri: hayatta kalma yanlılığı vardır (RAPOR_7 geniş evren kontrolü).",
          "- Sıra bir aylık görelidir: 'endeksten iyi gitme olasılığı daha yüksek' demektir, 'fiyat yükselecek' demek değildir.",
          "- Yatırım tavsiyesi değildir.", ""]
    dosya.write_text("\n".join(L), encoding="utf-8")


def main():
    oz = {s: ozellik_oku(s) for s in BIST}
    xu = yukle(ENDEKS["BIST"])
    ay, G = aylik_getiriler(oz, pd.DatetimeIndex(xu.index))
    xu_r = endeks_aylik(ay, xu["Open"])
    F, rho = grup_getirileri(aylik_siralar(oz, ay), G, xu_r)
    o = ozetle(F, rho)
    gecti, zayif = gecer_mi(o), zayif_mi(o)
    SONUC.write_text(json.dumps({"uretim": f"{datetime.now():%Y-%m-%d %H:%M}", "gecti": gecti, "zayif": zayif,
                                 "gruplar": GRUPLAR, "grup_boy": GRUP_BOY, "donem": o}, ensure_ascii=False, indent=1),
                     encoding="utf-8")
    rapor_yaz(o, gecti, zayif)
    for d in DONEMLER:
        if d in o:
            print(d, o[d]["ay"], {g: round(v * 100, 2) for g, v in o[d]["grup"].items()}, "rho", round(o[d]["rho"], 3))
    print("RAPOR_19_SIRA.md yazıldı. Geçti:", gecti, "zayıf:", zayif)


if __name__ == "__main__":
    main()
