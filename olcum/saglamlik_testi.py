"""PLAN.md Aşama 7 madde 22: aylık sıralamanın ilk 5'i rastgele 5 hisseden ayrılıyor mu? → RAPOR_22_SAGLAMLIK.md

Kullanım: python -m olcum.saglamlik_testi

Şartlar ölçümden ÖNCE yazıldı (PLAN.md madde 22, commit a9e2f05): her ay o ay getirisi olan hisselerden rastgele 5,
5000 yol (tohum 0), maliyetsiz aylık ortalama getiri. "Sağlam" ancak üç dönemde de sıralamanın yüzdeliği ≥ %95.
"""
import json
import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

import siralama as S
from olcum.altyapi import md_tablo, yuzde
from olcum.evren import BIST, ENDEKS, donem
from olcum.siralama_testi import aylik_getiriler, ozellik_oku
from olcum.veri_indir import yukle

warnings.filterwarnings("ignore")
KOK = Path(__file__).resolve().parent
SONUC = KOK / "sonuclar" / "saglamlik.json"
DONEMLER = ("gelistirme", "dogrulama", "son_sinav")
DONEM_AD = {"gelistirme": "Geliştirme (2018–2023)", "dogrulama": "Doğrulama (2024 – 10.12.2025)", "son_sinav": "Son 12 ay"}
YOL, TOHUM, ESIK = 5000, 0, 0.95


def rastgele_yollar(G, n=S.ILK_N, yol=YOL, tohum=TOHUM):
    """G: DataFrame[ay x sembol] getiriler (NaN = yok). Dönüş: ndarray[yol x ay], her ay rastgele n hissenin ortalaması."""
    rng = np.random.default_rng(tohum)
    out = np.full((yol, len(G)), np.nan)
    for j, (_, satir) in enumerate(G.iterrows()):
        v = satir.dropna().to_numpy(float)
        if len(v) < n:
            continue
        # her yol için tekrarsız n seçim: rastgele sayıların en küçük n'inin sırası
        idx = np.argsort(rng.random((yol, len(v))), axis=1)[:, :n]
        out[:, j] = v[idx].mean(axis=1)
    return out


def yuzdelik(gercek, rastgele):
    """gercek: float; rastgele: dağılım. Gerçeğin, rastgelelerin kaçının üstünde olduğu (eşitler yarım)."""
    r = np.asarray(rastgele, float)
    return float(((r < gercek).sum() + 0.5 * (r == gercek).sum()) / len(r))


def gecer_mi(o):
    return bool(all(d in o for d in DONEMLER) and all(o[d]["yuzdelik"] >= ESIK for d in DONEMLER))


def main():
    oz = {s: ozellik_oku(s) for s in BIST}
    xu = yukle(ENDEKS["BIST"])
    ay, G = aylik_getiriler(oz, pd.DatetimeIndex(xu.index))
    top = []
    for a in ay:
        sec = list(S.puan_tablosu(S.gun_tablosu(oz, a)).dropna(subset=["puan"]).index[:S.ILK_N])
        r = G.loc[a, sec].dropna()
        top.append(float(r.mean()) if len(r) else np.nan)
    top = pd.Series(top, index=ay)
    R = rastgele_yollar(G)
    dn = np.array([donem(a) for a in ay])
    o = {}
    for d in DONEMLER:
        m = (dn == d) & top.notna().to_numpy() & np.isfinite(R[0])
        if m.sum() < 3:
            continue
        rs = np.nanmean(R[:, m], axis=1)
        g = float(top[m].mean())
        o[d] = {"ay": int(m.sum()), "siralama": g, "rastgele_ort": float(rs.mean()),
                "rastgele_p05": float(np.quantile(rs, 0.05)), "rastgele_p95": float(np.quantile(rs, 0.95)),
                "yuzdelik": yuzdelik(g, rs)}
    gecti = gecer_mi(o)
    SONUC.write_text(json.dumps({"uretim": f"{datetime.now():%Y-%m-%d %H:%M}", "gecti": gecti, "yol": YOL, "donem": o},
                                ensure_ascii=False, indent=1), encoding="utf-8")
    yz = lambda x: yuzde(x, 2, isaret=True)
    satir = [[DONEM_AD[d], z["ay"], yz(z["siralama"]), yz(z["rastgele_ort"]), f"{yz(z['rastgele_p05'])} … {yz(z['rastgele_p95'])}",
              f"%{z['yuzdelik'] * 100:.1f}".replace(".", ",")] for d, z in o.items()]
    L = ["# RAPOR_22: Aylık sıralama rastgele seçimden ayrılıyor mu?", "",
         f"Üretim: {datetime.now():%d.%m.%Y %H:%M} · PLAN.md madde 22 · ön kayıt commit a9e2f05", "",
         f"Her ay aynı 31 hisseden rastgele 5 hisse seçildi ({YOL} yol). Sıralamanın ilk 5'i ile rastgele 5'in aylık ortalama "
         "getirisi karşılaştırıldı (ikisi de maliyetsiz, açılıştan açılışa). Evren aynı olduğu için hayatta kalma yanlılığı "
         "iki tarafta da vardır; fark, seçimin kendisinden gelir.", "",
         f"**Şart:** üç dönemde de sıralama rastgele yolların en az %95'inden iyi.", "",
         f"## Sonuç: {'SAĞLAM' if gecti else 'rastgele seçimden her dönemde belirgin ayrılmıyor'}", "",
         md_tablo(satir, ["Dönem", "Ay", "Sıralama ilk 5 (aylık ort.)", "Rastgele 5 (ort.)", "Rastgele %5 … %95",
                          "Sıralama, rastgelelerin yüzde kaçından iyi"]), "",
         "Rastgele 5'in ortalaması eşit ağırlıklı evrene çok yakındır; aradaki fark sıralamanın seçim becerisidir. "
         "Yatırım tavsiyesi değildir.", ""]
    (KOK / "RAPOR_22_SAGLAMLIK.md").write_text("\n".join(L), encoding="utf-8")
    for d, z in o.items():
        print(d, z["ay"], round(z["siralama"] * 100, 2), round(z["rastgele_ort"] * 100, 2), round(z["yuzdelik"] * 100, 1))
    print("Sağlam:", gecti)


if __name__ == "__main__":
    main()
