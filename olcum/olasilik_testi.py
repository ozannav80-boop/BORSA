"""Aşama 3: olasılık + aralık motoru ölçümü (PLAN.md 33) → olcum/RAPOR_31_OLASILIK.md, olcum/sonuclar/olasilik.json,
olasilik/model.json (canlı model).

Kullanım: python -m olcum.olasilik_testi     (geliştirme + doğrulama; son sınav yalnız olcum/son_sinav.py ile)
"""
import json
import sys
import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from olasilik import model as MD
from olasilik.etiket import UFUK, etiketle
from olasilik.ozellik import OZELLIKLER, OZELLIK_AD, hisse_ozellikleri, sira_ekle
from olcum import deneme_kaydi as DK
from olcum import istatistik as I
from olcum.altyapi import md_tablo, sayi, yuzde
from olcum.dogrulama import DONEM_AD, donem_dizisi, son_sinav_acik_mi, walk_forward
from olcum.h_kurallar import KURALLAR
from olcum.veri_indir import ONBELLEK

warnings.filterwarnings("ignore")
KOK = Path(__file__).resolve().parent
RAPOR = KOK / "RAPOR_31_OLASILIK.md"
SONUC = KOK / "sonuclar" / "olasilik.json"
TAHMIN = KOK / "sonuclar" / "olasilik_tahminler.parquet"
TABLO = ONBELLEK / "olasilik_tablo.parquet"
HEDEFLER = ("HAM5", "FAZLA5", "FAZLA10")
HEDEF_AD = {"HAM5": "5 günlük fiyat aralığı (ham)", "FAZLA5": "5 gün XU100'e göre", "FAZLA10": "10 gün XU100'e göre"}
TEST_YIL = {"gelistirme": [2020, 2021, 2022], "dogrulama": [2023, 2024], "son_sinav": [2025, 2026]}


def tablo_kur(D):
    """Uzun tablo: evrendeki her hisse-gün için özellikler + etiketler."""
    parca = []
    for s, x in D["p"].items():
        f = hisse_ozellikleri(x, D["xu"], D["m5"][s])
        e = etiketle(x)
        b = f[[f"B_{k}" for k in KURALLAR]].astype(bool)
        aday = (b[[f"B_{k}" for k in KURALLAR if KURALLAR[k][3]]].any(axis=1) & D["m5"][s]) | (b["B_H3"] & D["ev"][s])
        t = f.join(e)
        t["EVRENDE"] = D["ev"][s].to_numpy(bool)
        t["ADAY"] = aday.to_numpy(bool)
        t["sembol"], t["tarih"] = s, x.index
        bit = pd.Series(x.index).shift(-UFUK).to_numpy()
        t["bitis"] = pd.to_datetime(bit)
        parca.append(t.reset_index(drop=True))
    u = pd.concat(parca, ignore_index=True)
    u = sira_ekle(u)
    u = u[u["EVRENDE"] & (u["tarih"] >= pd.Timestamp("2018-01-01"))].reset_index(drop=True)
    u["donem"] = donem_dizisi(u["tarih"])
    return u


def _kantil_isi(yil, hedef, Xe, ye, Xt):
    km = MD.KantilModeli(OZELLIKLER).egit(Xe, ye)
    return yil, hedef, km.tahmin(Xt), km.sabit, km


def walk(u, yillar):
    from joblib import Parallel, delayed
    g = u[u["GECERLI"]].reset_index(drop=True)
    X = g[OZELLIKLER].to_numpy(float)
    y = g["Y"].to_numpy(float)
    tah = []
    isler = []
    for yil, eg, kal, te in walk_forward(g["tarih"], g["bitis"].fillna(pd.Timestamp("2100-01-01")), yillar):
        if te.sum() == 0:
            continue
        m = MD.OlasilikModeli(OZELLIKLER).egit(X[eg], y[eg], X[kal], y[kal])
        d = g[te][["sembol", "tarih", "Y", "SINIF", "NET_R", "BAR_FAZLA", "ILK5", "ADAY", "donem"] + list(HEDEFLER)].copy()
        d["p"], d["p_ham"], d["esik"], d["taban"], d["yil"] = m.olasilik(X[te]), m.ham(X[te]), m.esik, m.taban, yil
        tah.append(d)
        for h in HEDEFLER:
            isler.append((yil, h, X[eg], g[h].to_numpy(float)[eg], X[te]))
        print(f"  {yil}: eğitim {eg.sum()}, kalibrasyon {kal.sum()}, test {te.sum()}", flush=True)
    T = pd.concat(tah)
    sonuc = Parallel(n_jobs=min(9, len(isler)))(delayed(_kantil_isi)(*a) for a in isler)
    for yil, h, q, sabit, _ in sonuc:
        m = T["yil"] == yil
        for i, k in enumerate(("q10", "q50", "q90")):
            T.loc[m, f"{h}_{k}"] = q[:, i]
            T.loc[m, f"{h}_s{k[1:]}"] = sabit[float(k[1:]) / 100]
    return T


def degerlendir(T, dn):
    d = T[T.donem == dn]
    if not len(d):
        return {"n": 0}
    y, p = d["Y"].to_numpy(float), d["p"].to_numpy(float)
    b_model = I.brier(p, y)
    b_taban = I.brier(d["taban"].to_numpy(float), y)
    yuksek = d[d["p"] >= d["esik"]]
    ilk5 = d[d["ILK5"] == 1]
    aday = d[d["ADAY"]]
    yap = aday[aday["p"] >= aday["esik"]]
    o = {"n": int(len(d)), "oran": float(y.mean()), "brier": b_model, "brier_taban": b_taban,
         "bss": 1 - b_model / b_taban if b_taban > 0 else np.nan,
         "guvenilirlik": I.guvenilirlik_tablosu(p, y, 10),
         "siniflar": {k: float((d["SINIF"] == v).mean()) for k, v in (("ust", 1), ("alt", -1), ("sure", 0))},
         "yuksek": {"n": int(len(yuksek)), "oran": float(yuksek["Y"].mean()) if len(yuksek) else np.nan,
                    "net_R": float(yuksek["NET_R"].mean()) if len(yuksek) else np.nan,
                    "fazla": float(yuksek["BAR_FAZLA"].mean()) if len(yuksek) else np.nan,
                    "p_fazla": I.bootstrap_p(yuksek["BAR_FAZLA"].to_numpy(float), yuksek["tarih"]) if len(yuksek) >= 5 else 1.0},
         "hepsi": {"net_R": float(d["NET_R"].mean()), "fazla": float(d["BAR_FAZLA"].mean())},
         "ilk5": {"n": int(len(ilk5)), "net_R": float(ilk5["NET_R"].mean()) if len(ilk5) else np.nan,
                  "fazla": float(ilk5["BAR_FAZLA"].mean()) if len(ilk5) else np.nan},
         "meta": {"aday_n": int(len(aday)), "aday_net_R": float(aday["NET_R"].mean()) if len(aday) else np.nan,
                  "aday_fazla": float(aday["BAR_FAZLA"].mean()) if len(aday) else np.nan,
                  "yap_n": int(len(yap)), "yap_net_R": float(yap["NET_R"].mean()) if len(yap) else np.nan,
                  "yap_fazla": float(yap["BAR_FAZLA"].mean()) if len(yap) else np.nan},
         "kantil": {}}
    for h in HEDEFLER:
        m = d[[h, f"{h}_q10", f"{h}_q90"]].notna().all(axis=1)
        dd = d[m]
        if not len(dd):
            continue
        yy = dd[h].to_numpy(float)
        tm = dd[[f"{h}_q10", f"{h}_q50", f"{h}_q90"]].to_numpy(float)
        ts = dd[[f"{h}_s10", f"{h}_s50", f"{h}_s90"]].to_numpy(float)
        o["kantil"][h] = {"n": int(len(dd)), "kapsama": float(((yy >= tm[:, 0]) & (yy <= tm[:, 2])).mean()),
                          "kapsama_sabit": float(((yy >= ts[:, 0]) & (yy <= ts[:, 2])).mean()),
                          "pinball": MD.pinball(yy, tm), "pinball_sabit": MD.pinball(yy, ts),
                          "genislik": float(np.median(tm[:, 2] - tm[:, 0]))}
    return o


def karar_olasilik(o):
    v = o["dogrulama"]
    ok = (v["bss"] > 0 and v["yuksek"]["n"] >= 100 and v["yuksek"]["net_R"] > 0
          and v["yuksek"]["fazla"] > v["ilk5"]["fazla"])
    if not ok:
        return "GEÇMEDİ"
    s = o.get("son_sinav")
    if not s:
        return "DOĞRULAMADA GEÇTİ – SON SINAV BEKLİYOR"
    ok2 = s["bss"] > 0 and s["yuksek"]["net_R"] > 0 and s["yuksek"]["fazla"] > s["ilk5"]["fazla"]
    return "GEÇTİ" if ok2 else "GEÇMEDİ (son sınavda tutmadı)"


def karar_kantil(o, h):
    def ok(r):
        return r and 0.75 <= r["kapsama"] <= 0.85 and r["pinball"] < r["pinball_sabit"]
    v = o["dogrulama"]["kantil"].get(h)
    if not ok(v):
        return "GEÇMEDİ"
    s = o.get("son_sinav")
    if not s:
        return "DOĞRULAMADA GEÇTİ – SON SINAV BEKLİYOR"
    return "GEÇTİ" if ok(s["kantil"].get(h)) else "GEÇMEDİ (son sınavda tutmadı)"


def benzer_tablosu(T):
    """Canlı ekran için: test dönemi (örneklem dışı) tahminlerinin 10 olasılık kutusunda gerçekleşen oran ve net R."""
    p, y, r = T["p"].to_numpy(float), T["Y"].to_numpy(float), T["NET_R"].to_numpy(float)
    sinir = np.unique(np.quantile(p, np.linspace(0, 1, 11)))
    k = np.clip(np.searchsorted(sinir[1:-1], p, side="right"), 0, len(sinir) - 2)
    return {"sinir": sinir.tolist(), "oran": [float(y[k == i].mean()) for i in range(len(sinir) - 1)],
            "net_R": [float(np.nanmean(r[k == i])) for i in range(len(sinir) - 1)],
            "n": [int((k == i).sum()) for i in range(len(sinir) - 1)], "taban": float(y.mean())}


def canli_model(u, son_yil):
    """Canlı model: eğitim = etiketi son_yil başından 10 iş günü önce biten, kalibrasyon = son_yil."""
    g = u[u["GECERLI"]].reset_index(drop=True)
    X, y = g[OZELLIKLER].to_numpy(float), g["Y"].to_numpy(float)
    _, eg, kal, _ = next(walk_forward(g["tarih"], g["bitis"].fillna(pd.Timestamp("2100-01-01")), [son_yil + 1]))
    m = MD.OlasilikModeli(OZELLIKLER).egit(X[eg], y[eg], X[kal], y[kal])
    from joblib import Parallel, delayed
    km = Parallel(n_jobs=3)(delayed(_kantil_isi)(0, h, X[eg], g[h].to_numpy(float)[eg], X[:1]) for h in HEDEFLER)
    egitim_son = str(g["tarih"][eg].max().date()) if eg.any() else None
    kal_son = str(g["tarih"][kal].max().date()) if kal.any() else None
    return m, {h: k[4] for h, k in zip(HEDEFLER, km)}, egitim_son, kal_son


def calistir(son=False, u=None):
    from olcum.h_testi import hazirla
    if u is None:
        if TABLO.exists() and "--yeni" not in sys.argv:
            u = pd.read_parquet(TABLO)
        else:
            D = hazirla()
            u = tablo_kur(D)
            u.to_parquet(TABLO)
    print(f"Tablo: {len(u)} hisse-gün, geçerli etiket {int(u['GECERLI'].sum())}", flush=True)
    dns = ["gelistirme", "dogrulama"] + (["son_sinav"] if son else [])
    yillar = sum((TEST_YIL[d] for d in dns), [])
    T = walk(u, yillar)
    o = {dn: degerlendir(T, dn) for dn in dns}
    kar = {"lojistik": karar_olasilik(o), **{h: karar_kantil(o, h) for h in HEDEFLER}}
    for ad, k in kar.items():
        v = o["dogrulama"]
        DK.kaydet(f"asama3:{ad}", asama="3", aile="olasilik", ad=ad,
                  aciklama="lojistik (C=0,1) + izotonik" if ad == "lojistik" else f"kantil: {HEDEF_AD[ad]}",
                  donem="dogrulama", n=v["n"], ort_fazla=v["yuksek"]["fazla"] if ad == "lojistik" else None, sonuc=k)
    # canlı model: son sınav açılmadan önce 2024 kalibrasyonlu (2025–2026 verisi kullanılmaz); açıldıktan sonra 2026'ya kadar
    son_yil = 2026 if son else 2024
    m, km, eg_son, kal_son = canli_model(u, son_yil)
    katsayi = sorted(zip(OZELLIKLER, m.w.tolist()), key=lambda a: -abs(a[1]))
    icerik = {"tarih": datetime.now().strftime("%Y-%m-%d %H:%M"), "surum": "lojistik-v1", "egitim_son": eg_son,
              "kalibrasyon_son": kal_son, "karar": kar, "son_sinav_acik": son, "olasilik": m.sozluk(),
              "kantil": {h: k.sozluk() for h, k in km.items()}, "benzer": benzer_tablosu(T), "ufuk": UFUK}
    MD.kaydet(icerik)
    out = {"tarih": icerik["tarih"], "son_sinav_acik": son, "donem": o, "karar": kar, "deneme_sayisi": DK.deneme_sayisi(),
           "katsayi": katsayi[:12], "ornek": int(u["GECERLI"].sum()), "egitim_son": eg_son, "kalibrasyon_son": kal_son}
    SONUC.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    T.to_parquet(TAHMIN)
    rapor_yaz(out)
    return out, T


def _f(x, f=yuzde, **kw):
    return f(x, **kw) if x is not None and isinstance(x, (int, float)) and np.isfinite(x) else "—"


def rapor_yaz(o):
    dns = list(o["donem"])
    L = ["# RAPOR 31 — Aşama 3: olasılık + aralık motoru", "",
         f"Tarih: {o['tarih']}. Ön kayıt: PLAN.md madde 33 (commit `85e8977`, ölçümden önce). Örnek: {o['ornek']} hisse-gün "
         "(tarihsel likit-30, geçerli etiket). Model: L2 lojistik (C = 0,1 sabit) + izotonik kalibrasyon; kantil regresyon. "
         "Yıllık walk-forward (purge + embargo 10 iş günü). Son sınav: " + ("**açıldı**." if o["son_sinav_acik"] else "kapalı."),
         "",
         "Etiket: 10 işlem günü içinde fiyat önce +1R'ye mi (üst bariyer) yoksa stopa mı (−1R, son 10 gün dibi − 0,5 ATR) "
         "değiyor. Net R = maliyet sonrası (her yönde %0,15 + fiyat adımı).", "",
         "## Olasılık modeli", ""]
    rows = []
    for dn in dns:
        v = o["donem"][dn]
        rows.append([DONEM_AD[dn], v["n"], _f(v["oran"], nd=1), _f(v["bss"], sayi, nd=4), v["yuksek"]["n"],
                     _f(v["yuksek"]["oran"], nd=1), _f(v["yuksek"]["net_R"], sayi, nd=3), _f(v["yuksek"]["fazla"], nd=2, isaret=True),
                     _f(v["hepsi"]["net_R"], sayi, nd=3), _f(v["ilk5"]["fazla"], nd=2, isaret=True)])
    L += [md_tablo(rows, ["Dönem", "Örnek", "Üst önce oranı", "Brier beceri", "Yüksek dilim örnek", "Yüksek dilimde üst önce",
                          "Yüksek dilim net R", "Yüksek dilim XU100'e göre", "Hepsi net R", "İlk-5 XU100'e göre"]), "",
          "Sınıflar (üst önce / alt önce / süre doldu): "
          + "; ".join(f"{DONEM_AD[dn]}: " + " / ".join(_f(o['donem'][dn]['siniflar'][k], nd=0) for k in ("ust", "alt", "sure"))
                      for dn in dns) + ".", "",
          f"**Karar (olasılık): {o['karar']['lojistik']}.** Şart: doğrulamada Brier beceri > 0, yüksek dilimde ≥ 100 örnek, "
          "net R > 0 ve XU100'e göre fazla getiri ilk-5 hisse-günlerinden yüksek; son sınavda aynısı.", "",
          "### Güvenilirlik (kalibrasyon) tablosu", ""]
    for dn in dns:
        g = o["donem"][dn]["guvenilirlik"]
        L += [f"**{DONEM_AD[dn]}**", "", md_tablo([[k, n, _f(a, nd=1), _f(b, nd=1)] for k, n, a, b in g],
                                                  ["Kutu (düşük → yüksek)", "Örnek", "Tahmin ortalaması", "Gerçekleşen"]), ""]
    L += ["### Meta-etiket (kurallar aday üretir, model süzer)", ""]
    rows = []
    for dn in dns:
        m = o["donem"][dn]["meta"]
        rows.append([DONEM_AD[dn], m["aday_n"], _f(m["aday_net_R"], sayi, nd=3), _f(m["aday_fazla"], nd=2, isaret=True),
                     m["yap_n"], _f(m["yap_net_R"], sayi, nd=3), _f(m["yap_fazla"], nd=2, isaret=True)])
    L += [md_tablo(rows, ["Dönem", "Aday", "Aday net R", "Aday XU100'e göre", "Model 'yap'", "'Yap' net R", "'Yap' XU100'e göre"]),
          "", "### En büyük katsayılar (canlı model, standartlaştırılmış)", "",
          md_tablo([[OZELLIK_AD.get(k, k.replace("B_", "kural: ")), sayi(w, 3)] for k, w in o["katsayi"]], ["Özellik", "Katsayı"]),
          "", "## Aralık (kantil) modeli", ""]
    rows = []
    for h in HEDEFLER:
        for dn in dns:
            r = o["donem"][dn]["kantil"].get(h)
            if r:
                rows.append([HEDEF_AD[h], DONEM_AD[dn], r["n"], _f(r["kapsama"], nd=1), _f(r["kapsama_sabit"], nd=1),
                             _f(r["pinball"], sayi, nd=5), _f(r["pinball_sabit"], sayi, nd=5), _f(r["genislik"], nd=1)])
        rows.append([HEDEF_AD[h], "**Karar**", "", f"**{o['karar'][h]}**", "", "", "", ""])
    L += [md_tablo(rows, ["Hedef", "Dönem", "Örnek", "%10–%90 kapsama", "Sabit aralık kapsama", "Kayıp (model)",
                          "Kayıp (sabit)", "Medyan genişlik"]), "",
          "Şart: kapsama %75–%85 ve kayıp sabit aralıktan düşük, doğrulama ve son sınavda.", "",
          f"Deneme sayısı (deneme_kaydi.csv): {o['deneme_sayisi']}. LightGBM yalnız lojistik doğrulamada geçerse denenir."]
    RAPOR.write_text("\n".join(L), encoding="utf-8")


if __name__ == "__main__":
    if "--rapor" in sys.argv:
        rapor_yaz(json.loads(SONUC.read_text(encoding="utf-8")))
    else:
        calistir(son=son_sinav_acik_mi() and "--son" in sys.argv)
