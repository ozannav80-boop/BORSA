"""Ana ekranın sade özeti: kısa/uzun trend, alım-satım bölgeleri, not tarzı uyarılar ve tek net çıkarım.

Göstergeleri tek tek anlatmaz; panelin zaten hesapladığı parçaları (işlem planı, net karar, dış etkenler, haber tonu,
kanıtlı uyarılar, aylık sıralama) kısa Türkçe cümlelere çevirir. Yeni bir tahmin üretmez, kararı değiştirmez:
başlık, panelin net kararıdır (anlatim.net_karar + motorla uzlaştırma).
"""
import numpy as np

YON_AD = {"yukarı": "Yukarı", "aşağı": "Aşağı", "yatay": "Yatay", "belirsiz": "Belirsiz"}
UZUN_ESLE = {"yükselen": "yukarı", "düşen": "aşağı", "yatay": "yatay", "belirsiz": "belirsiz"}
BASLIK = {"AL": "Alım bölgesinde", "LİMİT EMİRLE AL": "Bölgeye gelirse al", "BEKLE": "Bekle", "UZAK DUR": "Uzak dur",
          "SAT": "Satış sinyali"}


def _y(x, nd=1):
    """Türkçe yüzde: 0.075 → '%7,5', -0.115 → '%−11,5'."""
    s = f"{abs(x) * 100:.{nd}f}".replace(".", ",")
    return f"%{'−' if x < 0 else ''}{s}"


def _o(x):
    return f"{x:.1f}".replace(".", ",")


def _f(x):
    if x is None:
        return "—"
    return f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") if x < 1000 else f"{x:,.0f}".replace(",", ".")


def kisa_trend(d, gun=5):
    """Birkaç haftalık yön: kapanış 20 günlük ortalamaya göre ve ortalamanın son `gun` gündeki eğimi."""
    if "SMA20" not in d or len(d) < 25:
        return "belirsiz"
    c, s = float(d["Close"].iloc[-1]), d["SMA20"]
    if not np.isfinite(s.iloc[-1]) or not np.isfinite(s.iloc[-1 - gun]):
        return "belirsiz"
    egim = s.iloc[-1] / s.iloc[-1 - gun] - 1
    if c > s.iloc[-1] and egim > 0:
        return "yukarı"
    if c < s.iloc[-1] and egim < 0:
        return "aşağı"
    return "yatay"


def bolgeler(p):
    """İşlem planından alım / satış / zarar kes bölgeleri. Yoksa None alanlar."""
    if not p:
        return {"alim": None, "satis": None, "stop": None, "fiyat": None, "uzaklik": None}
    alim = (p["alim_alt"], p["alim_ust"]) if p.get("alim_ust") is not None else None
    h1, h2 = p.get("hedef1"), p.get("hedef2")
    satis = (h1, h2) if h1 is not None and h2 is not None else ((h1, h1) if h1 is not None else None)
    fiyat = p.get("fiyat")
    uz = (fiyat / alim[1] - 1) if alim and fiyat else None
    return {"alim": alim, "satis": satis, "stop": p.get("stop"), "fiyat": fiyat, "uzaklik": uz, "kirilim": p.get("kirilim"),
            "risk_odul": p.get("risk_odul")}


def etken_notlari(kod, et, esik20=0.03, esik5=0.02):
    """Dış etkenlerden not: hisse bir etkene anlamlı bağlıysa ve etken son ay/hafta belirgin hareket ettiyse.
    Dönüş: [{renk, metin}] (renk: 'neg' | 'poz')."""
    out = []
    for s in (et or {}).get("satirlar") or []:
        if not s.get("anlamli") or not s.get("beklenen") or s.get("ticker", "").startswith(("XU", "^")):
            continue
        d20, d5 = s.get("d20"), s.get("d5")
        if d20 is not None and abs(d20) >= esik20:
            hareket, donem = d20, "son 1 ayda"
        elif d5 is not None and abs(d5) >= esik5:
            hareket, donem = d5, "son 1 haftada"
        else:
            continue
        etki = np.sign(hareket) * np.sign(s.get("beta") or s["beklenen"])
        neden = s.get("neden", "")
        out.append({"renk": "neg" if etki < 0 else "poz",
                    "metin": f"{kod}, {s['ad']} ile birlikte hareket ediyor" + (f" ({neden})" if neden else "")
                             + f". {s['ad']} {donem} {_y(abs(hareket))} " + ("düştü" if hareket < 0 else "yükseldi")
                             + f": hisse için {'olumsuz' if etki < 0 else 'olumlu'}."})
    return out[:2]


def haber_notu(haber_ak):
    t = (haber_ak or {}).get("ton", 0) or 0
    if t <= -1.5:
        return {"renk": "neg", "metin": "Son 3 günün haberleri ağırlıkla olumsuz."}
    if t >= 1.5:
        return {"renk": "poz", "metin": "Son 3 günün haberleri ağırlıkla olumlu."}
    return None


def siralama_notu(ozet):
    """kanit.portfoy_ozeti çıktısından tek satır (yalnızca sıralamada yeri varsa)."""
    if not ozet or ozet.get("sira") is None:
        return None
    s, n, ilk = ozet["sira"], ozet["liste_n"], ozet["ilk_n"]
    if s <= ilk:
        return {"renk": "poz", "metin": f"Aylık sıralamada {n} hisse içinde {s}.: bu ayın en güçlü {ilk} hissesinden biri "
                                        "(testte tutan tek alım kuralı)."}
    if ozet.get("renk") == "neg":
        return {"renk": "neg", "metin": f"Aylık sıralamada {n} hisse içinde {s}.: göreli olarak en zayıflardan."}
    return {"renk": "ai", "metin": f"Aylık sıralamada {n} hisse içinde {s}. (ilk {ilk} dışında)."}


def notlar(kod, et=None, haber_ak=None, kanitli_uyari=None, sira_ozeti=None, kritik=None):
    """Not tarzı uyarılar, önem sırasıyla (en fazla 5). kanitli_uyari: trader.son_olaylar çıktısından kanıtlılar."""
    out = []
    for u in (kanitli_uyari or [])[:1]:
        out.append({"renk": "neg", "metin": u["metin"] + " Geçmişte bundan sonra hisse çoğunlukla endeksin gerisinde kaldı."})
    out += etken_notlari(kod, et)
    for k in (kritik or [])[:1]:
        out.append({"renk": "neg", "metin": f"Bilanço uyarısı: {k}"})
    h = haber_notu(haber_ak)
    if h:
        out.append(h)
    s = siralama_notu(sira_ozeti)
    if s:
        out.append(s)
    return out[:5]


def cikarim(nk, kisa, uzun, b, not_listesi):
    """Tek net çıkarım: {baslik, renk, metin}. Başlık panelin net kararıdır; metin trend, bölge ve notları birleştirir."""
    etiket = (nk or {}).get("etiket", "BEKLE")
    renk = (nk or {}).get("renk", "ai")
    par = []
    if uzun == kisa and uzun in ("yukarı", "aşağı"):
        par.append(f"Kısa ve uzun vadede yön {uzun}.")
    else:
        par.append(f"Uzun vadede yön {uzun}, kısa vadede {kisa}.")
    if b.get("alim") and b.get("uzaklik") is not None:
        if b["uzaklik"] > 0.01:
            par.append(f"Fiyat alım bölgesinin {_y(b['uzaklik'])} üstünde; şimdiden kovalamak yerine {_f(b['alim'][1])} civarı beklenir.")
        elif b["uzaklik"] > 0:
            par.append("Fiyat alım bölgesine çok yakın.")
        elif b["fiyat"] >= b["alim"][0] * 0.99:
            par.append("Fiyat alım bölgesinde.")
        else:
            par.append(f"Fiyat alım bölgesinin altına indi; {_f(b['stop'])} altı kapanış zayıflık demek.")
    elif b.get("kirilim"):
        par.append(f"Yakında güçlü destek yok; {_f(b['kirilim'])} üstünde kapanış gelirse görünüm düzelir.")
    if etiket == "SAT":
        par.append("İstatistik motoru satış yönünde; elinde varsa zarar kese sadık kal.")
    elif (nk or {}).get("kosullu"):
        par.append("Ama kanıtlı bir alım sinyali yok: bölgeler yalnızca plan, öneri değil.")
    elif etiket == "BEKLE" and b.get("risk_odul") is not None and b["risk_odul"] < 1.5:
        par.append("Satış bölgesine kalan kazanç, zarar kese olan mesafeye göre küçük; acele etmeye gerek yok.")
    neg = [n for n in not_listesi if n["renk"] == "neg"]
    poz = [n for n in not_listesi if n["renk"] == "poz"]
    if neg and not poz:
        par.append("Dış etken ve uyarılar olumsuz tarafta.")
    elif poz and not neg:
        par.append("Dış etken ve uyarılar destekliyor.")
    elif neg and poz:
        par.append("Olumlu ve olumsuz notlar karışık.")
    return {"baslik": BASLIK.get(etiket, etiket.capitalize()), "etiket": etiket, "renk": renk, "metin": " ".join(par)}


# ---------------------------------------------------------------- trader koçu raporu (Analiz sekmesi)
KARAR_VAR, KARAR_ONAY, KARAR_YOK = "İŞLEM VAR", "ONAY BEKLE", "İŞLEM YOK - BEKLE"


def trader_karari(nk, kisa, uzun, b):
    """Kural 1: çelişki, zayıf R:R ya da plan yoksa önce 'işlem yok'. Dönüş (karar, gerekçe)."""
    et = (nk or {}).get("etiket", "BEKLE")
    if et == "SAT":
        return KARAR_YOK, "istatistik motoru satış yönünde"
    if et == "UZAK DUR" or (uzun == "aşağı" and et not in ("AL", "LİMİT EMİRLE AL")):
        return KARAR_YOK, "ana yön aşağı; düşen fiyata alım yapılmaz"
    if not b.get("alim"):
        return KARAR_YOK, "yakında mantıklı bir alım bölgesi yok"
    if b.get("risk_odul") is not None and b["risk_odul"] < 1.5:
        return KARAR_YOK, f"risk/ödül zayıf (1:{_o(b['risk_odul'])})"
    if kisa != uzun:
        return KARAR_YOK, f"vadeler çelişiyor (kısa vade {kisa}, uzun vade {uzun})"
    if et == "AL" and not nk.get("kosullu"):
        return KARAR_VAR, "fiyat alım bölgesinde ve sinyal kanıtlı"
    return KARAR_ONAY, "yön uyumlu ama fiyat bölgede değil ya da kanıtlı sinyal yok"


def trader_raporu(nk, kisa, uzun, b, ta=None, mk=None, et=None, py_uy=None, sira=None, kod=""):
    """Altı bölümlük kısa rapor: {karar, ozet, gurultu[], gorunum[(baslik, metin)], plan[(baslik, metin)], iptal, tuzak,
    arastirma[], kural}. Yalnızca verilen sayıları kullanır; olmayanı [EKSIK VERİ] diye yazar."""
    karar, neden = trader_karari(nk, kisa, uzun, b)
    al, st_, sat = b.get("alim"), b.get("stop"), b.get("satis")
    if karar == KARAR_VAR:
        ozet_ = f"Alım bölgesindesin ({_f(al[0])}–{_f(al[1])}); zarar kes {_f(st_)}, plana uy. Gerekçe: {neden}."
    elif karar == KARAR_ONAY:
        ozet_ = (f"Şimdi alma; fiyat {_f(al[0])}–{_f(al[1])} bölgesine gelip orada dönüş kapanışı yaparsa bak. Gerekçe: {neden}."
                 if al else f"Şimdi alma; onay gelmesini bekle. Gerekçe: {neden}.")
    else:
        kos = (f" {_f(b['kirilim'])} üstünde günlük kapanış gelirse yeniden bak." if b.get("kirilim") else "")
        ozet_ = f"İşlem açma. Gerekçe: {neden}.{kos}"

    gurultu = []
    if kisa != uzun and "belirsiz" not in (kisa, uzun):
        gurultu.append(f"Kısa vade {kisa}, uzun vade {uzun}: vadeler birbirini sönümlüyor, ikisi aynı yöne dönmeden yön seçme.")
    if ta and ta.get("olumlu") and ta.get("olumsuz"):
        gurultu.append(f"Grafikte lehte ({', '.join(ta['olumlu'])}) ve aleyhte ({', '.join(ta['olumsuz'])}) okumalar var; "
                       "birbirini götürdüğü için karar sayılmadı.")
    gurultu.append("Ortalamalar, bantlar, MACD ve RSI grafikte duruyor ama karar onlara değil; yalnızca ana yön, alım bölgesi, "
                   "tek onay, zarar kes ve risk/ödül sayıldı.")
    if b.get("risk_odul") is not None and b["risk_odul"] < 1.5:
        gurultu.append(f"Risk/ödül 1:{_o(b['risk_odul'])}: kazanılabilecek, kaybedilebilecekten yeterince büyük değil.")

    rejim = ((mk or {}).get("uzun") or {}).get("rejim") or ((mk or {}).get("kisa") or {}).get("rejim")
    gorunum = [("Rejim ve ana yapı", (f"{rejim}. " if rejim else "[EKSIK VERİ] rejim hesaplanamadı. ")
                + f"Uzun vadede yön {uzun}, kısa vadede {kisa}.")]
    gorunum.append(("Hacim / momentum", py_uy[0]["metin"] if py_uy else "Hacimde belirgin bir büyük oyuncu izi yok."))
    en = etken_notlari(kod or "Hisse", et)          # Özet ekranındaki notla aynı kaynak
    if en:
        gorunum.append(("Dış etken", en[0]["metin"]))
    elif et and et.get("ozet"):
        gorunum.append(("Dış etken", et["ozet"]))
    if sira and sira.get("sira") is not None:
        gorunum.append(("Aylık sıralama", f"{sira['liste_n']} hisse içinde {sira['sira']}. (testte tutan tek alım kuralı; "
                                          f"ilk {sira['ilk_n']} alınır)."))

    plan = []
    if al:
        plan.append(("Giriş ve onay", f"{_f(al[0])}–{_f(al[1])} bölgesi. Bölgeye dokunması yetmez: bölgede günlük kapanışın bir önceki "
                                      "günün tepesinin üstünde olması gerekir (yapısal onay = fiyatın gerçekten döndüğünü kapanışla "
                                      "göstermesi)."))
        risk = (al[1] - st_) / al[1] if st_ else None
        plan.append(("Zarar kes", f"{_f(st_)}" + (f"; bölgenin üstünden yaklaşık {_y(risk)} risk." if risk else ".")
                     + " Bunun altında günlük kapanış = plan yanlış."))
        if sat:
            plan.append(("Hedefler", f"İlk hedef {_f(sat[0])}: yarısını sat, zarar kesi giriş fiyatına çek (kâr kilitlenir). "
                                     f"Ana hedef {_f(sat[1])}: kalanını sat."))
        if b.get("risk_odul") is not None:
            rr = b["risk_odul"]
            plan.append(("Risk / ödül", f"1:{_o(rr)} (1 birim riske karşı {_o(rr)} birim kazanç)"
                                        + (" — zayıf, bu oranla işlem açılmaz." if rr < 1.5 else ".")))
    else:
        plan.append(("Giriş ve onay", "[EKSIK VERİ] yakında güvenilir destek yok"
                     + (f"; {_f(b['kirilim'])} üstünde günlük kapanış (kırılım = sınırı kapanışla geçip üstünde kalması) "
                        "beklenir." if b.get("kirilim") else ".")))

    if st_:
        iptal = f"{_f(st_)} altında günlük kapanış gelirse plan çöpe gider; yeni destek oluşmadan tekrar alım yapılmaz."
    else:
        iptal = "Fiyat yeni bir dip yaparsa beklemeye devam; plan yeniden hesaplanır."
    if b.get("uzaklik") is not None and b["uzaklik"] > 0.03:
        tuzak = "Fiyatı kovalamak: bölgenin üstündeyken 'kaçıracağım' korkusuyla almak, zarar kesi uzaklaştırıp riski büyütür."
    elif uzun == "aşağı":
        tuzak = "Düşen bıçağı tutmak: 'çok düştü, ucuz' diye onaysız almak."
    else:
        tuzak = "Bölgeye dokundu diye onay kapanışını beklemeden girmek; iğne atıp aşağı devam edebilir."

    arastirma = ["[ARAŞTIRMA GEREKLİ] Alım bölgesi, grafik okumaları ve trend yönü geçmiş testte yön tahmini olarak tutmadı "
                 "(RAPOR_3, RAPOR_4); yalnızca plan çerçevesidir.",
                 "[EKSIK VERİ] Aracı kurum dağılımı ve gün içi emir defteri yok; büyük oyuncu izi hacimden tahmin edilir."]
    if karar == KARAR_YOK:
        kural = "Çelişki varsa işlem yok: iki vade aynı yöne bakmadan ve risk/ödül en az 1:1,5 olmadan emir girme."
    elif karar == KARAR_ONAY:
        kural = "Emirden önce onay: bölgeye gelmesi değil, bölgede dönüş kapanışı yapması beklenir."
    else:
        kural = "Girişten önce zarar kesi yaz ve sonradan aşağı çekme."
    return dict(karar=karar, ozet=ozet_, gurultu=gurultu, gorunum=gorunum, plan=plan, iptal=iptal, tuzak=tuzak,
                arastirma=arastirma, kural=kural)
