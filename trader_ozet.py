"""Kısa işlem özeti. Kararı ve seviye gücünü değiştirmez."""
from math import isfinite
from analiz_motoru import yuvarla, KIRILIM_HACIM, RO_MIN, net_ro


def f(x):
    return f"{x:.2f}".replace(".", ",")


def aralik(alt,ust):
    return f(alt) if alt==ust else f(alt)+"–"+f(ust)


def seviyeler(a,ara,yon):
    """Ana haritada ilk güçlü seviye ve ondan önceki engel öncelikli."""
    destek = yon=="alt"
    fiyat = yuvarla(a.fiyat)
    aday = []
    kisa = (a.kisa_vade or {}).get("bolgeler",{}).get(yon,[])   # aradaki kısa vade bölgeleri de: yakın destek/direnç atlanmasın
    for b in a.seviyeler["tum_"+yon]+[z for z in ara if z["kod"]==("ara_destek" if destek else "ara_direnc")]+kisa:
        lo,hi = yuvarla(b["alt"]),yuvarla(b["ust"])
        if not (lo and hi and 0<lo<=hi and (hi<fiyat if destek else lo>fiyat)):
            continue
        guc = "güçlü" if b["guclu"] else "zayıf"
        uzak = fiyat-hi if destek else lo-fiyat
        aday.append(dict(alt=lo,ust=hi,guclu=bool(b["guclu"]),uzak=uzak,
                         etiket=aralik(lo,hi)+f" ({guc})",neden=b["neden"],
                         atr=uzak/a.atr if a.atr>0 else None, yuzde=uzak*100/fiyat))
    aday.sort(key=lambda z:(z["uzak"],not z["guclu"]))
    sec=[]
    for b in aday:
        if any(b["alt"]<=z["ust"] and b["ust"]>=z["alt"] for z in sec):
            continue
        sec.append(b)
    guclu=next((b for b in sec if b["guclu"]),None)
    if guclu and guclu not in sec[:2]:
        return [sec[0],guclu],sec
    return sec[:2],sec


def neden(a, ilk, aktif):
    karar=a.karar["giris"]
    if karar=="UZAK DUR":
        if a.kurulum["tur"]=="basarisiz_kirilim":
            return "Son kırılım kalıcı olmadı."
        if all(a.yapi[k]["yon"]=="dusus" for k in ("gunluk","haftalik")):
            return "Günlük ve haftalık yön aşağı."
        return "Hem hisse hem piyasa zayıf."
    if karar=="ŞARTLAR TAMAM":
        return "Kapanış koşulları sağlandı. Açılışta risk yeniden kontrol edilmeli."
    if ilk and ilk["atr"] is not None and ilk["atr"]<.5:
        return f"İlk dirence sadece %{f(ilk['yuzde'])} var."
    if not aktif:
        kapilar=a.seviyeler["kapilar"]
        if any(kapilar[k].get("kod")=="dar" for k in ("kirilim","geri_cekilme")):
            return "İlk hedefe kadar kazanç alanı dar."
        return "Giriş için destek veya hedef koşulu eksik."
    eksik={s["ad"] for s in a.karar.get("sartlar",[]) if not s["tamam"]}
    if "Piyasa" in eksik:
        return "BIST 100 uzun vadeli ortalamasının altında."
    if "Hacim / onay" in eksik:
        return "Kapanış teyidi eksik."
    if "Yapı" in eksik:
        return "Trend henüz alımı desteklemiyor."
    return "Giriş koşulları henüz tamamlanmadı."


def temaslar(x,b):
    """Bugünkü bantta geçmiş temas kümeleri. Başarı veya gelecek tahmini değildir."""
    lo,hi=b["alt"],b["ust"]
    d=x.tail(80)
    if "Volume" not in d:
        d=d.assign(Volume=float("nan"))
    son=None
    sayi=0
    icinde=False
    for t,h,l,c,v in d.tail(60)[["High","Low","Close","Volume"]].itertuples(name=None):
        if not all(isfinite(u) for u in (h,l,c)) or not 0<l<=c<=h:
            icinde=False
            continue
        temas=l<=hi and h>=lo
        if temas:
            sayi+=int(not icinde)
            son=(t,c,v)
        icinde=temas
    b["temas"]=sayi
    if son:
        t,c,v=son
        taraf="üstünde" if c>hi else "altında" if c<lo else "içinde"
        b["son"]=f"{t:%d.%m.%Y} · Kapanış {f(yuvarla(c))} TL, bölgenin {taraf}."
        gecmis=d.Volume.loc[d.index<t].tail(20)
        if len(gecmis)==20 and (gecmis>0).all() and isfinite(v) and v>0:
            b["son"]+=f" Hacim {f(v/gecmis.mean())} kat."


def ozet(a,ara,senaryolar,x):
    fiyat=yuvarla(a.fiyat)
    destek,alt=seviyeler(a,ara,"alt")
    direnc,ust=seviyeler(a,ara,"ust")
    ilk=ust[0] if ust else None
    # Çok yakın tekil ilk engel satış satırında kalır. Yanındaki bant ayrıca gösterilir.
    if (len(ust)>1 and not ilk["guclu"] and ilk["alt"]==ilk["ust"]
            and ust[1]["alt"]-ilk["ust"]<.35*a.atr and ust[1]["alt"]<ust[1]["ust"]):
        direnc=[ust[1]]+[z for z in direnc if z["alt"]>ust[1]["ust"]][:1]
    for b in alt[:4]+ust[:4]+destek+direnc:
        if "temas" not in b:
            temaslar(x,b)
    k=a.karar
    aktif=a.seviyeler["kapilar"]["aktif"]
    karar=k["giris"]
    metin={"UZAK DUR":"ALINMAZ","BEKLE":"BEKLE",
           "ŞARTLAR TAMAM":"ALIM KOŞULLARI TAMAM"}.get(karar,karar)
    iptal=yuvarla(k.get("iptal_kisa"))
    izlenen=aktif if karar in ("BEKLE","ŞARTLAR TAMAM") else None
    alim="Uygun yer yok"
    satis=aralik(ilk["alt"],ilk["ust"]) if ilk else "Direnç yok"
    stop=None
    if izlenen:
        giris=yuvarla(izlenen["giris"])
        alim=f(giris)+(" · kırılım" if izlenen["ad"]=="kirilim" else " · tepki")
        satis=f(yuvarla(izlenen["hedef"]))
        stop=yuvarla(izlenen["zarar_kes"])
    yuk=None
    if ilk:
        bolge=direnc[0]
        takip=next((b for b in ust if b["alt"]>bolge["ust"]),None)
        yuk=f"{f(bolge['ust'])} üstünde kapanırsa "
        yuk+=f"{aralik(takip['alt'],takip['ust'])} izlenir." if takip else "yukarı hareket güçlenebilir."
    elif a.seviyeler.get("icinde"):
        yuk=f"{f(yuvarla(a.seviyeler['icinde']['ust']))} üstünde kapanırsa bölgeden çıkar."
    else:
        yuk="Üstte doğrulanmış hedef yok."
    if alt:
        esik=alt[0]["alt"]
        sonraki=next((b for b in alt[1:] if b["ust"]<esik),None)
        dus=f"{f(esik)} altında kapanırsa "
        if iptal and esik>iptal and (not sonraki or sonraki["ust"]<iptal):
            dus+=f"sıradaki kritik seviye {f(iptal)}."
        elif sonraki:
            dus+=f"{aralik(sonraki['alt'],sonraki['ust'])} gündeme gelir."
        else:
            dus+="destek kaybedilir."
    elif iptal:
        dus=f"{f(iptal)} altında kapanırsa kısa vadeli beklenti bozulur."
    else:
        dus="Doğrulanmış alt seviye yok."
    olumlu=senaryolar.get("tepki")
    ara_senaryo=None
    if izlenen and izlenen["ad"]=="kirilim" and not izlenen["onay"]:
        ara_senaryo=f"{f(giris)} üstünde en az {f(KIRILIM_HACIM)} kat hacimle kapanırsa {satis} gündeme gelir."
    elif olumlu and olumlu.get("bolge_alt") and olumlu["giris"]<fiyat:
        b=olumlu
        ara_senaryo=(f"{aralik(b['bolge_alt'],b['giris'])} test edilir, gün açılışın ve "
                     f"{f(b['giris'])} üstünde biterse {f(b['ilk'])} izlenir.")
    if not ara_senaryo and "tetik" in senaryolar:
        b=senaryolar["tetik"]
        if b["giris"]>=fiyat:
            ara_senaryo=f"{f(b['giris'])} üstünde en az {f(KIRILIM_HACIM)} kat hacimli kapanışta {f(b['ilk'])} izlenir."
    gerekce=neden(a,ilk,aktif)
    # İlk engeli atlayan planın maliyetli oranını ayrıca göster.
    risk=None
    if izlenen and stop:
        engel=min([yuvarla(izlenen["hedef"])]+[b["alt"] for b in ust if b["alt"]>giris])
        oran=net_ro(giris,stop,engel)
        if oran is not None and isfinite(oran):
            risk=dict(engel=engel,oran=oran)
            if oran<RO_MIN:
                gerekce=f"{f(engel)} ilk engel. Net getiri/risk {f(oran)} ile {f(RO_MIN)} eşiğinin altında."
            if engel<yuvarla(izlenen["hedef"]):
                satis=f(engel)+" → "+satis
                if izlenen["ad"]=="kirilim" and not izlenen["onay"]:
                    ara_senaryo=f"{f(giris)} üstünde en az {f(KIRILIM_HACIM)} kat hacimle kapanış aranır. {f(engel)} geçilirse {f(yuvarla(izlenen['hedef']))} izlenir."
            if oran<RO_MIN and karar=="ŞARTLAR TAMAM":
                metin="BEKLE · İlk engel yakın"
    return dict(karar=karar,kisa=metin,neden=gerekce,alim=alim,satis=satis,
                satis_ad="Satış hedefi" if izlenen else "Satış takibi",stop=stop,iptal=iptal,
                destek=destek,direnc=direnc,senaryo=[t for t in (yuk,dus,ara_senaryo) if t],
                destekler=alt[:4],direncler=ust[:4],risk=risk)


def satirlar(z):
    def yaz(k):
        return " · ".join(b["etiket"] for b in z[k]) or "Belirgin seviye yok"
    return ["Alım takibi · "+z["alim"], z["satis_ad"]+" · "+z["satis"],
            "Destek · "+yaz("destek"),"Direnç · "+yaz("direnc"),
            ("Plan stopu · "+f(z["stop"]) if z["stop"] else "Plan stopu yok")+
            (" · İptal "+f(z["iptal"])+" altı kapanış" if z["iptal"] else ""),
            z["kisa"]+" · "+z["neden"], *z["senaryo"]]
