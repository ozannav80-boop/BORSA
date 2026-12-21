"""Kapanış grafiğinin tek veri kaynağı. Yalnızca seçilen tarihe kadar bilinen bilgiler."""
import math
import numpy as np
import pandas as pd

import analiz_motoru as motor
from analist import planlar
import kisa_vade_grafik as kv
from gostergeler import macd, rsi
from seviyeler import _pivotlar
from piyasa_yapisi import GUN_N, haftalik_veri, HAFTA_N


def fiyat(p):
    return motor.yuvarla(p, True) if pd.notna(p) and math.isfinite(p) else None


def gun(t):
    return pd.Timestamp(t).strftime("%Y-%m-%d")


def _f(p):
    return f"{p:.2f}".replace(".", ",") if p is not None and np.isfinite(p) else "—"


def _seri(x, para=False):
    return [dict(time=gun(t), value=fiyat(v) if para else float(v))
            for t,v in x.tail(500).items() if pd.notna(v) and math.isfinite(v)]


def _gelismis(x, a):
    h,l,c,v = x.High,x.Low,x.Close,x.Volume
    tep,dip = _pivotlar(h.to_numpy(),l.to_numpy(),GUN_N)
    isaret = []
    for ad,idx,seri in (("tepe",tep,h),("dip",dip,l)):
        if len(idx)>1:
            i,j=idx[-1],idx[-2]
            yon = "Yükselen" if seri.iloc[i]>seri.iloc[j] else "Alçalan" if seri.iloc[i]<seri.iloc[j] else "Eşit"
            isaret.append(dict(time=gun(x.index[i]),p=fiyat(seri.iloc[i]),ad=yon+" "+ad,
                               teyit=gun(x.index[i+GUN_N]),ust=ad=="tepe"))
    avwap,cap = [],None
    tip=(h+l+c)/3
    if len(dip):
        i=dip[-1]
        cap=gun(x.index[i])
        vol=v.iloc[i:]
        if vol.notna().all() and (vol>=0).all():
            avwap=_seri(((tip.iloc[i:]*vol).cumsum()/vol.cumsum().replace(0,np.nan)).iloc[GUN_N:],True)
    profil,poc=[],None
    if len(x)>=120 and v.tail(120).notna().all() and v.tail(120).min()>=0 and v.tail(120).sum()>0 and h.tail(120).max()>l.tail(120).min():
        agir,kenar=np.histogram(tip.tail(120),bins=30,range=(l.tail(120).min(),h.tail(120).max()),weights=v.tail(120))
        profil=[dict(p=fiyat(p),w=float(w/agir.max())) for p,w in zip((kenar[1:]+kenar[:-1])/2,agir)]
        poc=profil[int(agir.argmax())]["p"]
    w=haftalik_veri(x)
    wt,wd=_pivotlar(w.High.to_numpy(),w.Low.to_numpy(),HAFTA_N)
    haftalik=[]
    for ad,idx,seri,isaret_yon in [("Haftalık destek",wd,w.Low,-1),("Haftalık direnç",wt,w.High,1)]:
        aday=[i for i in idx if (seri.iloc[i]-a.fiyat)*isaret_yon>0]
        if aday:
            i=min(aday,key=lambda j:abs(seri.iloc[j]-a.fiyat))
            haftalik.append(dict(ad=ad,p=fiyat(seri.iloc[i]),time=gun(w.index[i])))
    bosluk=[]
    # Birbirini izleyen iki seansın uçları. Sonraki kısmi dolum sınırı daraltır.
    y=x.tail(500)
    hi,lo=y.High.to_numpy(),y.Low.to_numpy()
    enaz=np.minimum.accumulate(lo[::-1])[::-1]
    encok=np.maximum.accumulate(hi[::-1])[::-1]
    for i in range(1,len(y)):
        if hi[i-1]<enaz[i]:
            alt,ust=hi[i-1],enaz[i]
        elif lo[i-1]>encok[i]:
            alt,ust=encok[i],lo[i-1]
        else:
            continue
        if fiyat(alt)<fiyat(ust):
            bosluk.append(dict(time=gun(y.index[i]),alt=fiyat(alt),ust=fiyat(ust)))
    from piyasa_yapisi import olaylar as yapi_olaylari
    olaylar=[]
    for vade in ("gunluk","haftalik"):
        olaylar.extend(z for z in yapi_olaylari(x,vade)[0] if z["tur"] in ("BOS","CHoCH"))
    olay=None
    if olaylar:
        z=max(olaylar,key=lambda r:r["tarih"])
        # Motorun tek fiyat düzeltmesini grafikte de koru.
        z=next((o for o in a.yapi["grafik"] if o["tarih"]==z["tarih"] and o["vade"]==z["vade"] and o["tur"]==z["tur"]),z)
        olay=dict(ad=z["tur"]+(" ↑" if z["yon"]==1 else " ↓"),time=gun(z["tarih"]),
                  bas=gun(z["pivot_tarih"]),p=fiyat(z["seviye"]))
    tarihler=[]
    for k,ad in (("bilanco","Bilanço"),("temettu","Temettü")):
        if a.baglam.get(k) and gun(x.index[0])<=gun(a.baglam[k])<=gun(a.tarih):
            ix=x.index.searchsorted(pd.Timestamp(gun(a.baglam[k])))
            tarihler.append(dict(time=gun(x.index[ix]),tarih=gun(a.baglam[k]),ad=ad))
    return dict(avwap=avwap,cap=cap,profil=profil,poc=poc,haftalik=haftalik,
                bosluk=bosluk,isaret=isaret,olay=olay,tarihler=tarihler,
                onceki=[fiyat(h.iloc[-2]),fiyat(l.iloc[-2])])


def grupla(cizgiler,atr):
    """Öncelikli fiyat sabit kalır. Yakın rolleri ve tüm değerleri aynı etikette tut."""
    gruplar=[]
    for z in cizgiler:
        yakin=min(gruplar,key=lambda g:abs(z["p"]-g["p"]),default=None)
        if yakin and (len(gruplar)>=5 or abs(z["p"]-yakin["p"])<.35*atr or z["p"]==yakin["p"]):
            yakin["uyeler"].append(z)
        else:
            gruplar.append({"p":z["p"],"uyeler":[z]})
    return sorted(gruplar,key=lambda g:-g["p"])


def hazirla(a,d,endeks,gun_sayisi=42):
    x=motor.kurusla(motor.kes(motor.naif(d),a.tarih))   # motorla aynı kuruş yuvarlaması
    gun_sayisi=max(2,min(gun_sayisi,500))
    if not a.sembol.endswith(".IS") or len(x)<2 or x.index[-1]!=a.tarih or not x.index.is_unique or not x.index.is_monotonic_increasing:
        raise ValueError("Günlük BIST verisi ile analiz tarihi eşleşmiyor.")
    if len(x) and fiyat(x.Close.iloc[-1]) != fiyat(a.fiyat):
        raise ValueError("Fiyat ile analiz kapanışı farklı.")
    if "Volume" not in x:
        x["Volume"]=np.nan
    c=x.Close
    hatlar=kv.bantlar(c)
    r=rsi(c)
    mac,sinyal,hist=macd(c)
    e=motor.kes(motor.naif(endeks),a.tarih)
    ec=e.Close.reindex(c.index) if e is not None and e.index.is_unique else pd.Series(np.nan,index=c.index)
    rs=c/ec.where(ec>0)
    vol=x.Volume.where(x.Volume>=0)
    oran=a.hacim.get("hacim_orani")
    if oran is not None and not math.isfinite(oran):
        oran=None
    sir=a.guc.get("sira")
    sira=f"{sir}/{a.guc['adet']}" if sir and a.sembol in motor.bist50() else "—"
    s=a.seviyeler
    from trader_teknik import analiz as trader_analizi
    trader=trader_analizi(a,x,e)
    ciz=list(trader["ana"])
    tetik=trader["tetik"]
    if tetik:
        ciz.append(dict(kod="tetik",p=tetik,neden="Kısa vade kırılım takibi. Günlük kapanış ve hacim aranır."))
    if a.karar.get("iptal_kisa"):
        ciz.append(dict(kod="iptal",p=fiyat(a.karar["iptal_kisa"]),neden="Altında günlük kapanış kısa vadeli görünümü bozar."))
    senaryolar={k:dict(v) for k,v in trader["senaryolar"].items()}
    plan=senaryolar.get("tetik") or senaryolar.get("tepki")
    ana_ciz=ciz.copy()
    ara=trader["ara"]
    ciz.extend(ara)
    degerler=[dict(kod="bilgi",ad=ad,p=fiyat(v.iloc[-1])) for ad,v in hatlar.items() if pd.notna(v.iloc[-1])]
    ds=x.tail(gun_sayisi)
    alt,ust=fiyat(ds.Low.min()-a.atr*.55),fiyat(ds.High.max()+a.atr*.55)
    for sen in senaryolar.values():
        tepe=max(ust,sen["h2"])
        taban=min(alt,sen["stop"])
        sen.update(alt=taban,ust=fiyat(tepe+(tepe-taban)*.05))
    dis=[z for z in ciz if z.get("alt",z["p"])>ust or z.get("ust",z["p"])<alt]
    notlar=["Ölçek dışında · "+(_f(z["alt"])+"–"+_f(z["ust"]) if "alt" in z else _f(z["p"])) for z in dis]
    vade={"yukselis":"Yükseliş","dusus":"Düşüş","yatay":"Yatay"}
    piy=a.piyasa
    durum="—" if not piy.get("sma200") else ("üstünde" if piy["endeks"]>piy["sma200"] else "altında" if piy["endeks"]<piy["sma200"] else "üzerinde")
    hacim="Bugün "+_f(oran)+" kat" if oran is not None else "Hacim verisi yok"
    kir=any(z["kod"]=="yukari" and z["tarih"]==a.tarih.strftime("%d.%m.%Y") for z in (getattr(a,"seviye_takibi",None) or {}).get("olaylar",[]))
    kir=kir or bool(tetik and c.iloc[-2]<=tetik<c.iloc[-1]) or bool(c.iloc[-1]>x.High.iloc[-21:-1].max())
    if kir and (oran is None or oran<motor.KIRILIM_HACIM):
        hacim+=" · Kırılımda hacim teyidi yok"
    rson=r.iloc[-1]
    rsmet="Oran için veri eksik"
    if len(rs)>20 and np.isfinite(rs.iloc[[-21,-1]]).all():
        fark=100*(rs.iloc[-1]/rs.iloc[-21]-1)
        rsmet="20 seansta %"+_f(fark)+" · "+("Endeksten güçlü" if fark>0 else "Endeksten zayıf" if fark<0 else "Endeksle aynı")
    aday = next((b for b in s["destekler"] if b["guclu"]),None)
    aciklama=[]
    if aday:
        aciklama.append("Destek "+_f(fiyat(aday["alt"]))+"–"+_f(fiyat(aday["ust"]))+" TL. Üst sınır üzerinde güçlü kapanış aranır.")
    if tetik:
        satici_ust=fiyat(s["direncler"][0]["ust"]) if s["direncler"] else None
        aciklama.append(_f(tetik)+" TL üzerinde en az "+_f(motor.KIRILIM_HACIM)+" kat hacimli kapanış izlenir."
                         +(" Satıcı bölgesi "+_f(satici_ust)+" TL’ye kadar sürüyor." if satici_ust and satici_ust>tetik else ""))
    if a.karar.get("iptal_kisa"):
        aciklama.append(_f(fiyat(a.karar["iptal_kisa"]))+" TL altındaki günlük kapanış kısa vadeli senaryoyu bozar.")
    mesaj=[hacim,_f(rson)+" · "+("50 üstü" if rson>50 else "50 altı" if rson<50 else "Nötr"),
           _f(hist.iloc[-1])+" · "+("İvme artıyor" if hist.iloc[-1]>hist.iloc[-2] else "İvme azalıyor" if hist.iloc[-1]<hist.iloc[-2] else "Değişmedi"),rsmet]
    mum=[dict(time=gun(t),open=fiyat(o),high=fiyat(h),low=fiyat(l),close=fiyat(k))
         for t,o,h,l,k in x[["Open","High","Low","Close"]].tail(500).itertuples(name=None)]
    if any(None in z.values() for z in mum):
        raise ValueError("Eksik fiyat nedeniyle grafik oluşturulamadı.")
    if not np.isfinite(rson):
        mesaj[1]="Geçerli RSI verisi yok"
    saat=None
    if a.sembol[:-3].isalnum():
        for kok in (motor.ONBELLEK_CANLI,motor.ONBELLEK):
            yol=kok/(a.sembol[:-3]+"_IS_60m.parquet")
            if yol.exists():
                saat=motor._oku(yol)
                if saat is not None and not saat.empty:
                    break
    kisa=dict(trader["kisa"])
    kisa["notlar"]=list(kisa["notlar"])
    kisa["notlar"].insert(-1,kv.saatlik(x,saat))
    if np.isfinite(mac.iloc[-1]) and np.isfinite(sinyal.iloc[-1]):
        taraf="üstünde" if mac.iloc[-1]>sinyal.iloc[-1] else "altında" if mac.iloc[-1]<sinyal.iloc[-1] else "ile aynı"
        sifir="pozitif" if mac.iloc[-1]>0 else "negatif" if mac.iloc[-1]<0 else "sıfır"
        kisa["yorum"]=f"Sinyal {taraf} · {sifir}" if taraf=="ile aynı" else f"Sinyalin {taraf} · {sifir}"
    kisa.update(rsiOrt=_seri(r.rolling(14).mean()),macd=_seri(mac),sinyal=_seri(sinyal),
                sade=grupla(ana_ciz+degerler,a.atr))
    from islem_kalitesi import seriler
    kanal=seriler(x)
    bant={k:_seri(kanal[k].where(kanal[k]>0),True) for k in ("kama","ust","alt")}
    return dict(kaufman=bant,ozet=trader.get("ozet"),kontrol=trader.get('kontrol'),kisa=kisa,senaryolar=senaryolar,esik=trader['esik'],kod=a.sembol[:-3],tarih=gun(a.tarih),fiyat=fiyat(a.fiyat),degisim=100*a.gun["degisim"],
                atr=100*a.atr/a.fiyat,oran=oran,sira=sira,liste=gun(a.guc["liste_tarihi"]) if sir else None,
                piyasa=durum,yon=[vade.get(a.yapi[k]["yon"],"—") for k in ("gunluk","haftalik")],
                karar=a.karar["giris"],mum=mum,hatlar={k:_seri(v,True) for k,v in hatlar.items()},
                hacim=_seri(vol),ortalama=_seri(vol.rolling(20).mean()),rsi=_seri(r),hist=_seri(hist),rs=_seri(rs),
                mesaj=mesaj,aciklama=aciklama,uyari=kir and (oran is None or oran<motor.KIRILIM_HACIM),
                ciz=ciz,etiketler=grupla(ciz+degerler,a.atr),dis=dis,notlar=notlar,alt=alt,ust=ust,plan=plan,
                gelismis=_gelismis(x,a),gun=min(len(mum),gun_sayisi))
