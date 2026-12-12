"""ŞABLON — olcum/<ad>_testi.py olarak kopyala, yalnızca İŞARETLİ yerleri doldur.

<Başlık> → RAPOR_<N>_<AD>.md ve sonuclar/<ad>_istatistik.json

Kullanım: python -m olcum.<ad>_testi            (bütün evren)
          python -m olcum.<ad>_testi --hizli    (5 hisse; yalnızca betiğin çalıştığını görmek için, sonuç sayılmaz)

Geçme şartları ölçümden ÖNCE yazıldı (PLAN.md Aşama 7 madde <M>, <gg.aa.yyyy>; ayrı commit <hash>):
  <buraya PLAN.md'deki şartın aynısını kopyala>

Ortak kural: olay t kapanışında bilinir, t+1 açılışta alınır, t+UFUK kapanışında satılır; gidiş-dönüş %0,30 maliyet.
Taban = aynı dönemde herhangi bir günde aynı şekilde alıp tutmak. Endekse göre = aynı penceredeki XU100 / S&P 500 düşülmüş.
motor.karar()'ı değiştirmez.
"""
import json
import sys
import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from gostergeler import gostergeler
from olcum.altyapi import (bh_duzeltme, bootstrap_p, endeks_donemi_getirisi, ileri_getiri, md_tablo, supheli_gunler,
                           tarih_bootstrap, yuzde)
from olcum.evren import BIST, EVREN, donem, endeks_of
from olcum.veri_indir import yukle

warnings.filterwarnings("ignore")
KOK = Path(__file__).resolve().parent
AD = "ornek"                                              # ← DOLDUR: dosya adı kökü (ör. "vwap")
BASLIK = "Örnek olay ölçümü"                              # ← DOLDUR
RAPOR = KOK / f"RAPOR_N_{AD.upper()}.md"                  # ← DOLDUR: N = sıradaki rapor numarası
IST = KOK / "sonuclar" / f"{AD}_istatistik.json"
UFUKLAR = (5, 10, 20)
ANA_UFUK = 10                                             # ← şartta yazan ana vade
DON = ("gelistirme", "dogrulama", "son_sinav")            # son 12 ay şart DEĞİLSE ŞARTLI_DON'dan çıkar
SARTLI_DON = DON
DON_AD = {"gelistirme": "Geliştirme (2018–2023)", "dogrulama": "Doğrulama (2024 – 10.12.2025)", "son_sinav": "Son 12 ay"}
N_MIN = {"gelistirme": 30, "dogrulama": 10, "son_sinav": 10}

# ← DOLDUR: olay adı → (beklenen yön +1/−1, kısa açıklama, kontrol olayı adı ya da None)
OLAYLAR = {
    "ornek_olay": (1, "Kapanış 20 günün tepesinin üstünde (yalnızca şablon denemesi için)", "ornek_kontrol"),
}
KONTROLLER = {"ornek_kontrol": "Kapanış 10 günün tepesinin üstünde"}


def olay_serileri(x, ec):
    """← DOLDUR. x: gostergeler() çıktısı, ec: endeks kapanışı. Dönüş: index=x.index, her olay ve kontrol için bool kolon.
    Yalnızca t'ye kadarki veriyi kullan: rolling/shift(+) serbest; shift(−), center=True, tüm seri max/min, gelecekteki
    pivot YASAK. Swing tepe/dip için seviyeler._pivotlar (pivot i, i+n gününde bilinir: i+n ≤ t şartını koy)."""
    c, h = x["Close"], x["High"]
    out = pd.DataFrame(index=x.index)
    out["ornek_olay"] = c > h.shift(1).rolling(20).max()
    out["ornek_kontrol"] = c > h.shift(1).rolling(10).max()
    return out.fillna(False).astype(bool)


def sembol_tablosu(s):
    ham = yukle(s)
    if ham is None or len(ham) < 400:
        return None
    x = gostergeler(ham)
    x = x[x["Close"].notna()]
    ec = yukle(endeks_of(s))["Close"]
    ol = olay_serileri(x, ec)
    sup = supheli_gunler(x, s)                            # veri hatası şüpheli (±%10,5) pencereler NaN olur
    idx, N = x.index, len(x)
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
        df[k] = ol[k].to_numpy(bool)
    return df[df.donem.isin(DON)]


def _ozet(o, g, u):
    r, e = o[f"r{u}"], o[f"e{u}"]
    m = r.notna() & e.notna()
    fz = (r - e)[m]
    bs = tarih_bootstrap(fz.values, fz.index) if len(fz) >= 5 else {"alt": np.nan, "ust": np.nan}
    gm = g[f"r{u}"].notna() & g[f"e{u}"].notna()
    return {"n": int(m.sum()), "ort": float(r[m].mean()) if m.any() else None,
            "taban": float(g[f"r{u}"][gm].mean()), "fazla": float(fz.mean()) if m.any() else None,
            "fazla_taban": float((g[f"r{u}"] - g[f"e{u}"])[gm].mean()),
            "fazla_alt": bs["alt"], "fazla_ust": bs["ust"], "isabet": float((r[m] > 0).mean()) if m.any() else None,
            "sembol_sayisi": int(o[m]["sembol"].nunique())}


def gecer_mi(s, yon):
    """← Şart PLAN.md'dekinden farklıysa BURAYI şarta birebir uydur (önce yaz, sonra çalıştır)."""
    for dn in SARTLI_DON:
        z = s[dn][str(ANA_UFUK)]
        if z["n"] < N_MIN[dn] or z["ort"] is None:
            return False
        if not (yon * (z["ort"] - z["taban"]) > 0 and yon * z["fazla"] > 0):
            return False
        k = s[dn].get("kontrol")
        if k and k[str(ANA_UFUK)]["fazla"] is not None and not yon * (z["fazla"] - k[str(ANA_UFUK)]["fazla"]) > 0:
            return False
    return True


def olc(tum):
    ist = {"_evren": f"{tum.sembol.str.endswith('.IS').groupby(tum.sembol).first().sum()} BIST ve "
                     f"{(~tum.sembol.str.endswith('.IS')).groupby(tum.sembol).first().sum()} ABD hissesi",
           "_tarih": datetime.now().strftime("%d.%m.%Y"), "_ana_ufuk": ANA_UFUK}
    p = []
    for k, (yon, aciklama, kontrol) in OLAYLAR.items():
        s = {"yon": yon, "ad": aciklama, "kontrol_ad": KONTROLLER.get(kontrol)}
        for dn in DON:
            g = tum[tum.donem == dn]
            s[dn] = {str(u): _ozet(g[g[k]], g, u) for u in UFUKLAR}
            if kontrol:
                s[dn]["kontrol"] = {str(u): _ozet(g[g[kontrol]], g, u) for u in UFUKLAR}
        s["gecti"] = bool(gecer_mi(s, yon))
        dv = tum[(tum.donem == "dogrulama") & tum[k]]
        fz = (dv[f"r{ANA_UFUK}"] - dv[f"e{ANA_UFUK}"]).dropna()
        p.append(bootstrap_p(yon * fz.values, fz.index) if len(fz) >= 5 else 1.0)
        ist[k] = s
    for k, a, pv in zip(OLAYLAR, bh_duzeltme(p, q=0.10), p):   # çoklu test: bilgi olarak (şart değilse)
        ist[k]["bh"], ist[k]["p"] = bool(a), float(pv)
    return ist


def _y(x, nd=2):
    return "—" if x is None or not np.isfinite(x) else yuzde(x, nd, isaret=True)


def _o(x):
    return "—" if x is None or not np.isfinite(x) else yuzde(x, 0)


def rapor_yaz(ist):
    L = [f"# {RAPOR.stem.replace('_', ' ').title()}: {BASLIK}", "",
         f"Üretim: {ist['_tarih']} · `python -m olcum.{AD}_testi` · evren: {ist['_evren']}, 2018 – bugün.", "",
         "Kural: olay t günü kapanışında bilinir, t+1 açılışında alınır, vade sonunda kapanıştan satılır; maliyet sonrası "
         "(gidiş-dönüş %0,30). **Taban**: aynı dönemde herhangi bir günde aynı şekilde alıp tutmak. **Endekse göre**: aynı "
         "penceredeki XU100 / S&P 500 getirisi düşülmüş hâli. Geçme şartları ölçümden önce PLAN.md'ye yazıldı (ayrı commit). "
         "Aralıklar haftaya göre kümelenmiş bootstrap (%90).", ""]
    for k, s in ((k, ist[k]) for k in OLAYLAR):
        L += [f"## {s['ad']} ({ANA_UFUK} gün, beklenen yön: {'yukarı' if s['yon'] > 0 else 'aşağı (uyarı)'})", ""]
        sat = []
        for dn in DON:
            z = s[dn][str(ANA_UFUK)]
            kk = (s[dn].get("kontrol") or {}).get(str(ANA_UFUK))
            sat.append([DON_AD[dn], f"{z['n']} ({z['sembol_sayisi']})", _y(z["ort"]), _y(z["taban"]), _y(z["fazla"]),
                        f"{_y(z['fazla_alt'])} … {_y(z['fazla_ust'])}", _o(z["isabet"])]
                       + ([f"{kk['n']} · {_y(kk['fazla'])}"] if kk else []))
        L.append(md_tablo(sat, ["Dönem", "n (hisse)", "Olay sonrası", "Taban", "Endekse göre", "Endekse göre %90 aralık",
                                "Kârda biten"] + ([f"Kontrol ({s['kontrol_ad']}): n · endekse göre"] if s["kontrol_ad"] else [])))
        L += ["", "Vadeye göre (olay sonrası / endekse göre):", ""]
        L.append(md_tablo([[DON_AD[dn]] + [f"{_y(s[dn][str(u)]['ort'])} / {_y(s[dn][str(u)]['fazla'])}" for u in UFUKLAR]
                           for dn in DON], ["Dönem"] + [f"{u} gün" for u in UFUKLAR]))
        L += ["", f"Sonuç: **{'GEÇTİ' if s['gecti'] else 'GEÇMEDİ'}** · doğrulamada BH (q=%10): {'evet' if s['bh'] else 'hayır'}.", ""]
    L += ["## Sonuç", "",
          "Geçen okuma panelde/kurumsal raporda 'testte tuttu', geçmeyen 'ölçüldü, tutmadı' diye yazılır. Hiçbiri "
          "motor.karar()'ı değiştirmez. Ters yönde çıkan bulgu sonradan kurala çevrilmez (veriye uydurma olur).", "",
          "Not: evren bugün BIST30'da olan hisselerden oluşur (hayatta kalma yanlılığı). Yatırım tavsiyesi değildir."]
    RAPOR.write_text("\n".join(L) + "\n", encoding="utf-8")


def main():
    hizli = "--hizli" in sys.argv
    evren = (BIST[:3] + [s for s in EVREN if s not in BIST][:2]) if hizli else EVREN
    parca = []
    for i, s in enumerate(evren, 1):
        df = sembol_tablosu(s)
        if df is not None:
            parca.append(df)
        print(f"{i}/{len(evren)} {s}", flush=True)
    ist = olc(pd.concat(parca))
    if hizli:
        print("--hizli: rapor ve JSON YAZILMADI (5 hisse sonuç sayılmaz).")
        for k in OLAYLAR:
            print(k, {dn: ist[k][dn][str(ANA_UFUK)]["n"] for dn in DON})
        return
    IST.parent.mkdir(parents=True, exist_ok=True)
    IST.write_text(json.dumps(ist, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    rapor_yaz(ist)
    for k in OLAYLAR:
        print(k, "GEÇTİ" if ist[k]["gecti"] else "GEÇMEDİ",
              {dn: _y(ist[k][dn][str(ANA_UFUK)]["fazla"]) for dn in DON})
    print("Rapor:", RAPOR)


if __name__ == "__main__":
    main()
