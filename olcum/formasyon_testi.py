"""Aşama 7c: grafik formasyonlarının (trader.formasyonlar) isabeti → RAPOR_9_FORMASYON.md ve sonuclar/formasyon_istatistik.json

Kullanım: python -m olcum.formasyon_testi      (çok çekirdekli; birkaç dakika)

Yöntem (ölçmeden ÖNCE yazıldı, 12.12.2026):
  41 hissede her işlem günü trader.formasyonlar() yalnızca o güne kadarki veriyle çalıştırılır (göstergeler nedensel;
  tepe/dip ancak 5 gün sonra teyit edilir). Panelde ne görünecekse o ölçülür.
  Olaylar (aynı formasyon aynı olay için 10 gün içinde bir kez sayılır):
    <formasyon>_olusum : formasyon bugün ilk kez görünür ve henüz onaylı değildir (boyun kırılmamış)
    <formasyon>_onay   : formasyon bugün ilk kez onaylı görünür (boyun çizgisi kapanışla kırılmış)  [ikili dip/tepe, TOBO, OBO]
    üçgenlerde yalnızca _olusum vardır.
  Beklenen yön: ikili dip, TOBO, yükselen üçgen yukarı; ikili tepe, OBO, alçalan üçgen aşağı; simetrik üçgen yön
  belirtmez (yalnızca bilgi).
  Ölçü: t+1 açılışında alıp 10 gün (ana) / 20 gün tutmak, maliyet sonrası. Taban: aynı dönemde bütün günler.
  Endekse göre: aynı penceredeki XU100 / S&P 500 düşülür. Onaylı formasyonlarda ayrıca: 40 iş günü içinde ölçülen
  hedefe değme oranı ve 10 gün içinde boyun çizgisinin gerisine kapanışla dönme (bozulma) oranı.
  Kanıt şartı (RAPOR_6 ile aynı): geliştirme (2018–2023) ve doğrulama (2024 – 10.12.2025) dönemlerinin ikisinde de
  10 gün sonrası getiri tabanı beklenen yönde geçer VE endekse göre fazla getiri beklenen yönde; n ≥ 30 / 10.
  Doğrulamada Benjamini–Hochberg (q = %10) ve son 12 ay ayrıca gösterilir.
  Sonuç panelde formasyon bölümünün yanına "geçmişte" cümlesi olarak yazılır; kanıtlı olmayan formasyon yön rengi almaz.
"""
import json
import os
import warnings
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from olcum.altyapi import (bh_duzeltme, bootstrap_p, endeks_donemi_getirisi, ileri_getiri, md_tablo, supheli_gunler,
                           tarih_bootstrap, yuzde)
from olcum.evren import EVREN, donem, endeks_of

warnings.filterwarnings("ignore")
KOK = Path(__file__).resolve().parent
RAPOR = KOK / "RAPOR_9_FORMASYON.md"
SONUC = KOK / "sonuclar" / "formasyon_istatistik.json"
UFUKLAR = (10, 20)
ANA = 10
HEDEF_GUN = 40
SEYREK = 10
DON = ("gelistirme", "dogrulama", "son_sinav")
DON_AD = {"gelistirme": "Geliştirme (2018–2023)", "dogrulama": "Doğrulama (2024 – 10.12.2025)", "son_sinav": "Son 12 ay"}
FORMASYON = {  # trader.formasyonlar 'ad' → (anahtar, yön)
    "İkili dip": ("ikili_dip", 1), "İkili tepe": ("ikili_tepe", -1),
    "Ters omuz-baş-omuz (TOBO)": ("tobo", 1), "Omuz-baş-omuz (OBO)": ("obo", -1),
    "Yükselen üçgen": ("yukselen_ucgen", 1), "Alçalan üçgen": ("alcalan_ucgen", -1), "Simetrik üçgen": ("simetrik_ucgen", 0),
}
AD = {v[0]: k for k, v in FORMASYON.items()}
ONAYLI = ("ikili_dip", "ikili_tepe", "tobo", "obo")
OLAYLAR = [f"{k}_olusum" for k in AD] + [f"{k}_onay" for k in ONAYLI]


def olay_yonu(olay):
    return FORMASYON[AD[olay.rsplit("_", 1)[0]]][1]


def sembol_isi(s):
    warnings.filterwarnings("ignore")
    import trader as T
    from gostergeler import gostergeler
    from olcum.veri_indir import yukle
    ham = yukle(s)
    if ham is None or len(ham) < 400:
        return None
    x = gostergeler(ham)
    x = x[x["Close"].notna()]
    idx, N = x.index, len(x)
    sup = supheli_gunler(x, s)
    ec = yukle(endeks_of(s))["Close"]
    h, l_, c = x["High"].to_numpy(float), x["Low"].to_numpy(float), x["Close"].to_numpy(float)
    bas = max(300, int(np.searchsorted(idx, pd.Timestamp("2017-12-01"))))
    onceki = {}          # anahtar -> (var, onay)
    son_olay = {}        # olay -> son t
    satir = []
    for t in range(bas, N):
        try:
            fm = T.formasyonlar(x.iloc[t - 299:t + 1])
        except Exception:
            fm = []
        simdi = {}
        for f in fm:
            if f["ad"] in FORMASYON:
                simdi[FORMASYON[f["ad"]][0]] = f
        for k, f in simdi.items():
            var0, onay0 = onceki.get(k, (False, False))
            olay = None
            if not var0 and not f["onay"]:
                olay = f"{k}_olusum"
            elif f["onay"] and not onay0 and k in ONAYLI:
                olay = f"{k}_onay"
            if olay and t - son_olay.get(olay, -99) > SEYREK:
                son_olay[olay] = t
                yon = FORMASYON[AD[k]][1]
                hedef_ok = bozuldu = np.nan
                if olay.endswith("_onay") and t + HEDEF_GUN < N and f.get("hedef"):
                    if yon > 0:
                        hedef_ok = float(h[t + 1:t + 1 + HEDEF_GUN].max() >= f["hedef"])
                        bozuldu = float((c[t + 1:t + 11] < f["seviye"]).any())
                    else:
                        hedef_ok = float(l_[t + 1:t + 1 + HEDEF_GUN].min() <= f["hedef"])
                        bozuldu = float((c[t + 1:t + 11] > f["seviye"]).any())
                satir.append({"sembol": s, "t": t, "tarih": idx[t], "olay": olay, "hedef_ok": hedef_ok, "bozuldu": bozuldu})
        onceki = {k: (True, bool(f["onay"])) for k, f in simdi.items()}
    # ileri getiriler ve taban (bütün günler)
    gun = pd.DataFrame({"sembol": s, "tarih": idx, "donem": [donem(z) for z in idx]})
    for u in UFUKLAR:
        r = ileri_getiri(x, u, sup)
        e = np.full(N, np.nan)
        ok = np.arange(N) + u < N
        e[ok] = endeks_donemi_getirisi(ec, idx[ok], idx[np.arange(N)[ok] + u])
        gun[f"r{u}"], gun[f"e{u}"] = r, e
    ol = pd.DataFrame(satir)
    if len(ol):
        ol = ol.join(gun.drop(columns=["sembol", "tarih"]), on="t")
    return ol, gun[gun.donem.isin(DON)]


def olc(ol, gun):
    ist = {"_tarih": datetime.now().strftime("%d.%m.%Y"), "_ana_ufuk": ANA}
    pler = []
    for k in OLAYLAR:
        yon = olay_yonu(k)
        s = {"yon": yon, "ad": AD[k.rsplit("_", 1)[0]], "tur": "onay" if k.endswith("_onay") else "olusum"}
        for dn in DON:
            g, o = gun[gun.donem == dn], ol[(ol.donem == dn) & (ol.olay == k)]
            for u in UFUKLAR:
                m = o[f"r{u}"].notna() & o[f"e{u}"].notna()
                r, fz = o.loc[m, f"r{u}"], (o.loc[m, f"r{u}"] - o.loc[m, f"e{u}"])
                fz.index = pd.DatetimeIndex(o.loc[m, "tarih"])
                bs = tarih_bootstrap(fz.values, fz.index) if len(fz) >= 5 else {"alt": np.nan, "ust": np.nan}
                taban = float(g[f"r{u}"].mean())
                s[f"{dn}_{u}"] = {"n": int(m.sum()), "ort": float(r.mean()) if len(r) else None, "taban": taban,
                                  "fark": float(r.mean() - taban) if len(r) else None,
                                  "fazla": float(fz.mean()) if len(fz) else None,
                                  "fazla_alt": bs["alt"], "fazla_ust": bs["ust"],
                                  "isabet": float((r > 0).mean()) if len(r) else None}
            if s["tur"] == "onay":
                s[f"{dn}_hedef"] = float(o["hedef_ok"].mean()) if o["hedef_ok"].notna().any() else None
                s[f"{dn}_bozulma"] = float(o["bozuldu"].mean()) if o["bozuldu"].notna().any() else None
        gv, vv = s[f"gelistirme_{ANA}"], s[f"dogrulama_{ANA}"]
        yeterli = gv["n"] >= 30 and vv["n"] >= 10 and None not in (gv["fark"], vv["fark"], gv["fazla"], vv["fazla"])
        s["kanitli"] = bool(yon != 0 and yeterli and yon * gv["fark"] > 0 and yon * vv["fark"] > 0
                            and yon * gv["fazla"] > 0 and yon * vv["fazla"] > 0)
        dv = ol[(ol.donem == "dogrulama") & (ol.olay == k)]
        fz = (dv[f"r{ANA}"] - dv[f"e{ANA}"])
        fz.index = pd.DatetimeIndex(dv["tarih"])
        fz = fz.dropna()
        pler.append(bootstrap_p((yon or 1) * fz.values, fz.index) if len(fz) >= 5 else 1.0)
        ist[k] = s
    for k, a, p in zip(OLAYLAR, bh_duzeltme(pler, q=0.10), pler):
        ist[k]["bh"], ist[k]["p"] = bool(a), float(p)
    return ist


def _y(x, nd=2):
    return "—" if x is None or (isinstance(x, float) and not np.isfinite(x)) else yuzde(x, nd, isaret=True)


def _o(x):
    return "—" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"%{x * 100:.0f}"


def rapor_yaz(ist, n_gun):
    L = ["# Rapor 9: Grafik formasyonlarının isabeti", "",
         f"Üretim: {datetime.now():%Y-%m-%d %H:%M} · `python -m olcum.formasyon_testi` · 41 hisse, {n_gun} hisse-gün.", "",
         "Formasyonlar her gün yalnızca o güne kadarki veriyle, panelde göründüğü haliyle tespit edildi. 'Oluşum' = formasyon ilk "
         "kez görünür, boyun henüz kırılmamış; 'onay' = boyun çizgisi kapanışla kırılmış. Alım t+1 açılışında, maliyet sonrası. "
         "Endekse göre: aynı penceredeki XU100 / S&P 500 düşülmüş.", "",
         "**Kanıt şartı (önceden yazıldı):** geliştirme ve doğrulamada 10 gün sonrası getiri tabanı beklenen yönde geçer ve endekse "
         "göre fazla getiri beklenen yönde; n ≥ 30 / 10.", "", "## Özet (10 gün, endekse göre fazla getiri)", ""]
    sat = []
    for k in OLAYLAR:
        s = ist[k]
        yon = {1: "yukarı", -1: "aşağı", 0: "—"}[s["yon"]]
        sat.append([f"{s['ad']} ({s['tur']})", yon] +
                   [f"{_y(s[f'{dn}_{ANA}']['fazla'])} (n={s[f'{dn}_{ANA}']['n']})" for dn in DON] +
                   [f"{_y(s[f'dogrulama_{ANA}']['fazla_alt'])} … {_y(s[f'dogrulama_{ANA}']['fazla_ust'])}",
                    "**KANITLI**" if s["kanitli"] else "değil", "geçti" if s["bh"] else "—"])
    L.append(md_tablo(sat, ["Formasyon", "Beklenen", "Geliştirme", "Doğrulama", "Son 12 ay", "Doğrulama %90 aralık", "Sonuç", "BH"]))
    L += ["", "## Mutlak getiri ve tabana göre fark (10 gün)", ""]
    sat = []
    for k in OLAYLAR:
        s = ist[k]
        sat.append([f"{s['ad']} ({s['tur']})"] + [f"{_y(s[f'{dn}_{ANA}']['ort'])} / taban {_y(s[f'{dn}_{ANA}']['taban'])}"
                                                  for dn in DON] + [_o(s[f"dogrulama_{ANA}"]["isabet"])])
    L.append(md_tablo(sat, ["Formasyon", "Geliştirme", "Doğrulama", "Son 12 ay", "Doğrulamada kazandıran"]))
    L += ["", "## Onaylı formasyonlar: hedef ve bozulma", "",
          f"Hedef: {HEDEF_GUN} iş günü içinde ölçülen hedefe değdi mi. Bozulma: 10 gün içinde boyun çizgisinin gerisine kapanış.", ""]
    L.append(md_tablo([[ist[f"{k}_onay"]["ad"]] + [f"{_o(ist[f'{k}_onay'].get(f'{dn}_hedef'))} / {_o(ist[f'{k}_onay'].get(f'{dn}_bozulma'))}"
                                                     for dn in DON] for k in ONAYLI],
                      ["Formasyon", "Geliştirme (hedef / bozulma)", "Doğrulama", "Son 12 ay"]))
    kan = [ist[k]["ad"] + f" ({ist[k]['tur']})" for k in OLAYLAR if ist[k]["kanitli"]]
    L += ["", "## Sonuç", "", ("Kanıtlı: " + ", ".join(kan) + "." if kan else "Hiçbir formasyon kanıt şartını sağlamadı."),
          "Kanıtlı olmayan formasyonlar panelde tarif olarak, yön rengi almadan ve bu ölçümün cümlesiyle gösterilir.", "",
          "Yatırım tavsiyesi değildir."]
    RAPOR.write_text("\n".join(L) + "\n", encoding="utf-8")


def main():
    with ProcessPoolExecutor(max_workers=max(1, (os.cpu_count() or 2) - 2)) as ex:
        sonuc = [p for p in ex.map(sembol_isi, EVREN) if p is not None]
    ol = pd.concat([p[0] for p in sonuc if len(p[0])], ignore_index=True)
    gun = pd.concat([p[1] for p in sonuc], ignore_index=True)
    ol = ol[ol.donem.isin(DON)]
    ist = olc(ol, gun)
    SONUC.parent.mkdir(parents=True, exist_ok=True)
    SONUC.write_text(json.dumps(ist, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    rapor_yaz(ist, len(gun))
    for k in OLAYLAR:
        s = ist[k]
        print(f"{k:24s}", *(f"{_y(s[f'{dn}_{ANA}']['fazla'])}(n={s[f'{dn}_{ANA}']['n']})" for dn in DON),
              "KANITLI" if s["kanitli"] else "-", "BH" if s["bh"] else "")
    print("Rapor:", RAPOR)


if __name__ == "__main__":
    main()
