"""Trader analizi olaylarının evren genelinde ölçümü → RAPOR_6_TRADER.md ve sonuclar/trader_istatistik.json

Kullanım: python -m olcum.trader_testi

Ölçülen olaylar (trader.olay_serileri; hepsi t günü kapanışında bilinir, t+1 açılışında alınır):
  yatay bant yukarı/aşağı kırılımı (hacimli ve hacimsiz), piyasa yapısı CHoCH/BOS, Bollinger sıkışması sonrası
  bant kırılımı, RSI uyumsuzluğu.
Her olay için 5/10/20 gün sonrası maliyet sonrası getiri; kıyas: aynı dönemde herhangi bir günde alıp tutmak (taban)
ve aynı pencerede endeks (fazla getiri). Geliştirme 2018–2023 / doğrulama 2024 – 10.12.2025; son 12 ay kullanılmaz.

Kanıt şartı (önceden yazıldı, sonuçlara bakılmadan):
  yukarı olay: iki dönemde de olay sonrası getiri tabanı geçer, endekse göre fazla getiri > 0, n ≥ 30 / 10;
  aşağı olay (uyarı): iki dönemde de olay sonrası getiri tabanın ALTINDA ve endekse göre fazla getiri < 0.
  Ana vade 10 gün. Doğrulamada Benjamini–Hochberg (q = %10) ayrıca raporlanır.
Bu ölçüm yalnızca panelde olayın yanında "geçmişte ne oldu" cümlesini besler; motor.karar()'ı değiştirmez.

Aşama 6b (ölçmeden ÖNCE yazıldı, 12.12.2026): ilk ölçüm aşağı kırılımlardan sonra geri dönüş gösterdi. Bu fikir doğrulama
dönemine bakılarak doğduğu için o dönem bu sorular için artık temiz değil. Yeni olaylar:
  tuzak_asagi   : bant aşağı kırıldıktan sonra 5 gün içinde ilk kez yeniden bandın içinde kapanış      (beklenen yön: yukarı)
  tuzak_yukari  : bant yukarı kırıldıktan sonra 5 gün içinde ilk kez yeniden bandın içinde kapanış     (beklenen yön: aşağı)
  geritest_yukari: yukarı kırılımdan 2–15 gün sonra, kapanışlar hep bandın üstündeyken gün içi düşük kırılan üst sınıra
                  0,25 ATR yaklaşır ve kapanış üst sınırın üstünde kalır (tutunma)                       (yukarı)
  geritest_asagi: aynısının aşağı yönlüsü                                                               (aşağı)
  supurme_dip   : gün içi düşük teyitli son dibin altına iner, kapanış son dibin üstünde (stop avı)       (yukarı)
  supurme_tepe  : gün içi yüksek teyitli son tepenin üstüne çıkar, kapanış son tepenin altında           (aşağı)
Bu altı olay için kanıt şartına SON 12 AY (11.12.2025 sonrası, en az 10 olay) da eklenir: üç dönemde de aynı yönde
tutmalı. Son 12 ay başka modeller için daha önce kullanıldı; bu olaylar için ise ilk kez bakılıyor.
"""
import json
import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

import trader as T
from gostergeler import gostergeler
from olcum.altyapi import (bh_duzeltme, bootstrap_p, endeks_donemi_getirisi, ileri_getiri, md_tablo, supheli_gunler,
                           tarih_bootstrap, yuzde)
from olcum.evren import BIST, EVREN, donem, endeks_of
from olcum.veri_indir import yukle

warnings.filterwarnings("ignore")
KOK = Path(__file__).resolve().parent
RAPOR = KOK / "RAPOR_6_TRADER.md"
UFUKLAR = (5, 10, 20)
ANA_UFUK = 10
DON = ("gelistirme", "dogrulama")
DON_TUM = DON + ("son_sinav",)
DON_AD = {"gelistirme": "Geliştirme (2018–2023)", "dogrulama": "Doğrulama (2024 – 10.12.2025)", "son_sinav": "Son 12 ay"}


def sembol_tablosu(s):
    """Bir sembol için her gün: olaylar, ileri getiriler, endeks getirisi, dönem; bant kırılımları için hedef/başarısızlık."""
    ham = yukle(s)
    if ham is None or len(ham) < 300:
        return None
    x = gostergeler(ham)
    ol = T.olay_serileri(x)
    sup = supheli_gunler(x, s)
    idx = x.index
    N = len(x)
    ec = yukle(endeks_of(s))["Close"]
    df = pd.DataFrame(index=idx)
    df["sembol"] = s
    df["donem"] = [donem(t) for t in idx]
    for u in UFUKLAR:
        r = ileri_getiri(x, u, sup)
        e = np.full(N, np.nan)
        ok = np.arange(N) + u < N
        e[ok] = endeks_donemi_getirisi(ec, idx[ok], idx[np.arange(N)[ok] + u])
        df[f"r{u}"], df[f"e{u}"] = r, e
    for k in ol.columns:
        df[k] = ol[k].to_numpy()
    # bant kırılımı: 20 gün içinde ölçülen hedefe ulaştı mı, 5 gün içinde bandın içine geri döndü mü
    b = T.bant_serisi(x)
    ust, alt = b["BANT_UST"].shift(1).to_numpy(), b["BANT_ALT"].shift(1).to_numpy()
    h, l_, c = x["High"].to_numpy(float), x["Low"].to_numpy(float), x["Close"].to_numpy(float)
    hedef_ok, geri = np.full(N, np.nan), np.full(N, np.nan)
    for t in np.flatnonzero(df["bant_yukari"].to_numpy() | df["bant_asagi"].to_numpy()):
        if t + 20 >= N or not np.isfinite(ust[t]):
            continue
        yuk = ust[t] - alt[t]
        if df["bant_yukari"].iat[t]:
            hedef_ok[t] = float(h[t + 1:t + 21].max() >= ust[t] + yuk)
            geri[t] = float((c[t + 1:t + 6] < ust[t]).any())
        else:
            hedef_ok[t] = float(l_[t + 1:t + 21].min() <= alt[t] - yuk)
            geri[t] = float((c[t + 1:t + 6] > alt[t]).any())
    df["hedef_ok"], df["geri"] = hedef_ok, geri
    return df[df.donem.isin(DON_TUM)]


def olc(tum):
    ist = {"_evren": f"{len(BIST)} BIST ve {len(EVREN) - len(BIST)} ABD hissesinde 2018 – 10.12.2025 arasında",
           "_tarih": datetime.now().strftime("%d.%m.%Y"), "_ana_ufuk": ANA_UFUK}
    satir_p = []
    for k, yon in T.OLAY_YON.items():
        s = {"yon": yon, "ad": T.KANIT_ANAHTAR[k]}
        for dn in DON_TUM:
            g = tum[tum.donem == dn]
            o = g[g[k]]
            for u in UFUKLAR:
                r, e = o[f"r{u}"], o[f"e{u}"]
                m = r.notna() & e.notna()
                taban = float(g[f"r{u}"].mean())
                taban_f = float((g[f"r{u}"] - g[f"e{u}"]).mean())
                fz = (r - e)[m]
                bs = tarih_bootstrap(fz.values, fz.index) if len(fz) >= 5 else {"alt": np.nan, "ust": np.nan}
                s[f"{dn}_{u}"] = {"n": int(m.sum()), "ort": float(r[m].mean()) if m.any() else None,
                                  "taban": taban, "fark": float(r[m].mean() - taban) if m.any() else None,
                                  "fazla": float(fz.mean()) if m.any() else None, "fazla_taban": taban_f,
                                  "fazla_alt": bs["alt"], "fazla_ust": bs["ust"],
                                  "isabet": float((r[m] > 0).mean()) if m.any() else None}
            if k.startswith("bant"):
                s[f"{dn}_hedef_orani"] = float(o["hedef_ok"].mean()) if o["hedef_ok"].notna().any() else None
                s[f"{dn}_geri_donus"] = float(o["geri"].mean()) if o["geri"].notna().any() else None
        g, v = s[f"gelistirme_{ANA_UFUK}"], s[f"dogrulama_{ANA_UFUK}"]
        yeterli = g["n"] >= 30 and v["n"] >= 10 and None not in (g["fark"], v["fark"], g["fazla"], v["fazla"])
        if yon > 0:
            s["kanitli"] = bool(yeterli and g["fark"] > 0 and v["fark"] > 0 and g["fazla"] > 0 and v["fazla"] > 0)
        else:
            s["kanitli"] = bool(yeterli and g["fark"] < 0 and v["fark"] < 0 and g["fazla"] < 0 and v["fazla"] < 0)
        if k in T.YENI_OLAYLAR:   # doğrulama dönemi bu fikir için görülmüştü: son 12 ay da aynı yönde tutmalı
            z = s[f"son_sinav_{ANA_UFUK}"]
            s["yeni"] = True
            s["son_tuttu"] = bool(z["n"] >= 10 and None not in (z["fark"], z["fazla"])
                                  and yon * z["fark"] > 0 and yon * z["fazla"] > 0)
            s["kanitli"] = bool(s["kanitli"] and s["son_tuttu"])
        # BH için tek yönlü p (doğrulamada, endekse göre fazla getirinin yönü)
        dv = tum[(tum.donem == "dogrulama") & tum[k]]
        fz = (dv[f"r{ANA_UFUK}"] - dv[f"e{ANA_UFUK}"]).dropna()
        satir_p.append(bootstrap_p(yon * fz.values, fz.index) if len(fz) >= 5 else 1.0)
        ist[k] = s
    for k, a in zip(T.OLAY_YON, bh_duzeltme(satir_p, q=0.10)):
        ist[k]["bh"] = bool(a)
        ist[k]["p"] = float(satir_p[list(T.OLAY_YON).index(k)])
    return ist


def _y(x, nd=2):
    return "—" if x is None or not np.isfinite(x) else yuzde(x, nd, isaret=True)


def rapor_yaz(ist):
    L = ["# Rapor 6: Trader analizi olaylarının geçmiş sonuçları", "",
         f"Üretim: {ist['_tarih']} · `python -m olcum.trader_testi` · evren: {ist['_evren']}.", "",
         "Kural: olay t günü kapanışında bilinir, t+1 açılışında alınır, t+ufuk kapanışında satılır; maliyet sonrası "
         "(gidiş-dönüş %0,30). **Taban**: aynı dönemde herhangi bir günde aynı şekilde alıp tutmak. **Endekse göre**: "
         "aynı penceredeki XU100 / S&P 500 getirisi düşülmüş hâli. Son 12 ay (11.12.2025 sonrası) kullanılmadı.", "",
         "Kanıt şartı önceden yazıldı: yukarı olaylarda iki dönemde de tabanı ve endeksi geçmek; aşağı olaylarda "
         "(uyarılar) iki dönemde de tabanın ve endeksin altında kalmak; geliştirmede en az 30, doğrulamada en az 10 olay; "
         f"ana vade {ANA_UFUK} gün.", ""]
    L += [f"## Özet ({ANA_UFUK} gün)", ""]
    sat = []
    for k in T.OLAY_YON:
        s = ist[k]
        g, v = s[f"gelistirme_{ANA_UFUK}"], s[f"dogrulama_{ANA_UFUK}"]
        sat.append([s["ad"], "yukarı" if s["yon"] > 0 else "aşağı (uyarı)",
                    f"{g['n']} / {v['n']}", f"{_y(g['ort'])} / {_y(v['ort'])}", f"{_y(g['taban'])} / {_y(v['taban'])}",
                    f"{_y(g['fazla'])} / {_y(v['fazla'])}",
                    f"{_y(v['fazla_alt'])} … {_y(v['fazla_ust'])}",
                    "**evet**" if s["kanitli"] else "hayır", "evet" if s.get("bh") else "hayır"])
    L.append(md_tablo(sat, ["Olay", "Beklenen yön", "n (gel. / doğ.)", "Olay sonrası (gel. / doğ.)", "Taban (gel. / doğ.)",
                            "Endekse göre (gel. / doğ.)", "Doğrulama endekse göre %90 aralık", "Kanıtlı", "BH (q=%10)"]))
    L += ["", f"## Aşama 6b: tuzak, geri test ve süpürme ({ANA_UFUK} gün, üç dönem)", "",
          "Bu olaylar ilk ölçümdeki 'aşağı kırılımdan sonra geri dönüş' bulgusu görüldükten sonra tanımlandı; doğrulama "
          "dönemi bu fikir için temiz sayılmaz. Bu yüzden son 12 ayda da (11.12.2025 sonrası) aynı yönde tutmaları şartı "
          "ölçümden önce eklendi.", ""]
    sat = []
    for k in T.YENI_OLAYLAR:
        s = ist[k]
        hucre = []
        for dn in DON_TUM:
            z = s[f"{dn}_{ANA_UFUK}"]
            hucre.append(f"n={z['n']} · {_y(z['ort'])} (taban {_y(z['taban'])}) · endekse göre {_y(z['fazla'])}")
        sat.append([s["ad"], "yukarı" if s["yon"] > 0 else "aşağı (uyarı)"] + hucre
                   + ["evet" if s.get("son_tuttu") else "hayır", "**evet**" if s["kanitli"] else "hayır"])
    L.append(md_tablo(sat, ["Olay", "Beklenen yön"] + [DON_AD[d] for d in DON_TUM] + ["Son 12 ayda tuttu", "Kanıtlı"]))
    L += ["", "## Vadeye göre (doğrulama)", ""]
    sat = []
    for k in T.OLAY_YON:
        s = ist[k]
        sat.append([s["ad"]] + [f"{_y(s[f'dogrulama_{u}']['ort'])} (taban {_y(s[f'dogrulama_{u}']['taban'])})" for u in UFUKLAR])
    L.append(md_tablo(sat, ["Olay"] + [f"{u} gün" for u in UFUKLAR]))
    L += ["", "## Yatay bant kırılımları: ölçülen hedef ve başarısız kırılım", "",
          "Ölçülen hedef = kırılım seviyesi ± bant yüksekliği. 'Geri döndü' = ilk 5 gün içinde bir kapanış yeniden bandın içinde.", ""]
    sat = []
    for k in ("bant_yukari", "bant_yukari_hacimli", "bant_asagi"):
        s = ist[k]
        sat.append([s["ad"]] + [f"{_y(s.get(f'{dn}_hedef_orani'), 0)} / {_y(s.get(f'{dn}_geri_donus'), 0)}".replace("+", "")
                                for dn in DON])
    L.append(md_tablo(sat, ["Olay", "Geliştirme: 20 günde hedefe ulaşma / 5 günde geri dönme",
                            "Doğrulama: 20 günde hedefe ulaşma / 5 günde geri dönme"]))
    kan = [ist[k]["ad"] for k in T.OLAY_YON if ist[k]["kanitli"]]
    L += ["", "## Sonuç", "",
          ("Kanıt şartını geçen olaylar: " + ", ".join(kan) + "." if kan else "Hiçbir olay kanıt şartını geçmedi.")
          + " Kanıtlı olmayan olaylar panelde yalnızca tarif olarak gösterilir ve yanında 'tek başına güvenilir bir sinyal "
            "sayılmaz' notu yazar. Hiçbiri motor.karar()'ı değiştirmez.", "",
          "Not: evren bugün BIST30'da olan hisselerden oluşur (hayatta kalma yanlılığı); sonuçlar iyimser olabilir. "
          "Yatırım tavsiyesi değildir."]
    RAPOR.write_text("\n".join(L) + "\n", encoding="utf-8")


def main():
    parca = []
    for i, s in enumerate(EVREN, 1):
        df = sembol_tablosu(s)
        if df is not None:
            parca.append(df)
        print(f"{i}/{len(EVREN)} {s}", flush=True)
    tum = pd.concat(parca)
    ist = olc(tum)
    T.IST_DOSYA.parent.mkdir(parents=True, exist_ok=True)
    T.IST_DOSYA.write_text(json.dumps(ist, ensure_ascii=False, indent=1), encoding="utf-8")
    rapor_yaz(ist)
    for k in T.OLAY_YON:
        s = ist[k]
        v = s[f"dogrulama_{ANA_UFUK}"]
        print(f"{s['ad']:45s} n={v['n']:4d} ort={_y(v['ort'])} taban={_y(v['taban'])} fazla={_y(v['fazla'])} kanıtlı={s['kanitli']}")
    print("Rapor:", RAPOR)


if __name__ == "__main__":
    main()
