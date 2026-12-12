"""Grafik okuması alım kurulumu, geçmiş veride → RAPOR_24_GRAFIK_OKUMA.md ve sonuclar/grafik_okuma_istatistik.json

Kullanım: python -m olcum.grafik_okuma_testi            (bütün evren, birkaç dakika)
          python -m olcum.grafik_okuma_testi --hizli    (5 hisse; yalnızca betiğin çalıştığını görmek için, sonuç sayılmaz)

Geçme şartları ölçümden ÖNCE yazıldı (PLAN.md Aşama 7 madde 25, 12.12.2026; ayrı commit 0ed545f):
  Olay: ozet.grafik_okuma() "alım düşünülebilir" (kod = alim_yerinde ve momentum alıcı). Kontrol (bilgi): kod = alim_yerinde.
  Taban: alım yeri ve satış yeri olan bütün günler. Giriş t+1 açılış; zarar kes = plan stop, hedef = satış yeri, en geç
  10 gün (olcum.altyapi.simule); gidiş-dönüş %0,30. Geçer ancak üç dönemin hepsinde n ≥ 30 / 10 / 10, ortalama getiri > 0,
  endekse göre fark > 0 ve endekse göre fark tabanınkinden büyük.

Okuma her gün yalnızca o günün kapanışına kadarki veriyle yapılır (panelde gösterilen fonksiyonun aynısı).
motor.karar()'ı değiştirmez.
"""
import json
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from olcum.altyapi import md_tablo, simule, supheli_gunler, tarih_bootstrap, endeks_donemi_getirisi, yuzde
from olcum.evren import BIST, EVREN, OLCUM_BAS, donem, endeks_of

warnings.filterwarnings("ignore")
KOK = Path(__file__).resolve().parent
AD = "grafik_okuma"
BASLIK = "Grafik okuması alım kurulumu (Özet kartı), geçmiş veride"
RAPOR = KOK / "RAPOR_24_GRAFIK_OKUMA.md"
IST = KOK / "sonuclar" / f"{AD}_istatistik.json"
UFUK = 10
B_UFUK = 5
DON = ("gelistirme", "dogrulama", "son_sinav")
DON_AD = {"gelistirme": "Geliştirme (2018–2023)", "dogrulama": "Doğrulama (2024 – 10.12.2025)", "son_sinav": "Son 12 ay"}
N_MIN = {"gelistirme": 30, "dogrulama": 10, "son_sinav": 10}
GRUP_AD = {"olay": "Alım düşünülebilir (olay)", "kontrol": "Fiyat alım yerinde, momentum şartı yok (kontrol)",
           "taban": "Alım ve satış yeri olan bütün günler (taban)"}
ISINMA = 250   # ilk 250 gün okuma yapılmaz (200 günlük ortalama ve trend çizgisi bakışı dolsun)


def gunluk_okumalar(x, bist=True, bas=None):
    """Her gün t için o günün okuması, yalnızca x.iloc[:t+1] ile. Dönüş: DataFrame(index=tarih; alim_alt, stop, satis, kod,
    sinyal). bas: bu tarihten önceki günler atlanır (hız için)."""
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
        ok = O.grafik_okuma(d, tc, bist)
        p = ok["plan"]
        sat.append((x.index[t], p["alim_alt"], p["stop"], p["hedef1"], ok["kod"], bool(ok["alim_sinyali"])))
    return pd.DataFrame(sat, columns=["tarih", "alim_alt", "stop", "satis", "kod", "sinyal"]).set_index("tarih")


def _sembol(s):
    """Bir sembolün bütün işlemleri ve senaryo sonuçları (ayrı süreçte çalışır)."""
    from gostergeler import gostergeler
    from olcum.veri_indir import yukle
    import senaryo as SN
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
    gecerli = np.isfinite(stop) & np.isfinite(satis) & np.isfinite(alim_alt) & (satis > alim_alt)
    tr = simule(x, pos[gecerli], np.ones(gecerli.sum()), stop[gecerli], satis[gecerli], UFUK, sup)
    if len(tr):
        tr["tarih"] = idx[tr["t"].to_numpy()]
        tr["endeks"] = endeks_donemi_getirisi(ec, tr["tarih"], idx[(tr["t"] + tr["gun"]).to_numpy()])
        k = ok.loc[tr["tarih"]]
        tr["kod"], tr["sinyal"] = k["kod"].to_numpy(), k["sinyal"].to_numpy(bool)
        tr["sembol"] = s
        tr["donem"] = [donem(t) for t in tr["tarih"]]
    # senaryo isabeti (madde 24 Ölçüm B tanımı)
    sn = []
    c = x["Close"].to_numpy(float)
    for i in np.where(gecerli)[0]:
        t = pos[i]
        if sup[t:t + B_UFUK + 1].any():
            continue
        r = SN._senaryo(x, t, alim_alt[i], satis[i])
        if r is None:
            continue
        bek = min(max((c[t] - alim_alt[i]) / (satis[i] - alim_alt[i]), 0.0), 1.0)
        sn.append((idx[t], s, donem(idx[t]), ok["kod"].iloc[i], bool(ok["sinyal"].iloc[i]), r, bek))
    sn = pd.DataFrame(sn, columns=["tarih", "sembol", "donem", "kod", "sinyal", "sonuc", "beklenen"])
    gun = {"gun": int(len(ok)), "sinyal": int(ok["sinyal"].sum()), "alim_yerinde": int((ok["kod"] == "alim_yerinde").sum())}
    return tr, sn, gun


def _grup(tr, ad):
    if ad == "olay":
        return tr[tr["sinyal"]]
    if ad == "kontrol":
        return tr[tr["kod"] == "alim_yerinde"]
    return tr


def _ozet(g):
    m = g["getiri"].notna() & g["endeks"].notna()
    g = g[m]
    if not len(g):
        return {"n": 0, "ort": None, "fazla": None, "fazla_alt": None, "fazla_ust": None, "isabet": None,
                "hedef": None, "stop": None, "sure": None, "ort_02": None, "gun": None, "sembol_sayisi": 0}
    fz = (g["getiri"] - g["endeks"]).to_numpy(float)
    bs = tarih_bootstrap(fz, g["tarih"]) if len(g) >= 5 else {"alt": np.nan, "ust": np.nan}
    return {"n": int(len(g)), "ort": float(g["getiri"].mean()), "fazla": float(fz.mean()),
            "fazla_alt": float(bs["alt"]), "fazla_ust": float(bs["ust"]), "isabet": float((g["getiri"] > 0).mean()),
            "hedef": float((g["sonuc"] == "hedef").mean()), "stop": float((g["sonuc"] == "stop").mean()),
            "sure": float((g["sonuc"] == "sure").mean()), "ort_02": float(g["getiri"].mean() + 0.001),
            "gun": float(g["gun"].mean()), "sembol_sayisi": int(g["sembol"].nunique())}


def gecer_mi(ist):
    """PLAN.md madde 25'in birebir kodu."""
    for dn in DON:
        z, tb = ist[dn]["olay"], ist[dn]["taban"]
        if z["n"] < N_MIN[dn] or z["ort"] is None or tb["fazla"] is None:
            return False
        if not (z["ort"] > 0 and z["fazla"] > 0 and z["fazla"] > tb["fazla"]):
            return False
    return True


def _sn_ozet(s):
    if not len(s):
        return {"n": 0}
    return {"n": int(len(s)), "yukari": float((s["sonuc"] == "yukari").mean()), "asagi": float((s["sonuc"] == "asagi").mean()),
            "yatay": float((s["sonuc"] == "yatay").mean()), "beklenen_yukari": float(s["beklenen"].mean())}


def olc(tr, sn, gun):
    tr = tr[tr["donem"].isin(DON)]
    sn = sn[sn["donem"].isin(DON)]
    ist = {"_evren": f"{tr[tr.sembol.str.endswith('.IS')].sembol.nunique()} BIST ve "
                     f"{tr[~tr.sembol.str.endswith('.IS')].sembol.nunique()} ABD hissesi",
           "_tarih": datetime.now().strftime("%d.%m.%Y"), "_ufuk": UFUK, "_gun": gun}
    for dn in DON:
        g = tr[tr.donem == dn]
        ist[dn] = {ad: _ozet(_grup(g, ad)) for ad in GRUP_AD}
        ist[dn]["pazar"] = {p: _ozet(_grup(g[g.sembol.str.endswith(".IS") == (p == "BIST")], "olay")) for p in ("BIST", "ABD")}
        s = sn[sn.donem == dn]
        ist[dn]["senaryo"] = {"olay": _sn_ozet(s[s["sinyal"]]), "hepsi": _sn_ozet(s)}
    ist["gecti"] = bool(gecer_mi(ist))
    return ist


def _y(x, nd=2):
    return "—" if x is None or not np.isfinite(x) else yuzde(x, nd, isaret=True)


def _o(x):
    return "—" if x is None or not np.isfinite(x) else yuzde(x, 0)


def rapor_yaz(ist):
    L = [f"# Rapor 24: {BASLIK}", "",
         f"Üretim: {ist['_tarih']} · `python -m olcum.{AD}_testi` · evren: {ist['_evren']}, 2018 – bugün · "
         f"okuma yapılan gün: {ist['_gun']['gun']:,}".replace(",", ".") + f", bunların {ist['_gun']['sinyal']:,}".replace(",", ".")
         + " gününde kart \"alım düşünülebilir\" dedi.", "",
         "Kural: her gün okuma yalnızca o günün kapanışına kadarki veriyle yapıldı (`ozet.grafik_okuma`, panelin aynısı). "
         "Ertesi gün açılışta alındı; zarar kes (alım yerinin 0,5 ATR altı) ya da satış yeri önce gelirse oradan, gelmezse "
         "10. işlem günü kapanışından çıkıldı; aynı gün ikisi birden görülürse zarar kes sayıldı. Maliyet gidiş-dönüş %0,30. "
         "**Endekse göre**: aynı penceredeki XU100 / S&P 500 getirisi düşülmüş hâli. **Taban**: alım ve satış yeri olan "
         "bütün günlerde aynı kuralla alınsaydı. Geçme şartları ölçümden önce PLAN.md madde 25'e yazıldı (commit 0ed545f). "
         "Aralıklar haftaya göre kümelenmiş bootstrap (%90).", ""]
    for ad in GRUP_AD:
        L += [f"## {GRUP_AD[ad]}", ""]
        sat = []
        for dn in DON:
            z = ist[dn][ad]
            sat.append([DON_AD[dn], f"{z['n']} ({z['sembol_sayisi']})", _y(z["ort"]), _y(z["fazla"]),
                        f"{_y(z['fazla_alt'])} … {_y(z['fazla_ust'])}", _o(z["isabet"]),
                        f"{_o(z['hedef'])} / {_o(z['stop'])} / {_o(z['sure'])}"])
        L.append(md_tablo(sat, ["Dönem", "İşlem (hisse)", "Ortalama getiri", "Endekse göre", "Endekse göre %90 aralık",
                                "Kârda biten", "Satış yeri / zarar kes / süre"]))
        L.append("")
    L += ["## Pazara göre (olay)", ""]
    L.append(md_tablo([[DON_AD[dn]] + [f"{ist[dn]['pazar'][p]['n']} · {_y(ist[dn]['pazar'][p]['ort'])} · "
                                       f"{_y(ist[dn]['pazar'][p]['fazla'])}" for p in ("BIST", "ABD")] for dn in DON],
                      ["Dönem", "BIST: n · ortalama · endekse göre", "ABD: n · ortalama · endekse göre"]))
    L += ["", "## Senaryo isabeti (bilgi; 5 gün içinde önce hangisi oldu)", "",
          "Yukarı: gün içi yüksek satış yerine değdi. Aşağı: alım yerinin altında kapanış. Rastgele yürüyüş beklentisi: "
          "fiyatın alım yeri ile satış yeri arasındaki konumu (satış yerine ne kadar yakınsa yukarı o kadar olası).", ""]
    sat = []
    for dn in DON:
        for k, ad in (("olay", "Alım düşünülebilir"), ("hepsi", "Bütün günler")):
            z = ist[dn]["senaryo"][k]
            if z["n"]:
                sat.append([DON_AD[dn], ad, str(z["n"]), _o(z["yukari"]), _o(z["asagi"]), _o(z["yatay"]),
                            _o(z["beklenen_yukari"])])
    L.append(md_tablo(sat, ["Dönem", "Günler", "n", "Yukarı", "Aşağı", "Yatay", "Rastgele beklenen yukarı"]))
    L += ["", "Dikkat: 'yukarı' gün içi yüksekle (iğne yeter), 'aşağı' kapanışla sayılıyor. Bu yüzden bütün günlerde de yukarı "
          "oranı rastgele beklenenden belirgin yüksek çıkıyor; aradaki fark tanımdan gelir, okumanın isabeti sayılmaz. "
          "Para kazandırıp kazandırmadığını yukarıdaki işlem tabloları gösterir. (Canlı karnedeki aynı karşılaştırma için de "
          "geçerli; ölçümden sonra kural yapılmaz, yalnızca not.)"]
    z = {dn: ist[dn]["olay"] for dn in DON}
    L += ["", "## Sonuç", "",
          f"Şart (üç dönemde de ortalama > 0, endekse göre > 0 ve tabandan iyi): **{'GEÇTİ' if ist['gecti'] else 'GEÇMEDİ'}**.", "",
          "Olay, dönem dönem: " + " · ".join(f"{DON_AD[dn]}: ortalama {_y(z[dn]['ort'])}, endekse göre {_y(z[dn]['fazla'])} "
                                              f"(taban {_y(ist[dn]['taban']['fazla'])})" for dn in DON) + ".", "",
          "Bilgi: %0,2 maliyetle ortalama " + " · ".join(_y(z[dn]["ort_02"]) for dn in DON) + ".", "",
          "Ne demek: kart \"alım düşünülebilir\" dediğinde fiyat işlemlerin yaklaşık yarısında satış yerine ulaşıyor, "
          "yarısında zarar kese değiyor; kazançlar kayıpları ancak karşılıyor. Endekse göre sonuç rastgele bir günde aynı "
          "kuralla almaktan (taban) farksız, son 12 ayda daha kötü. Momentum şartı da bir şey eklemiyor (kontrolle aynı). "
          "Yani çizgiler grafiği okumaya, zarar kesin ve hedefin nerede olduğunu görmeye yarıyor, ama tek başına alım "
          "sinyali değil.", "",
          "Geçmeyen okuma panelde 'geçmişte ölçüldü, tutmadı' diye yazılır; seviyeler tarif olarak kalır. Canlı karne "
          "(madde 24) ayrıca sürer. motor.karar() değişmez. Ters yönde çıkan bulgu sonradan kurala çevrilmez.", "",
          "Not: evren bugün BIST30'da olan hisselerden oluşur (hayatta kalma yanlılığı). Okuma kuralı 12.12.2026'da "
          "güncel grafiklere (ASELS, TUPRS) bakılarak tasarlandı; son 12 ay bu yüzden şarttır. Yatırım tavsiyesi değildir."]
    RAPOR.write_text("\n".join(L) + "\n", encoding="utf-8")


def main():
    hizli = "--hizli" in sys.argv
    evren = (BIST[:3] + [s for s in EVREN if s not in BIST][:2]) if hizli else EVREN
    trs, sns, gun = [], [], {"gun": 0, "sinyal": 0, "alim_yerinde": 0}
    with ProcessPoolExecutor(max_workers=8) as ex:
        for i, (s, r) in enumerate(zip(evren, ex.map(_sembol, evren)), 1):
            if r is not None:
                trs.append(r[0])
                sns.append(r[1])
                for k in gun:
                    gun[k] += r[2][k]
            print(f"{i}/{len(evren)} {s}", flush=True)
    ist = olc(pd.concat(trs, ignore_index=True), pd.concat(sns, ignore_index=True), gun)
    if hizli:
        print("--hizli: rapor ve JSON YAZILMADI (5 hisse sonuç sayılmaz).")
        print({dn: ist[dn]["olay"]["n"] for dn in DON})
        return
    IST.parent.mkdir(parents=True, exist_ok=True)
    IST.write_text(json.dumps(ist, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    rapor_yaz(ist)
    print("GEÇTİ" if ist["gecti"] else "GEÇMEDİ",
          {dn: (_y(ist[dn]["olay"]["ort"]), _y(ist[dn]["olay"]["fazla"]), _y(ist[dn]["taban"]["fazla"])) for dn in DON})
    print("Rapor:", RAPOR)


if __name__ == "__main__":
    main()
