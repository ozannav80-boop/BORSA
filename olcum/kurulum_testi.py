"""Aşama 2 ölçümü: her kurulum, güven puanı ve filtreler; RAPOR_2_TEKNIK.md ve kurulum_istatistik.json üretir.

Kullanım: python -m olcum.kurulum_testi

Dönemler (olcum/evren.py):
  geliştirme 2018–2023: uygun rejimler ve güven eşiği burada seçilir
  doğrulama 2024 – 10.12.2025: test görmemiş veri; kurulum ancak burada da kazandırıyorsa "kanıtlı" sayılır
  son sınav (son 12 ay): bu betik hiç kullanmaz (Aşama 3'ün sonunda bir kez kullanılır)
"""
import json
import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

import kurulumlar as K
from guven import ISARETLER, guven_puani, isaretler
from olcum.altyapi import md_tablo, ozet, sayi, simule, supheli_gunler, yuzde
from olcum.evren import (DOGRULAMA_SON, EVREN, GIDIS_DONUS, GELISTIRME_SON, OLCUM_BAS, donem, endeks_of)
from olcum.veri_indir import ONBELLEK, yukle
from ozellikler import hazirla
from rejim import AD as REJIM_AD, REJIMLER

warnings.filterwarnings("ignore")
KOK = Path(__file__).resolve().parent
SONUC = KOK / "sonuclar"
UFUKLAR = (2, 10)
KISA, UZUN = 2, 10
ISARET_ADLARI = [k for k in ISARETLER if k != "rejim"]


def ozellik(sembol):
    """Özellik tablosunu hesaplar ve önbelleğe yazar (Aşama 3 de buradan okur)."""
    f = ONBELLEK / f"ozellik_{sembol.replace('^', '_').replace('.', '_')}.parquet"
    d = yukle(sembol)
    x = hazirla(d, yukle(endeks_of(sembol)), yukle(sembol, "60m"))
    x.to_parquet(f)
    return x


def ileri_getiri(x, ufuk, sup):
    """Her gün için: t+1 açılışta al, t+ufuk kapanışta sat, maliyet sonrası getiri (stop yok)."""
    o, c = x["Open"].to_numpy(float), x["Close"].to_numpy(float)
    N = len(c)
    r = np.full(N, np.nan)
    if N > ufuk + 1:
        r[:N - ufuk] = c[ufuk:] / np.concatenate([o[1:N - ufuk + 1]]) - 1 - GIDIS_DONUS
    kotu = pd.Series(sup).rolling(ufuk + 1).max().shift(-ufuk).fillna(1).astype(bool).to_numpy()
    r[kotu] = np.nan
    return r


def olaylari_topla():
    olay, gunluk = [], []
    for s in EVREN:
        x = ozellik(s)
        sup = supheli_gunler(x, s)
        tarih = x.index
        don = np.array([donem(t) for t in tarih])
        # son sınavı hiç kullanma: vade penceresi doğrulama sonunu aşan sinyaller de dışarıda
        izinli = lambda t, u: don[t] in ("gelistirme", "dogrulama") and (t + u < len(tarih) and tarih[t + u] <= DOGRULAMA_SON)

        g = pd.DataFrame({"sembol": s, "tarih": tarih, "donem": don, "rejim": x["REJIM"].to_numpy()})
        for u in (2, 10, 20):
            g[f"ileri{u}"] = ileri_getiri(x, u, sup)
            g.loc[[not izinli(t, u) for t in range(len(x))], f"ileri{u}"] = np.nan
        for k in ("RSI2", "RSI", "EMA20_UZAK", "ADX", "HACIM_ORAN", "RS20", "RS126", "EGIM200", "HAF_YON",
                  "ZIRVE52_UZAK", "MOM_12_1", "ATR_SIRA"):
            g[k] = x[k].to_numpy()
        # rastgele giriş kıyası: her gün, stop 1,5 ATR, hedef 1,5R
        a, c = x["ATR"].to_numpy(float), x["Close"].to_numpy(float)
        for u in UFUKLAR:
            ts = [t for t in range(len(x)) if izinli(t, u) and np.isfinite(a[t])]
            r = simule(x, ts, [1] * len(ts), [c[t] - 1.5 * a[t] for t in ts], [c[t] + 2.25 * a[t] for t in ts], u, sup)
            g[f"rastgele{u}"] = np.nan
            g.loc[r["t"].to_numpy(), f"rastgele{u}"] = r["getiri"].to_numpy()
        gunluk.append(g)

        tablo = K.tara(x)
        for ad, df in tablo.items():
            yon = int(df["YON"].iloc[0])
            isr = isaretler(x, yon, K.VARSAYILAN_REJIM[ad])
            tl = np.flatnonzero(df["VAR"].to_numpy())
            for u in UFUKLAR:
                ts = [t for t in tl if izinli(t, u)]
                if not ts:
                    continue
                r = simule(x, ts, [yon] * len(ts), df["STOP"].to_numpy()[ts], df["HEDEF"].to_numpy()[ts], u, sup)
                if r.empty:
                    continue
                t_ = r["t"].to_numpy()
                r["kurulum"], r["ufuk"], r["sembol"] = ad, u, s
                r["tarih"], r["donem"] = tarih[t_], don[t_]
                r["rejim"] = x["REJIM"].to_numpy()[t_]
                r["endeks_rejim"] = x["ENDEKS_REJIM"].to_numpy()[t_]
                r["haf_yon"] = x["HAF_YON"].to_numpy()[t_]
                r["saat_onay"] = x["SAAT_ONAY"].to_numpy()[t_]
                for k in ISARET_ADLARI:
                    r[k] = isr[k].to_numpy()[t_]
                olay.append(r)
        print(f"  {s}: {len(x)} gün")
    return pd.concat(olay, ignore_index=True), pd.concat(gunluk, ignore_index=True)


def main():
    SONUC.mkdir(exist_ok=True)
    import sys
    if "--hizli" in sys.argv and (ONBELLEK / "olaylar_asama2.parquet").exists():
        olay, gun = pd.read_parquet(ONBELLEK / "olaylar_asama2.parquet"), pd.read_parquet(ONBELLEK / "gunluk_asama2.parquet")
    else:
        print("Özellikler ve olaylar hesaplanıyor...")
        olay, gun = olaylari_topla()
        olay.to_parquet(ONBELLEK / "olaylar_asama2.parquet")
        gun.to_parquet(ONBELLEK / "gunluk_asama2.parquet")

    gel, dog = olay[olay["donem"] == "gelistirme"], olay[olay["donem"] == "dogrulama"]
    ist = {"uretim": datetime.now().strftime("%Y-%m-%d %H:%M"), "maliyet_gidis_donus": GIDIS_DONUS,
           "kisa_ufuk": KISA, "uzun_ufuk": UZUN, "kurulumlar": {}}
    # kıyas: aynı dönemde rastgele gün + aynı stop/hedef yapısı
    kiyas = {(dn, u): float(np.nanmean(gun.loc[gun["donem"] == dn, f"rastgele{u}"]))
             for dn in ("gelistirme", "dogrulama") for u in UFUKLAR}
    ist["kiyas_rastgele"] = {f"{dn}_{u}": v for (dn, u), v in kiyas.items()}

    # ---- 1) kurulum × rejim (geliştirme, kısa) → uygun rejimler ----
    for ad, (baslik, _) in K.KURULUMLAR.items():
        k = {"baslik": baslik, "yon": int(olay.loc[olay["kurulum"] == ad, "yon"].iloc[0]) if (olay["kurulum"] == ad).any() else 1}
        for u, ad_u in ((KISA, "kisa"), (UZUN, "uzun")):
            gx = gel[(gel["kurulum"] == ad) & (gel["ufuk"] == u)]
            uygun = []
            rej_tab = {}
            for rj in REJIMLER:
                o = ozet(gx[gx["rejim"] == rj])
                rej_tab[rj] = o
                if o["n"] >= 20 and o["beklenen"] > 0:
                    uygun.append(rj)
            dx = dog[(dog["kurulum"] == ad) & (dog["ufuk"] == u)]
            hepsi_gel, hepsi_dog = ozet(gx), ozet(dx)
            sec_gel, sec_dog = ozet(gx[gx["rejim"].isin(uygun)]), ozet(dx[dx["rejim"].isin(uygun)])
            kanitli = bool(uygun) and sec_gel.get("n", 0) >= 30 and sec_gel["beklenen"] > max(0, kiyas[("gelistirme", u)]) \
                and sec_dog.get("n", 0) >= 10 and sec_dog["beklenen"] > max(0, kiyas[("dogrulama", u)])
            tum = pd.concat([gx[gx["rejim"].isin(uygun)], dx[dx["rejim"].isin(uygun)]])
            k[ad_u] = {"uygun_rejimler": uygun, "kanitli": kanitli, "gelistirme": hepsi_gel, "dogrulama": hepsi_dog,
                       "gelistirme_uygun": sec_gel, "dogrulama_uygun": sec_dog, "rejim": rej_tab,
                       "kanit": ozet(tum), "sembol_n": tum.groupby("sembol").size().astype(int).to_dict()}
        ist["kurulumlar"][ad] = k

    # ---- 2) güven puanı ve 3) filtreler: her vade için, o vadede kanıtlı kurulumlarla ----
    ist["guven"], ist["filtreler"], gv = {}, {}, {}
    for u, hz in ((KISA, "kisa"), (UZUN, "uzun")):
        kanitli = [a for a, k in ist["kurulumlar"].items() if k[hz]["kanitli"]]
        ist[f"kanitli_{hz}"] = kanitli
        ks = olay[(olay["ufuk"] == u) & olay["kurulum"].isin(kanitli)].copy()
        secim, esik = [], None
        if len(ks):
            ks["rejim_isaret"] = [int(r in ist["kurulumlar"][a][hz]["uygun_rejimler"]) for a, r in zip(ks["kurulum"], ks["rejim"])]
            ks["n_isaret"] = ks["rejim_isaret"] + ks[ISARET_ADLARI].sum(axis=1)
            ks["gecmis_isabet"] = [ist["kurulumlar"][a][hz]["gelistirme_uygun"].get("isabet", np.nan) for a in ks["kurulum"]]
            ks["guven"] = guven_puani(ks["n_isaret"], ks["gecmis_isabet"])
            gks = ks[ks["donem"] == "gelistirme"]
            en_iyi = None
            for e in range(30, 85, 5):
                o = ozet(gks[gks["guven"] >= e])
                secim.append((e, o))
                if o["n"] >= max(30, 0.15 * len(gks)) and (en_iyi is None or o["beklenen"] > en_iyi[1]["beklenen"]):
                    en_iyi = (e, o)
            esik = en_iyi[0] if en_iyi else None
            # kalibrasyon: güven dilimine göre gerçekleşen isabet (geliştirme), motor olasılığı buradan okur
            kal = {}
            for lo in range(0, 100, 10):
                m = gks[(gks["guven"] >= lo) & (gks["guven"] < lo + 10)]
                if len(m) >= 20:
                    kal[str(lo)] = {"n": int(len(m)), "isabet": float((m["getiri"] > 0).mean()),
                                    "hedef_once": float((m["sonuc"] == "hedef").mean())}
            filtre = {}
            al = ks[ks["yon"] > 0]
            for don_ad in ("gelistirme", "dogrulama"):
                a_ = al[al["donem"] == don_ad]
                if len(a_):
                    filtre[don_ad] = {
                        "haftalik_asagi": ozet(a_[a_["haf_yon"] < 0]), "haftalik_degil": ozet(a_[a_["haf_yon"] >= 0]),
                        "endeks_kotu": ozet(a_[a_["endeks_rejim"].isin(["DUSEN", "OYNAK"])]),
                        "endeks_iyi": ozet(a_[~a_["endeks_rejim"].isin(["DUSEN", "OYNAK"])]),
                        "saat_onayli": ozet(a_[a_["saat_onay"] > 0]), "saat_onaysiz": ozet(a_[a_["saat_onay"] < 0])}
            ist["filtreler"][hz] = filtre
            ist["guven"][hz] = {"esik": esik, "kalibrasyon": kal}
        else:
            ist["guven"][hz] = {"esik": None, "kalibrasyon": {}}
        gv[hz] = (ks, secim, esik)
    (SONUC / "kurulum_istatistik.json").write_text(json.dumps(ist, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    rapor_yaz(ist, olay, gun, gv)
    print("Bitti:", SONUC / "kurulum_istatistik.json")


def _o(o, alan, f=yuzde, **kw):
    return f(o.get(alan), **kw) if o and o.get("n") else "—"


def rapor_yaz(ist, olay, gun, gv):
    K_ = ist["kurulumlar"]
    L = ["# Aşama 2 Raporu: Teknik kurulumlar, rejim ve güven puanı", "",
         f"Üretim: {ist['uretim']}. Veri: yfinance günlük (auto_adjust). Evren: {len(EVREN)} hisse "
         f"(yaklaşık BIST30 + 10 büyük ABD hissesi), endeksler XU100 ve S&P 500.", "",
         "**Kurallar:** Sinyal gün sonu kapanışla bilinir, işleme ertesi gün açılışta girilir. Stop ve hedef gün içi "
         "yüksek/düşükle kontrol edilir; ikisi aynı gün görülürse stop sayılır. Gidiş-dönüş maliyet %0,30. "
         "Risk/ödül her kurulumda 1,5. Veri hatası şüpheli günler (BIST'te ±%10,5'u aşan hareket) içeren işlemler sayılmadı.", "",
         "**Dönemler:** Geliştirme 2018–2023 (seçimler burada yapıldı), doğrulama 2024 – 10.12.2025 (test görmemiş veri). "
         "Son 12 ay (11.12.2025 sonrası) bu raporda hiç kullanılmadı; Aşama 3'ün son sınavı için saklandı.", "",
         "**Uyarı:** Evren bugünün büyük hisselerinden seçildi (hayatta kalan hisse yanlılığı). Sonuçlar gerçekte olduğundan biraz iyi görünebilir.", ""]

    # ---- özet ----
    g2 = gun[gun["donem"] == "dogrulama"]
    L += ["## Özet", ""]
    kk, ku = ist["kanitli_kisa"], ist["kanitli_uzun"]
    L.append(f"- 14 kurulum test edildi. **Kısa vadede (2 gün) kanıtlı:** {', '.join(K_[a]['baslik'] for a in kk) or 'yok'}.")
    L.append(f"- **Uzun vadede (10 gün) kanıtlı:** {', '.join(K_[a]['baslik'] for a in ku) or 'yok'}.")
    L.append("- \"Kanıtlı\" = uygun rejimde geliştirme döneminde en az 30 işlemde ve doğrulama döneminde en az 10 işlemde "
             "maliyet sonrası ortalama getirisi pozitif. Diğerleri motora girmez.")
    L.append("- \"Kanıtlı\" ayrıca aynı dönemde rastgele girişi (aynı stop/hedef yapısıyla) de yenmeli.")
    L.append(f"- Karşılaştırma (doğrulama, işlem başı): her gün al-2 gün tut {yuzde(np.nanmean(g2['ileri2']), 2, isaret=True)}, "
             f"rastgele giriş 2 gün {yuzde(np.nanmean(g2['rastgele2']), 2, isaret=True)}, 10 gün {yuzde(np.nanmean(g2['rastgele10']), 2, isaret=True)}.")
    for hz, ad_ in (("kisa", "Kısa vade"), ("uzun", "Uzun vade")):
        e = ist["guven"][hz]["esik"]
        L.append(f"- {ad_} güven eşiği: " + (f"**{e}** (altındaki sinyaller BEKLE olur)." if e is not None else "yok (kanıtlı kurulum yok)."))
    if not kk:
        L.append("- **Önemli:** 1–2 günlük işlemlerde, %0,30 gidiş-dönüş maliyetinden sonra test edilen hiçbir kurulum "
                 "doğrulama döneminde kazandırmadı. Ortalama 2 günlük fiyat hareketi maliyeti karşılamaya yetmiyor. "
                 "Bu yüzden kısa vade kararı kurulumlara dayanamaz; Aşama 3 motoru bunu ayrıca ölçer.")
    L.append("")

    # ---- kurulum tablosu ----
    for u, ad_u, bas in ((KISA, "kisa", "Kısa vade (2 gün)"), (UZUN, "uzun", "Uzun vade (10 gün)")):
        L += [f"## Kurulumlar: {bas}", "",
              "Uygun rejim içinde. İsabet = maliyet sonrası kârla kapanan işlem oranı. Hedef önce = hedefe stoptan önce ulaşma oranı.", ""]
        sat = []
        for ad, k in sorted(K_.items(), key=lambda kv: -(kv[1][ad_u]["dogrulama_uygun"].get("beklenen", -9) if kv[1][ad_u]["dogrulama_uygun"].get("n") else -9)):
            z = k[ad_u]
            g, d_ = z["gelistirme_uygun"], z["dogrulama_uygun"]
            sat.append([k["baslik"] + (" (SAT)" if k["yon"] < 0 else ""), ", ".join(REJIM_AD[r] for r in z["uygun_rejimler"]) or "yok",
                        g.get("n", 0), _o(g, "isabet", nd=0), _o(g, "beklenen", nd=2, isaret=True),
                        d_.get("n", 0), _o(d_, "isabet", nd=0), _o(d_, "hedef_once", nd=0), _o(d_, "ort_kazanc", nd=1),
                        _o(d_, "ort_kayip", nd=1), _o(d_, "beklenen", nd=2, isaret=True), "**EVET**" if z["kanitli"] else "hayır"])
        L.append(md_tablo(sat, ["Kurulum", "Uygun rejim", "Gel. n", "Gel. isabet", "Gel. beklenen", "Doğ. n", "Doğ. isabet",
                                "Hedef önce", "Ort. kazanç", "Ort. kayıp", "Doğ. beklenen", "Kanıtlı"]))
        L.append("")
        L += ["Rejimden bağımsız (filtresiz) doğrulama sonucu, kıyas için:", ""]
        sat = [[k["baslik"], k[ad_u]["dogrulama"].get("n", 0), _o(k[ad_u]["dogrulama"], "isabet", nd=0),
                _o(k[ad_u]["dogrulama"], "beklenen", nd=2, isaret=True)] for k in K_.values()]
        L += [md_tablo(sat, ["Kurulum", "n", "İsabet", "Beklenen"]), ""]

    # ---- rejim kırılımı ----
    L += ["## Rejime göre kırılım (geliştirme, 2 gün, beklenen getiri / işlem sayısı)", ""]
    sat = []
    for k in K_.values():
        sat.append([k["baslik"]] + [f"{_o(k['kisa']['rejim'][r], 'beklenen', nd=2, isaret=True)} ({k['kisa']['rejim'][r].get('n', 0)})" for r in REJIMLER])
    L += [md_tablo(sat, ["Kurulum"] + [REJIM_AD[r] for r in REJIMLER]), ""]

    # ---- güven ve filtreler (her vade) ----
    for hz, bas in (("kisa", "kısa vade (2 gün)"), ("uzun", "uzun vade (10 gün)")):
        ks, secim, esik = gv[hz]
        L += [f"## Güven puanı: {bas}", ""]
        if not len(ks):
            L += ["Bu vadede kanıtlı kurulum olmadığı için güven puanı hesaplanmadı.", ""]
            continue
        L += ["Güven = yarısı 6 bağımsız işaretin uyumu (rejim, haftalık yön, seviye, hacim, endeks, göreceli güç), yarısı kurulumun "
              "geliştirme dönemindeki isabeti. Eşik, geliştirme döneminde sinyallerin en az %15'ini tutarak beklenen getiriyi en yüksek yapan değer.", ""]
        sat = []
        for e, o in secim:
            od = ozet(ks[(ks["donem"] == "dogrulama") & (ks["guven"] >= e)])
            sat.append([e, o.get("n", 0), _o(o, "isabet", nd=0), _o(o, "beklenen", nd=2, isaret=True),
                        od.get("n", 0), _o(od, "isabet", nd=0), _o(od, "beklenen", nd=2, isaret=True)])
        L += [md_tablo(sat, ["Güven ≥", "Gel. n", "Gel. isabet", "Gel. beklenen", "Doğ. n", "Doğ. isabet", "Doğ. beklenen"]), ""]
        dk = ks[ks["donem"] == "dogrulama"]
        tum = ozet(dk)
        ust = ozet(dk[dk["guven"] >= esik]) if esik is not None else {"n": 0}
        L.append(f"Doğrulamada tüm kanıtlı sinyaller: {tum['n']} işlem, isabet {_o(tum, 'isabet', nd=0)}, "
                 f"beklenen {_o(tum, 'beklenen', nd=2, isaret=True)}. Güven ≥ {esik}: {ust.get('n', 0)} işlem, isabet "
                 f"{_o(ust, 'isabet', nd=0)}, beklenen {_o(ust, 'beklenen', nd=2, isaret=True)}.")
        L += ["", "İşaret sayısına göre (doğrulama):", ""]
        sat = [[n, int((dk["n_isaret"] == n).sum()), _o(ozet(dk[dk["n_isaret"] == n]), "isabet", nd=0),
                _o(ozet(dk[dk["n_isaret"] == n]), "beklenen", nd=2, isaret=True)] for n in range(0, 7) if (dk["n_isaret"] == n).any()]
        L += [md_tablo(sat, ["Aynı yönde işaret", "n", "İsabet", "Beklenen"]), ""]
        L += [f"### Filtrelerin etkisi: {bas}, kanıtlı AL sinyalleri", ""]
        for don_ad, f in ist["filtreler"].get(hz, {}).items():
            L += [f"**{'Geliştirme' if don_ad == 'gelistirme' else 'Doğrulama'}:**", ""]
            sat = [[ad, o.get("n", 0), _o(o, "isabet", nd=0), _o(o, "beklenen", nd=2, isaret=True)] for ad, o in (
                ("Haftalık yön aşağı", f["haftalik_asagi"]), ("Haftalık yön aşağı değil", f["haftalik_degil"]),
                ("Endeks düşen/aşırı oynak", f["endeks_kotu"]), ("Endeks diğer", f["endeks_iyi"]),
                ("60 dk onaylı (VWAP üstü kapanış)", f["saat_onayli"]), ("60 dk onaysız", f["saat_onaysiz"]))]
            L += [md_tablo(sat, ["Durum", "n", "İsabet", "Beklenen"]), ""]
        L += ["60 dakikalık veri sadece son ~2 yıl için var; o satırlar sadece bu dönemi kapsar.", ""]
        # ---- otomatik sonuç ----
        fark = (ust.get("isabet", np.nan) - tum.get("isabet", np.nan)) * 100 if ust.get("n") else np.nan
        f = ist["filtreler"].get(hz, {}).get("dogrulama", {})
        so, sn = f.get("saat_onayli", {}), f.get("saat_onaysiz", {})
        L += [f"### Sonuç: {bas}", ""]
        if np.isfinite(fark) and fark >= 3:
            L.append(f"- Güven eşiği isabeti {fark:.0f} puan artırıyor: ölçüt sağlandı.")
        else:
            L.append(f"- Güven eşiği doğrulamada isabeti belirgin artırmıyor ({sayi(fark, 1)} puan). Beklenen getiri "
                     f"{_o(tum, 'beklenen', nd=2, isaret=True)} → {_o(ust, 'beklenen', nd=2, isaret=True)}. "
                     "PLAN.md'deki \"belirgin şekilde yüksek\" ölçütü **sağlanmadı**. Elle ağırlıklandırılmış güven yerine "
                     "Aşama 3'te kalibre edilmiş olasılık kullanılmalı.")
        if so.get("n", 0) >= 50 and sn.get("n", 0) >= 50:
            L.append(f"- 60 dakikalık onay (günü VWAP üstünde kapatma): onaylı {so['n']} işlem beklenen "
                     f"{_o(so, 'beklenen', nd=2, isaret=True)}, onaysız {sn['n']} işlem {_o(sn, 'beklenen', nd=2, isaret=True)}. "
                     + ("Onay faydalı görünüyor: AL sinyalinde kapı olarak kullanılacak (son sınavda ayrıca doğrulanacak)."
                        if so["beklenen"] > sn["beklenen"] else "Onay fayda sağlamıyor."))
        L.append("")

    # ---- gösterge dilimleri ----
    L += ["## Göstergelerin tek başına öngörü gücü (geliştirme, 5 dilim)", "",
          "Her gösterge 5 eşit dilime ayrıldı; her dilim için ertesi gün açılışta alıp 2 ve 20 gün sonra satmanın maliyet sonrası ortalaması.", ""]
    gg = gun[gun["donem"] == "gelistirme"]
    sat = []
    for k in ("RSI2", "RSI", "EMA20_UZAK", "ADX", "HACIM_ORAN", "RS20", "RS126", "EGIM200", "ZIRVE52_UZAK", "MOM_12_1", "ATR_SIRA"):
        z = gg[[k, "ileri2", "ileri20"]].dropna()
        if len(z) < 500:
            continue
        q = pd.qcut(z[k], 5, labels=False, duplicates="drop")
        m2, m20 = z.groupby(q)["ileri2"].mean(), z.groupby(q)["ileri20"].mean()
        sat.append([k] + [f"{yuzde(m2.get(i), 2, isaret=True)} / {yuzde(m20.get(i), 1, isaret=True)}" for i in range(5)])
    L += [md_tablo(sat, ["Gösterge", "1. dilim (düşük)", "2", "3", "4", "5. dilim (yüksek)"]), ""]
    z = gg[["HAF_YON", "ileri2", "ileri20"]].dropna()
    sat = [[int(v), len(z[z["HAF_YON"] == v]), yuzde(z.loc[z["HAF_YON"] == v, "ileri2"].mean(), 2, isaret=True),
            yuzde(z.loc[z["HAF_YON"] == v, "ileri20"].mean(), 1, isaret=True)] for v in (-1, 0, 1)]
    L += ["Haftalık yön:", "", md_tablo(sat, ["Haftalık yön", "Gün", "2 gün", "20 gün"]), ""]
    z = gg[["rejim", "ileri2", "ileri20"]].dropna()
    sat = [[REJIM_AD[r], len(z[z["rejim"] == r]), yuzde(z.loc[z["rejim"] == r, "ileri2"].mean(), 2, isaret=True),
            yuzde(z.loc[z["rejim"] == r, "ileri20"].mean(), 1, isaret=True)] for r in REJIMLER]
    L += ["Rejim:", "", md_tablo(sat, ["Rejim", "Gün", "2 gün", "20 gün"]), ""]

    L += ["## Karşılaştırma ölçütleri", ""]
    sat = []
    for don_ad in ("gelistirme", "dogrulama"):
        z = gun[gun["donem"] == don_ad]
        sat.append([don_ad, yuzde(np.nanmean(z["ileri2"]), 2, isaret=True), yuzde(np.nanmean(z["rastgele2"]), 2, isaret=True),
                    yuzde(np.nanmean(z["ileri10"]), 2, isaret=True), yuzde(np.nanmean(z["rastgele10"]), 2, isaret=True)])
    L += [md_tablo(sat, ["Dönem", "Her gün al, 2 gün", "Rastgele, 2 gün", "Her gün al, 10 gün", "Rastgele, 10 gün"]), ""]
    L.append("Yatırım tavsiyesi değildir. Geçmiş sonuçlar geleceği garanti etmez.")
    (KOK / "RAPOR_2_TEKNIK.md").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
