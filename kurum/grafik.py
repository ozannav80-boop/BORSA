"""Kurumsal grafik: TradingView Lightweight Charts altyapısı (depodaki tv_*.js, Apache 2.0; ağdan bir şey indirmez). Yalnız motorun
nesnesini çizer, kendisi hesap yapmaz. Açılışta sade: karar için gereken katmanlar açık, bütün eski katmanlar "Katmanlar" ve "Hepsi açık" düğmelerinde.

 Sağdaki boş alan gelecek 20 gündür: orada yalnız koşullu senaryo okları ve ölçülmüş bant vardır, tahmin çizgisi yoktur.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from kurum import getiri, pazar
from kurum.anlam import ara_direncler
from kurum.bicim import bolge, direncler, f
from kurum.veri_motoru import simdi_tr
from kurum.yapi import KISA

SABLON = Path(__file__).with_name("grafik.html")
KUTUPHANE = Path(__file__).resolve().parent.parent / "tv_lightweight-charts.standalone.production.js"
MUM = 400


def _l(s: pd.Series, n: int = 3) -> list:
    return [None if not np.isfinite(v) else round(float(v), n) for v in s]


def veri(a: dict, plan: str | None = None, gecmis: pd.Series | None = None) -> dict:
    """Grafiğin okuduğu sade sözlük. plan: 'kirilim' | 'cekilme' | None (uygun ve yakın olan). gecmis: yalnız vadeye göre getiri için daha uzun kapanış geçmişi."""
    pazar.ayarla(a)
    hn = pazar.hane(a["fiyat"])
    _l = lambda s_: globals()["_l"](s_, hn + 2 if hn > 2 else 3)                             # küçük kripto fiyatında üç hane mumları düzleştirir
    x, ac, ac_gun = a["x"].tail(MUM), a["veri"]["acik_mum"], a["veri"].get("acik_gun")
    if ac:                                                                      # bugünün bitmemiş mumu yalnız çizilir; ortalama ve seviyeler son kapanıştandır
        x = pd.concat([x, pd.DataFrame([ac], index=[ac_gun if ac_gun is not None else pd.Timestamp(simdi_tr().date())])])      # mumun kendi günü: 7/24 piyasada gece yarısı ile 03.00 arasında takvim günü bir ileridedir
    yer = {t: i for i, t in enumerate(x.index)}
    uzun = a["x"]["Close"] if not ac else pd.concat([a["x"]["Close"], x["Close"].iloc[-1:]])      # getiri bütün geçmişten; grafikte yalnız son MUM gün çizilir
    gt = [dict(ad=q["ad"], g=round(100 * q["getiri"], 2), t=f"{q['tarih']:%Y-%m-%d}", f=q["fiyat"], i=yer.get(q["tarih"])) for q in getiri.vadeler(getiri.uzat(uzun, gecmis))]
    g = lambda t: yer.get(pd.Timestamp(t), max(0, int(x.index.searchsorted(pd.Timestamp(t))) - (0 if pd.Timestamp(t) <= x.index[-1] else 1)))
    ol = [dict(i0=g(e["pivot_tarih"]), i1=g(e["tarih"]), f=e["seviye"], y=e["yon"], ad=KISA[e["tur"]], bozuk=_bozuk(a, e)) for e in a["yapi"]["gunluk"]["olaylar"]
          if e["tarih"] >= x.index[0] and e["pivot_tarih"] >= x.index[0]]
    dz = [dict(i=g(z["tarih"]), f=z["fiyat"], y=z["yon"], ad=z["sinif"]) for z in a["yapi"]["gunluk"]["dizi"] if z["tarih"] >= x.index[0]]
    cz = []
    n0 = len(a["x"]) + bool(ac) - len(x)
    for tur, q in a["cizgiler"].items():
        son, i1, p1 = q["son"], q["i1"], q["p1"]
        e = (q["p2"] - p1) / (q["i2"] - i1)
        b = max(0, i1 - n0)
        cz.append(dict(i0=b, f0=p1 + e * (b + n0 - i1), i1=len(x) - 1, f1=son + e * bool(ac), egim=e, tur=tur, taslak=q["taslak"]))      # son = son KAPANMIŞ mumdaki değer; açık mum varsa çizgi bir mum ileri uzar
    sn = a["senaryo"]
    adaylar = [sn[k] for k in (("cekilme", "kirilim") if a["okuma"]["ana"] >= 0 else ("kirilim", "cekilme")) if sn[k]]
    p = sn.get(plan) if plan else next((q for q in adaylar if q["uygun"] and q["yakin"]), None)
    sv = [dict(alt=b["alt"], ust=b["ust"], y=b["yon"], s=b["sinif"], guc=b["guc"], neden=pazar.uyarla(", ".join(b["neden"][:3])), don=b["deginde"] and round(100 * b["deginde"]["doner"]), kir=b["deginde"] and round(100 * b["deginde"]["kirar"]),
               i0=g(b["son"]) if b["son"] is not None else max(0, len(x) - 60)) for b in a["seviyeler"]["direnc"] + a["seviyeler"]["destek"]]
    sm = a.get("smc") or dict(fvg=[], blok=[])
    vw, lk, kn = a.get("vwap"), a.get("likidite") or dict(ust=[], alt=[], supurme=None), a["trend"]["kanal"]
    return dict(getiri=gt, ad=a["ad"], hane=hn, kripto=a["pazar"] == "kripto", ond=pazar.PAZAR[a["pazar"]].get("ondalik", 2), t=[f"{t:%Y-%m-%d}" for t in x.index], acik=bool(ac or a.get("canli")), secili=bool(plan), planli=_planli(a, plan), birincil=_yol(a, plan), ikincil=_yol(a, plan, 1), o=_l(x["Open"]), h=_l(x["High"]), l=_l(x["Low"]), c=_l(x["Close"]), v=[float(v) for v in x["Volume"]],
                ort={k: _l(x[k]) for k in ("S20", "K21", "S50", "S100", "S200")}, bbu=_l(x["BBU"]), bbl=_l(x["BBL"]), rsi=_l(x["RSI"]), rsio=_l(x["RSIO"]), macd=_l(x["MACD"]), macds=_l(x["MACDS"]),
                macdh=_l(x["MACDH"]), sev=sv, yapi=ol, dizi=dz, cizgi=cz, plan=p and dict(ad=p["ad"], tetik=p["tetik"], stop=p["stop"], h1=p["h1"], h2=p["h2"], h3=p.get("h3"), uygun=p["uygun"]),
                taban=a.get("yeni_taban") and dict(alt=a["yeni_taban"]["alt"], ust=a["yeni_taban"]["ust"], i=g(a["yeni_taban"]["bas"])),
                asagi=sn["asagi"] and dict(kayip=sn["asagi"]["kayip"], sonraki=sn["asagi"]["sonraki"] and sn["asagi"]["sonraki"]["ust"]),
                yukari=sn["kirilim"] and dict(tetik=sn["kirilim"]["tetik"], h1=sn["kirilim"]["h1"]), bant=[a["bant"].get(5), a["bant"].get(20)],
                profil=a["profil"] and dict(f=a["profil"]["fiyat"], v=a["profil"]["hacim"], poc=a["profil"]["poc"], vah=a["profil"]["vah"], val=a["profil"]["val"]),
                kanal=dict(i0=len(x) - bool(ac) - kn["gun"], i1=len(x) - bool(ac) - 1, u0=kn["ust0"], a0=kn["alt0"], u1=kn["ust"], a1=kn["alt"]),
                likit=[dict(i=g(z["ilk"]), f=z["fiyat"], y=y_, n=z["adet"]) for ad, y_ in (("ust", 1), ("alt", -1)) for z in lk[ad]],
                supurme=lk["supurme"] and dict(i=g(lk["supurme"]["tarih"]), f=lk["supurme"]["fiyat"], y=lk["supurme"]["yon"]),
                vwap=vw and _l(vw["seri"].reindex(x.index).astype(float)), vwapu=vw and _l(vw["ust"].reindex(x.index).astype(float)), vwapa=vw and _l(vw["alt"].reindex(x.index).astype(float)), fvg=[dict(alt=z["alt"], ust=z["ust"], y=z["yon"], i=g(z["tarih"])) for z in sm["fvg"] if z["tarih"] >= x.index[0]],
                blok=[dict(alt=z["alt"], ust=z["ust"], y=z["yon"], i=g(z["tarih"]), ad=z["tur"] + (" (sınandı)" if z["sinandi"] else "")) for z in sm["blok"] if z["tarih"] >= x.index[0]],
                form=[dict(ad=f["ad"], durum=f["durum"], n=[[g(t), q] for t, q in f["noktalar"]], y=f["yon"], cizgi="ucgen" in f["kod"] or "kanal" in f["kod"] or "takoz" in f["kod"]) for f in a["formasyon"][:2]])


def _bozuk(a: dict, e: dict) -> bool:
    """Kırılım grafikte "tutmadı" mı? "Kırılım gerçek mi?" kutusunda anlatılan kırılımda kutuyla aynı 5 günlük süre, ötekilerde yapının kendi süresi (MU 27.12.2026: kutu "yalancı çıktı", grafik işaretsizdi)."""
    k = a["anlam"]["kirilim"]
    return k["hal"] in ("yalanci", "yeniden") if k and e["yon"] > 0 and k["tarih"] == e["tarih"] and abs(k["seviye"] - e["seviye"]) < 1e-9 else bool(e["basarisiz"])


def _planli(a: dict, plan: str | None) -> bool:
    """Çizilen yol ekrandaki Plan kutusunda da var mı? Yoksa grafik "stop" ve "hedef" demez (BIMAS 25.12.2026: Plan "alım şu an yok" derken grafikte stop ve hedef yazıyordu)."""
    q = _yol(a, plan)
    return bool(q and q["yon"] > 0 and any(abs(p["tetik"] - q["tetik"]) < 1e-9 for p in a["anlam"]["trade"]))


def sartli(q: dict) -> str:
    """Koşulun cümle içi hali: "... kapanış gelirse", "... yükselerek kapanırsa", "ertesi açılış ... değilse"."""
    k = q["kosul"]
    if q["tur"] == "calisan":                                                   # koşul zaten "değilse" ile biter
        return k
    return k[:-len("kapanış")] + "kapanırsa" if q["tur"] == "cekilme" and k.endswith("yükselerek kapanış") else k + " gelirse"


def _guclu_yol(a: dict) -> list:
    """Plan bölümündeki güçlü destek planı, öteki yollarla aynı alanlarla; ikincil koşul aşağı yöndekidir."""
    p = next((p for p in a["anlam"]["trade"] if p["kod"] == "guclu"), None)
    if not p:
        return [a["birincil"], a["ikincil"]]
    ne = f"ertesi açılış {f(p['giris_ust'])} üstünde değilse" if p["hal"] == "geldi" else f"{f(p['tetik'])} civarına inip o gün yükselerek kapanış"
    q = dict(yon=1, tur="calisan" if p["hal"] == "geldi" else "cekilme", ad=p["ad"], kosul=ne, tetik=p["tetik"], hedef=[p["h1"], p["h2"]], iptal=p["stop"], iptal_yon=-1, giris=p["giris"], stop=p["stop"], ro1=None, ro=p["ro"],
             uygun=True, ara=False, bosluk=False, vade="günlük mum, en çok 20 işlem günü")
    return [q, next((z for z in (a["birincil"], a["ikincil"]) if z and z["yon"] < 0), None)]


def _yol(a: dict, plan: str | None, n: int = 0) -> dict | None:
    """Grafikte tek yol. plan verilirse kullanıcının seçtiği plan çizilir ve öyle adlandırılır; ikincil koşul hep ters yöndedir."""
    y = [a["birincil"], a["ikincil"]]
    if plan == "guclu":                                                         # güçlü destek planı motorun senaryosu değildir; kart ve Plan yazıyorsa grafik de onu çizer (GLYHO 30.12.2026)
        y = _guclu_yol(a)
    if plan and a["yollar"].get(plan):
        y[0] = a["yollar"][plan]
        y[1] = next((q for q in (a["ikincil"], a["birincil"]) if q and q["yon"] != y[0]["yon"]), None)
    q = y[n]
    bas = q and (a["fiyat"] if q["tur"] == "calisan" else q["tetik"])
    ar = ara_direncler(a, bas, q["hedef"][0]) if q and q["yon"] > 0 and q["hedef"] else []      # çizimde görünen ara direnç cümlede de geçer
    return q and {"bosluk": bool(q["bosluk"] and q["yon"] < 0), "arada": direncler(ar) if ar else None, "sart": pazar.uyarla(sartli(q))} | {k: pazar.uyarla(q[k]) if k in ("kosul", "vade") else q[k] for k in ("yon", "tur", "ad", "kosul", "tetik", "hedef", "iptal", "iptal_yon", "giris", "stop", "ro1", "ro", "uygun", "ara", "vade")}


def html(a: dict, yukseklik: int = 640, plan: str | None = None, gecmis: pd.Series | None = None) -> str:
    v = json.dumps(veri(a, plan, gecmis), ensure_ascii=False, default=float).replace("</", "<\\/")
    return SABLON.read_text(encoding="utf-8").replace("/*LIB*/", KUTUPHANE.read_text(encoding="utf-8")).replace("__VERI__", v).replace("__YUKSEKLIK__", str(int(yukseklik)))
