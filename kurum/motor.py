"""KURUM motoru: bütün modülleri sırayla çalıştırır, TEK analiz nesnesi üretir. Ekran, yorum ve grafik yalnız bunu okur.

Sıra: veri -> rejim -> üst zaman dilimi -> yapı -> seviyeler -> trend -> momentum -> hacim -> likidite -> oynaklık -> risk -> senaryo -> geçersizlik.
Karar yalnız karar.py'dendir (ölçülen kural). Kanıt aileleri kararı DEĞİŞTİRMEZ, açıklar. Yatırım tavsiyesi değildir.
"""
from __future__ import annotations

import logging
from datetime import datetime

import numpy as np
import pandas as pd

from kurum import anlam, bolgeler, cizgi, destek_donus, formasyon, gucler, olasilik, piyasa, rejim, risk, sebep, seviye, teknik, veri_motoru, yapi, zaman
from kurum import karar as KR
from enstruman import profil
from kurum import pazar
from kurum.pazar import fiyat_adimi
from kurum.bicim import bolge, f as F, s as S

log = logging.getLogger("kurum")
AILE = {"yapi": "piyasa yapısı", "trend": "trend", "momentum": "momentum", "hacim": "hacim", "goreli": "endekse göre güç"}


def _guvenli(ad: str, hatalar: list[str], f, yedek):
    try:
        return f()
    except Exception as h:                                                    # tek modül hatası bütün analizi düşürmez, ama yazılır
        log.exception("kurum modülü hata verdi: %s", ad)
        hatalar.append(f"{ad} hesaplanamadı ({type(h).__name__})")
        return yedek


def _yapi_oyu(yp: dict) -> float:
    """Haftalık ve günlük tepe/dip dizisi. BOS / CHoCH olayları katılmaz: tek başlarına kanıtlanmadı (RAPOR_6); çizim ve açıklama olarak durur."""
    return 0.6 * yp["haftalik"]["yon"] + 0.4 * yp["gunluk"]["yon"]


def _kanit(oylar: dict, ag: dict) -> dict:
    """Her aile tek oy. Dönüş: teknik uyum (-100..+100), destekleyenler, karşı çıkanlar."""
    v = {k: o for k, o in oylar.items() if o is not None}
    t = sum(ag[k] for k in v)
    u = 100 * sum(ag[k] * o for k, o in v.items()) / t if t else 0.0
    return dict(uyum=float(u), oylar=v, arti=[k for k, o in v.items() if o >= .25], eksi=[k for k, o in v.items() if o <= -.25], notr=[k for k, o in v.items() if abs(o) < .25])


def _celiskiler(a: dict) -> list[str]:
    o, z, k, yp, out = a["okuma"], a["zaman"], a["kanit"], a["yapi"], []
    if o["ana"] > 0 and yp["gunluk"]["yon"] < 0:
        out.append("Uzun vadeli yön yukarı ama günlük yapı aşağı: yükseliş dinleniyor ya da yoruluyor.")
    if o["ana"] < 0 and o["kisa"] > 0:
        out.append("Kısa vade toparlandı ama uzun vadeli yön hâlâ aşağı: bu yükseliş şimdilik tepki sayılır.")
    if z["celiski"]:
        out.append(z["cumle"])
    if o["kisa"] > 0 and k["oylar"].get("hacim") is not None and k["oylar"]["hacim"] < -.25:
        out.append("Fiyat yükseliyor ama hacim satıcıların günlerinde daha yüksek: yükselişin arkası zayıf.")
    uy = a["momentum"]["uyumsuzluk"]
    if uy and uy["yon"] * o["kisa"] < 0 and not uy["gizli"]:
        out.append("Fiyat yeni uç yaptı ama güç göstergesi yapmadı: hareket hız kaybediyor.")
    g = a["goreli"]
    if g["var"] and g["fark"][60] > .05 and g["endeks_yon"] < 0:
        out.append("Hisse son üç ayda endeksten güçlü ama son bir ayda geri kaldı: üstünlüğü azalıyor." if g["fark"][20] < -.02 else
                   "Endeksin uzun vadeli yönü aşağıyken hisse ondan güçlü duruyor: iyi işaret, ama endeks bozulursa hisseyi de aşağı çekebilir.")
    if g["var"] and g["fark"][60] < -.05 and g["endeks_yon"] > 0:
        out.append("Hisse son üç ayda endeksin gerisinde ama son bir ayda arayı kapatıyor." if g["fark"][20] > .02 else "Endeksin yönü yukarıyken hisse geride kalıyor: para başka hisselere gidiyor.")
    return out


def _ayrim(a: dict) -> str | None:
    """Kısa dilim günlükle ters gidiyorsa: düzeltme mi, bozulma mı? Ölçü günlük yapıyı bozan fiyattır."""
    z, g = a["zaman"], a["yapi"]["gunluk"]
    if not z["alt"] or not g["yon"] or z["alt"] == g["yon"] or not g["bozan"]:
        return None
    b, f = veri_motoru.adima_yuvarla(g["bozan"], -g["yon"]), a["fiyat"]
    if g["yon"] > 0:
        return f"Saatlik düşüş şimdilik bir düzeltme: günlük tepe ve dipler hâlâ yükseliyor, bu yapı {F(b)} altında kapanışla bozulur." if f > b else f"Saatlik düşüş artık düzeltme değil: fiyat günlük yapıyı bozan {F(b)} seviyesinin altında."
    return f"Saatlik yükseliş şimdilik bir tepki: günlük tepe ve dipler hâlâ alçalıyor, bu yapı {F(b)} üstünde kapanışla döner." if f < b else f"Saatlik yükseliş tepkiden fazlası olabilir: fiyat günlük düşüş yapısını bozan {F(b)} seviyesinin üstünde."


def _islem(x: pd.DataFrame, fiyat: float, bist: bool, sembol: str, canli: bool = False) -> dict:
    """İşlem yapılabilirlik: ertesi günün fiyat sınırları, günlük işlem tutarı ve tavan/taban kilidi. Karara girmez, uyarır."""
    ciro = float((x["Close"] * x["Volume"]).tail(20).median())
    out = dict(taban=None, tavan=None, ciro=ciro, sig=False, kilit=0)
    if bist:
        out["taban"], out["tavan"] = veri_motoru.fiyat_sinirlari(float(x["Close"].iloc[-2]) if canli else fiyat)      # gün içinde bugünün sınırı dünkü kapanıştandır
        esik = profil(sembol if sembol.endswith(".IS") else sembol + ".IS").likidite_esik
        out["sig"] = bool(esik and ciro < esik)
        alt, ust = veri_motoru.fiyat_sinirlari(float(x["Close"].iloc[-2]))
        s = x.iloc[-1]
        out["kilit"] = 1 if fiyat >= ust - 1e-6 and s["Close"] == s["High"] else -1 if fiyat <= alt + 1e-6 and s["Close"] == s["Low"] else 0
    return out


ERKEN = 0.3                                                                      # ATR: bundan yakın desteğin kaybı günlük oynamadır, uyarı sayılmaz


def _anlik(a: dict) -> dict | None:
    """Bugünkü fiyattan alınsaydı: ilk dirence kadar kazanç yeri, bozulma fiyatına kadar kayıp."""
    dr, f = next((b for b in a["seviyeler"]["direnc"] if b["sinif"] >= 1), None), a["fiyat"]
    asg = next((q for q in (a["birincil"], a["ikincil"]) if q and q["yon"] < 0), None)
    if not dr or not asg or asg["tetik"] >= f:
        return None
    st, at = asg["tetik"], a["okuma"]["atr"]                                      # yorumdaki ilk uyarı yeri: tek ve aynı fiyat
    if f - st < .6 * at:                                                          # uyarı çok yakınsa riski küçük göstermesin: bir sonraki destek, yoksa bir günlük oynama
        st = next((b["alt"] for b in a["seviyeler"]["destek"] if f - b["alt"] >= .6 * at), veri_motoru.adima_yuvarla(f - at, -1))
    ilk = a["seviyeler"]["direnc"][0]                                             # hesap ilk BELİRGİN dirence göredir; ondan önceki ara direnç gizlenmez (NVDA 21.12.2026: %1,9 yukarıda ara direnç varken "ilk dirence %20,9 yer" yazıyordu)
    return dict(ara=ilk if ilk["alt"] < dr["alt"] - 1e-9 else None, kazanc=dr["alt"] / f - 1, kayip=1 - st / f, hedef=dr["alt"], stop=st, oran=max(0.0, dr["alt"] - f) / (f - st))


def _senaryolar(a: dict) -> dict:
    o, sv, f, at = a["okuma"], a["seviyeler"], a["okuma"]["fiyat"], a["okuma"]["atr"]
    pl = {k: risk.plan(k, o["plan"][k], f, at, a["sermaye"]) for k in ("yukari", "cekilme") if o["plan"].get(k)}
    k = a["karar"]
    if k["karar"] == "AL":                                                      # bugün çalışan alım yeri "geri çekilme" kartının yerini alır: tek giriş, tek stop
        pl["cekilme"] = {**risk.plan("cekilme", {**k["plan"], "giris": f}, f, at, a["sermaye"]), "ad": "Kırılım" if k["kod"] == "yukari" else "Geri çekilme", "calisti": k["kod"], "yakin": True}
    for p in pl.values():                                                       # üçüncü hedef yalnız gerçekten bir direnç varsa ve ulaşılabilir uzaklıktaysa; orana girmez
        p["h3"] = next((b["alt"] for b in sv["direnc"] if b["sinif"] >= 1 and p["h2"] + .5 * at < b["alt"] <= p["giris"] + 8 * at), None)
    if "yukari" in pl and o["plan"]["yukari"]["bolge"] is None:                  # üstte direnç yok: kırılacak yer de yok
        pl.pop("yukari")
    ds = [b for b in sv["destek"] if b["sinif"] >= 1]
    dr = [b for b in sv["direnc"] if b["sinif"] >= 1]
    asagi = None
    if ds:
        # tek "bozulma" fiyatı: bu desteğe kurulan geri çekilme planının stopu ile aynıdır
        # UZAK DUR'da plan yoktur, stop da yoktur: destek kendi alt kenarında kaybedilir (GUBRF 22.12.2026: 244,30 yerine %11 aşağıdaki 232,60 yazıyordu)
        kayip = min(ds[0]["alt"], pl["cekilme"]["stop"]) if "cekilme" in pl and a["karar"]["karar"] != "UZAK DUR" else ds[0]["alt"]
        alt = [b for b in sv["destek"] if b["ust"] < ds[0]["alt"] - 1e-9]                 # hemen alttaki destek de destektir, atlanmaz (THYAO 16.12.2025: 271,50 altında 266,50–269,25 varken 249,20 yazıyordu)
        erken = bool(alt and alt[0]["ust"] > kayip - .75 * at)                       # stopun hemen altında başka destek var: ilk uyarı bölgenin alt kenarı
        kayip = ds[0]["alt"] if erken else kayip
        # fiyat ile asıl destek arasındaki en yakın ara destek: ilk uyarı orada verilir, uzak desteğe atlanmaz
        ara = next((b for b in sv["destek"] if b["sinif"] == 0 and b["ust"] <= f and f - b["alt"] >= ERKEN * at and b["alt"] > ds[0]["ust"] + .25 * at), None)
        asagi = dict(kayip=kayip, uyari=erken, bolge=ds[0], sonraki=next((b for b in sv["destek"] if b["ust"] < kayip - 1e-9), None), ara=ara)
    neden = []
    if a["karar"]["karar"] != "AL":
        if dr and ds:
            neden.append(("arada", f"fiyat {bolge(ds[0])} desteği ile {bolge(dr[0])} direnci arasında"))
        neden += [("oran", f"{p['ad'].lower()} planında {p['neden']}") for p in pl.values() if not p["uygun"]]
        if a["zaman"]["celiski"]:
            neden.append(("zaman", "zaman dilimleri çelişiyor"))
        if a["yapi"]["gunluk"]["yapi"] in ("yatay", None):
            neden.append(("yapi", "günlük yapı kararsız"))
    ol = None
    if dr and ds:
        ol = olasilik.once_hangisi((dr[0]["alt"] - f) / at, (f - ds[0]["ust"]) / at)
        ol = ol and {**ol, "ust_fiyat": dr[0]["alt"], "alt_fiyat": ds[0]["ust"]}
    return dict(kirilim=pl.get("yukari"), cekilme=pl.get("cekilme"), asagi=asagi, bekle=neden, once=ol)


def _yeni_taban(x, destek: list[dict]) -> dict | None:
    """Son günlerde oluşan, henüz onaylanmamış taban (PLAN.md 55). Yalnız grafik ve yorum içindir; sınavı geçmedi, plan ve karar buna dayanmaz."""
    i = len(x) - 1
    b = teknik.yeni_taban(x, i, teknik.seviyeler(x, i, teknik.ESIK[teknik.SURUM][0])[1] + destek)
    return b and {**b, "alt": veri_motoru.adima_yuvarla(b["alt"], -1), "ust": veri_motoru.adima_yuvarla(b["ust"], 1), "bas": x.index[-b["gun"]]}


def _yakin_plan(a: dict) -> dict | None:
    """Asıl geri çekilme planı uzaktayken yakındaki ara desteğe kurulan plan (PLAN.md 54). Yalnız gözlem: sınavı geçmedi, kararı ve birincil senaryoyu değiştirmez.
    Sınandığı koşulda gösterilir: BIST, ana yön yukarı, karar UZAK DUR ya da AL değil."""
    o, x, ck = a["okuma"], a["x"], a["senaryo"]["cekilme"]
    if a["pazar"] != "bist" or o["ana"] < 1 or a["karar"]["karar"] != "BEKLE" or (ck and ck["yakin"] and ck["uygun"]):
        return None
    n, sakla = len(x), {}
    p, dun = teknik.gecerli_yakin(x, n, planlar=sakla), teknik.gecerli_yakin(x, n - 1, planlar=sakla)
    if not p or not p["giris"] < o["fiyat"]:
        return None
    r = risk.plan("yakin", p, o["fiyat"], o["atr"], a["sermaye"])
    if not r["uygun"]:
        return None
    calisti = bool(not a["canli"] and dun and o["dusuk"] <= dun["giris"] < o["fiyat"] and o["yesil"] and abs(dun["giris"] - p["giris"]) < 1e-9)
    return {**r, "h3": None, "kuruldu": x.index[p["kuruldu"]], "kalan": teknik.YAKIN_GUN - (n - 1 - p["kuruldu"]), "son_calisti": calisti,
            "bolge": dict(alt=veri_motoru.adima_yuvarla(p["bolge"]["alt"], -1), ust=veri_motoru.adima_yuvarla(p["bolge"]["ust"], -1))}


def _iner(t: float, a: dict, p: dict | None = None) -> str:
    """Geri çekilme yerinin koşulu. Fiyat zaten oradaysa "inip" denmez (TOASO 24.12.2026); eşik kutudaki sözle aynıdır."""
    if anlam.yer_hali(a, t, p) == "yeni":                                       # son gün aşağıdan gelip geçti: şart, buraya YENİDEN inmesidir
        return f"{F(t)} civarına yeniden inip o gün yükselerek kapanış"
    return f"{F(t)} " + ("seviyesine (fiyat zaten burada) değip" if abs(a["fiyat"] - t) <= anlam.ORADA * a["okuma"]["atr"] else "civarına inip") + " o gün yükselerek kapanış"


def _yol(yon: int, tur: str, ad: str, kosul: str, tetik: float, hedef: list, iptal: float | None, iptal_yon: int, p: dict | None = None, ol: dict | None = None) -> dict:
    """Koşullu yol: EĞER koşul olursa hedefe bakılır; iptal: stopu olan yolda fiyatın değmesi, stopu olmayan yolda günlük kapanış yolu bitirir. Kesin tahmin değildir."""
    return dict(yon=yon, tur=tur, ad=ad, kosul=kosul, tetik=tetik, hedef=[h for h in hedef if h is not None and (tur == "calisan" or (h - tetik) * yon > 1e-9)], iptal=iptal, iptal_yon=iptal_yon, giris=p and p["giris"], stop=p and p["stop"],
                ro1=p and p["ro1"], ro=p and p["ro"], uygun=bool(p and p["uygun"]), olasilik=ol, yolda=[], dar=False, uzak=False, bosluk=False, ara=False, asil=None, vade="günlük mum, en çok 20 işlem günü")


UZAK_YOL = 2.5                                                                  # ATR: bundan uzaktaki koşul "bugünün senaryosu" sayılmaz


def _yakin_yol(a: dict, uzak: dict) -> dict | None:
    """Asıl plan uzakken en yakın ara seviyeye dayanan yol. Kazanç/risk hesaplanmaz: bu bir işlem planı değil, ilk bakılacak yerdir."""
    f, at, dr, ds = a["fiyat"], a["okuma"]["atr"], a["seviyeler"]["direnc"], a["seviyeler"]["destek"]
    d1, s1 = next((b for b in dr if b["ust"] - f <= UZAK_YOL * at), None), next((b for b in ds if f - b["ust"] <= UZAK_YOL * at), None)
    alt = s1["alt"] if s1 else veri_motoru.adima_yuvarla(f - 1.5 * at, -1)
    if d1:
        h = next((b["alt"] for b in dr if b["alt"] >= d1["ust"] + .5 * at), None)
        q = _yol(1, "kirilim", "İlk engel", f"{F(d1['ust'])} üstünde günlük kapanış", d1["ust"], [h if h is not None else uzak["tetik"] if uzak["tetik"] > d1["ust"] else None], alt, -1)
    elif s1:
        tepe = veri_motoru.adima_yuvarla(float(a["x"]["High"].tail(20).max()), -1)
        q = _yol(1, "cekilme", "Yakın destek", _iner(s1['ust'], a), s1["ust"], [dr[0]["alt"] if dr else tepe if tepe > f else None], s1["alt"] if s1["alt"] < s1["ust"] else veri_motoru.adima_yuvarla(s1["alt"] - .4 * at, -1), -1)
    else:
        return None
    return {**q, "ara": True, "asil": uzak["tetik"]}


def _yollar(a: dict) -> tuple[dict | None, dict | None, dict]:
    """Tek birincil senaryo ve onu bozan ikincil koşul. Yön karardan gelir: ana yön aşağıysa birincil yol aşağıdır, yukarı hedef birincil olamaz."""
    sn, f, at, k = a["senaryo"], a["fiyat"], a["okuma"]["atr"], a["karar"]
    ck, kr, asg, ge = sn["cekilme"], sn["kirilim"], sn["asagi"], a["gecersizlik"]
    ab = asg and asg["ara"]
    # ara desteğin altında önce GERÇEK sıradaki destek söylenir; asıl desteğe atlanmaz (ASELS 16.03.2026: 300,75 altında 295 vardı, 223,40 yazıyordu)
    at_, ah = (ab["alt"], next((b["ust"] for b in a["seviyeler"]["destek"] if b["ust"] < ab["alt"] - 1e-9), asg["bolge"]["ust"])) if ab else (asg["kayip"], asg["sonraki"]["ust"] if asg["sonraki"] else None) if asg else (None, None)
    asa = asg and _yol(-1, "asagi", "Destek kaybı", f"{F(at_)} altında günlük kapanış", at_, [ah], ge["fiyat"] if ge and ge["yon"] > 0 else (kr or {}).get("tetik"), 1)
    if not asa:                                                                 # altta orta ya da güçlü destek yok: ara destek, o da yoksa son 20 günün dibi
        zy = next((b for b in a["seviyeler"]["destek"] if f - b["alt"] >= ERKEN * at), None)
        t_ = zy["alt"] if zy else veri_motoru.adima_yuvarla(min(float(a["x"]["Low"].tail(20).min()), f), -1)
        sr_ = next((b["ust"] for b in a["seviyeler"]["destek"] if b["ust"] < t_), None)
        asa = _yol(-1, "asagi", "Destek kaybı", f"{F(t_)} altında günlük kapanış", t_, [sr_], ge["fiyat"] if ge and ge["yon"] > 0 else (kr or {}).get("tetik"), 1)
    kir = kr and _yol(1, "kirilim", "Kırılım", f"{F(kr['tetik'])} üstünde günlük kapanış ve ortalamanın en az 1,2 katı hacim", kr["tetik"], [kr["h1"], kr["h2"], kr["h3"]], kr["stop"], -1, kr)
    if kir:                                                                     # tetikten önceki ara dirençler: önce onlar görülür
        kir["yolda"] = [b for b in a["seviyeler"]["direnc"] if b["sinif"] == 0 and b["ust"] < kr["tetik"] - .25 * at]
    if f - asa["tetik"] > 2.5 * at:                                             # asıl destek çok uzak: yakındaki bölgelerin ve son 10 günün en altı izlenir
        son10 = veri_motoru.adima_yuvarla(float(a["x"]["Low"].tail(10).min()), -1)
        yk = [b["alt"] for b in a["seviyeler"]["destek"] if f - b["alt"] <= 2.5 * at] + [son10]
        if min(yk) < f and f - min(yk) <= 2.5 * at:
            t_ = min(yk)
            asa = {**asa, "tetik": t_, "kosul": f"{F(t_)} altında günlük kapanış", "hedef": [next((b["ust"] for b in a["seviyeler"]["destek"] if b["ust"] < t_ - 1e-9), asa["tetik"])]}
    ic = next((b for b in a["seviyeler"]["destek"] if b["alt"] < asa["tetik"] <= b["ust"]), None)
    if ic:                                                                      # tetik desteğin içindeyse kayıp sayılmaz: bölgenin alt kenarı beklenir (DOAS 22.12.2026: 101,30–103 içindeyken 102,90)
        t_ = ic["alt"]
        sr_ = next((b["ust"] for b in a["seviyeler"]["destek"] if b["ust"] < t_ - 1e-9), None)
        asa = {**asa, "tetik": t_, "kosul": f"{F(t_)} altında günlük kapanış", "hedef": [sr_] if sr_ is not None else []}
    for q in (asa, kir):
        if q and q["hedef"]:
            q["dar"] = abs(q["hedef"][0] - q["tetik"]) < .5 * at                 # eşiğin hemen ötesinde yeni engel var
            q["uzak"] = abs(q["tetik"] - f) > 2.5 * at
            q["bosluk"] = abs(q["hedef"][0] - q["tetik"]) > 4 * at                # sonraki yer çok uzakta: arada tutunacak bölge yok
    if a["okuma"]["ana"] < 0:
        ters = ck and _yol(1, "cekilme", "Geri çekilme", _iner(ck['tetik'], a), ck["tetik"], [ck["h1"], ck["h2"], ck["h3"]], ck["stop"], -1, ck)
        ik = kir
        if kir and kir["tetik"] - f > UZAK_YOL * at:                            # %37 yukarıdaki direnç "ilk toparlanma işareti" olamaz: en yakın direnç izlenir
            q = _yakin_yol(a, kir)
            if q and q["tur"] == "kirilim":
                ik = q
                if not (ge and ge["yon"] > 0):
                    asa["iptal"] = q["tetik"]
        return asa, ik, {"cekilme": ters, "kirilim": kir}
    geri = None
    if ck and ck.get("calisti"):
        ol = olasilik.once_hangisi((ck["h1"] - f) / at, (f - ck["stop"]) / at)
        geri = _yol(1, "calisan", "Çalışan alım yeri", f"ertesi açılış {F(ck['giris_ust'])} üstünde değilse", ck["giris"], [ck["h1"], ck["h2"], ck["h3"]], ck["stop"], -1, ck, ol)
    elif ck:
        geri = _yol(1, "cekilme", "Geri çekilme", _iner(ck['tetik'], a), ck["tetik"], [ck["h1"], ck["h2"], ck["h3"]], ck["stop"], -1, ck)
    if geri and geri["hedef"]:
        geri["dar"] = geri["hedef"][0] - geri["tetik"] < .5 * at
    aday = [geri, kir]
    uy = [q for q, p in zip(aday, (ck, kr)) if q and p["uygun"] and p["yakin"]]
    bir = geri if geri and geri["tur"] == "calisan" else uy[0] if uy else kir or geri
    if bir and bir["tur"] != "calisan" and abs(bir["tetik"] - f) > UZAK_YOL * at:       # asıl plan çok uzakta: en yakın gerçek seviye izlenir
        bir = _yakin_yol(a, bir) or bir
    return (*((bir, asa) if bir else (asa, None)), {"cekilme": geri, "kirilim": kir})


def _gorus(a: dict) -> dict | None:
    """Görüş fiyatı + 'doner': o fiyatta ana yön kuralı gerçekten değişir mi? Değişmiyorsa metin 'değişir' değil 'yumuşar / zayıflar' der
    (GUBRF 21.12.2026: 286,25 ilk güçlü direnç ama 200 günlük ortalama 434,60; orada sinyal hâlâ UZAK DUR kalır)."""
    ge, o = _gecersizlik(a), a["okuma"]
    if not ge:
        return None
    s200, f = o["ort"]["S200"], o["fiyat"]
    doner = True if not np.isfinite(s200) else ge["fiyat"] >= s200 - 1e-9 if ge["yon"] > 0 else ge["fiyat"] <= s200 + 1e-9 and f >= s200
    return {**ge, "doner": bool(doner), "fiil": "değişir" if doner else "yumuşar" if ge["yon"] > 0 else "zayıflar", "kalkar": _kalkar(a, ge), "uyari": "uzak dur uyarısı" if a["karar"]["etiket"] == "UZAK DUR" else "aşağı yön uyarısı"}


def _kalkar(a: dict, ge: dict) -> float | None:
    """'Uzak dur' uyarısının kalktığı fiyat; görüş fiyatından belirgin farklıysa ayrı basamak olarak yazılır (ASELS 23.12.2026: 366,75'te kalkıyor, yalnız 373 yazıyordu).
    Yarınki kapanış ortalamaya da girer: k > (son 199 kapanış + k) / 200 demek, k > son 199 kapanışın ortalaması demektir. Yön dönse de zayıf hisse uyarısı sürecekse None."""
    pn, c = KR.motor_puani(a["puanlar"]), a["x"]["Close"]
    c = c.iloc[:-1] if a["canli"] else c                                       # gün içinde beklenen kapanış yarınki değil bugünkü: açık mum hesaba girmez
    if a["okuma"]["ana"] >= 0 or ge["yon"] < 0 or (pn is not None and pn < KR.ZAYIF) or len(c) < 199:
        return None
    u, k = float(c.iloc[-199:].sum()), float(c.iloc[-49:].sum())                # uyarı, 50 günlük ortalama 200 günlüğü geçerse de kalkar: (k + x) / 50 >= (u + x) / 200
    v = veri_motoru.adima_yuvarla(min(u / 199, (u - 4 * k) / 3), -1)
    return v if a["fiyat"] < v <= 1.25 * a["fiyat"] and abs(v - ge["fiyat"]) > .1 * a["okuma"]["atr"] else None


def _gecersizlik(a: dict) -> dict | None:
    """Ana görüşü değiştiren fiyat: yükselişte haftalık yapıyı bozan yer ya da ilk güçlü desteğin altı; düşüşte tersi."""
    o, sv, f, h = a["okuma"], a["seviyeler"], a["okuma"]["fiyat"], a["yapi"]["haftalik"]
    if o["ana"] >= 0:
        ad = [b["alt"] for b in sv["destek"] if b["sinif"] == 2]
        if h["yon"] > 0 and h["bozan"] and h["bozan"] < f:
            ad.append(h["bozan"])
        ad = [z for z in ad if z >= .75 * f]
        asg = a["senaryo"]["asagi"]
        if ad and asg and max(ad) == asg["bolge"]["alt"]:                        # aynı desteğin "kaybedildi" fiyatı neyse görüş de orada değişir
            return dict(fiyat=min(asg["kayip"], veri_motoru.adima_yuvarla(max(ad), -1)), yon=-1)
        return dict(fiyat=veri_motoru.adima_yuvarla(max(ad), -1), yon=-1) if ad else None
    s200 = o["ort"]["S200"]
    ad = [b["ust"] for b in sv["direnc"] if b["sinif"] == 2]
    if s200 > f:                                                                # ortalama bir direnç bölgesinin içindeyse bölgenin üstü beklenir
        ad.append(max([s200] + [b["ust"] for b in sv["direnc"] if b["alt"] - .25 * o["atr"] <= s200 <= b["ust"]]))
    ad = [z for z in ad if z <= 1.25 * f]
    return dict(fiyat=veri_motoru.adima_yuvarla(min(ad), 1), yon=1) if ad else None


def _eksik(a: dict) -> list[str]:
    """Yükseliş görüşünün tamamlanması için ne gerek."""
    o, out = a["okuma"], []
    dr = [b for b in a["seviyeler"]["direnc"] if b["sinif"] >= 1]
    if o["ana"] < 1 and np.isfinite(o["ort"]["S200"]) and o["fiyat"] < o["ort"]["S200"]:
        out.append(f"200 günlük ortalamanın ({F(veri_motoru.adima_yuvarla(o['ort']['S200']))}) üstünde kalıcılık")
    if dr:
        out.append(f"{F(dr[0]['ust'])} üstünde günlük kapanış")
    if o["hacim"] is not None and o["hacim"] < teknik.HACIM_KAT:
        out.append(f"ortalamanın en az {S(teknik.HACIM_KAT)} katı hacim")
    return out


def _etiketle(k: dict) -> dict:
    """Ekrana çıkan ad. Kurallar yalnız BIST'te sınandı: başka pazarda karar sözü yerine 'GÖZLEM' yazılır. Sınavı geçmeyen kural AL diyemez; şartlar tamamsa 'GÖZLEM' yazılır (CLAUDE.md, PLAN 47 T3)."""
    if not pazar.etkin()["olculdu"]:
        return {**k, "kanitli": False, "etiket": "BEKLE" if k["karar"] == "BEKLE" else "GÖZLEM", "eksik": [e for e in k.get("eksik", []) if "üçte birde" not in e],
                "neden": "alım yeri henüz çalışmadı" if "üçte birde" in k["neden"] else k["neden"], "not": pazar.etkin().get("not_", pazar.SINANMADI)}
    if k["karar"] == "AL":
        gecti = olasilik.kural_gecti("al")
        return {**k, "kanitli": gecti, "etiket": "AL" if gecti else "GÖZLEM", "neden": k["neden"] if gecti else "alım şartı geldi, ama bu kural geçmişte kazandırmadı",
                "not": "" if gecti else "Geçmişte böyle 10 plandan yaklaşık 3–4 tanesi kazandırdı: izlemek içindir."}
    if k["karar"] == "UZAK DUR":
        gecti = olasilik.kural_gecti("uzak")
        return {**k, "kanitli": gecti, "etiket": "UZAK DUR" if gecti else "GÖZLEM",
                "not": "Geçmişte böyle hisseler 20 günde endeksin gerisinde kaldı." if gecti else "Bu uyarı geçmiş sınavını geçemedi."}
    return {**k, "kanitli": None, "etiket": "BEKLE", "not": ""}


def analiz(gunluk: pd.DataFrame, endeks: pd.DataFrame | None = None, saatlik: pd.DataFrame | None = None, puanlar: dict | None = None, sembol: str = "", ad: str | None = None,
           sektor_kapanis: dict | None = None, sektor_endeks: tuple | None = None, genislik: dict | None = None, sermaye: float = 100_000.0, simdi: datetime | None = None, bist: bool = True, canli: bool = False, an: pd.Timestamp | None = None) -> dict:
    """gunluk: OHLCV (bölünme düzeltilmiş). puanlar: {guc, kazanc, deger} 0-100. Yetersiz veride 'karar': VERİ YETERSİZ.
    canli: bugünün açık mumu da okunur ("gün bu fiyattan kapansaydı"); an: o fiyatın saati. Ekran içindir: defterler, listeler ve sınavlar hep kapanışla çalışır."""
    pz = pazar.ayarla("bist" if bist else pazar.bul(sembol) if pazar.bul(sembol) != "bist" else "abd")
    simdi = simdi or veri_motoru.simdi_tr()
    if not pazar.hacimli() and gunluk is not None and "Volume" in gunluk:             # vadeli kontrat hacmi ay geçişlerinde sıfırlanır, gram fiyatında hiç yoktur
        gunluk = gunluk.assign(Volume=0.0)
    x, vr = veri_motoru.dogrula(gunluk, simdi, bist, sembol, canli)
    temel = dict(pazar=pz["kod"], sembol=sembol, ad=ad or pazar.VARLIK_AD.get(sembol) or (pazar.KRIPTO_AD.get(sembol.split("-")[0]) if pz["kod"] == "kripto" else None) or sembol.replace(".IS", "").replace("-USDT", "").replace("-USD", ""), veri=vr, hatalar=[], sermaye=sermaye, canli=dict(an=an, pay=None) if vr["canli"] else None)
    if not vr["yeterli"]:
        return {**temel, "gecerli": False, "karar": dict(karar="VERİ YETERSİZ", etiket="VERİ YETERSİZ", kanitli=None, **{"not": ""}, neden=" ".join(vr["notlar"]) or "yeterli geçmiş yok", kod=None, plan=None, eksik=[])}
    ht: list[str] = temel["hatalar"]
    if vr["canli"] and vr["hacim_var"]:
        x, temel["canli"]["pay"] = _guvenli("Gün sonu hacmi", ht, lambda: veri_motoru.gun_sonu_hacmi(x, saatlik, an, pz["kod"] == "kripto"), (x, None))
    e = None
    if endeks is not None and len(endeks):
        e = endeks.copy()
        ix = pd.DatetimeIndex(e.index)
        e.index = (ix.tz_localize(None) if ix.tz is not None else ix).normalize()
        e = e[(e.index <= x.index[-1]) & e["Close"].notna()]
        e = e[~e.index.duplicated(keep="last")]
        if not len(e) or (x.index[-1] - e.index[-1]).days > 7:                   # eski endeksle kıyas yanlış olur: hiç yapılmaz
            vr["notlar"].append(f"{pz['endeks'] or 'Endeks'} verisi güncel değil; endeksle kıyas yapılmadı.")
            e = None
    if saatlik is not None and len(saatlik):
        s = saatlik.copy()
        ix = pd.DatetimeIndex(s.index)
        s.index = ix.tz_convert("Europe/Istanbul" if bist else "UTC" if pz["kod"] == "kripto" else "Europe/London" if pz.get("ondalik") else "Europe/Istanbul" if sembol.endswith(".IS") else "Europe/Berlin" if sembol == "^GDAXI" else "America/New_York").tz_localize(None) if ix.tz is not None else ix
        saatlik = s[(s.index.normalize() <= x.index[-1]) & s["Close"].notna()]
    h = teknik.hazirla(x)
    if pz["kod"] == "kripto" and x["Close"].tail(60).nunique() < 30:             # kaynak çok küçük fiyatı 6 haneye yuvarlıyor (SHIB: 60 günde 4 farklı kapanış)
        m = "Kaynak bu coinin fiyatını yuvarlayarak veriyor; aynı fiyat günlerce tekrar ediyor. Seviye, stop ve hedef güvenilir hesaplanamaz."
        return {**temel, "gecerli": False, "karar": dict(karar="VERİ YETERSİZ", etiket="VERİ YETERSİZ", kanitli=None, **{"not": ""}, neden=m, kod=None, plan=None, eksik=[])}
    if bist:
        oy, son_ = float(h["ATR"].iloc[-1]), float(x["Close"].iloc[-1])
        m = None
        if oy < 2 * fiyat_adimi(son_):                                          # günlük oynama bir iki kademe: seviye, stop ve hedef anlamsız olur
            m = "Hisse çok az oynuyor: günlük hareketi fiyat adımına yakın, seviye ve plan üretilemez."
        elif oy > .15 * son_:                                                   # günlük sınır %10: bu kadar oynama ancak haftalarca taban ya da tavan yapmış hissede, eski fiyattan kalır (RALYH, IEYHO)
            m = f"Fiyat son haftalarda olağan dışı sert değişti; günlük oynama ölçüsü eski fiyattan kalma (%{100 * oy / son_:.0f}). Seviye, stop ve hedef güvenilir hesaplanamaz."
        if m:
            return {**temel, "gecerli": False, "karar": dict(karar="VERİ YETERSİZ", etiket="VERİ YETERSİZ", kanitli=None, **{"not": ""}, neden=m, kod=None, plan=None, eksik=[])}
    o, once = teknik.oku(h), teknik.oku(h, len(h) - 2)
    a = {**temel, "gecerli": True, "x": h, "okuma": o, "tarih": o["tarih"], "fiyat": o["fiyat"], "endeks": e, "puanlar": puanlar or {}}
    a["temettu"] = _guvenli("Temettü", ht, lambda: veri_motoru.temettuler(gunluk, x.index[-1]), [])
    xt = veri_motoru.temettulu(x, a["temettu"])                                # yalnız endeksle kıyasta kullanılır; seviyeler ekrandaki fiyattan
    a["yapi"] = yapi.oku(x)
    a["trend"], a["oynaklik"] = gucler.trend(x), gucler.oynaklik(x)
    a["rejim"] = rejim.belirle(o["ana"], o["kisa"], a["trend"], a["yapi"], a["oynaklik"])
    a["trend"]["guc"] = a["rejim"]["trend_guc"]                                  # bütün metinler aynı sözü okur
    a["momentum"] = gucler.momentum(x, o["ana"])
    a["hacim"] = gucler.hacim(x, vr["hacim_var"])
    a["goreli"] = _guvenli("Göreli güç", ht, lambda: gucler.goreli(xt, e, sektor_kapanis, sektor_endeks), dict(oy=None, var=False))
    a["zaman"] = zaman.oku(x, saatlik)
    a["zaman"]["ayrim"] = _ayrim(a)
    vr["capraz"] = _guvenli("Veri karşılaştırması", ht, lambda: veri_motoru.capraz(x, saatlik) if pz["endeks"] or pz["kod"] == "kripto" else None, None)       # ons altında gün sınırı farklıdır, karşılaştırılmaz
    if vr["capraz"] and vr["capraz"]["gun"] - vr["capraz"]["uyusan"] > 2:
        vr["notlar"].append("Günlük ve saatlik fiyatlar " + ", ".join(vr["capraz"]["kotu"][:3]) + " günlerinde uyuşmuyor; o günlerin seviyelerine temkinli bak.")
    a["profil"] = _guvenli("Hacim profili", ht, lambda: bolgeler.profil(x, saatlik=None if pz["kod"] == "kripto" else saatlik), None) if vr["hacim_var"] else None
    dip = x["Low"].tail(250).idxmin()
    a["vwap"] = _guvenli("Çapalı VWAP", ht, lambda: bolgeler.capali_vwap(x, dip), None) if vr["hacim_var"] else None
    a["likidite"] = _guvenli("Likidite", ht, lambda: bolgeler.likidite(x, o["atr"]), dict(ust=[], alt=[], supurme=None))
    a["smc"] = _guvenli("Akıllı para", ht, lambda: bolgeler.akilli_para(x, h["ATR"], a["yapi"]["gunluk"]["olaylar"]), None)
    a["formasyon"] = _guvenli("Formasyon", ht, lambda: formasyon.bul(x, o["atr"]), [])
    a["mum"] = _guvenli("Mum", ht, lambda: formasyon.mum(x, o["atr"]), None)
    a["seviyeler"] = seviye.harita(h, prof=a["profil"])
    a["icinde"] = seviye.icinde(a["seviyeler"]["direnc"], a["seviyeler"]["destek"], o["atr"])
    a["cizgiler"] = _guvenli("Trend çizgisi", ht, lambda: cizgi.oku(h, o["cizgi"]), {})
    if pz["kod"] == "abd" and o["atr"] < .005 * o["fiyat"]:                     # satın alma teklifiyle sabitlenen fiyat (PTC 30.12.2026: günde %0,4)
        vr["notlar"].append(f"Fiyat neredeyse sabit (günlük oynama %{S(100 * o['atr'] / o['fiyat'])}); satın alma teklifi olabilir. Seviye ve plan bu hâlde anlamlı değildir.")
    for b in a["seviyeler"]["direnc"] + a["seviyeler"]["destek"]:
        b["degme"], b["deginde"] = (olasilik.degme(b["atr_uzaklik"], b["yon"]), olasilik.deginde(b["sinif"], b["yon"])) if pz["olculdu"] else (None, None)
    a["yeni_taban"] = _guvenli("Yeni taban", ht, lambda: _yeni_taban(h, a["seviyeler"]["destek"]), None)
    a["bant"] = {g: piyasa.bant(x["Close"], g) for g in (5, 20) if pz["olculdu"] and olasilik.bant_gecti(g)}
    a["rotasyon"] = _guvenli("Rotasyon", ht, lambda: piyasa.rotasyon(xt["Close"], e["Close"]), None) if e is not None and len(e) > 70 else None
    a["risk"] = _guvenli("Beta", ht, lambda: piyasa.risk_ozeti(xt["Close"], e["Close"]), None) if e is not None and len(e) > 70 else None
    a["genislik"] = genislik
    a["puan"] = KR.motor_puani(puanlar or {})
    k = KR.karar(o, once, a["puan"])
    if vr["kalite"] == "zayıf" and k["karar"] == "AL":
        k = {**k, "karar": "BEKLE", "neden": "veri güvenilir değil", "eksik": ["veri güvenilir değil"]}
    if temel["canli"] and k["karar"] == "AL":                                        # sinyal yalnız günlük kapanışta oluşur; gün içinde şart gelip gidebilir
        k = {**k, "karar": "BEKLE", "kod": None, "plan": None, "neden": "alım şartı şu an sağlanıyor ama gün böyle kapanmadan geçerli olmaz", "eksik": ["günlük kapanış"]}
    a["karar"] = _etiketle(k)
    a["kanit"] = _kanit(dict(yapi=_yapi_oyu(a["yapi"]), trend=a["trend"]["oy"], momentum=a["momentum"]["oy"], hacim=a["hacim"]["oy"], goreli=a["goreli"]["oy"]), a["rejim"]["agirlik"])
    a["islem"] = _islem(x, o["fiyat"], bist, sembol, bool(temel["canli"]))
    a["dun_yer"] = once["plan"]["cekilme"]["giris"] if once["plan"].get("cekilme") else None      # şart hep DÜNKÜ yere göre aranır (karar.tetik)
    a["senaryo"] = _senaryolar(a)
    a["senaryo"]["yakin"] = _guvenli("Yakın geri çekilme", ht, lambda: _yakin_plan(a), None)
    a["gecersizlik"], a["eksik"], a["celiski"] = _gorus(a), _eksik(a), _celiskiler(a)
    a["birincil"], a["ikincil"], a["yollar"] = _yollar(a)
    yk = a["senaryo"]["yakin"]
    if yk:                                                                      # yalnız grafikte seçilebilen ek yol; birincil senaryo değişmez
        cal = yk["son_calisti"]
        a["yollar"]["yakin"] = _yol(1, "calisan" if cal else "cekilme", yk["ad"], f"ertesi açılış {F(yk['giris_ust'])} üstünde değilse" if cal else _iner(yk['tetik'], a, yk), yk["tetik"], [yk["h1"], yk["h2"]], yk["stop"], -1, yk)
    a["sebep"] = _guvenli("Alım sebepleri", ht, lambda: sebep.bugun(h, e), None) if pz["olculdu"] and vr["hacim_var"] else None      # 200 günlük ortalamaya bakmaz; kararı değiştirmez (PLAN.md 64)
    a["guclu"] = _guvenli("Güçlü destek", ht, lambda: destek_donus.bugun(h, None if e is None else e["Close"]), None) if pz["olculdu"] else None      # gözlem; kararı ve planı değiştirmez (PLAN.md 65)
    a["anlik"] = _anlik(a)
    a["anlam"] = anlam.kur(a)                                                    # bütün metinler anlamı buradan okur
    if a["karar"]["neden"] == "alım yeri henüz çalışmadı" and not a["anlam"]["planlar"]:      # karar aynı, neden doğru yazılır: ortada beklenecek bir yer yok (BIMAS 25.12.2026: başlık "çalışmadı", kısa plan "yok" diyordu)
        a["karar"]["neden"] = "kazancı riskine değen bir alım yeri yok"
    if a["karar"]["karar"] == "AL" and not a["anlam"]["planlar"]:                # şart geldi ama ilk satış yeri riske değmiyor: plan yazılmaz, başlık da bunu söyler
        a["karar"]["neden"] = "alım şartı geldi ama ilk satış yeri çok yakın, trade'e değmez"
    if a["karar"]["neden"] == "kazanç yeri riske göre dar":                    # hangi yer dar? Bugün gelen kırılımın yeri; Plan'daki yeni yerle karışmasın (BIMAS 29.12.2026: başlık "dar", Plan "1 TL riske 2,7 TL" diyordu)
        ne = "kırılım" if a["karar"]["kod"] == "yukari" else "destekten dönüş"
        # Plan bölümü yeni bir yer yazıyorsa "bu fiyattan dar" sözü onunla çelişir gibi durur (BIMAS 29.12.2026: Plan "şimdi alınırsa 1 TL riske 2,5 TL" diyordu)
        a["karar"]["neden"] = f"{ne} için geç, yeni yer bekleniyor" if a["anlam"]["trade"] else f"{ne} var ama bu fiyattan kazanç yeri dar"
    return a
