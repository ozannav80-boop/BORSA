"""Grafik okuması v3 (kırılım, sert mum, güçlü destek), geçmiş veride → RAPOR_26_GRAFIK_OKUMA_V3.md ve
sonuclar/grafik_okuma_v3_istatistik.json

Kullanım: python -m olcum.grafik_okuma_v3_testi            (bütün evren)
          python -m olcum.grafik_okuma_v3_testi --hizli    (5 hisse; yalnızca betiğin çalıştığını görmek için)

Geçme şartları ölçümden ÖNCE yazıldı (PLAN.md Aşama 7 madde 27, 13.12.2026; ayrı commit fb1ee5e):
  Olay (v3): ozet.grafik_okuma_v3() kod = alim_onayli (kırılım yok, sert mum yok, güçlü destekte + onay + satış yeri +
  risk/ödül ≥ 1,5). Kontrol (bilgi): risk/ödül şartı yok. Taban (rastgele gün): v3'ün güçlü alım yeri ve satış yeri olan
  bütün günleri. v1 / v2 olayları RAPOR_24 / RAPOR_25 JSON'larından. Giriş t+1 açılış; zarar kes / satış yeri / en geç
  10 gün; gidiş-dönüş %0,30. Geçer ancak üç dönemin hepsinde n ≥ 30 / 10 / 10, ortalama > 0, endekse göre > 0 ve endekse
  göre tabandan, v1'den ve v2'den büyük. Bilgi: kırılım ve sert mum günlerinden sonraki 10 günün endekse göre getirisi.

Okuma her gün yalnızca o günün kapanışına kadarki veriyle yapılır (önceki günlerin ilk desteği o günlerin okumasından).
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
AD = "grafik_okuma_v3"
BASLIK = "Grafik okuması v3 (kırılım ve sert mum filtresi, güçlü destek), geçmiş veride"
RAPOR = KOK / "RAPOR_26_GRAFIK_OKUMA_V3.md"
IST = KOK / "sonuclar" / f"{AD}_istatistik.json"
V1_JSON = KOK / "sonuclar" / "grafik_okuma_istatistik.json"
V2_JSON = KOK / "sonuclar" / "grafik_okuma_v2_istatistik.json"
UFUK = 10
DON = ("gelistirme", "dogrulama", "son_sinav")
DON_AD = {"gelistirme": "Geliştirme (2018–2023)", "dogrulama": "Doğrulama (2024 – 10.12.2025)", "son_sinav": "Son 12 ay"}
N_MIN = {"gelistirme": 30, "dogrulama": 10, "son_sinav": 10}
GRUP_AD = {"olay": "v3: güçlü destekte + onay + risk/ödül ≥ 1,5, kırılım ve sert mum yok (olay)",
           "kontrol": "v3: aynı, risk/ödül şartı yok (kontrol)",
           "taban": "v3: güçlü alım yeri ve satış yeri olan bütün günler (taban, rastgele gün)"}
ISINMA = 250


def gunluk_okumalar(x, bist=True, bas=None):
    """Her gün t için v3 okuması, yalnızca x.iloc[:t+1] ile; kırılım için önceki 3 günün ilk desteği o günlerin
    okumasından (önbellek). Dönüş: DataFrame(index=tarih)."""
    import ozet as O
    from seviyeler import trend_cizgileri
    ilk, sat = {}, []
    bas_i = 0 if bas is None else max(int(np.searchsorted(x.index, bas)) - O.V3_KIRILIM_GUN, 0)
    for t in range(max(ISINMA, bas_i), len(x)):
        d = x.iloc[:t + 1]
        try:
            tc = trend_cizgileri(d)
        except Exception:
            tc = None
        onceki = {k: ilk[t - k] for k in range(1, O.V3_KIRILIM_GUN + 1) if t - k in ilk}
        g = O.grafik_okuma_v3(d, tc, bist, onceki=onceki)
        ilk[t] = g["ilk_bolge"]
        if bas is not None and x.index[t] < bas:
            continue
        p = g["plan"]
        guclu_plan = g["alim"] is not None and g["satis"] is not None
        sat.append((x.index[t], p["alim_alt"], p["stop"], p["hedef1"], g["kod"], bool(guclu_plan), g["etiket"],
                    bool(g["kirilim"]), bool(g["sert_mum"])))
    return pd.DataFrame(sat, columns=["tarih", "alim_alt", "stop", "satis", "kod", "plan_var", "etiket",
                                      "kirilim", "sert"]).set_index("tarih")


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
    idx = x.index
    pos = idx.get_indexer(ok.index)
    f = lambda k: pd.to_numeric(ok[k], errors="coerce").to_numpy(float)
    alim_alt, stop, satis = f("alim_alt"), f("stop"), f("satis")
    g = ok["plan_var"].to_numpy(bool) & np.isfinite(stop) & np.isfinite(satis) & np.isfinite(alim_alt) & (satis > alim_alt)
    tr = simule(x, pos[g], np.ones(g.sum()), stop[g], satis[g], UFUK, sup)
    if len(tr):
        tr["tarih"] = idx[tr["t"].to_numpy()]
        tr["endeks"] = endeks_donemi_getirisi(ec, tr["tarih"], idx[(tr["t"] + tr["gun"]).to_numpy()])
        k = ok.loc[tr["tarih"]]
        tr["kod"], tr["etiket"] = k["kod"].to_numpy(), k["etiket"].to_numpy()
        tr["sembol"] = s
        tr["donem"] = [donem(t) for t in tr["tarih"]]
    # bilgi: kırılım / sert mum günlerinden sonra 10 gün (t+1 açılış → t+10 kapanış), endekse göre
    o, c = x["Open"].to_numpy(float), x["Close"].to_numpy(float)
    sec = [i for i, t in enumerate(pos) if t + UFUK < len(c) and not sup[t:t + UFUK + 1].any() and o[t + 1] > 0]
    tt = pos[sec]
    bilgi = pd.DataFrame({"tarih": idx[tt], "sembol": s, "donem": [donem(t) for t in idx[tt]],
                          "kirilim": ok["kirilim"].to_numpy(bool)[sec], "sert": ok["sert"].to_numpy(bool)[sec],
                          "getiri": c[tt + UFUK] / o[tt + 1] - 1,
                          "endeks": endeks_donemi_getirisi(ec, idx[tt], idx[tt + UFUK]) if len(tt) else []})
    gun = {"gun": int(len(ok)), "olay": int((ok["kod"] == "alim_onayli").sum()), "kirilim": int(ok["kirilim"].sum()),
           "sert": int(ok["sert"].sum())}
    return tr, bilgi, gun


def _grup(tr, ad):
    if ad == "olay":
        return tr[tr["kod"] == "alim_onayli"]
    if ad == "kontrol":
        return tr[tr["kod"].isin(["alim_onayli", "alim_rr_zayif"])]
    return tr


def _ozet(g):
    m = g["getiri"].notna() & g["endeks"].notna()
    g = g[m]
    if not len(g):
        return {"n": 0, "ort": None, "fazla": None, "fazla_alt": None, "fazla_ust": None, "hedef": None, "stop": None,
                "sure": None, "hedef_once": None, "ort_02": None, "sembol_sayisi": 0}
    fz = (g["getiri"] - g["endeks"]).to_numpy(float)
    bs = tarih_bootstrap(fz, g["tarih"]) if len(g) >= 5 else {"alt": np.nan, "ust": np.nan}
    h, st = float((g["sonuc"] == "hedef").mean()), float((g["sonuc"] == "stop").mean())
    return {"n": int(len(g)), "ort": float(g["getiri"].mean()), "fazla": float(fz.mean()),
            "fazla_alt": float(bs["alt"]), "fazla_ust": float(bs["ust"]), "hedef": h, "stop": st,
            "sure": float((g["sonuc"] == "sure").mean()), "hedef_once": h / (h + st) if h + st > 0 else None,
            "ort_02": float(g["getiri"].mean() + 0.001), "sembol_sayisi": int(g["sembol"].nunique())}


def _bilgi_ozet(b):
    b = b[b["getiri"].notna() & b["endeks"].notna()]
    if not len(b):
        return {"n": 0, "fazla": None}
    return {"n": int(len(b)), "fazla": float((b["getiri"] - b["endeks"]).mean()), "ort": float(b["getiri"].mean())}


def _eski(dosya):
    try:
        return json.loads(Path(dosya).read_text(encoding="utf-8"))
    except Exception:
        return None


def gecer_mi(ist):
    """PLAN.md madde 27'nin birebir kodu."""
    for dn in DON:
        z, tb, v1, v2 = ist[dn]["olay"], ist[dn]["taban"], ist[dn]["v1"], ist[dn]["v2"]
        if z["n"] < N_MIN[dn] or z["ort"] is None or tb["fazla"] is None or v1.get("fazla") is None or v2.get("fazla") is None:
            return False
        if not (z["ort"] > 0 and z["fazla"] > 0 and z["fazla"] > tb["fazla"] and z["fazla"] > v1["fazla"]
                and z["fazla"] > v2["fazla"]):
            return False
    return True


def olc(tr, bilgi, gun):
    tr = tr[tr["donem"].isin(DON)]
    bilgi = bilgi[bilgi["donem"].isin(DON)]
    e1, e2 = _eski(V1_JSON) or {}, _eski(V2_JSON) or {}
    ist = {"_evren": f"{tr[tr.sembol.str.endswith('.IS')].sembol.nunique()} BIST ve "
                     f"{tr[~tr.sembol.str.endswith('.IS')].sembol.nunique()} ABD hissesi",
           "_tarih": datetime.now().strftime("%d.%m.%Y"), "_ufuk": UFUK, "_gun": gun}
    for dn in DON:
        g = tr[tr.donem == dn]
        ist[dn] = {ad: _ozet(_grup(g, ad)) for ad in GRUP_AD}
        ist[dn]["v1"] = (e1.get(dn) or {}).get("olay") or {}
        ist[dn]["v2"] = (e2.get(dn) or {}).get("olay") or {}
        o = _grup(g, "olay")
        ist[dn]["etiket"] = {e: _ozet(o[o["etiket"] == e]) for e in ("trend alımı", "tepki alımı")}
        b = bilgi[bilgi.donem == dn]
        ist[dn]["bilgi"] = {"hepsi": _bilgi_ozet(b), "kirilim": _bilgi_ozet(b[b["kirilim"]]), "sert": _bilgi_ozet(b[b["sert"]])}
    ist["gecti"] = bool(gecer_mi(ist))
    return ist


def _b(n):
    return f"{n:,}".replace(",", ".")


def _y(x, nd=2):
    return "—" if x is None or not np.isfinite(x) else yuzde(x, nd, isaret=True)


def _o(x):
    return "—" if x is None or not np.isfinite(x) else yuzde(x, 0)


def _tablo(sec):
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
    L = [f"# Rapor 26: {BASLIK}", "",
         f"Üretim: {ist['_tarih']} · `python -m olcum.{AD}_testi` · evren: {ist['_evren']}, 2018 – bugün · okuma günü "
         f"{_b(gn['gun'])}; v3 alım {_b(gn['olay'])}, kırılım {_b(gn['kirilim'])}, sert satış mumu {_b(gn['sert'])} gün.", "",
         "Kural: okuma her gün yalnızca o günün kapanışına kadarki veriyle (`ozet.grafik_okuma_v3`). v2 seviyelerine "
         "yuvarlak sayılar eklendi; alım yeri ilk **güçlü** bölge (puan ≥ 6); son 3 günde ilk destek kapanışla kırıldıysa "
         "ve geri alınmadıysa ya da bugün / dün sert satış mumu varsa alım yok; alım için onay (üç şarttan ikisi) ve "
         "risk/ödül ≥ 1,5. Ertesi gün açılışta alındı; zarar kes / satış yeri / en geç 10 gün; maliyet gidiş-dönüş %0,30. "
         "v1 ve v2 rakamları RAPOR_24 / RAPOR_25 JSON'larından (aynı evren, dönem ve kurallar). Şartlar ölçümden önce "
         "PLAN.md madde 27'ye yazıldı (commit fb1ee5e). Aralıklar haftaya göre kümelenmiş bootstrap (%90).", ""]
    for ad in GRUP_AD:
        L += [f"## {GRUP_AD[ad]}", "", _tablo(lambda dn, ad=ad: ist[dn][ad]), ""]
    for e in ("trend alımı", "tepki alımı"):
        L += [f"## Olay, yalnızca {e} (bilgi)", "", _tablo(lambda dn, e=e: ist[dn]["etiket"][e]), ""]
    L += ["## Karşılaştırma: endekse göre, işlem başı", ""]
    L.append(md_tablo([[DON_AD[dn], _y(ist[dn]["olay"]["fazla"]), _y(ist[dn]["taban"]["fazla"]),
                        _y(ist[dn]["v1"].get("fazla")), _y(ist[dn]["v2"].get("fazla"))] for dn in DON],
                      ["Dönem", "v3 olay", "Rastgele gün (taban)", "v1", "v2"]))
    L += ["", "## Bilgi: uyarı günlerinden sonra 10 gün (t+1 açılış → t+10 kapanış, endekse göre, maliyetsiz)", ""]
    L.append(md_tablo([[DON_AD[dn]] + [f"{ist[dn]['bilgi'][k]['n']} · {_y(ist[dn]['bilgi'][k]['fazla'])}"
                                       for k in ("hepsi", "kirilim", "sert")] for dn in DON],
                      ["Dönem", "Bütün günler: n · endekse göre", "Kırılım günleri", "Sert satış mumu günleri"]))
    z = {dn: ist[dn]["olay"] for dn in DON}
    L += ["", "## Sonuç", "",
          "Şart (üç dönemde de n yeterli, ortalama > 0, endekse göre > 0, rastgele günden, v1'den ve v2'den iyi): "
          f"**{'GEÇTİ' if ist['gecti'] else 'GEÇMEDİ'}**.", "",
          "Ortalama getiri (maliyet sonrası): " + " · ".join(f"{DON_AD[dn]} {_y(z[dn]['ort'])}" for dn in DON)
          + ". %0,2 maliyetle: " + " · ".join(_y(z[dn]["ort_02"]) for dn in DON) + ".", "",
          "Geçmezse kart v3'ü yalnızca harita olarak gösterir (\"alım düşünülebilir\" denmez); kırılım ve sert mum "
          "uyarıları alım demediği için gösterilir. Canlı karne v1'i ölçmeye devam eder. motor.karar() değişmez. Ters "
          "bulgu kural yapılmaz.", "",
          "Not: grafik okuması üçüncü kez ölçüldü (RAPOR_24, 25, 26). v3 kullanıcının tek bir vakasından (TUPRS "
          "11.12.2026) doğdu; son 12 ay bu yüzden şarttır. Evren bugün BIST30'da olan hisseler (hayatta kalma "
          "yanlılığı). Yatırım tavsiyesi değildir."]
    RAPOR.write_text("\n".join(L) + "\n", encoding="utf-8")


def main():
    hizli = "--hizli" in sys.argv
    evren = (BIST[:3] + [s for s in EVREN if s not in BIST][:2]) if hizli else EVREN
    trs, bls, gun = [], [], {"gun": 0, "olay": 0, "kirilim": 0, "sert": 0}
    with ProcessPoolExecutor(max_workers=8) as ex:
        for i, (s, r) in enumerate(zip(evren, ex.map(_sembol, evren)), 1):
            if r is not None:
                trs.append(r[0])
                bls.append(r[1])
                for k in gun:
                    gun[k] += r[2][k]
            print(f"{i}/{len(evren)} {s}", flush=True)
    ist = olc(pd.concat(trs, ignore_index=True), pd.concat(bls, ignore_index=True), gun)
    if hizli:
        print("--hizli: rapor ve JSON YAZILMADI (5 hisse sonuç sayılmaz).")
        print({dn: ist[dn]["olay"]["n"] for dn in DON}, gun)
        return
    IST.parent.mkdir(parents=True, exist_ok=True)
    IST.write_text(json.dumps(ist, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    rapor_yaz(ist)
    print("GEÇTİ" if ist["gecti"] else "GEÇMEDİ",
          {dn: (_y(ist[dn]["olay"]["fazla"]), _y(ist[dn]["taban"]["fazla"])) for dn in DON})
    print("Rapor:", RAPOR)


if __name__ == "__main__":
    main()
