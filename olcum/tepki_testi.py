"""Tepki motorunun iki kısa vade kurulumunu ölçer (tepki_motoru.py). Ön kayıt: kural ve eşikler aşağıda, sonuca bakılarak değiştirilmez.

Kurulumlar (sinyal t kapanışında, plan t-1'e kadarki veriyle; giriş t+1 açılışı; en çok 10 gün):
  tepki: t-1'deki en yakın güçlü tepki bölgesine (en çok 2 ATR aşağıda) t günü değip bölgenin üstünde yeşil kapanış.
         Zarar kes ve hedef1 plandaki gibi.
  tetik: t-1'deki tetik seviyesinin üstünde kapanış ve hacim 20 günlük ortalamanın ≥1,2 katı. Zarar kes plandaki, hedef = hedef2.
Çıkış: zarar kes (aynı gün ikisi de değerse zarar kes sayılır, boşlukta açılış), hedef, ya da 10. gün kapanışı. Maliyet: olcum/maliyet.
Kontrol: her olay için aynı hissede aynı dönemden 10 rastgele gün, aynı zarar kes ve hedef uzaklığı (ATR cinsinden).
Bağlam süzgeçleri (ön kayıt, trader mantığından, iki tane; başka süzgeç denenmez):
  trend: t günü kapanış > SMA200 ve SMA50 > SMA200 (hisse yükseliş trendinde)
  trend_piyasa: trend + XU100 kapanışı kendi SMA200'ünün üstünde
  guclu_hisse (3. ön kayıt, 20.12.2026, sonuca bakmadan önce yazıldı): t günü 63 günlük XU100'e göre getirisi (RS63) o günkü
         31 hisse içinde en iyi %30'da. Projede testi geçen tek şey göreli güç sıralaması olduğu için (RAPOR_22) seçildi.
Geçme şartı: geliştirme (2018-2023) ve doğrulama (2024-2025.12.10) dönemlerinin İKİSİNDE de n ≥ 30, ortalama R > 0 ve kontrolden
en az 0,10 R iyi. Son sınav dönemine bakılmaz. Hayatta kalan hisse yanlılığı vardır (bugünkü büyük hisseler).
Çalıştır: python -m olcum.tepki_testi
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))

import analiz_motoru as M  # noqa: E402
import tepki_motoru as T  # noqa: E402
from olcum.evren import BIST, DOGRULAMA_SON, GELISTIRME_SON, OLCUM_BAS, donem  # noqa: E402
from olcum.maliyet import net_getiri  # noqa: E402

CIKTI = KOK / "olcum" / "sonuclar" / "tepki_testi.json"
SURE, KONTROL_N, MIN_N, FARK = 10, 10, 30, 0.10


def _sim(o, h, l, c, i, zk, hedef):
    """i: giriş günü indeksi (açılış). Döner: R (maliyet sonrası) ya da None."""
    giris = o[i]
    if giris <= zk or hedef <= giris:
        return None
    cikis = None
    for j in range(i, min(i + SURE, len(o))):
        if l[j] <= zk:
            cikis = min(o[j], zk) if j > i else zk
            break
        if h[j] >= hedef:
            cikis = max(o[j], hedef) if j > i else hedef
            break
    if cikis is None:
        cikis = c[min(i + SURE - 1, len(o) - 1)]
    risk = (giris - zk) / giris
    return float(net_getiri(giris, cikis)) / risk


_GUC = None


def guc_tablosu():
    """{sembol: bool Series} t günü RS63 sıralamasında ilk %30 mu (yalnız t'ye kadarki veri)."""
    global _GUC
    if _GUC is None:
        xu = M.naif(M.onbellek_yukle("XU100.IS"))["Close"].astype(float)
        rs = {}
        for s in BIST:
            d = M.onbellek_yukle(s)
            if d is not None:
                c = M.naif(d)["Close"].astype(float)
                rs[s] = c.pct_change(63) - xu.reindex(c.index, method="ffill").pct_change(63)
        t = pd.DataFrame(rs)
        _GUC = (t.rank(axis=1, pct=True) >= 0.70)
    return _GUC


def hisse(sembol):
    d = M.naif(M.onbellek_yukle(sembol))
    if d is None or len(d) < 400:
        return []
    d = d[d.index <= DOGRULAMA_SON + pd.Timedelta(days=20)]
    o, h, l, c, v = (d[k].astype(float).values for k in ("Open", "High", "Low", "Close", "Volume"))
    atr = M._atr(d).values
    vo = pd.Series(v).shift(1).rolling(20).mean().values
    idx = d.index
    cs = pd.Series(c)
    s50, s200 = cs.rolling(50).mean().values, cs.rolling(200).mean().values
    xu = M.naif(M.onbellek_yukle("XU100.IS"))["Close"].astype(float)
    xu_ok = (xu > xu.rolling(200).mean()).reindex(idx, method="ffill").fillna(False).values
    gt = guc_tablosu()
    guc_ok = gt[sembol].reindex(idx).fillna(False).values if sembol in gt else np.zeros(len(idx), bool)
    rng = np.random.default_rng(abs(hash(sembol)) % 2**32)
    olaylar = []
    bas = max(idx.searchsorted(OLCUM_BAS), 260)
    for t in range(bas, len(d) - SURE - 1):
        if idx[t] > DOGRULAMA_SON:
            break
        aday_tepki = c[t] > o[t] and l[t] < c[t - 1] - 0.2 * atr[t - 1]
        aday_tetik = vo[t] > 0 and v[t] >= 1.2 * vo[t] and c[t] > c[t - 1]
        if not (aday_tepki or aday_tetik):
            continue
        x = d.iloc[max(0, t - 400):t]                    # t-1'e kadar
        a = float(atr[t - 1])
        try:
            kv = T.kisa_vade(x, a, M.seviyeler(x, a), olcum={})
        except Exception:
            continue
        for p in kv["planlar"]:
            if p["kod"] == "tepki" and aday_tepki:
                b = p["bolge"]
                if not (l[t] <= b["ust"] and c[t] > b["ust"]):
                    continue
                hedef = p["hedef1"]
            elif p["kod"] == "tetik" and aday_tetik:
                if not c[t] > p["giris"]:
                    continue
                hedef = p["hedef2"]
            else:
                continue
            r = _sim(o, h, l, c, t + 1, p["zarar_kes"], hedef)
            if r is None:
                continue
            zk_atr, hd_atr = (o[t + 1] - p["zarar_kes"]) / a, (hedef - o[t + 1]) / a
            dnm = donem(idx[t])
            ayni = [k for k in range(bas, len(d) - SURE - 1) if donem(idx[k]) == dnm and abs(k - t) > SURE]
            kr = []
            for k in rng.choice(ayni, size=min(KONTROL_N, len(ayni)), replace=False):
                ak = float(atr[k - 1])
                rk = _sim(o, h, l, c, k, o[k] - zk_atr * ak, o[k] + hd_atr * ak)
                if rk is not None:
                    kr.append(rk)
            olaylar.append({"sembol": sembol, "tarih": str(idx[t].date()), "kod": p["kod"], "donem": dnm, "R": r,
                            "kontrol_R": float(np.mean(kr)) if kr else None, "guclu": p["uygun"],
                            "trend": bool(c[t] > s200[t] and s50[t] > s200[t]), "piyasa": bool(xu_ok[t]),
                            "guc": bool(guc_ok[t])})
    return olaylar


def ozet(ol):
    out = {}
    for kod in ("tepki", "tetik"):
        for filtre in ("hepsi", "uygun", "trend", "trend_piyasa", "guclu_hisse", "guclu_hisse_trend"):
            sec = {"hepsi": lambda e: True, "uygun": lambda e: e["guclu"],
                   "trend": lambda e: e["guclu"] and e["trend"],
                   "trend_piyasa": lambda e: e["guclu"] and e["trend"] and e["piyasa"],
                   "guclu_hisse": lambda e: e["guclu"] and e.get("guc"),
                   "guclu_hisse_trend": lambda e: e["guclu"] and e.get("guc") and e["trend"]}[filtre]
            z = [e for e in ol if e["kod"] == kod and sec(e)]
            parca = {}
            for dn in ("gelistirme", "dogrulama"):
                y = [e for e in z if e["donem"] == dn and e["kontrol_R"] is not None]
                if not y:
                    parca[dn] = {"n": 0}
                    continue
                R = np.array([e["R"] for e in y]); K = np.array([e["kontrol_R"] for e in y])
                parca[dn] = {"n": len(y), "ort_R": round(float(R.mean()), 3), "kontrol_R": round(float(K.mean()), 3),
                             "isabet": round(float((R > 0).mean()), 3), "fark": round(float(R.mean() - K.mean()), 3)}
            gecti = all(parca[dn].get("n", 0) >= MIN_N and parca[dn]["ort_R"] > 0 and parca[dn]["fark"] >= FARK
                        for dn in ("gelistirme", "dogrulama"))
            out[f"{kod}_{filtre}"] = {"donemler": parca, "gecti": gecti,
                                      "n": sum(parca[dn].get("n", 0) for dn in parca)}
    return out


def main():
    with ProcessPoolExecutor() as ex:
        ol = [e for r in ex.map(hisse, BIST) for e in r]
    oz = ozet(ol)
    def en_iyi(kod):                                     # geçen süzgeç varsa onu, yoksa süzgeçsiz sonucu yaz
        for f in ("guclu_hisse_trend", "guclu_hisse", "trend_piyasa", "trend", "uygun"):
            if oz[f"{kod}_{f}"]["gecti"]:
                return dict(oz[f"{kod}_{f}"], suzgec=f)
        return dict(oz[f"{kod}_uygun"], suzgec="uygun")
    sonuc = {"tepki": en_iyi("tepki"), "tetik": en_iyi("tetik"), "ayrinti": oz,
             "not": "Ön kayıtlı kural. Son sınav dönemine bakılmadı. Hayatta kalan hisse yanlılığı var. Yatırım tavsiyesi değildir.",
             "olay_sayisi": len(ol)}
    CIKTI.write_text(json.dumps(sonuc, ensure_ascii=False, indent=1), encoding="utf-8")
    pd.DataFrame(ol).to_csv(CIKTI.with_suffix(".csv"), index=False)
    print(json.dumps(oz, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
