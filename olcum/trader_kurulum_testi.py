"""TRADER sekmesi kurulumları (K1–K4), geçmiş veride → olcum/RAPOR_TRADER.md ve sonuclar/trader_kurulum_istatistik.json

Kullanım: python -m olcum.trader_kurulum_testi            (31 BIST hissesi)
          python -m olcum.trader_kurulum_testi --hizli    (5 hisse; rapor yazmaz)

Geçme şartları ölçümden ÖNCE yazıldı (PLAN.md Aşama 7 madde 30, 13.12.2026; ayrı commit 7c8c292).
Kural kodu trader_kurulum.py'dedir (panel aynı fonksiyonları kullanır): kurulumlar_t, islem_yonet, piyasa_serisi.
"""
import json
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from olcum.altyapi import md_tablo, supheli_gunler, tarih_bootstrap, yuzde
from olcum.evren import BIST, GIDIS_DONUS, OLCUM_BAS, SON_SINAV_BAS, DOGRULAMA_SON, GELISTIRME_SON, donem

warnings.filterwarnings("ignore")
KOK = Path(__file__).resolve().parent
RAPOR = KOK / "RAPOR_TRADER.md"
IST = KOK / "sonuclar" / "trader_kurulum_istatistik.json"
DON = ("gelistirme", "dogrulama", "son_sinav")
DON_AD = {"gelistirme": "Geliştirme (2018–2023)", "dogrulama": "Doğrulama (2024 – 10.12.2025)",
          "son_sinav": "Son 12 ay (11.12.2025 – 11.12.2026)"}
KARAR_DON = ("dogrulama", "son_sinav")
N_MIN = 30
TEKRAR = 1000
ISINMA = 260
VARYANT = {"kapali_hepsi": "Filtre kapalı, bütün hisseler", "acik_hepsi": "Filtre açık, bütün hisseler (ANA)",
           "kapali_ilk5": "Filtre kapalı, yalnız aylık ilk 5", "acik_ilk5": "Filtre açık, yalnız aylık ilk 5"}
ANA = "acik_hepsi"


def _donem_yil(dn, son_gun):
    bas = {"gelistirme": OLCUM_BAS, "dogrulama": GELISTIRME_SON + pd.Timedelta(days=1), "son_sinav": SON_SINAV_BAS}[dn]
    bit = {"gelistirme": GELISTIRME_SON, "dogrulama": DOGRULAMA_SON, "son_sinav": son_gun}[dn]
    return max((bit - bas).days / 365.25, 1e-9)


def aylik_siralar():
    """{ay sonu tarihi: {sembol: sıra}} — siralama.py'nin bileşik puanıyla (yalnızca o güne kadarki özellikler)."""
    import siralama as S
    from olcum.siralama_testi import ozellik_oku
    from olcum.veri_indir import yukle
    oz = {s: ozellik_oku(s) for s in BIST}
    takvim = yukle("XU100.IS").index
    out = {}
    for a in S.ay_sonlari(takvim[takvim >= OLCUM_BAS - pd.Timedelta(days=40)]):
        p = S.puan_tablosu(S.gun_tablosu(oz, a)).dropna(subset=["puan"])
        out[a] = {s: int(r) for s, r in p["sira"].items()}
    return out


def _sira_bul(siralar, ay_sonlari, tarih):
    """t'nin ayından önceki son ay sonunun sırası."""
    ilk = pd.Timestamp(tarih).to_period("M").start_time
    i = int(np.searchsorted(ay_sonlari, ilk)) - 1
    return siralar[ay_sonlari[i]] if i >= 0 else {}


def _sembol(arg):
    s, siralar = arg
    import trader_kurulum as T
    from gostergeler import gostergeler
    from olcum.veri_indir import yukle
    ham = yukle(s)
    if ham is None or len(ham) < 400:
        return None
    xu = yukle("XU100.IS")
    x = gostergeler(ham)
    x = x[x["Close"].notna()]
    d = T.hazirla(x)
    sup = supheli_gunler(x, s)
    piy = T.piyasa_serisi(xu).reindex(d.index, method="ffill")
    xo, xc = (xu[k].reindex(d.index, method="ffill").to_numpy(float) for k in ("Open", "Close"))
    ay = sorted(siralar)
    idx = d.index
    bas = max(ISINMA, int(np.searchsorted(idx, OLCUM_BAS)))
    on = np.zeros(len(d), bool)
    for k in T.KOD:
        on |= d[f"{k}_ON"].fillna(False).to_numpy(bool)
    sat, acilmadi = [], []
    for t in np.where(on)[0]:
        if t < bas:
            continue
        for k in T.kurulumlar_t(d, int(t)):
            r = T.islem_yonet(d, int(t), k["stop"], k["tp1"], k["tp2"])
            if r["durum"] == "acilmadi":
                acilmadi.append((k["kod"], donem(idx[t])))
                continue
            if r["durum"] != "kapandi":
                continue
            tc = r["t_cikis"]
            if sup[t:tc + 1].any():
                continue
            sr = _sira_bul(siralar, ay, idx[t]).get(s)
            puan, _ = T.guc_puani(k, d, sr, xu)
            xu_r = xc[tc] / xo[t + 1] - 1
            sat.append({"sembol": s, "kod": k["kod"], "tarih": idx[t], "t": int(t), "giris_tarih": r["giris_tarih"],
                        "cikis_tarih": r["cikis_tarih"], "gun": int(r["gun"]), "giris": r["giris"], "stop": k["stop"],
                        "risk_orani": (r["giris"] - k["stop"]) / r["giris"], "rr": k["rr"], "getiri": r["getiri"],
                        "R": r["R"], "sonuc": r["sonuc"], "endeks": xu_r, "fazla": r["getiri"] - xu_r,
                        "piyasa": piy.iloc[t], "sira": sr, "puan": puan, "donem": donem(idx[t])})
    # rastgele giriş tabanı: her gün t ve tutma süresi g (1..20) için endekse göre getiri
    o, c = d["Open"].to_numpy(float), d["Close"].to_numpy(float)
    N = len(c)
    rast = np.full((N, T.SURE + 1), np.nan)
    sup_c = np.concatenate([[0], np.cumsum(sup.astype(int))])
    for g in range(1, T.SURE + 1):
        tt = np.arange(bas, N - g)
        r_ = c[tt + g] / o[tt + 1] - 1 - GIDIS_DONUS - (xc[tt + g] / xo[tt + 1] - 1)
        temiz = (sup_c[tt + g + 1] - sup_c[tt]) == 0
        rast[tt, g] = np.where(temiz, r_, np.nan)
    dn = np.array([donem(z) for z in idx])
    return pd.DataFrame(sat), acilmadi, {"rast": rast, "donem": dn, "sembol": s}


def rastgele_dagilim(g, tabanlar, tekrar=TEKRAR, tohum=0):
    """g: işlemler (bir dönem). Her işlem için aynı hisse + aynı dönemden rastgele gün, aynı tutma süresi.
    Dönüş: tekrar adet ortalama (endekse göre)."""
    rng = np.random.default_rng(tohum)
    top = np.zeros(tekrar)
    n = 0
    for (s, dn, gun), grp in g.groupby(["sembol", "donem", "gun"]):
        tb = tabanlar[s]
        aday = tb["rast"][(tb["donem"] == dn), gun]
        aday = aday[np.isfinite(aday)]
        if not len(aday):
            continue
        k = len(grp)
        top += aday[rng.integers(0, len(aday), size=(tekrar, k))].sum(axis=1)
        n += k
    return top / max(n, 1)


def portfoy(g, filtre_acik, yil):
    """Gerçekleşen sonuçla sermaye eğrisi (PLAN.md 30 portföy notu). Dönüş: {yillik, en_buyuk_dusus, alinan}."""
    import trader_kurulum as T
    if not len(g):
        return {"yillik": None, "en_buyuk_dusus": None, "alinan": 0}
    g = g.sort_values(["giris_tarih", "puan"], ascending=[True, False])
    acik = []                 # (çıkış tarihi, kâr)
    kapanan = []              # (çıkış tarihi, kâr)
    sermaye0 = 1.0
    for _, z in g.iterrows():
        D = z["giris_tarih"]
        kapanan += [a for a in acik if a[0] < D]
        acik = [a for a in acik if a[0] >= D]
        if len(acik) >= T.MAKS_ISLEM:
            continue
        risk = T.RISK.get(z["piyasa"], 0.0) if filtre_acik else T.RISK["yesil"]
        if risk <= 0:
            continue
        sermaye = sermaye0 + sum(p for _, p in kapanan)
        pay = min(risk / z["risk_orani"], T.MAKS_POZ_PAY) if z["risk_orani"] > 0 else 0
        acik.append((z["cikis_tarih"], sermaye * pay * z["getiri"]))
    kapanan += acik
    kapanan.sort(key=lambda a: a[0])
    egri = sermaye0 + np.cumsum([p for _, p in kapanan])
    tepe = np.maximum.accumulate(np.concatenate([[sermaye0], egri]))[1:]
    son = float(egri[-1]) if len(egri) else 1.0
    return {"yillik": float(max(son, 1e-9) ** (1 / yil) - 1), "en_buyuk_dusus": float((egri / tepe - 1).min()) if len(egri) else 0.0,
            "alinan": len(kapanan), "toplam": son - 1}


def _ozet(g, tabanlar, yil, filtre_acik):
    if not len(g):
        return {"n": 0}
    bs = tarih_bootstrap(g["fazla"].to_numpy(float), g["tarih"]) if len(g) >= 5 else {"alt": np.nan, "ust": np.nan}
    rd = rastgele_dagilim(g, tabanlar)
    pf = portfoy(g, filtre_acik, yil)
    return {"n": int(len(g)), "yilda": len(g) / yil, "kazanma": float((g["getiri"] > 0).mean()),
            "ort_R": float(g["R"].mean()), "ort": float(g["getiri"].mean()), "fazla": float(g["fazla"].mean()),
            "fazla_alt": float(bs["alt"]), "fazla_ust": float(bs["ust"]), "rast_ort": float(rd.mean()),
            "rast_p95": float(np.quantile(rd, 0.95)), "tp1_orani": float(g["sonuc"].str.startswith("tp1").mean()),
            "stop_orani": float((g["sonuc"] == "stop").mean()), "ort_gun": float(g["gun"].mean()),
            "portfoy_yillik": pf["yillik"], "portfoy_dusus": pf["en_buyuk_dusus"], "portfoy_alinan": pf["alinan"],
            "hisse": int(g["sembol"].nunique())}


def karar(ist_kod):
    """PLAN.md 30'un birebir kodu (ana varyant): 'gecti' / 'gecmedi' / 'yok' (karar verilemez)."""
    z = {dn: ist_kod.get(dn, {"n": 0}) for dn in KARAR_DON}
    if any(z[dn]["n"] < N_MIN for dn in KARAR_DON):
        return "yok"
    return "gecti" if all(z[dn]["fazla"] > 0 and z[dn]["fazla"] > z[dn]["rast_p95"] for dn in KARAR_DON) else "gecmedi"


def kiyaslar(son_gun):
    """XU100 al-tut ve aylık ilk 5 (dönemde yıllık)."""
    from olcum.altyapi import portfoy_ozet
    from olcum.siralama_testi import aylik_getiriler, ozellik_oku, portfoy as sp
    from olcum.veri_indir import yukle
    xu = yukle("XU100.IS")
    out = {}
    oz = {s: ozellik_oku(s) for s in BIST}
    ay, G = aylik_getiriler(oz, pd.DatetimeIndex(xu.index))
    top, _ = sp(ay, G, oz)
    for dn in DON:
        m = np.array([donem(t) == dn for t in xu.index])
        x = xu[m]
        yil = _donem_yil(dn, son_gun)
        xa = float(x["Close"].iloc[-1] / x["Open"].iloc[0]) ** (1 / yil) - 1 if len(x) else None
        tm = top[[donem(a) == dn for a in top.index]].dropna()
        out[dn] = {"xu_yillik": xa, "ilk5_yillik": portfoy_ozet(tm).get("yillik") if len(tm) >= 3 else None,
                   "ilk5_ay": int(len(tm))}
    return out


def olc(tr, acilmadi, tabanlar, son_gun):
    ist = {"_tarih": datetime.now().strftime("%d.%m.%Y"), "_evren": f"{len(BIST)} BIST hissesi ({tr.sembol.nunique()} hissede kurulum çıktı)",
           "_son_gun": f"{son_gun:%d.%m.%Y}", "_on_kayit": "7c8c292", "ana_varyant": ANA, "varyant": {}}
    for v in VARYANT:
        acik_f = v.startswith("acik")
        g0 = tr[tr.piyasa.isin(["yesil", "sari"])] if acik_f else tr
        if v.endswith("ilk5"):
            g0 = g0[g0.sira.notna() & (g0.sira <= 5)]
        ist["varyant"][v] = {}
        for kod in ("K1", "K2", "K3", "K4", "HEPSI"):
            g1 = g0 if kod == "HEPSI" else g0[g0.kod == kod]
            ist["varyant"][v][kod] = {dn: _ozet(g1[g1.donem == dn], tabanlar, _donem_yil(dn, son_gun), acik_f) for dn in DON}
    ist["ana"] = ist["varyant"][ANA]
    ist["karar"] = {k: karar(ist["ana"][k]) for k in ("K1", "K2", "K3", "K4")}
    ist["alt_grup_gecti"] = {k: [v for v in VARYANT if v != ANA and karar(ist["varyant"][v][k]) == "gecti"]
                             for k in ("K1", "K2", "K3", "K4")}
    ac = pd.DataFrame(acilmadi, columns=["kod", "donem"]) if acilmadi else pd.DataFrame(columns=["kod", "donem"])
    ist["acilmadi"] = {k: int((ac.kod == k).sum()) for k in ("K1", "K2", "K3", "K4")}
    ist["kiyas"] = kiyaslar(son_gun)
    ist["denenen_varyant"] = len(VARYANT) * 4
    return ist


def _y(x, nd=2):
    return "—" if x is None or not np.isfinite(x) else yuzde(x, nd, isaret=True)


def _o(x):
    return "—" if x is None or not np.isfinite(x) else yuzde(x, 0)


def _s(x, nd=2):
    return "—" if x is None or not np.isfinite(x) else f"{x:.{nd}f}".replace(".", ",")


KARAR_AD = {"gecti": "GEÇTİ", "gecmedi": "GEÇMEDİ", "yok": "KARAR VERİLEMEZ (işlem < 30)"}


def _tablo(blok):
    sat = []
    for dn in DON:
        z = blok[dn]
        if not z.get("n"):
            sat.append([DON_AD[dn], 0] + ["—"] * 10)
            continue
        sat.append([DON_AD[dn], f"{z['n']} ({z['hisse']})", _s(z["yilda"], 1), _o(z["kazanma"]), _s(z["ort_R"]),
                    _y(z["ort"]), _y(z["fazla"]), f"{_y(z['fazla_alt'])} … {_y(z['fazla_ust'])}",
                    f"{_y(z['rast_ort'])} / {_y(z['rast_p95'])}", _o(z["tp1_orani"]),
                    _y(z["portfoy_yillik"], 1), _y(z["portfoy_dusus"], 1)])
    return md_tablo(sat, ["Dönem", "İşlem (hisse)", "Yılda", "Kazanma", "Ort. R", "İşlem başı", "Endekse göre",
                          "%90 aralık", "Rastgele ort. / %95", "TP1'e varan", "Portföy yıllık", "Portföy en büyük düşüş"])


def rapor_yaz(ist):
    L = ["# Rapor: TRADER sekmesi kurulumları (K1–K4), geçmiş veride", "",
         f"Üretim: {ist['_tarih']} · `python -m olcum.trader_kurulum_testi` · evren: {ist['_evren']}, 2018 – "
         f"{ist['_son_gun']} · ön kayıt {ist['_on_kayit']} (PLAN.md madde 30).", "",
         "Kural: her gün yalnızca o güne kadarki veriyle `trader_kurulum.kurulumlar_t` (panel aynı fonksiyonu kullanır). "
         "Giriş ertesi gün açılış; TP1'de yarısı satılır, zarar kes girişe çekilir; kalan yarı TP2'de ya da 10 günlük "
         "ortalamanın altında kapanışta; en geç 20 iş günü. Maliyet tek yön %0,15. Endekse göre = getiri − aynı pencerede "
         "XU100 (giriş açılışından çıkış kapanışına). Rastgele: her işlem için aynı hisse, aynı dönem, rastgele gün, aynı "
         "tutma süresi; 1000 tekrarın ortalaması ve %95 dilimi. Aralık: haftaya göre kümelenmiş bootstrap (%90). "
         "Portföy: %1 risk (filtre açıkken sarıda %0,5), pozisyon en fazla sermayenin 1/5'i, aynı anda en fazla 5 işlem, "
         "gerçekleşen sonuçla.", "",
         "**Geçme şartı (ana varyant: filtre açık, bütün hisseler):** doğrulama VE son 12 ayda işlem ≥ 30, endekse göre "
         "ortalama > 0 ve rastgele girişin %95 diliminden büyük. İşlem < 30 → karar verilemez.", "",
         "## Sonuç", ""]
    for k in ("K1", "K2", "K3", "K4"):
        ek = ""
        if ist["alt_grup_gecti"][k]:
            ek = " · alt grupta geçti: " + ", ".join(VARYANT[v] for v in ist["alt_grup_gecti"][k]) + \
                 " (yeni ön kayıt + canlı defter gerekir; rozet değişmez)"
        L.append(f"- **{k} {__import__('trader_kurulum').AD[k]}: {KARAR_AD[ist['karar'][k]]}**{ek}")
    L += ["", f"Denenen varyant sayısı: {ist['denenen_varyant']} (4 kurulum × filtre açık/kapalı × bütün hisseler/ilk 5). "
          "Bu kadar varyantta birinin şansla geçmesi beklenebilir; yalnızca ana varyant karar verir.", ""]
    kv = ist["kiyas"]
    L += ["## Kıyaslar (dönemde yıllık)", "",
          md_tablo([[DON_AD[dn], _y(kv[dn]["xu_yillik"], 1), _y(kv[dn]["ilk5_yillik"], 1)] for dn in DON],
                   ["Dönem", "XU100 al-tut", "Aylık ilk 5'i ay sonu almak"]), ""]
    for k in ("K1", "K2", "K3", "K4", "HEPSI"):
        baslik = "Bütün kurulumlar birlikte (bilgi)" if k == "HEPSI" else f"{k} {__import__('trader_kurulum').AD[k]}"
        L += [f"## {baslik}", ""]
        for v in VARYANT:
            L += [f"### {VARYANT[v]}" + (f": **{KARAR_AD[karar(ist['varyant'][v][k])]}**" if k != "HEPSI" else ""), "",
                  _tablo(ist["varyant"][v][k]), ""]
        if k != "HEPSI":
            L += [f"Açılış zarar kesin altında ya da TP1'in üstünde olduğu için açılmayan: {ist['acilmadi'][k]}.", ""]
    L += ["## Notlar", "",
          "- Evren bugün BIST30'da olan hisseler (hayatta kalma yanlılığı): sonuçlar olduğundan iyi görünebilir.",
          "- Bu fikirlerin yakınları daha önce ölçüldü ve tutmadı (RAPOR_2, 6, 11, 13, 24–28); burada fark sabit işlem "
          "yönetimi, trend + hacim + R/Ö ≥ 2 birlikte ve piyasa filtresi.",
          "- Son 12 ayın sonunda süresi dolmamış işlemler sayılmadı.",
          "- Portföy sonucu gerçekleşen (kapanmış) işlemlerle; açık pozisyonların ara değeri en büyük düşüşe girmez. "
          "%10 düşüşte durma kuralı ölçülmedi (panelde uyarı).",
          "- Güç puanı, \"yarın izle\", analist anlatımı ölçülmedi. Yatırım tavsiyesi değildir."]
    RAPOR.write_text("\n".join(L) + "\n", encoding="utf-8")


def main():
    hizli = "--hizli" in sys.argv
    evren = BIST[:5] if hizli else BIST
    siralar = aylik_siralar()
    trs, acm, tab = [], [], {}
    with ProcessPoolExecutor(max_workers=8) as ex:
        for i, (s, r) in enumerate(zip(evren, ex.map(_sembol, [(s, siralar) for s in evren])), 1):
            if r is not None:
                trs.append(r[0]); acm += r[1]; tab[s] = r[2]
            print(f"{i}/{len(evren)} {s} {0 if r is None else len(r[0])}", flush=True)
    tr = pd.concat([t for t in trs if len(t)], ignore_index=True)
    from olcum.veri_indir import yukle
    son_gun = yukle("XU100.IS").index[-1]
    tr = tr[tr.donem.isin(DON)]
    if hizli:
        print("--hizli: rapor yazılmadı.", tr.groupby(["kod", "donem"]).size().to_dict())
        return
    tr.to_parquet(KOK / "onbellek" / "trader_kurulum_islemler.parquet")
    ist = olc(tr, acm, tab, son_gun)
    IST.write_text(json.dumps(ist, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    rapor_yaz(ist)
    print(ist["karar"], ist["alt_grup_gecti"])
    for k in ("K1", "K2", "K3", "K4"):
        print(k, {dn: (ist["ana"][k][dn].get("n"), _y(ist["ana"][k][dn].get("fazla")), _y(ist["ana"][k][dn].get("rast_p95")))
                  for dn in DON})


if __name__ == "__main__":
    main()
