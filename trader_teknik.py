"""BIST günlük kapanış analizi. Grafik ve diğer okuyucular için tek teknik çıktı."""
from analiz_motoru import net_ro, yuvarla, RO_MIN, en_fazla_giris, VARSAYILAN_SERMAYE, VARSAYILAN_RISK
from kisa_vade_grafik import ara_bolgeler, degerlendir
from analist import planlar


def harita(a):
    s = a.seviyeler
    ana = []
    for kod,liste in (("alim",s["destekler"][:1]),("satici",s["direncler"][:1]),
                      ("ikinci",s["direncler"][1:2])):
        if liste:
            b=liste[0]
            ana.append(dict(kod=kod,p=yuvarla(b["ana"]),alt=yuvarla(b["alt"]),
                            ust=yuvarla(b["ust"]),guclu=bool(b["guclu"]),neden=b["neden"]))
    ara = ara_bolgeler(a,ana)
    pl = planlar(a)
    senaryolar = {}
    from islem_kalitesi import boyut
    for kod,ad in (("tetik","Kırılım"),("tepki","Tepki")):
        p = pl.get(kod)
        if not p or not all(p.get(k) for k in ("giris","zarar_kes","hedef1","hedef2","ilk")):
            continue
        g,z,h1,h2,ilk = (yuvarla(p[k]) for k in ("giris","zarar_kes","hedef1","hedef2","ilk"))
        if not 0<z<g<h1<h2 or ilk<=g:
            continue
        ilk = min([ilk]+[b["alt"] for b in ara if b["kod"]=="ara_direnc" and g<b["alt"]])
        oran, on = net_ro(g,z,h1), net_ro(g,z,ilk)
        tavan = en_fazla_giris(z,ilk)
        lot = boyut(VARSAYILAN_SERMAYE,VARSAYILAN_SERMAYE*VARSAYILAN_RISK,g,z,ilk)
        senaryolar[kod] = dict(lot=lot["adet"] if lot else None,sermaye=VARSAYILAN_SERMAYE,risk=VARSAYILAN_SERMAYE*VARSAYILAN_RISK,kod=kod,bolge_alt=yuvarla((p.get("bolge") or {}).get("alt")),giris=g,stop=z,h1=h1,h2=h2,oran=oran,ilk=ilk,
                               ilk_oran=on, tur=ad, sart=p["sart"], tavan=tavan,
                               risk_pct=(g-z)*100/g,alan_pct=(ilk-g)*100/g,
                               dar=oran is None or oran<RO_MIN,
                               ilk_dar=on is None or on<RO_MIN)
    return ana,ara,pl,senaryolar


def analiz(a,x,endeks=None):
    from trader_teyit import takip
    s = a.seviyeler
    ana,ara,pl,senaryolar = harita(a)
    kontrol = takip(a,x,endeks)
    kisa = degerlendir(a,x,ana,ara,pl)
    # Saatlik veri, günlük motorun tarihi dışında ayrı bir veri kaynağıdır.
    kisa["notlar"] = [t for t in kisa["notlar"] if not t.startswith("60 dk")]
    tetik = yuvarla(pl["tetik"]["giris"]) if "tetik" in pl else (
        yuvarla(s["direncler"][0]["ust"]) if s["direncler"] else None)
    from trader_ozet import ozet
    kisa_ozet=ozet(a,ara,senaryolar,x) if a.veri.get("yeterli") else None
    if kisa_ozet:
        from islem_kalitesi import incele
        kisa_ozet["kalite"]=incele(x,a.tarih)
        from klasik_okuma import oku
        kisa_ozet["klasik"] = oku(x,a.tarih,kisa_ozet)
    return dict(ozet=kisa_ozet,kontrol=kontrol,ana=ana,ara=ara,kisa=kisa,senaryolar=senaryolar,tetik=tetik,
                esik=RO_MIN, karar=a.karar["giris"],tarih=a.tarih.date().isoformat())
