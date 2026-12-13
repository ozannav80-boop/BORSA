"""Dört durumlu plan kartı, geçmiş veride → RAPOR_27_PLAN_KARTI.md ve sonuclar/plan_karti_istatistik.json

Kullanım: python -m olcum.plan_karti_testi            (bütün evren)
          python -m olcum.plan_karti_testi --hizli    (5 hisse; rapor yazmaz)

Geçme şartları ölçümden ÖNCE yazıldı (PLAN.md Aşama 7 madde 28, 13.12.2026; ayrı commit 5a2c392):
  Durum 1 (şimdi al): t+1 açılış. Durum 2 (bekleme emri): sonraki 10 iş gününde düşük ≤ bant üstü ve kapanış ≥ bant
  altı olan ilk gün j → j+1 açılış. Durum 3 (kırılımda al): sonraki 10 iş gününde kapanış > Z ve hacim ≥ 1,2 × önceki
  20 gün ortalaması olan ilk gün j → j+1 açılış. Çıkış stop / TP1 / en geç 10 gün (`altyapi.simule`), gidiş-dönüş %0,30.
  Bir durum geçer ancak üç dönemin hepsinde n ≥ 30 / 10 / 10, ortalama > 0, endekse göre > 0 ve endekse göre
  tabandan (RAPOR_26 taban) büyük.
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
AD = "plan_karti"
RAPOR = KOK / "RAPOR_27_PLAN_KARTI.md"
IST = KOK / "sonuclar" / f"{AD}_istatistik.json"
V3_JSON = KOK / "sonuclar" / "grafik_okuma_v3_istatistik.json"
UFUK = 10
DON = ("gelistirme", "dogrulama", "son_sinav")
DON_AD = {"gelistirme": "Geliştirme (2018–2023)", "dogrulama": "Doğrulama (2024 – 10.12.2025)", "son_sinav": "Son 12 ay"}
N_MIN = {"gelistirme": 30, "dogrulama": 10, "son_sinav": 10}
DURUM_AD = {1: "1 · Şimdi alınabilir", 2: "2 · Şu olursa al (bekleme emri, tetiklenenler)",
            3: "3 · Kırılımda al (tetiklenenler)"}
ISINMA = 250


def gunluk_kartlar(x, bist=True, bas=None):
    """Her gün t için plan kartı, yalnızca x.iloc[:t+1] ile (kırılım için önceki günlerin ilk desteği önbellekten)."""
    import ozet as O
    import plan_karti as K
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
        k = K.plan_karti(d, g=g, olasilik=False)
        p = k["plan"] or {}
        b = p.get("bolge") or (np.nan, np.nan)
        sat.append((x.index[t], k["durum"], p.get("giris", np.nan), p.get("stop", np.nan), p.get("tp1", np.nan),
                    b[0], b[1]))
    return pd.DataFrame(sat, columns=["tarih", "durum", "giris", "stop", "tp1", "b_alt", "b_ust"]).set_index("tarih")


def tetik_gunleri(x, kart, tetik_gun=UFUK, hacim_kat=1.2):
    """Durum 2 ve 3 için tetik günü j (konum) ya da −1. kart: gunluk_kartlar çıktısı, konumlar x'e göre."""
    lo, c, v = (x[k].to_numpy(float) for k in ("Low", "Close", "Volume"))
    v20 = pd.Series(v).rolling(20).mean().shift(1).to_numpy()
    pos = x.index.get_indexer(kart.index)
    du, giris, alt, ust = (kart[k].to_numpy() for k in ("durum", "giris", "b_alt", "b_ust"))
    j_out = np.full(len(pos), -1)
    N = len(c)
    for i, t in enumerate(pos):
        for j in range(t + 1, min(t + 1 + tetik_gun, N - 1)):
            if du[i] == 2 and lo[j] <= ust[i] and c[j] >= alt[i]:
                j_out[i] = j
                break
            if du[i] == 3 and c[j] > giris[i] and v[j] >= hacim_kat * v20[j]:
                j_out[i] = j
                break
    return j_out


def _sembol(s):
    from gostergeler import gostergeler
    from olcum.veri_indir import yukle
    ham = yukle(s)
    if ham is None or len(ham) < 400:
        return None
    x = gostergeler(ham)
    x = x[x["Close"].notna()]
    kart = gunluk_kartlar(x, s.endswith(".IS"), OLCUM_BAS)
    ec = yukle(endeks_of(s))["Close"]
    sup = supheli_gunler(x, s)
    idx = x.index
    pos = idx.get_indexer(kart.index)
    du = kart["durum"].to_numpy()
    j = tetik_gunleri(x, kart)
    stop, tp1 = kart["stop"].to_numpy(float), kart["tp1"].to_numpy(float)
    trs = []
    for dr in (1, 2, 3):
        m = (du == dr) & np.isfinite(stop) & np.isfinite(tp1)
        if dr > 1:
            m &= j >= 0
        gun = pos[m] if dr == 1 else j[m]
        tr = simule(x, gun, np.ones(m.sum()), stop[m], tp1[m], UFUK, sup)
        if len(tr):
            tr["durum"] = dr
            trs.append(tr)
    tr = pd.concat(trs, ignore_index=True) if trs else pd.DataFrame(columns=["t", "gun", "getiri", "sonuc", "durum"])
    if len(tr):
        tr["tarih"] = idx[tr["t"].to_numpy(int)]
        tr["endeks"] = endeks_donemi_getirisi(ec, tr["tarih"], idx[(tr["t"] + tr["gun"]).to_numpy(int)])
        tr["sembol"] = s
        tr["donem"] = [donem(t) for t in tr["tarih"]]
    # bilgi: durum 4 günleri sonrası 10 gün, bütün günlerle
    o, c = x["Open"].to_numpy(float), x["Close"].to_numpy(float)
    sec = [i for i, t in enumerate(pos) if t + UFUK < len(c) and not sup[t:t + UFUK + 1].any() and o[t + 1] > 0]
    tt = pos[sec]
    bilgi = pd.DataFrame({"tarih": idx[tt], "donem": [donem(t) for t in idx[tt]], "durum": du[sec],
                          "getiri": c[tt + UFUK] / o[tt + 1] - 1,
                          "endeks": endeks_donemi_getirisi(ec, idx[tt], idx[tt + UFUK]) if len(tt) else []})
    sayim = pd.DataFrame({"donem": [donem(t) for t in kart.index], "durum": du, "tetik": j >= 0})
    return tr, bilgi, sayim


def _ozet(g):
    g = g[g["getiri"].notna() & g["endeks"].notna()]
    if not len(g):
        return {"n": 0, "ort": None, "fazla": None, "fazla_alt": None, "fazla_ust": None, "hedef": None, "stop": None,
                "sure": None, "hedef_once": None, "sembol_sayisi": 0}
    fz = (g["getiri"] - g["endeks"]).to_numpy(float)
    bs = tarih_bootstrap(fz, g["tarih"]) if len(g) >= 5 else {"alt": np.nan, "ust": np.nan}
    h, st = float((g["sonuc"] == "hedef").mean()), float((g["sonuc"] == "stop").mean())
    return {"n": int(len(g)), "ort": float(g["getiri"].mean()), "fazla": float(fz.mean()),
            "fazla_alt": float(bs["alt"]), "fazla_ust": float(bs["ust"]), "hedef": h, "stop": st,
            "sure": float((g["sonuc"] == "sure").mean()), "hedef_once": h / (h + st) if h + st > 0 else None,
            "sembol_sayisi": int(g["sembol"].nunique())}


def gecer_mi(ist, dr):
    """PLAN.md madde 28'in birebir kodu (bir durum için)."""
    for dn in DON:
        z, tb = ist[dn][str(dr)], ist[dn]["taban"]
        if z["n"] < N_MIN[dn] or z["ort"] is None or tb.get("fazla") is None:
            return False
        if not (z["ort"] > 0 and z["fazla"] > 0 and z["fazla"] > tb["fazla"]):
            return False
    return True


def olc(tr, bilgi, sayim):
    tr, bilgi, sayim = (z[z["donem"].isin(DON)] for z in (tr, bilgi, sayim))
    v3 = json.loads(V3_JSON.read_text(encoding="utf-8"))
    ist = {"_tarih": datetime.now().strftime("%d.%m.%Y"), "_evren": f"{tr.sembol.nunique()} hisse"}
    for dn in DON:
        g = tr[tr.donem == dn]
        ist[dn] = {str(dr): _ozet(g[g.durum == dr]) for dr in (1, 2, 3)}
        ist[dn]["taban"] = v3[dn]["taban"]
        sy = sayim[sayim.donem == dn]
        ist[dn]["gun"] = {str(dr): int((sy.durum == dr).sum()) for dr in (1, 2, 3, 4)}
        ist[dn]["tetik_orani"] = {str(dr): float(sy[sy.durum == dr].tetik.mean()) if (sy.durum == dr).any() else None
                                  for dr in (2, 3)}
        b = bilgi[bilgi.donem == dn]
        f = lambda z: float((z["getiri"] - z["endeks"]).mean()) if len(z) else None
        ist[dn]["bilgi"] = {"hepsi": f(b), "uzak_dur": f(b[b.durum == 4]), "n_uzak": int((b.durum == 4).sum())}
    ist["gecti"] = {str(dr): bool(gecer_mi(ist, dr)) for dr in (1, 2, 3)}
    return ist


def _y(x, nd=2):
    return "—" if x is None or not np.isfinite(x) else yuzde(x, nd, isaret=True)


def _o(x):
    return "—" if x is None or not np.isfinite(x) else yuzde(x, 0)


def rapor_yaz(ist):
    L = [f"# Rapor 27: Dört durumlu plan kartı, geçmiş veride", "",
         f"Üretim: {ist['_tarih']} · `python -m olcum.{AD}_testi` · evren: {ist['_evren']} (31 BIST + 10 ABD), 2018 – bugün.", "",
         "Kural (PLAN.md madde 28, ön kayıt 5a2c392): her gün yalnızca o güne kadarki veriyle `plan_karti.plan_karti`. "
         "Durum 1 ertesi gün açılışta alınır; durum 2 (bekleme emri) ve 3 (kırılımda al) yalnızca sonraki 10 iş gününde "
         "tetiklenirse, tetik gününün ertesi açılışında. Çıkış stop / TP1 / en geç 10 gün; maliyet gidiş-dönüş %0,30. "
         "Bütün alım durumlarında R/Ö ≥ 2. Taban: RAPOR_26'daki rastgele gün. Aralıklar haftaya göre kümelenmiş bootstrap (%90).", ""]
    for dr in (1, 2, 3):
        sat = []
        for dn in DON:
            z = ist[dn][str(dr)]
            sat.append([DON_AD[dn], f"{z['n']} ({z['sembol_sayisi']})", _y(z["ort"]), _y(z["fazla"]),
                        f"{_y(z['fazla_alt'])} … {_y(z['fazla_ust'])}", _y(ist[dn]["taban"]["fazla"]), _o(z["hedef_once"]),
                        f"{_o(z['hedef'])} / {_o(z['stop'])} / {_o(z['sure'])}"])
        L += [f"## Durum {DURUM_AD[dr]}: **{'GEÇTİ' if ist['gecti'][str(dr)] else 'GEÇMEDİ'}**", "",
              md_tablo(sat, ["Dönem", "İşlem (hisse)", "Ortalama getiri", "Endekse göre", "%90 aralık", "Rastgele gün",
                             "TP1'e stoptan önce", "TP1 / stop / süre"]), ""]
    L += ["## Bilgi: durumların sıklığı ve tetiklenme", ""]
    L.append(md_tablo([[DON_AD[dn]] + [f"{ist[dn]['gun'][str(dr)]:,}".replace(",", ".") for dr in (1, 2, 3, 4)]
                       + [_o(ist[dn]["tetik_orani"]["2"]), _o(ist[dn]["tetik_orani"]["3"])] for dn in DON],
                      ["Dönem", "1 gün", "2 gün", "3 gün", "4 gün", "2 tetiklenme", "3 tetiklenme"]))
    L += ["", "## Bilgi: \"uzak dur\" günlerinden sonra 10 gün (endekse göre, maliyetsiz)", ""]
    L.append(md_tablo([[DON_AD[dn], _y(ist[dn]["bilgi"]["hepsi"]), f"{ist[dn]['bilgi']['n_uzak']} · {_y(ist[dn]['bilgi']['uzak_dur'])}"]
                       for dn in DON], ["Dönem", "Bütün günler", "Uzak dur günleri (n · endekse göre)"]))
    L += ["", "## Sonuç", "",
          " · ".join(f"Durum {dr}: **{'GEÇTİ' if ist['gecti'][str(dr)] else 'GEÇMEDİ'}**" for dr in (1, 2, 3)) + ".", "",
          "Kart her durumda gösterilir (kullanıcının kuralı); geçmeyen durumun yanında \"geçmişte ölçüldü, endeksi geçmedi: "
          "tek başına sinyal değil\" yazar. \"Fikrimi değiştirecek şey\", \"Elinde varsa\" ve lot ölçülmedi. Canlı karne v1'i "
          "ölçmeye devam eder; motor.karar() değişmez; ters bulgu kural yapılmaz.", "",
          "Not: grafik okumasının dördüncü ölçümü (RAPOR_24–27); şansla geçme olasılığı artıyor. Evren bugün BIST30'da olan "
          "hisseler (hayatta kalma yanlılığı). Yatırım tavsiyesi değildir."]
    RAPOR.write_text("\n".join(L) + "\n", encoding="utf-8")


def main():
    hizli = "--hizli" in sys.argv
    evren = (BIST[:3] + [s for s in EVREN if s not in BIST][:2]) if hizli else EVREN
    trs, bls, sys_ = [], [], []
    with ProcessPoolExecutor(max_workers=8) as ex:
        for i, (s, r) in enumerate(zip(evren, ex.map(_sembol, evren)), 1):
            if r is not None:
                trs.append(r[0]); bls.append(r[1]); sys_.append(r[2])
            print(f"{i}/{len(evren)} {s}", flush=True)
    ist = olc(pd.concat(trs, ignore_index=True), pd.concat(bls, ignore_index=True), pd.concat(sys_, ignore_index=True))
    if hizli:
        print("--hizli: rapor yazılmadı.", {dn: ({k: ist[dn][k]["n"] for k in "123"}, ist[dn]["gun"]) for dn in DON})
        return
    IST.write_text(json.dumps(ist, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    rapor_yaz(ist)
    print(ist["gecti"], {dn: {k: _y(ist[dn][k]["fazla"]) for k in "123"} for dn in DON})


if __name__ == "__main__":
    main()
