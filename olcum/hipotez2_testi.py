"""Kurumsal rapordaki kalan üç hipotezin ölçümü → RAPOR_13_HIPOTEZ2.md ve sonuclar/hipotez2_istatistik.json

Kullanım: python -m olcum.hipotez2_testi

Geçme şartları ölçümden ÖNCE yazıldı (PLAN.md Aşama 7 madde 13, 12.12.2026; ayrı commit). Evren, giriş/çıkış, maliyet
ve dönemler madde 11 ile aynı (olay t kapanışında bilinir, t+1 açılışta alınır, gidiş-dönüş %0,30); son 12 ay da şart.

H3 · eşit tepe/dip likiditesinde "kabul" (10 gün)
  Havuz: son 250 günün teyitli swing tepeleri (pivot i, i+5'te bilinir) içinde aralarındaki fark ≤ 0,25 ATR olan en az iki
  tepe; havuz seviyesi grubun en yükseği. Olay: gün içi yüksek havuzun üstüne ilk kez çıkar (önceki gün yüksek ≤ havuz) ve
  kapanış havuzun üstünde. Kontrol: aynı tanım tek (eşit olmayan) tepe için, aynı gün eşit havuz olayı yoksa. Dip tersi.
  Geçer (tepe): üç dönemde n ≥ 30/10/10, getiri > taban, endekse göre > 0 ve endekse göre > kontrol.
  Geçer (dip, uyarı): üç dönemde getiri < taban, endekse göre < 0 ve endekse göre < kontrol.
H4 · FVG dolması (10 gün)
  Boğa FVG: Low[i] > High[i−2], büyüklük ≥ 0,25 ATR[i]; dolma: i+1 … i+20 içinde ilk kez Low ≤ High[i−2]; olay dolma günü.
  Ayı FVG tersi. 5/10/20 günde dolma oranı raporlanır.
  Geçer (boğa): üç dönemde n ≥ 30/10/10, getiri > taban ve endekse göre > 0. Ayı dolması: < taban ve endekse göre < 0.
H5 · kırılımdan sonra geri test girişi kovalamaktan iyi mi (R)
  Olay: trader.olay_serileri bant_yukari. Stop = kırılan üst sınır − 1 ATR, hedef = üst sınır + bant yüksekliği, en fazla
  20 gün. Kovalama: t+1 açılış. Geri test: t+1 … t+10, limit = üst + 0,25 ATR; açılış limitin altındaysa açılıştan, gün içi
  düşük limite inerse limitten; açılış stopun altındaysa ya da önce kapanış stopun altına inerse ya da dolmazsa işlem yok.
  Dolduğu gün düşük stopun altındaysa stop sayılır (temkinli). R = maliyet sonrası getiri / ((giriş − stop) / giriş).
  Geçer: üç dönemde (kovalama işlemi ≥ 100/30/10) geri testin işlem başı R'si VE sinyal başı R'si (dolmayan = 0)
  kovalamadan yüksek.
Wyckoff ve Elliott ölçülmez (mekanik tanım serbest parametresiz yazılamıyor). motor.karar()'ı değiştirmez.
"""
import json
import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

import trader as T
from gostergeler import gostergeler
from olcum.altyapi import (endeks_donemi_getirisi, ileri_getiri, md_tablo, simule, supheli_gunler, tarih_bootstrap,
                           yuzde)
from olcum.evren import BIST, EVREN, GIDIS_DONUS, donem, endeks_of
from olcum.veri_indir import yukle
from seviyeler import _pivotlar

warnings.filterwarnings("ignore")
KOK = Path(__file__).resolve().parent
RAPOR = KOK / "RAPOR_13_HIPOTEZ2.md"
IST = KOK / "sonuclar" / "hipotez2_istatistik.json"
DON = ("gelistirme", "dogrulama", "son_sinav")
DON_AD = {"gelistirme": "Geliştirme (2018–2023)", "dogrulama": "Doğrulama (2024 – 10.12.2025)", "son_sinav": "Son 12 ay"}
N_MIN = {"gelistirme": 30, "dogrulama": 10, "son_sinav": 10}
N_MIN_H5 = {"gelistirme": 100, "dogrulama": 30, "son_sinav": 10}
PN = 5
TOL = 0.25
BAKIS = 250


def likidite_olaylari(h, l, c, a):
    """H3: her gün eşit/tek tepe ve dip kabulü (bool dizileri). Yalnızca t'ye kadarki veri (pivot i, i+PN'de bilinir)."""
    N = len(c)
    ph, pl = _pivotlar(h, l, PN)
    out = {k: np.zeros(N, bool) for k in ("tepe_esit", "tepe_tek", "dip_esit", "dip_tek")}
    for piv, fiy, yon in ((ph, h, 1), (pl, l, -1)):
        bil = piv + PN                       # teyit günü
        for t in range(1, N):
            at = a[t - 1]
            if not np.isfinite(at):
                continue
            m = (bil <= t - 1) & (piv >= t - BAKIS)
            if not m.any():
                continue
            p = fiy[piv[m]]
            esit_ol, tek_ol = False, False
            for k in range(len(p)):
                es = np.abs(p - p[k]) <= TOL * at
                esit = es.sum() >= 2
                sev = p[es].max() if yon > 0 else p[es].min()
                if yon > 0:
                    ok = h[t] > sev and h[t - 1] <= sev and c[t] > sev
                else:
                    ok = l[t] < sev and l[t - 1] >= sev and c[t] < sev
                if ok:
                    if esit:
                        esit_ol = True
                    else:
                        tek_ol = True
            ad = "tepe" if yon > 0 else "dip"
            out[f"{ad}_esit"][t] = esit_ol
            out[f"{ad}_tek"][t] = tek_ol and not esit_ol
    return out


def fvg_olaylari(h, l, a):
    """H4: boğa/ayı FVG dolma günleri ve her FVG için dolma gecikmesi."""
    N = len(h)
    bog, ayi = np.zeros(N, bool), np.zeros(N, bool)
    gec = {"boga": [], "ayi": []}
    for i in range(2, N):
        if not np.isfinite(a[i]):
            continue
        if l[i] > h[i - 2] and l[i] - h[i - 2] >= 0.25 * a[i]:
            sinir, hedef, yon = h[i - 2], bog, "boga"
            dol = [j for j in range(i + 1, min(i + 21, N)) if l[j] <= sinir]
        elif h[i] < l[i - 2] and l[i - 2] - h[i] >= 0.25 * a[i]:
            sinir, hedef, yon = l[i - 2], ayi, "ayi"
            dol = [j for j in range(i + 1, min(i + 21, N)) if h[j] >= sinir]
        else:
            continue
        if i + 20 < N:
            gec[yon].append((i, dol[0] - i if dol else 99))
        if dol:
            hedef[dol[0]] = True
    return bog, ayi, gec


def geritest_karsilastir(x, ol, sup):
    """H5: her yukarı bant kırılımı için kovalama ve geri test R'si."""
    b = T.bant_serisi(x)
    ust, alt = b["BANT_UST"].shift(1).to_numpy(float), b["BANT_ALT"].shift(1).to_numpy(float)
    o, h, l, c, a = (x[k].to_numpy(float) for k in ("Open", "High", "Low", "Close", "ATR"))
    N = len(c)
    satir = []
    for t in np.flatnonzero(ol["bant_yukari"].to_numpy(bool)):
        if t + 31 >= N or not (np.isfinite(ust[t]) and np.isfinite(alt[t]) and np.isfinite(a[t])):
            continue
        if sup[t:t + 31].any():
            continue
        stop, hedef = ust[t] - a[t], ust[t] + (ust[t] - alt[t])
        kv = simule(x, [t], [1], [stop], [hedef], 20)
        R_k = float(kv["R"].iloc[0]) if len(kv) and o[t + 1] > stop else np.nan
        # geri test
        lim = ust[t] + 0.25 * a[t]
        R_g, dolu = np.nan, False
        for j in range(t + 1, t + 11):
            if o[j] <= stop:
                break
            g = o[j] if o[j] <= lim else (lim if l[j] <= lim else None)
            if g is not None:
                dolu = True
                cik = None
                if l[j] <= stop:
                    cik = stop
                if cik is None:
                    for k in range(j + 1, j + 20):
                        if o[k] <= stop:
                            cik = o[k]
                        elif o[k] >= hedef:
                            cik = o[k]
                        elif l[k] <= stop:
                            cik = stop
                        elif h[k] >= hedef:
                            cik = hedef
                        if cik is not None:
                            break
                    if cik is None:
                        cik = c[j + 19]
                r = cik / g - 1 - GIDIS_DONUS
                R_g = r / ((g - stop) / g)
                break
            if c[j] < stop:
                break
        satir.append((t, R_k, R_g, dolu))
    return pd.DataFrame(satir, columns=["t", "R_kov", "R_geri", "dolu"])


def sembol_tablosu(s):
    ham = yukle(s)
    if ham is None or len(ham) < 400:
        return None, None, None
    x = gostergeler(ham)
    x = x[x["Close"].notna()]
    ec = yukle(endeks_of(s))["Close"]
    sup = supheli_gunler(x, s)
    idx, N = x.index, len(x)
    h, l, c, a = (x[k].to_numpy(float) for k in ("High", "Low", "Close", "ATR"))
    df = pd.DataFrame(index=idx)
    df["sembol"] = s
    df["donem"] = [donem(t) for t in idx]
    r = ileri_getiri(x, 10, sup)
    e = np.full(N, np.nan)
    ok = np.arange(N) + 10 < N
    e[ok] = endeks_donemi_getirisi(ec, idx[ok], idx[np.arange(N)[ok] + 10])
    df["r10"], df["e10"] = r, e
    for k, v in likidite_olaylari(h, l, c, a).items():
        df[k] = v
    bog, ayi, gec = fvg_olaylari(h, l, a)
    df["fvg_boga"], df["fvg_ayi"] = bog, ayi
    gec_df = pd.DataFrame([(s, idx[i], y, g) for y, lst in gec.items() for i, g in lst],
                          columns=["sembol", "tarih", "yon", "gecikme"])
    ol = T.olay_serileri(x)
    gt = geritest_karsilastir(x, ol.reindex(idx, fill_value=False), sup)
    gt["tarih"] = idx[gt["t"].to_numpy()] if len(gt) else []
    gt["sembol"] = s
    return df[df.donem.isin(DON)], gec_df, gt


def _ozet(o, g):
    m = o["r10"].notna() & o["e10"].notna()
    fz = (o["r10"] - o["e10"])[m]
    bs = tarih_bootstrap(fz.values, fz.index) if len(fz) >= 5 else {"alt": np.nan, "ust": np.nan}
    gm = g["r10"].notna() & g["e10"].notna()
    return {"n": int(m.sum()), "ort": float(o["r10"][m].mean()) if m.any() else None,
            "taban": float(g["r10"][gm].mean()), "fazla": float(fz.mean()) if m.any() else None,
            "fazla_alt": bs["alt"], "fazla_ust": bs["ust"], "isabet": float((o["r10"][m] > 0).mean()) if m.any() else None,
            "sembol_sayisi": int(o[m]["sembol"].nunique())}


def _gecer(z, yon, n_min, kontrol=None):
    if z["n"] < n_min or z["ort"] is None:
        return False
    ok = yon * (z["ort"] - z["taban"]) > 0 and yon * z["fazla"] > 0
    if kontrol is not None:
        ok = ok and kontrol["fazla"] is not None and yon * (z["fazla"] - kontrol["fazla"]) > 0
    return bool(ok)


def olc(tum, gec, gt):
    ist = {"_evren": f"{len(BIST)} BIST ve {len(EVREN) - len(BIST)} ABD hissesi", "_tarih": datetime.now().strftime("%d.%m.%Y")}
    gec = gec.assign(donem=[donem(t) for t in gec.tarih])
    gt = gt.assign(donem=[donem(t) for t in gt.tarih])
    h3, h4, h5 = {}, {}, {}
    for dn in DON:
        g = tum[tum.donem == dn]
        h3[dn] = {k: _ozet(g[g[k]], g) for k in ("tepe_esit", "tepe_tek", "dip_esit", "dip_tek")}
        h4[dn] = {k: _ozet(g[g[k]], g) for k in ("fvg_boga", "fvg_ayi")}
        for y in ("boga", "ayi"):
            gg = gec[(gec.donem == dn) & (gec.yon == y)]
            h4[dn][f"dolma_{y}"] = {str(u): float((gg.gecikme <= u).mean()) if len(gg) else None for u in (5, 10, 20)}
            h4[dn][f"sayi_{y}"] = int(len(gg))
        z = gt[gt.donem == dn]
        kov = z["R_kov"].dropna()
        geri = z["R_geri"].dropna()
        h5[dn] = {"sinyal": int(len(z)), "kov_n": int(len(kov)), "geri_n": int(len(geri)),
                  "dolma": float(z["dolu"].mean()) if len(z) else None,
                  "kov_R": float(kov.mean()) if len(kov) else None, "geri_R": float(geri.mean()) if len(geri) else None,
                  "kov_R_sinyal": float(z["R_kov"].fillna(0).mean()) if len(z) else None,
                  "geri_R_sinyal": float(z["R_geri"].fillna(0).mean()) if len(z) else None,
                  "kov_isabet": float((kov > 0).mean()) if len(kov) else None,
                  "geri_isabet": float((geri > 0).mean()) if len(geri) else None}
        # aynı olaylarda (ikisi de işlem) fark için güven aralığı
        ikisi = z.dropna(subset=["R_kov", "R_geri"])
        fk = (ikisi["R_geri"] - ikisi["R_kov"]).to_numpy()
        bs = tarih_bootstrap(fk, pd.DatetimeIndex(ikisi["tarih"])) if len(fk) >= 5 else {"alt": np.nan, "ust": np.nan}
        h5[dn]["ayni_fark"], h5[dn]["ayni_alt"], h5[dn]["ayni_ust"] = (float(fk.mean()) if len(fk) else None,
                                                                         bs["alt"], bs["ust"])
    h3["gecti_tepe"] = all(_gecer(h3[dn]["tepe_esit"], 1, N_MIN[dn], h3[dn]["tepe_tek"]) for dn in DON)
    h3["gecti_dip"] = all(_gecer(h3[dn]["dip_esit"], -1, N_MIN[dn], h3[dn]["dip_tek"]) for dn in DON)
    h3["gecti"] = bool(h3["gecti_tepe"] or h3["gecti_dip"])
    h4["gecti_boga"] = all(_gecer(h4[dn]["fvg_boga"], 1, N_MIN[dn]) for dn in DON)
    h4["gecti_ayi"] = all(_gecer(h4[dn]["fvg_ayi"], -1, N_MIN[dn]) for dn in DON)
    h4["gecti"] = bool(h4["gecti_boga"] or h4["gecti_ayi"])
    h5["gecti"] = bool(all(h5[dn]["kov_n"] >= N_MIN_H5[dn] and None not in (h5[dn]["geri_R"], h5[dn]["kov_R"])
                           and h5[dn]["geri_R"] > h5[dn]["kov_R"] and h5[dn]["geri_R_sinyal"] > h5[dn]["kov_R_sinyal"]
                           for dn in DON))
    ist["h3"], ist["h4"], ist["h5"] = h3, h4, h5
    return ist


def _y(x, nd=2):
    return "—" if x is None or not np.isfinite(x) else yuzde(x, nd, isaret=True)


def _o(x):
    return "—" if x is None or not np.isfinite(x) else yuzde(x, 0)


def _r(x):
    return "—" if x is None or not np.isfinite(x) else f"{x:+.2f}".replace(".", ",")


def _satir(ad, z, kontrol=None):
    return [ad, f"{z['n']} ({z['sembol_sayisi']})", _y(z["ort"]), _y(z["taban"]), _y(z["fazla"]),
            f"{_y(z['fazla_alt'])} … {_y(z['fazla_ust'])}", _o(z["isabet"])] + ([_y(kontrol["fazla"])] if kontrol else [])


def rapor_yaz(ist):
    h3, h4, h5 = ist["h3"], ist["h4"], ist["h5"]
    G = lambda b: "GEÇTİ" if b else "GEÇMEDİ"  # noqa: E731
    L = ["# Rapor 13: Kurumsal rapordaki kalan üç hipotez", "",
         f"Üretim: {ist['_tarih']} · `python -m olcum.hipotez2_testi` · evren: {ist['_evren']}, 2018 – bugün.", "",
         "Kural: olay t kapanışında bilinir, t+1 açılışta alınır, 10 gün sonra kapanıştan satılır; maliyet sonrası (gidiş-dönüş "
         "%0,30). **Taban**: aynı dönemde herhangi bir günde aynı şekilde alıp tutmak. **Endekse göre**: aynı penceredeki "
         "XU100 / S&P 500 getirisi düşülmüş hâli. Geçme şartları ölçümden önce PLAN.md Aşama 7 madde 13'e yazıldı (ayrı commit); "
         "son 12 ay da şarttır. Aralıklar haftaya göre kümelenmiş bootstrap (%90).", ""]
    H = ["Dönem / olay", "n (hisse)", "Olay sonrası", "Taban", "Endekse göre", "Endekse göre %90 aralık", "Kârda biten"]
    L += ["## H3 · Eşit tepe/dip likiditesinde 'kabul' (10 gün)", "",
          "Olay: son 250 günde aralarındaki fark ≤ 0,25 ATR olan en az iki teyitli tepenin (dibin) ilk kez aşılıp kapanışın öteye "
          "yapılması. Kontrol: tek (eşit olmayan) tepe/dip için aynı olay.", ""]
    sat = []
    for dn in DON:
        sat.append(_satir(f"{DON_AD[dn]} · eşit tepe kabulü", h3[dn]["tepe_esit"], h3[dn]["tepe_tek"]))
        sat.append(_satir(f"{DON_AD[dn]} · eşit dip kabulü (uyarı)", h3[dn]["dip_esit"], h3[dn]["dip_tek"]))
    L.append(md_tablo(sat, H + ["Kontrol (tek tepe/dip) endekse göre"]))
    L += ["", f"Tepe kabulü **{G(h3['gecti_tepe'])}** · dip kabulü (uyarı) **{G(h3['gecti_dip'])}**.", ""]
    L += ["## H4 · FVG (fiyat boşluğu) dolması (10 gün)", "",
          "Boğa FVG: bugünün düşüğü iki gün önceki yüksekten en az 0,25 ATR yukarıda. Dolma: sonraki 20 günde fiyatın iki gün "
          "önceki yükseğe inmesi; olay dolma günü. Ayı FVG tersi.", ""]
    L.append(md_tablo([[DON_AD[dn], h4[dn]["sayi_boga"]] + [_o(h4[dn]["dolma_boga"][u]) for u in ("5", "10", "20")]
                       + [h4[dn]["sayi_ayi"]] + [_o(h4[dn]["dolma_ayi"][u]) for u in ("5", "10", "20")] for dn in DON],
                      ["Dönem", "Boğa FVG", "5 günde dolan", "10 günde", "20 günde", "Ayı FVG", "5 günde dolan", "10 günde", "20 günde"]))
    L.append("")
    sat = []
    for dn in DON:
        sat.append(_satir(f"{DON_AD[dn]} · boğa FVG doldu", h4[dn]["fvg_boga"]))
        sat.append(_satir(f"{DON_AD[dn]} · ayı FVG doldu (uyarı)", h4[dn]["fvg_ayi"]))
    L.append(md_tablo(sat, H))
    L += ["", f"Boğa FVG dolması **{G(h4['gecti_boga'])}** · ayı FVG dolması **{G(h4['gecti_ayi'])}**.", ""]
    L += ["## H5 · Kırılımdan sonra geri test girişi ve kovalama (R)", "",
          "Yukarı bant kırılımında stop = kırılan üst sınır − 1 ATR, hedef = ölçülen hedef, en fazla 20 gün. Kovalama: ertesi "
          "gün açılış. Geri test: 10 gün içinde üst sınır + 0,25 ATR'ye limit emir. R = maliyet sonrası kâr / başlangıç riski.", ""]
    L.append(md_tablo([[DON_AD[dn], z["sinyal"], f"{z['kov_n']} · {_r(z['kov_R'])} · {_o(z['kov_isabet'])}",
                        f"{z['geri_n']} ({_o(z['dolma'])}) · {_r(z['geri_R'])} · {_o(z['geri_isabet'])}",
                        f"{_r(z['kov_R_sinyal'])} / {_r(z['geri_R_sinyal'])}",
                        f"{_r(z['ayni_fark'])} ({_r(z['ayni_alt'])} … {_r(z['ayni_ust'])})"]
                       for dn, z in ((d, h5[d]) for d in DON)],
                      ["Dönem", "Kırılım", "Kovalama: işlem · R · kârda", "Geri test: işlem (dolma) · R · kârda",
                       "Sinyal başı R (kovalama / geri test)", "Aynı olaylarda geri test − kovalama (%90 aralık)"]))
    L += ["", f"H5 **{G(h5['gecti'])}**.", "",
          "## Ölçülmeyenler", "",
          "Wyckoff fazı ve Elliott sayımı: mekanik tanımları serbest parametre çok olduğu için veriye uydurmadan yazılamıyor; "
          "kurumsal raporda 'ölçülemez' olarak kalır.", "",
          "## Sonuç", "",
          "Geçen hipotez kurumsal raporda 'testte tuttu' etiketiyle, geçmeyen 'ölçüldü, tutmadı' diye yazılır. Hiçbiri "
          "motor.karar()'ı değiştirmez.", "",
          "Not: evren bugün BIST30'da olan hisselerden oluşur (hayatta kalma yanlılığı). Yatırım tavsiyesi değildir."]
    RAPOR.write_text("\n".join(L) + "\n", encoding="utf-8")


def main():
    p1, p2, p3 = [], [], []
    for i, s in enumerate(EVREN, 1):
        df, gec, gt = sembol_tablosu(s)
        if df is not None:
            p1.append(df), p2.append(gec), p3.append(gt)
        print(f"{i}/{len(EVREN)} {s}", flush=True)
    ist = olc(pd.concat(p1), pd.concat(p2), pd.concat(p3))
    IST.parent.mkdir(parents=True, exist_ok=True)
    IST.write_text(json.dumps(ist, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    rapor_yaz(ist)
    print("H3:", ist["h3"]["gecti_tepe"], ist["h3"]["gecti_dip"], "· H4:", ist["h4"]["gecti_boga"], ist["h4"]["gecti_ayi"],
          "· H5:", ist["h5"]["gecti"])
    print("Rapor:", RAPOR)


if __name__ == "__main__":
    main()
