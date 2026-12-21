"""Önceki kapanış planını bugünkü mumla karşılaştırır. İşlem emri üretmez."""
from math import isfinite
from types import SimpleNamespace

import numpy as np

from analiz_motoru import RO_MIN, net_ro, yuvarla
from tepki_motoru import TETIK_HACIM


def f(v):
    return f"{v:.2f}".replace(".",",")


def teyit(p, mum, hacim):
    """Seviye dünkü planındır. Hacim karşılaştırması bugünü içermez."""
    o,h,l,c = (yuvarla(mum[k]) for k in ("Open","High","Low","Close"))
    g = p["giris"]
    if any(v is None or v<=0 for v in (o,h,l,c)) or not l<=min(o,c)<=max(o,c)<=h:
        return "eksik","Günlük mum geçersiz."
    if c<=p["stop"]:
        return "iptal","Kapanış stop seviyesinde veya altında."
    if p["kod"]=="tetik":
        if c<=g:
            if h>g:
                return "geri_dondu",f"{f(g)} TL gün içinde geçildi ama kapanışta korunamadı."
            return "bekliyor",f"{f(g)} TL üzerinde kapanış olmadı."
        if hacim is None or not isfinite(hacim) or hacim<=0:
            return "eksik","Kapanış eşiği aşıldı. Hacim doğrulanamadı."
        if hacim<TETIK_HACIM:
            return "hacim",f"Fiyat geçti ama hacim {f(hacim)} kat. Gereken {f(TETIK_HACIM)} kat."
    else:
        if c<p["bolge_alt"]:
            return "iptal",f"Destek bandının altında kapanış ({f(c)} TL)."
        if l>g:
            return "bekliyor",f"Günlük dip {f(l)} TL. {f(g)} TL desteğine temas yok."
        if c<=g or c<=o:
            return "zayif",f"Temas var. Hem {f(g)} TL hem açılış üzerinde kapanış aranıyor."
    if c>=p["ilk"]:
        return "gec",f"İlk engel {f(p['ilk'])} TL kapanışta zaten aşıldı veya görüldü."
    return "teyit","Fiyat ve hacim koşulları gerçekleşti." if p["kod"]=="tetik" else "Desteğe temas sonrası yeşil kapanış bölgenin üzerinde."


def acilis(p, fiyat):
    """Sadece teyit edilmiş senaryolarda açılış hassasiyeti."""
    x = yuvarla(fiyat)
    if x is None or x<=0:
        return dict(fiyat=None,oran=None,metin="Fiyat geçersiz")
    oran = None
    if x<=p["stop"]:
        durum = "Stop geçildi"
    elif x<p["giris"]:
        durum = "Eşik kaybedildi"
    elif x>=p["ilk"]:
        durum = "İlk engel geçildi"
    else:
        oran = net_ro(x,p["stop"],p["ilk"])
        if oran is None or oran<=0:
            durum = "Masraf karşılanmıyor"
        else:
            durum = "Oran düşük" if oran<RO_MIN else "Oran eşiği sağlandı"
    return dict(fiyat=x,oran=oran,metin=durum)


def prova(p,c,gecmis):
    satir = []
    oranlar = (gecmis or {}).get("oran",[])
    if len(oranlar)==120 and np.isfinite(oranlar).all() and min(oranlar)>0:
        alt,ust = np.quantile(oranlar,[.1,.9])
        satir.append(dict(ad="Alt %10 sınırı",**acilis(p,c*alt)))
        satir.append(dict(ad="Üst %10 sınırı",**acilis(p,c*ust)))
    satir.insert(0,dict(ad="Kapanışla aynı",**acilis(p,c)))
    return satir


def takip(a,x,endeks):
    from analiz_motoru import _atr, seviyeler, sec_seviyeler, hacim_oynaklik
    from tepki_motoru import kisa_vade
    from trader_teknik import harita
    if len(x)<121 or endeks is None or "Volume" not in x:
        return None
    e = endeks.loc[:a.tarih]
    if len(e)<222 or not x.index[-22:].equals(e.index[-22:]):
        return dict(neden="Son 22 seansta hisse ve endeks takvimi eşleşmiyor.",planlar=[])
    if not np.isfinite(e.Close.tail(22).to_numpy(float)).all():
        return dict(neden="Endeks kapanışları eksik.",planlar=[])
    once = x.iloc[:-1]
    tarih = once.index[-1]
    sonuc = dict(kaynak=str(tarih.date()),gun=str(a.tarih.date()),planlar=[],
                 hacim=a.hacim.get("hacim_orani"),kapanis=yuvarla(a.fiyat),
                 karar=a.karar["giris"],gerekce=(a.karar.get("nedenler") or [""])[0])
    for u in a.uyarilar:
        if u["tur"]=="basarisiz_yukari" and u.get("seviye") and sonuc["karar"]=="UZAK DUR":
            sonuc["gerekce"]=u["metin"]
            if a.fiyat>u["seviye"]:
                sonuc["gerekce"]+=f" Son kapanış yeniden {f(u['seviye'])} TL üzerinde."
            break
    from acilis_riski import gecmis
    acilislar = gecmis(x,endeks)
    son = once.iloc[-1]
    atr = float(_atr(once).iloc[-1])
    if not isfinite(atr) or atr<=0 or not np.isfinite(son[["Open","High","Low","Close"]].to_numpy(float)).all():
        return dict(sonuc,neden="Önceki seans için geçerli veri yok.")
    bl = seviyeler(once,atr,True)
    sv = sec_seviyeler(bl,float(son.Close),atr)
    oran = hacim_oynaklik(once,atr).get("hacim_orani")
    dun = SimpleNamespace(sembol=a.sembol,tarih=tarih,fiyat=float(son.Close),seviyeler=sv,
                          veri={"yeterli":True},kisa_vade=kisa_vade(once,atr,bl,oran,True))
    _,_,_,planlar = harita(dun)
    if sonuc["hacim"] is not None and not isfinite(sonuc["hacim"]):
        sonuc["hacim"]=None
    for p in planlar.values():
        kod,metin = teyit(p,x.iloc[-1],a.hacim.get("hacim_orani"))
        satir = dict(tur=p["tur"],giris=p["giris"],stop=p["stop"],ilk=p["ilk"],
                     tavan=p["tavan"],kod=kod,metin=metin,prova=[])
        if kod=="teyit":
            satir["prova"] = prova(p,a.fiyat,acilislar)
            if p["tavan"] is None or p["tavan"]<p["giris"]:
                satir["metin"] += " Teyit seviyesinde bile ilk engele net oran yetersiz."
        sonuc["planlar"].append(satir)
    if not sonuc["planlar"]:
        sonuc["neden"]="Önceki kapanışta iki hedefli izleme planı yoktu."
    return sonuc
