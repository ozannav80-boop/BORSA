"""Panelde kalan ölçülmemiş okumalar (hacim bölümü, Keltner sıkışması, rejim etiketi) → RAPOR_15_OKUMALAR.md
ve sonuclar/okumalar_istatistik.json

Kullanım: python -m olcum.okumalar_testi            (bütün evren)
          python -m olcum.okumalar_testi --hizli    (5 hisse; yalnızca betiğin çalıştığını görmek için, sonuç sayılmaz)

Geçme şartları ölçümden ÖNCE yazıldı (PLAN.md Aşama 7 madde 15, 12.12.2026; ayrı commit 3e61fba). Olay duruma giriş günü:
  P1/P2 kapanış son 120 gün hacim profilinin değer alanının üstüne çıkar (+1) / altına iner (−1)
  B1/B2 son 20 günde yükselen gün hacmi / düşen gün hacmi ≥ 1,3 (+1) / ≤ 0,77 (−1)
  O1/O2 20 günde fiyat < −%1 ve OBV yükseldi (+1) / fiyat > +%1 ve OBV düştü (−1)
  K1/K2 Keltner sıkışması (BB, EMA20 ± 1,5 ATR içinde) dün vardı bugün yok; kapanış EMA20 üstünde (+1) / altında (−1)
  R1/R2 kurumsal_rapor.rejim "Trend (yukarı)" (+1) / "Trend (aşağı)" (−1) rejimine giriş
  Ana vade 10 gün. Geçer ancak üç dönemde de n ≥ 30/10/10; +1: getiri > taban ve endekse göre > 0; −1: < taban ve < 0.
  Doğrulamada BH (q = %10) yanına yazılır; BH'yi geçmeyen geçiş "zayıf".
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
AD = "okumalar"
BASLIK = "Panelde kalan okumalar: hacim bölümü, Keltner sıkışması, rejim"
RAPOR = KOK / "RAPOR_15_OKUMALAR.md"
IST = KOK / "sonuclar" / f"{AD}_istatistik.json"
UFUKLAR = (5, 10, 20)
ANA_UFUK = 10                                             # ← şartta yazan ana vade
DON = ("gelistirme", "dogrulama", "son_sinav")            # son 12 ay şart DEĞİLSE ŞARTLI_DON'dan çıkar
SARTLI_DON = DON
DON_AD = {"gelistirme": "Geliştirme (2018–2023)", "dogrulama": "Doğrulama (2024 – 10.12.2025)", "son_sinav": "Son 12 ay"}
N_MIN = {"gelistirme": 30, "dogrulama": 10, "son_sinav": 10}

OLAYLAR = {
    "p1_deger_ustu": (1, "P1 · Kapanış değer alanının üstüne çıktı (son 120 gün hacim profili)", None),
    "p2_deger_alti": (-1, "P2 · Kapanış değer alanının altına indi", None),
    "b1_birikim": (1, "B1 · Birikim izi: 20 günde yükselen gün hacmi düşen günün ≥ 1,3 katı", None),
    "b2_dagitim": (-1, "B2 · Dağıtım: 20 günde düşen gün hacmi yükselen günün ≥ 1,3 katı", None),
    "o1_obv_poz": (1, "O1 · Pozitif OBV uyumsuzluğu (fiyat düşerken OBV yükseldi)", None),
    "o2_obv_neg": (-1, "O2 · Negatif OBV uyumsuzluğu (fiyat yükselirken OBV düştü)", None),
    "k1_keltner_yukari": (1, "K1 · Keltner sıkışması bitti, kapanış EMA20 üstünde", None),
    "k2_keltner_asagi": (-1, "K2 · Keltner sıkışması bitti, kapanış EMA20 altında", None),
    "r1_trend_yukari": (1, "R1 · Rejim 'Trend (yukarı)'ya girdi", None),
    "r2_trend_asagi": (-1, "R2 · Rejim 'Trend (aşağı)'ya girdi", None),
}
KONTROLLER = {}
REJIMLER = ("Yüksek volatilite", "Sıkışmadan genişlemeye geçiş", "Sıkışma", "Trend (yukarı)", "Trend (aşağı)", "Yatay / geçiş")


def deger_alani_serisi(x, bakis=120, kutu=30, alan=0.70):
    """Her t için trader.hacim_profili(x.iloc[:t+1]) değer alanı (val, vah). trader.hacim son 60 günde hacim yoksa göstermez."""
    h, l, c, v = (x[k].to_numpy(float) for k in ("High", "Low", "Close", "Volume"))
    v = np.nan_to_num(v)
    tp = (h + l + c) / 3
    N = len(c)
    val, vah = np.full(N, np.nan), np.full(N, np.nan)
    for t in range(bakis - 1, N):
        a = t - bakis + 1
        w_ = v[a:t + 1]
        if w_.sum() <= 0 or v[max(0, t - 59):t + 1].sum() <= 0:
            continue
        lo, hi = l[a:t + 1].min(), h[a:t + 1].max()
        if not hi > lo:
            continue
        w, kenar = np.histogram(tp[a:t + 1], bins=kutu, range=(lo, hi), weights=w_)
        k = int(np.argmax(w))
        sol, sag, top = k, k, w[k]
        while top < alan * w.sum() and (sol > 0 or sag < kutu - 1):
            ss = w[sol - 1] if sol > 0 else -1
            sg = w[sag + 1] if sag < kutu - 1 else -1
            if sg >= ss:
                sag += 1
                top += w[sag]
            else:
                sol -= 1
                top += w[sol]
        val[t], vah[t] = kenar[sol], kenar[sag + 1]
    return val, vah


def rejim_serisi(x):
    """Her t için kurumsal_rapor.rejim(olcumler(x.iloc[:t+1])) etiketi (aynı kurallar, aynı sıra)."""
    c = x["Close"]
    atr_y = x["ATR"] / c
    medyan = atr_y.rolling(250, min_periods=1).median()
    bw = (x["BBu"] - x["BBl"]) / x["SMA20"]
    yz = bw.rolling(120).rank(pct=True)
    yz5 = yz.shift(5)
    e20 = c.ewm(span=20, adjust=False).mean()
    sq = (x["BBu"] < e20 + 1.5 * x["ATR"]) & (x["BBl"] > e20 - 1.5 * x["ATR"])
    adx = x["ADX"]
    out = pd.Series("Yatay / geçiş", index=x.index, dtype=object)
    trend = adx >= 25
    out[trend & (x["PDI"] > x["MDI"])] = "Trend (yukarı)"
    out[trend & ~(x["PDI"] > x["MDI"])] = "Trend (aşağı)"
    out[(yz <= 0.2) | sq] = "Sıkışma"
    out[(yz5 <= 0.2) & (yz >= yz5 + 0.1)] = "Sıkışmadan genişlemeye geçiş"
    out[medyan.notna() & (atr_y > 1.5 * medyan)] = "Yüksek volatilite"
    return out, sq, e20


def olay_serileri(x, ec):
    """Duruma giriş günleri. Yalnızca t'ye kadarki veri."""
    c, v = x["Close"], x["Volume"].fillna(0)
    out = pd.DataFrame(index=x.index)

    def giris(durum):
        durum = durum.fillna(False).astype(bool)
        return durum & ~durum.shift(1, fill_value=False)

    val, vah = (pd.Series(a, index=x.index) for a in deger_alani_serisi(x))
    out["p1_deger_ustu"] = (c > vah) & (c.shift(1) <= vah.shift(1))
    out["p2_deger_alti"] = (c < val) & (c.shift(1) >= val.shift(1))
    dc = c.diff()
    yv = v.where(dc > 0, 0).rolling(19).sum()
    dv = v.where(dc < 0, 0).rolling(19).sum()
    oran = yv / dv.clip(lower=1e-9)
    gecerli = (yv + dv) > 0
    out["b1_birikim"] = giris(gecerli & (oran >= 1.3))
    out["b2_dagitim"] = giris(gecerli & (oran <= 0.77))
    fd = c / c.shift(20) - 1
    od = x["OBV"] - x["OBV"].shift(20)
    out["o1_obv_poz"] = giris((fd < -0.01) & (od > 0))
    out["o2_obv_neg"] = giris((fd > 0.01) & (od < 0))
    rj, sq, e20 = rejim_serisi(x)
    bitti = sq.shift(1, fill_value=False) & ~sq
    out["k1_keltner_yukari"] = bitti & (c > e20)
    out["k2_keltner_asagi"] = bitti & (c < e20)
    out["r1_trend_yukari"] = giris(rj == "Trend (yukarı)")
    out["r2_trend_asagi"] = giris(rj == "Trend (aşağı)")
    out["_rejim"] = rj
    return out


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
        df[k] = ol[k].to_numpy() if k == "_rejim" else ol[k].fillna(False).to_numpy(bool)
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
        ist[k]["zayif"] = bool(ist[k]["gecti"] and not a)
    rt = {}
    for r in REJIMLER:
        rt[r] = {}
        for dn in DON:
            g = tum[(tum.donem == dn) & (tum["_rejim"] == r)]
            fz = (g["r10"] - g["e10"]).dropna()
            rt[r][dn] = {"n": int(len(fz)), "fazla": float(fz.mean()) if len(fz) else None}
    ist["_rejim_tarifi"] = rt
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
    rt = ist.get("_rejim_tarifi") or {}
    if rt:
        L += ["## Rejimlerin 10 günlük sonucu (tarif, şart değil)", "",
              "Rejimde olunan bütün günler (giriş günü değil); endekse göre 10 günlük fazla getiri ve gün sayısı.", ""]
        L.append(md_tablo([[r] + [f"{_y(rt[r][dn]['fazla'])} ({rt[r][dn]['n']})" for dn in DON] for r in REJIMLER if r in rt],
                          ["Rejim"] + [DON_AD[dn] for dn in DON]))
        L.append("")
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
