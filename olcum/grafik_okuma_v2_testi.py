"""Grafik okuması v2 (güçlü seviye + onay), geçmiş veride → RAPOR_25_GRAFIK_OKUMA_V2.md ve
sonuclar/grafik_okuma_v2_istatistik.json

Kullanım: python -m olcum.grafik_okuma_v2_testi            (bütün evren)
          python -m olcum.grafik_okuma_v2_testi --hizli    (5 hisse; yalnızca betiğin çalıştığını görmek için)

Geçme şartları ölçümden ÖNCE yazıldı (PLAN.md Aşama 7 madde 26, 13.12.2026; ayrı commit 18c9727):
  Olay (v2): ozet.grafik_okuma_v2() kod = alim_onayli (alım yerinde + onay + satış yeri). Kontrol (bilgi): v2 alım yerinde,
  onaysız da. Taban (rastgele gün): v2'nin alım ve satış yeri olan bütün günleri. v1 olayı: aynı koşuda grafik_okuma()
  "alım düşünülebilir", v1'in kendi seviyeleriyle. Giriş t+1 açılış; zarar kes / satış yeri / en geç 10 gün
  (olcum.altyapi.simule); gidiş-dönüş %0,30. Geçer ancak üç dönemin hepsinde n ≥ 30 / 10 / 10, ortalama > 0,
  endekse göre > 0, endekse göre > taban ve endekse göre > v1 olayı.

Okuma her gün yalnızca o günün kapanışına kadarki veriyle yapılır. motor.karar() ve grafik_okuma() (v1) değişmez.
"""
import json
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from olcum.altyapi import endeks_donemi_getirisi, md_tablo, simule, supheli_gunler, tarih_bootstrap, yuzde
from olcum.evren import BIST, EVREN, OLCUM_BAS, donem, endeks_of

warnings.filterwarnings("ignore")
KOK = Path(__file__).resolve().parent
AD = "grafik_okuma_v2"
BASLIK = "Grafik okuması v2 (güçlü seviye + tutunma onayı), geçmiş veride"
RAPOR = KOK / "RAPOR_25_GRAFIK_OKUMA_V2.md"
IST = KOK / "sonuclar" / f"{AD}_istatistik.json"
UFUK = 10
DON = ("gelistirme", "dogrulama", "son_sinav")
DON_AD = {"gelistirme": "Geliştirme (2018–2023)", "dogrulama": "Doğrulama (2024 – 10.12.2025)", "son_sinav": "Son 12 ay"}
N_MIN = {"gelistirme": 30, "dogrulama": 10, "son_sinav": 10}
GRUP_AD = {"olay": "v2: alım yerinde + onay (olay)", "kontrol": "v2: alım yerinde, onay şartı yok (kontrol)",
           "taban": "v2: alım ve satış yeri olan bütün günler (taban, rastgele gün)",
           "v1": "v1: \"alım düşünülebilir\" (RAPOR_24 tanımı)"}
ISINMA = 250


def gunluk_okumalar(x, bist=True, bas=None):
    """Her gün t için v1 ve v2 okuması, yalnızca x.iloc[:t+1] ile. Dönüş: DataFrame(index=tarih)."""
    import ozet as O
    from seviyeler import trend_cizgileri
    sat = []
    for t in range(ISINMA, len(x)):
        if bas is not None and x.index[t] < bas:
            continue
        d = x.iloc[:t + 1]
        try:
            tc = trend_cizgileri(d)
        except Exception:
            tc = None
        v2 = O.grafik_okuma_v2(d, tc, bist)
        v1 = O.grafik_okuma(d, tc, bist)
        p2, p1 = v2["plan"], v1["plan"]
        sat.append((x.index[t], p2["alim_alt"], p2["stop"], p2["hedef1"], v2["kod"], bool(v2["alim_yerinde"]),
                    v2["etiket"], p1["alim_alt"], p1["stop"], p1["hedef1"], bool(v1["alim_sinyali"])))
    return pd.DataFrame(sat, columns=["tarih", "alim_alt", "stop", "satis", "kod", "yerinde", "etiket",
                                      "v1_alim_alt", "v1_stop", "v1_satis", "v1_sinyal"]).set_index("tarih")


def _islemler(x, ok, pos, maske, kol, sup, ec, s, grup):
    f = lambda k: pd.to_numeric(ok[k], errors="coerce").to_numpy(float)
    alim_alt, stop, satis = f(kol[0]), f(kol[1]), f(kol[2])
    g = maske & np.isfinite(stop) & np.isfinite(satis) & np.isfinite(alim_alt) & (satis > alim_alt)
    tr = simule(x, pos[g], np.ones(g.sum()), stop[g], satis[g], UFUK, sup)
    if not len(tr):
        return tr
    idx = x.index
    tr["tarih"] = idx[tr["t"].to_numpy()]
    tr["endeks"] = endeks_donemi_getirisi(ec, tr["tarih"], idx[(tr["t"] + tr["gun"]).to_numpy()])
    k = ok.loc[tr["tarih"]]
    tr["kod"], tr["yerinde"], tr["etiket"] = k["kod"].to_numpy(), k["yerinde"].to_numpy(bool), k["etiket"].to_numpy()
    tr["grup_v"] = grup
    tr["sembol"] = s
    tr["donem"] = [donem(t) for t in tr["tarih"]]
    return tr


def _sembol(s):
    from gostergeler import gostergeler
    from olcum.veri_indir import yukle
    ham = yukle(s)
    if ham is None or len(ham) < 400:
        return None
    x = gostergeler(ham)
    x = x[x["Close"].notna()]
    ok = gunluk_okumalar(x, s.endswith(".IS"), OLCUM_BAS)
    ec = yukle(endeks_of(s))["Close"]
    sup = supheli_gunler(x, s)
    pos = x.index.get_indexer(ok.index)
    hep = np.ones(len(ok), bool)
    t2 = _islemler(x, ok, pos, hep, ("alim_alt", "stop", "satis"), sup, ec, s, "v2")
    t1 = _islemler(x, ok, pos, ok["v1_sinyal"].to_numpy(bool), ("v1_alim_alt", "v1_stop", "v1_satis"), sup, ec, s, "v1")
    gun = {"gun": int(len(ok)), "olay": int((ok["kod"] == "alim_onayli").sum()), "yerinde": int(ok["yerinde"].sum()),
           "v1": int(ok["v1_sinyal"].sum())}
    return pd.concat([t2, t1], ignore_index=True), gun


def _grup(tr, ad):
    if ad == "v1":
        return tr[tr["grup_v"] == "v1"]
    v2 = tr[tr["grup_v"] == "v2"]
    if ad == "olay":
        return v2[v2["kod"] == "alim_onayli"]
    if ad == "kontrol":
        return v2[v2["yerinde"]]
    return v2


def _ozet(g):
    m = g["getiri"].notna() & g["endeks"].notna()
    g = g[m]
    if not len(g):
        return {"n": 0, "ort": None, "fazla": None, "fazla_alt": None, "fazla_ust": None, "isabet": None, "hedef": None,
                "stop": None, "sure": None, "hedef_once": None, "ort_02": None, "gun": None, "sembol_sayisi": 0}
    fz = (g["getiri"] - g["endeks"]).to_numpy(float)
    bs = tarih_bootstrap(fz, g["tarih"]) if len(g) >= 5 else {"alt": np.nan, "ust": np.nan}
    h, st = float((g["sonuc"] == "hedef").mean()), float((g["sonuc"] == "stop").mean())
    return {"n": int(len(g)), "ort": float(g["getiri"].mean()), "fazla": float(fz.mean()),
            "fazla_alt": float(bs["alt"]), "fazla_ust": float(bs["ust"]), "isabet": float((g["getiri"] > 0).mean()),
            "hedef": h, "stop": st, "sure": float((g["sonuc"] == "sure").mean()),
            "hedef_once": h / (h + st) if h + st > 0 else None, "ort_02": float(g["getiri"].mean() + 0.001),
            "gun": float(g["gun"].mean()), "sembol_sayisi": int(g["sembol"].nunique())}


def gecer_mi(ist):
    """PLAN.md madde 26'nın birebir kodu."""
    for dn in DON:
        z, tb, v1 = ist[dn]["olay"], ist[dn]["taban"], ist[dn]["v1"]
        if z["n"] < N_MIN[dn] or z["ort"] is None or tb["fazla"] is None or v1["fazla"] is None:
            return False
        if not (z["ort"] > 0 and z["fazla"] > 0 and z["fazla"] > tb["fazla"] and z["fazla"] > v1["fazla"]):
            return False
    return True


def olc(tr, gun):
    tr = tr[tr["donem"].isin(DON)]
    ist = {"_evren": f"{tr[tr.sembol.str.endswith('.IS')].sembol.nunique()} BIST ve "
                     f"{tr[~tr.sembol.str.endswith('.IS')].sembol.nunique()} ABD hissesi",
           "_tarih": datetime.now().strftime("%d.%m.%Y"), "_ufuk": UFUK, "_gun": gun}
    for dn in DON:
        g = tr[tr.donem == dn]
        ist[dn] = {ad: _ozet(_grup(g, ad)) for ad in GRUP_AD}
        o = _grup(g, "olay")
        ist[dn]["etiket"] = {e: _ozet(o[o["etiket"] == e]) for e in ("trend alımı", "tepki alımı")}
        ist[dn]["pazar"] = {p: _ozet(o[o.sembol.str.endswith(".IS") == (p == "BIST")]) for p in ("BIST", "ABD")}
    ist["gecti"] = bool(gecer_mi(ist))
    return ist


def _y(x, nd=2):
    return "—" if x is None or not np.isfinite(x) else yuzde(x, nd, isaret=True)


def _o(x):
    return "—" if x is None or not np.isfinite(x) else yuzde(x, 0)


def _tablo(ist, sec):
    sat = []
    for dn in DON:
        z = sec(dn)
        sat.append([DON_AD[dn], f"{z['n']} ({z['sembol_sayisi']})", _y(z["ort"]), _y(z["fazla"]),
                    f"{_y(z['fazla_alt'])} … {_y(z['fazla_ust'])}", _o(z["hedef_once"]),
                    f"{_o(z['hedef'])} / {_o(z['stop'])} / {_o(z['sure'])}"])
    return md_tablo(sat, ["Dönem", "İşlem (hisse)", "Ortalama getiri", "Endekse göre", "Endekse göre %90 aralık",
                          "Satış yerine zarar kesten önce", "Satış yeri / zarar kes / süre"])


def rapor_yaz(ist):
    gn = ist["_gun"]
    L = [f"# Rapor 25: {BASLIK}", "",
         f"Üretim: {ist['_tarih']} · `python -m olcum.{AD}_testi` · evren: {ist['_evren']}, 2018 – bugün · okuma günü "
         f"{gn['gun']:,}".replace(",", ".") + f"; v2 onaylı alım {gn['olay']:,}".replace(",", ".")
         + f", v2 alım yerinde {gn['yerinde']:,}".replace(",", ".") + f", v1 alım düşünülebilir {gn['v1']:,}".replace(",", ".")
         + " gün.", "",
         "Kural: her gün okuma yalnızca o günün kapanışına kadarki veriyle yapıldı (`ozet.grafik_okuma_v2`; v1 için "
         "`ozet.grafik_okuma`). Ertesi gün açılışta alındı; zarar kes ya da satış yeri önce gelirse oradan, gelmezse 10. "
         "işlem günü kapanışından çıkıldı (aynı gün ikisi → zarar kes). Maliyet gidiş-dönüş %0,30. Endekse göre: aynı "
         "penceredeki XU100 / S&P 500 düşülmüş. v2 seviyeleri: güç puanıyla elenmiş tepe/dip, ortalamalar, trend çizgisi, "
         "haftalık tepe/dip, doğru roldeki Bollinger; satış yeri en az 1 ATR yukarıda; zarar kes gerçek dibin 0,4 ATR "
         "altı, en az 1 ATR. Onay: yeşil mum, alt iğne ≥ %40, hacim ≥ 1,2× ortalamadan en az ikisi. Şartlar ölçümden önce "
         "PLAN.md madde 26'ya yazıldı (commit 18c9727). Aralıklar haftaya göre kümelenmiş bootstrap (%90).", ""]
    for ad in GRUP_AD:
        L += [f"## {GRUP_AD[ad]}", "", _tablo(ist, lambda dn, ad=ad: ist[dn][ad]), ""]
    for e in ("trend alımı", "tepki alımı"):
        L += [f"## Olay, yalnızca {e} (bilgi)", "", _tablo(ist, lambda dn, e=e: ist[dn]["etiket"][e]), ""]
    L += ["## Pazara göre (olay)", ""]
    L.append(md_tablo([[DON_AD[dn]] + [f"{ist[dn]['pazar'][p]['n']} · {_y(ist[dn]['pazar'][p]['ort'])} · "
                                       f"{_y(ist[dn]['pazar'][p]['fazla'])}" for p in ("BIST", "ABD")] for dn in DON],
                      ["Dönem", "BIST: n · ortalama · endekse göre", "ABD: n · ortalama · endekse göre"]))
    z = {dn: ist[dn]["olay"] for dn in DON}
    L += ["", "## Sonuç", "",
          "Şart (üç dönemde de n yeterli, ortalama > 0, endekse göre > 0, rastgele günden ve v1'den iyi): "
          f"**{'GEÇTİ' if ist['gecti'] else 'GEÇMEDİ'}**.", "",
          "Dönem dönem endekse göre: " + " · ".join(
              f"{DON_AD[dn]}: v2 {_y(z[dn]['fazla'])}, rastgele gün {_y(ist[dn]['taban']['fazla'])}, v1 "
              f"{_y(ist[dn]['v1']['fazla'])}" for dn in DON) + ".", "",
          "Ortalama getiri (maliyet sonrası): " + " · ".join(f"{DON_AD[dn]} {_y(z[dn]['ort'])}" for dn in DON)
          + ". %0,2 maliyetle: " + " · ".join(_y(z[dn]["ort_02"]) for dn in DON) + ".", "",
          "Geçmezse v2 ekrana geçmez; v1 ve 'geçmişte tutmadı' uyarısı kalır. motor.karar() değişmez. Ters bulgu kural "
          "yapılmaz.", "",
          "Not: evren bugün BIST30'da olan hisselerden oluşur (hayatta kalma yanlılığı). v2 tasarımı 13.12.2026'da "
          "güncel grafiklere (SASA, ASELS, GARAN, THYAO, AAPL) bakılarak yapıldı; son 12 ay bu yüzden şarttır. "
          "Yatırım tavsiyesi değildir."]
    RAPOR.write_text("\n".join(L) + "\n", encoding="utf-8")


def main():
    hizli = "--hizli" in sys.argv
    evren = (BIST[:3] + [s for s in EVREN if s not in BIST][:2]) if hizli else EVREN
    trs, gun = [], {"gun": 0, "olay": 0, "yerinde": 0, "v1": 0}
    with ProcessPoolExecutor(max_workers=8) as ex:
        for i, (s, r) in enumerate(zip(evren, ex.map(_sembol, evren)), 1):
            if r is not None:
                trs.append(r[0])
                for k in gun:
                    gun[k] += r[1][k]
            print(f"{i}/{len(evren)} {s}", flush=True)
    ist = olc(pd.concat(trs, ignore_index=True), gun)
    if hizli:
        print("--hizli: rapor ve JSON YAZILMADI (5 hisse sonuç sayılmaz).")
        print({dn: (ist[dn]["olay"]["n"], ist[dn]["v1"]["n"]) for dn in DON})
        return
    IST.parent.mkdir(parents=True, exist_ok=True)
    IST.write_text(json.dumps(ist, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    rapor_yaz(ist)
    print("GEÇTİ" if ist["gecti"] else "GEÇMEDİ",
          {dn: (_y(ist[dn]["olay"]["fazla"]), _y(ist[dn]["taban"]["fazla"]), _y(ist[dn]["v1"]["fazla"])) for dn in DON})
    print("Rapor:", RAPOR)


if __name__ == "__main__":
    main()
