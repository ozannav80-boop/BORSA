"""Günlük kapanışta kısa vadeli grafik için gözlemler. Karar üretmez."""
import math
import numpy as np
import pandas as pd

from analiz_motoru import net_ro, yuvarla, RO_MIN
from gostergeler import bollinger


def bantlar(c):
    """Her pencereyi ayrı hesapla. Uzak geçmişteki ölçek değişimi bugüne taşınmaz."""
    x = c.tail(700).astype(float)
    ort,ust,alt = bollinger(x)
    return {"SMA 20":ort, "SMA 50":x.rolling(50).mean(), "SMA 200":x.rolling(200).mean(),
            "BB üst":ust, "BB alt":alt}


def fmt(p):
    return f"{p:.2f}".replace(".",",")


def ara_bolgeler(a, ana):
    """Yalnızca kapanış ile ilk ana bölge arasındaki en yakın, ayrık kısa vade bandı."""
    kapanis = yuvarla(a.fiyat)
    bolgeler = (a.kisa_vade or {}).get("bolgeler",{})
    sonuc = []
    for yon, rol, kod in (("ust","satici","ara_direnc"),("alt","alim","ara_destek")):
        ana_bant = next((z for z in ana if z["kod"]==rol),None)
        uygun = []
        for b in bolgeler.get(yon,[]):
            alt,ust = yuvarla(b["alt"]),yuvarla(b["ust"])
            if alt is None or ust is None or not 0 < alt <= ust:
                continue
            if yon=="ust":
                if alt<=kapanis or (ana_bant and ust>=ana_bant["alt"]):
                    continue
                mesafe = alt-kapanis
            else:
                if ust>=kapanis or (ana_bant and alt<=ana_bant["ust"]):
                    continue
                mesafe = kapanis-ust
            uygun.append(dict(kod=kod,alt=alt,ust=ust,p=yuvarla(b["orta"]),
                               mesafe=100*mesafe/kapanis,guclu=bool(b["guclu"]),
                               neden=b["neden"],tarih=a.tarih.strftime("%d.%m.%Y")))
        if uygun:
            sonuc.append(min(uygun,key=lambda z:z["mesafe"]))
    return sonuc


def saatlik(x, saat):
    """Son günlük mum ile uyumsuz veya tarihi geçmiş saatlik veriyi kullanma."""
    if saat is None or saat.empty or not {"High","Low","Close","Volume"}.issubset(saat):
        return "60 dk verisi yok."
    t = pd.Timestamp(x.index[-1]).normalize()
    idx = pd.DatetimeIndex(saat.index)
    if idx.tz is not None:
        idx = idx.tz_convert("Europe/Istanbul").tz_localize(None)
    g = saat.loc[idx.normalize()==t]
    if g.empty:
        return "60 dk · Bu seansa ait veri yok."
    if (len(g)<2 or not g.index.is_unique or not g.index.is_monotonic_increasing
            or (g.index.to_series().diff().dropna()>pd.Timedelta(hours=1)).any()):
        return "60 dk · Seans verisi eksik."
    v = g[["High","Low","Close","Volume"]].to_numpy(float)
    h,l,c,vol = v.T
    if (not np.isfinite(v).all() or (l<=0).any() or (vol<0).any() or not vol.sum()
            or (l>c).any() or (h<c).any()
            or any(yuvarla(p)!=yuvarla(q) for p,q in
                   [(h.max(),x.High.iloc[-1]),(l.min(),x.Low.iloc[-1]),(c[-1],x.Close.iloc[-1])])):
        return "60 dk · Günlük mumla doğrulanamadı."
    maliyet = yuvarla(np.average((h+l+c)/3,weights=vol))
    son = yuvarla(c[-1])
    taraf = "üstünde" if son>maliyet else "altında" if son<maliyet else "seviyesinde"
    return f"60 dk · Kapanış, hacim ağırlıklı ortalama fiyatın ({fmt(maliyet)} TL) {taraf}."


def degerlendir(a, x, ana, ara, planlar, saat=None):
    fiyat = yuvarla(a.fiyat)
    bant = next((b for b in ara if b["kod"]=="ara_direnc"),None)
    engeller = [yuvarla(z["alt"]) for z in a.seviyeler["hepsi"] if yuvarla(z["alt"])>fiyat]
    engeller.extend(b["alt"] for b in ara if b["kod"]=="ara_direnc")
    ilk = min(engeller,default=None)
    bilgiler = []
    if ilk:
        bilgiler.append(("İlk engel",fmt(ilk)+" TL · %"+fmt(100*(ilk-fiyat)/fiyat)))
    if bant:
        bilgiler.append(("Ara direnç",fmt(bant["alt"])+"–"+fmt(bant["ust"])))
    ana_direnc = next((z for z in ana if z["kod"]=="satici"),None)
    if ana_direnc:
        bilgiler.append(("Ana direnç",fmt(ana_direnc["alt"])+"–"+fmt(ana_direnc["ust"])))
    notlar = []
    for b in ara:
        ad = "Ara direnç" if b["kod"]=="ara_direnc" else "Ara destek"
        guc = "güçlü" if b["guclu"] else "zayıf"
        notlar.append(f"{ad} {fmt(b['alt'])}–{fmt(b['ust'])} TL ({guc}). Dayanak · {b['neden']}.")
    if bant and ana_direnc:
        notlar.append(f"{fmt(bant['ust'])} TL üstünde kapanış ara bölgeyi aşar. Ana direnç {fmt(ana_direnc['alt'])} TL'de başlar.")
    if len(x)>=2:
        dun = x.iloc[-2]
        tepe,dip = yuvarla(dun.High),yuvarla(dun.Low)
        if tepe and dip:
            if fiyat>tepe:
                durum = "Kapanış dünkü zirveyi geçti."
            elif fiyat<dip:
                durum = "Kapanış dünkü dibin altında."
            elif yuvarla(x.High.iloc[-1])>tepe:
                durum = "Dünkü zirve gün içinde geçildi ama üstünde kapanış olmadı."
            else:
                durum = "Kapanış dünkü aralığın içinde."
            notlar.append(f"Önceki gün {fmt(dip)}–{fmt(tepe)} TL. {durum}")
    if ilk and ilk-fiyat < a.atr:
        notlar.append("İlk engele kalan mesafe, son 14 seansın ortalama günlük fiyat aralığından küçük.")
    for k,ad in (("tepki","Tepki"),("tetik","Kırılım")):
        p = planlar.get(k)
        if not p or not all(p.get(a) for a in ("giris","zarar_kes","ilk")):
            continue
        g,z,h = (yuvarla(p[a]) for a in ("giris","zarar_kes","ilk"))
        if not z<g<h:
            continue
        h = min([h]+[b["alt"] for b in ara if b["kod"]=="ara_direnc" and g<b["alt"]])
        ro = net_ro(g,z,h)
        if ro is None or not math.isfinite(ro):
            continue
        sinir = " Eşiğin altında." if ro<RO_MIN else ""
        notlar.append(f"{ad} senaryosu · {p['sart']} izlenir. Örnek giriş {fmt(g)}, stop {fmt(z)}, ilk engel {fmt(h)} TL. İlk engele net getiri/risk {fmt(ro)} (eşik {fmt(RO_MIN)}).{sinir}")
    notlar.append(saatlik(x,saat))
    notlar.append("Gözlem · Kapanış teyidinden sonra en erken ertesi açılış değerlendirilir. Açılış fiyatı değişirse oran da değişir.")
    return dict(bilgiler=bilgiler,notlar=notlar,ilk=ilk)
