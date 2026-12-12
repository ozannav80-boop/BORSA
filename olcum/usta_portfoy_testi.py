"""Ustaların risk tarafı: sıralama portföyüne oynaklık yönetimi (17a) ve Minervini trend şablonu filtresi (17b)
→ RAPOR_17_USTA_PORTFOY.md ve sonuclar/usta_portfoy.json

Kullanım: python -m olcum.usta_portfoy_testi            (Evren A ve B)
          python -m olcum.usta_portfoy_testi --hizli    (yalnızca Evren A, dosya yazmaz)

Geçme şartları ölçümden ÖNCE yazıldı (PLAN.md Aşama 7 madde 17, 12.12.2026; ayrı commit de7f5d5):
  17a: w = min(1, σ_XU100 / σ_portföy) (son 126 gün, günlük kapanış), kalan nakit (getiri 0); ay getirisi
       w × net − %0,15 × |Δw|. Geçer ancak Evren A'da üç dönemde de Sharpe (aylık ort / aylık std × √12) yüksek ve
       en büyük düşüş daha küçük.
  17b: puan sırasına göre trend şablonunu geçen ilk 5 hisse, eksik kısım nakit. Geçer ancak Evren A'da üç dönemde de
       aylık ortalama fark ≥ 0 ve en büyük düşüş daha küçük ya da eşit.
  Evren B aynı ölçülerle bilgi. Sıralama değişmez.
"""
import json
import sys
import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

import siralama as S
from olcum.altyapi import md_tablo, portfoy_ozet, supheli_gunler, tarih_bootstrap, yuzde
from olcum.evren import BIST, ENDEKS, GIDIS_DONUS, OLCUM_BAS, donem
from olcum.veri_indir import _dosya, yukle
from ozellikler import normalize

warnings.filterwarnings("ignore")
KOK = Path(__file__).resolve().parent
RAPOR = KOK / "RAPOR_17_USTA_PORTFOY.md"
JSON = KOK / "sonuclar" / "usta_portfoy.json"
TEK_YON = GIDIS_DONUS / 2
VOL_GUN = 126
DON = ("gelistirme", "dogrulama", "son_sinav")
DON_AD = {"gelistirme": "Geliştirme (2018–2023)", "dogrulama": "Doğrulama (2024 – 10.12.2025)", "son_sinav": "Son 12 ay"}
EVREN_AD = {"A": "BIST30 evreni (RAPOR_5)", "B": "Geniş evren, her ay en likit 100 (RAPOR_7)"}


class Fiyat:
    def __init__(self):
        self._d, self._s = {}, {}

    def d(self, s):
        if s not in self._d:
            f = _dosya(s, "1d")
            self._d[s] = normalize(pd.read_parquet(f) if f.exists() else yukle(s))
        return self._d[s]

    def supheli(self, s):
        if s not in self._s:
            self._s[s] = supheli_gunler(self.d(s), s)
        return self._s[s]


def trend_sablonu(d, a):
    """Minervini trend şablonu, a günü kapanışında (yalnızca a'ya kadarki veri). Veri yetmezse False."""
    x = d.loc[:a]
    if len(x) < 252 + 21:
        return False
    c = x["Close"]
    s50, s150, s200 = c.rolling(50).mean(), c.rolling(150).mean(), c.rolling(200).mean()
    k, m50, m150, m200, m200_21 = c.iloc[-1], s50.iloc[-1], s150.iloc[-1], s200.iloc[-1], s200.iloc[-22]
    dip, tepe = x["Low"].tail(252).min(), x["High"].tail(252).max()
    return bool(k > m150 and k > m200 and m150 > m200 and m200 > m200_21 and m50 > m150 and m50 > m200
                and k > m50 and k >= 1.30 * dip and k >= 0.75 * tepe)


def sirali_listeler(evren, takvim):
    """Her ay sonu için puan sırasına göre bütün adaylar (en iyiden kötüye)."""
    ay = S.ay_sonlari(takvim[takvim >= OLCUM_BAS])
    if evren == "A":
        from olcum.siralama_testi import ozellik_oku
        oz = {s: ozellik_oku(s) for s in BIST}
        return ay, [list(S.puan_tablosu(S.gun_tablosu(oz, a)).dropna(subset=["puan"]).index) for a in ay]
    from olcum import genis_evren as GE
    oz, _, _ = GE.oku_hepsi()
    out = []
    for a in ay:
        ev = GE.likit_evren(oz, a, GE.LIKIT_N)
        out.append(list(S.puan_tablosu(S.gun_tablosu({s: oz[s] for s in ev}, a)).dropna(subset=["puan"]).index))
    return ay, out


def pozisyon_getirisi(ay, secimler, F):
    """(ay, sembol) → açılıştan açılışa getiri (maliyet hariç); RAPOR_12'deki 'tut' ile aynı kural."""
    r = {}
    for i in range(len(ay) - 1):
        a, b = ay[i], ay[i + 1]
        for s in secimler[i]:
            d = F.d(s)
            o, idx = d["Open"].to_numpy(float), d.index
            gi, ci = idx.searchsorted(a, "right"), idx.searchsorted(b, "right")
            if gi >= len(idx) or ci >= len(idx) or (idx[gi] - a).days > 7 or (idx[ci] - b).days > 7:
                continue
            if F.supheli(s)[gi:ci + 1].any():
                continue
            r[(a, s)] = o[ci] / o[gi] - 1
    return r


def aylik_portfoy(ay, secimler, F, n=S.ILK_N):
    """Eşit ağırlık (1/n her hisseye; boş yer nakit), taşınmayan giriş/çıkışta tek yön maliyet (RAPOR_12 ile aynı)."""
    r = pozisyon_getirisi(ay, secimler, F)
    out = {}
    for i in range(len(ay) - 1):
        a = ay[i]
        onceki = set(secimler[i - 1]) if i > 0 else set()
        sonraki = set(secimler[i + 1]) if i + 1 < len(secimler) else set()
        net = []
        for s in secimler[i]:
            if (a, s) not in r:
                continue
            c = TEK_YON * ((0 if s in onceki else 1) + (0 if s in sonraki else 1))
            net.append(r[(a, s)] - c)
        if net:   # şablonla 5'ten az hisse seçildiyse boş yerler nakit (getiri 0); veri eksikse mevcutların ortalaması
            out[a] = sum(net) / (n if len(secimler[i]) < n else len(net))
    return pd.Series(out).sort_index()


def oynaklik(F, semboller, a, gun=VOL_GUN):
    """Eşit ağırlıklı sepetin son `gun` gündeki yıllık oynaklığı (günlük kapanış getirisi), a dahil."""
    rr = []
    for s in semboller:
        c = F.d(s)["Close"].loc[:a].tail(gun + 1)
        rr.append(c.pct_change().rename(s))
    if not rr:
        return np.nan
    p = pd.concat(rr, axis=1).dropna(how="all").mean(axis=1).dropna()
    return float(p.std(ddof=1) * np.sqrt(252)) if len(p) > 20 else np.nan


def oynaklik_yonetimi(ay, secimler, F, xu, taban):
    xc = normalize(xu)["Close"]
    w, onceki = {}, 1.0
    out = {}
    for i, a in enumerate(ay[:-1]):
        if a not in taban.index:
            continue
        sp = oynaklik(F, secimler[i], a)
        sx = float(xc.loc[:a].tail(VOL_GUN + 1).pct_change().std(ddof=1) * np.sqrt(252))
        wa = float(min(1.0, sx / sp)) if np.isfinite(sp) and sp > 0 and np.isfinite(sx) else 1.0
        out[a] = wa * taban[a] - TEK_YON * abs(wa - onceki)
        w[a], onceki = wa, wa
    return pd.Series(out).sort_index(), pd.Series(w).sort_index()


def sharpe_aylik(r):
    r = r.dropna()
    return float(r.mean() / r.std(ddof=1) * np.sqrt(12)) if len(r) > 2 and r.std(ddof=1) > 0 else np.nan


def ozet(seri, taban, ekstra=None):
    out = {}
    for dn in DON:
        m = [donem(a) == dn for a in seri.index]
        s, t = seri[m], taban.reindex(seri.index)[m]
        fark = (s - t).dropna()
        bs = tarih_bootstrap(fark.values, fark.index, kume="M") if len(fark) >= 5 else {}
        out[dn] = {"ay": int(len(s)), "ort": float(s.mean()), "sharpe": sharpe_aylik(s), "ozet": portfoy_ozet(s),
                   "fark": float(fark.mean()), "fark_alt": bs.get("alt"), "fark_ust": bs.get("ust")}
        if ekstra is not None:
            out[dn]["ekstra"] = float(ekstra.reindex(s.index).mean())
    return out


def evren_olc(ev, xu, F):
    takvim = pd.DatetimeIndex(normalize(xu).index)
    ay, listeler = sirali_listeler(ev, takvim)
    sec = [lst[:S.ILK_N] for lst in listeler]
    taban = aylik_portfoy(ay, sec, F)
    vy, w = oynaklik_yonetimi(ay, sec, F, xu, taban)
    sec_t, dolu = [], []
    for a, lst in zip(ay, listeler):
        g = [s for s in lst if trend_sablonu(F.d(s), a)][:S.ILK_N]
        sec_t.append(g)
        dolu.append(len(g) / S.ILK_N)
    ts = aylik_portfoy(ay, sec_t, F)
    dolu = pd.Series(dolu, index=ay)
    z = {"taban": ozet(taban, taban), "oynaklik": ozet(vy, taban, w), "sablon": ozet(ts, taban, dolu)}
    sp, xc = oynaklik(F, sec[-1], ay[-1]), normalize(xu)["Close"]
    sx = float(xc.loc[:ay[-1]].tail(VOL_GUN + 1).pct_change().std(ddof=1) * np.sqrt(252))
    z["son"] = {"tarih": f"{ay[-1]:%Y-%m-%d}", "secim": sec[-1], "sigma_portfoy": sp, "sigma_endeks": sx,
                "w": float(min(1.0, sx / sp)) if np.isfinite(sp) and sp > 0 else 1.0,
                "sablon_gecen": [s for s in sec[-1] if trend_sablonu(F.d(s), ay[-1])]}
    return z


def sart(z):
    t = z["taban"]
    a = all(z["oynaklik"][dn]["sharpe"] > t[dn]["sharpe"]
            and z["oynaklik"][dn]["ozet"]["en_buyuk_dusus"] > t[dn]["ozet"]["en_buyuk_dusus"] for dn in DON)
    b = all(z["sablon"][dn]["fark"] >= 0
            and z["sablon"][dn]["ozet"]["en_buyuk_dusus"] >= t[dn]["ozet"]["en_buyuk_dusus"] for dn in DON)
    return {"oynaklik": bool(a), "sablon": bool(b)}


def _y(x, nd=2):
    return "—" if x is None or not np.isfinite(x) else yuzde(x, nd, isaret=True)


def _k(x):
    return "—" if x is None or not np.isfinite(x) else f"{x:.2f}".replace(".", ",")


def rapor_yaz(ist):
    L = ["# RAPOR_17: Ustaların risk tarafı, sıralama portföyüne iki kural", "",
         f"Üretim: {ist['_tarih']}. Şartlar ölçümden önce yazıldı (PLAN.md Aşama 7 madde 17, commit de7f5d5). Kaynak: "
         "ARASTIRMA_USTALAR.md. Seçim, giriş/çıkış ve maliyet RAPOR_12 ile aynı; nakit getirisi sıfır (TL faizi yok "
         "sayıldı, iki kuralın da aleyhine).", ""]
    for ev, z in ist["evren"].items():
        g = z["gecti"]
        L += [f"## {EVREN_AD[ev]}" + (" (ana şart)" if ev == "A" else " (bilgi)"), ""]
        satir = []
        for ad, k in (("Sıralama (olduğu gibi)", "taban"), ("17a Oynaklık yönetimi", "oynaklik"), ("17b Trend şablonu filtresi", "sablon")):
            for dn in DON:
                o = z[k][dn]
                satir.append([ad if dn == "gelistirme" else "", DON_AD[dn], o["ay"], _y(o["ort"]), _k(o["sharpe"]),
                              _y(o["ozet"].get("en_buyuk_dusus"), 1), _y(o["ozet"].get("yillik"), 1),
                              "" if k == "taban" else f"{_y(o['fark'])} ({_y(o['fark_alt'])} … {_y(o['fark_ust'])})",
                              "" if k == "taban" else (f"ort. hisse payı %{o['ekstra'] * 100:.0f}" if k == "oynaklik"
                                                       else f"ort. dolu yer %{o['ekstra'] * 100:.0f}")])
        L.append(md_tablo(satir, ["Kural", "Dönem", "Ay", "Aylık ort.", "Sharpe", "En büyük düşüş", "Yıllık",
                                  "Aylık fark (%90 aralık)", "Not"]))
        L += ["", f"Sonuç: 17a oynaklık yönetimi **{'GEÇTİ' if g['oynaklik'] else 'GEÇMEDİ'}** · 17b trend şablonu "
                  f"**{'GEÇTİ' if g['sablon'] else 'GEÇMEDİ'}**" + (" (Evren A ana şarttır)" if ev == "B" else ""), ""]
    L += ["## Sonuç", "",
          "Sıralama değişmez. Geçen kural Sıralama sekmesinde ölçülmüş bir seçenek olarak gösterilir; sıralamaya eklenmesi "
          "canlı defter ister. İki kural aynı soruda denendi (çoklu deneme). Evren bugün BIST30'da olan hisselerden oluşur "
          "(hayatta kalma yanlılığı); Evren B bu yanlılığı azaltır. Yatırım tavsiyesi değildir."]
    RAPOR.write_text("\n".join(L) + "\n", encoding="utf-8")


def main():
    hizli = "--hizli" in sys.argv
    xu = yukle(ENDEKS["BIST"])
    F = Fiyat()
    ist = {"_tarih": datetime.now().strftime("%d.%m.%Y"), "evren": {}}
    for ev in (("A",) if hizli else ("A", "B")):
        z = evren_olc(ev, xu, F)
        z["gecti"] = sart(z)
        ist["evren"][ev] = z
        for k in ("taban", "oynaklik", "sablon"):
            print(ev, k, {dn: (round(z[k][dn]["ort"] * 100, 2), round(z[k][dn]["sharpe"], 2),
                               round(z[k][dn]["ozet"]["en_buyuk_dusus"] * 100, 1)) for dn in DON}, flush=True)
        print(ev, "gecti", z["gecti"], "son", z["son"], flush=True)
    if hizli:
        print("--hizli: dosya yazılmadı.")
        return
    ist["gecti"] = ist["evren"]["A"]["gecti"]
    JSON.parent.mkdir(parents=True, exist_ok=True)
    JSON.write_text(json.dumps(ist, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    rapor_yaz(ist)
    print("Rapor:", RAPOR)


if __name__ == "__main__":
    main()
