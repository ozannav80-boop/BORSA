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
    if 0 < x < 1 and abs(round(x, 2) - x) > 1e-9:                             # küçük fiyat (kripto): iki hane yetmez
        return f"{x:.{max(4, 3 - int(np.floor(np.log10(x))))}f}".replace(".", ",")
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
    if not p.get("alim_ust"):
        satis = None
    fiyat = p.get("fiyat")
    uz = (fiyat / alim[1] - 1) if alim and fiyat else None
    return {"alim": alim, "satis": satis, "stop": p.get("stop"), "fiyat": fiyat, "uzaklik": uz, "kirilim": p.get("kirilim"),
            "risk_odul": p.get("risk_odul"), "engel": p.get("engel"), "destek_kaynak": p.get("destek_kaynak") or [],
            "direnc_kaynak": p.get("direnc_kaynak") or []}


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
                    "metin": f"{kod}, {s['ad']} ile birlikte hareket ediyor" + (f" ({neden})" if neden and "birlikte hareket" not in neden else "")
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


KONUM_CUMLE = {"alim_yerinde": "Fiyat alım yerinde.",
               "satis_yakin": "Fiyat satış yerine yakın; yeni alım için geç.",
               "orta": "Fiyat alım yeri ile satış yeri arasında.",
               "destek_yok": "Altta yakın destek yok."}


def momentum_kisa(mom_yon, mom_cumle=""):
    """Özet kartı için göstergesiz tek cümle (RSI/MACD adı geçmez)."""
    t = {"alıcı": "Güç: alıcılar güçleniyor.", "satıcı": "Güç: satıcılar baskın."}.get(mom_yon, "Güç: kararsız, iki yön de zayıf.")
    if "70 üstü" in (mom_cumle or ""):
        t += " Kısa vadede şişkin; geri çekilme olabilir."
    elif "30 altı" in (mom_cumle or ""):
        t += " Çok satılmış; tepki gelebilir."
    return t


def cikarim(nk, kisa, uzun, b, not_listesi, okuma_kod=None):
    """Tek net çıkarım: {baslik, renk, metin}. Başlık panelin net kararıdır; metin trend, bölge ve notları birleştirir.
    okuma_kod verilirse (grafik_okuma()['kod']) fiyatın konumu grafik okumasıyla aynı cümleyle söylenir (çelişmesin diye)."""
    etiket = (nk or {}).get("etiket", "BEKLE")
    renk = (nk or {}).get("renk", "ai")
    par = []
    if uzun == kisa and uzun in ("yukarı", "aşağı"):
        par.append(f"Kısa ve uzun vadede yön {uzun}.")
    else:
        par.append(f"Uzun vadede yön {uzun}, kısa vadede {kisa}.")
    if okuma_kod in KONUM_CUMLE:
        par.append(KONUM_CUMLE[okuma_kod])
    elif b.get("alim") and b.get("uzaklik") is not None:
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
    tk, neden = trader_karari(nk, kisa, uzun, b)
    if okuma_kod in ("kirilim_asagi", "direnc_donusu", "sert_mum") and tk == KARAR_VAR:   # kırılım / sert mum: alım denmez
        tk, neden = KARAR_YOK, KONUM_CUMLE[okuma_kod]
    baslik, renk = {KARAR_VAR: ("Alım yapılabilir", "poz"), KARAR_ONAY: ("Onay bekle", "ai"),
                    KARAR_YOK: ("İşlem yok, bekle", "neg" if etiket in ("SAT", "UZAK DUR") else "ai")}[tk]
    if etiket == "SAT":
        baslik, renk = "Satış sinyali", "neg"
    if b.get("engel") and tk != KARAR_VAR and okuma_kod is None:
        par.append(f"Yukarıda ilk engel {_f(b['engel'])}; bunun üstünde günlük kapanış görünümü güçlendirir.")
    return {"baslik": baslik, "etiket": etiket, "karar": tk, "neden": neden, "renk": renk, "metin": " ".join(par)}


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
    if al:
        gorunum.append(("Destek / direnç", f"Destek {_f(al[0])}–{_f(al[1])} ({', '.join(b['destek_kaynak'][:3])})"
                        + (f"; ilk direnç {_f(b['engel'])}" if b.get("engel") else "")
                        + (f"; sonra {_f(sat[0])} ({', '.join(b['direnc_kaynak'][:2])})" if sat else "") + "."))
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
        giris = min(b["fiyat"], al[1]) if b.get("fiyat") else al[1]
        risk = (giris - st_) / giris if st_ else None
        plan.append(("Zarar kes", f"{_f(st_)}" + (f"; girişten yaklaşık {_y(risk)} risk." if risk else ".")
                     + " Bunun altında günlük kapanış = plan yanlış."))
        if b.get("engel"):
            plan.append(("İlk engel", f"{_f(b['engel'])}: hedeften önce bu direncin kapanışla geçilmesi gerekir; geçemezse "
                                      "kârın bir kısmını burada al."))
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


# ---------------------------------------------------------------- fiyata en yakın gerçek seviyeler
YAKIN_PIVOT_N = 3        # tepe/dip: sağında ve solunda 3 mum
YAKIN_BAKIS = 120        # son ~6 ay
YAKIN_KUME_ATR = 0.4     # bu kadar yakın seviyeler tek bölge sayılır
YAKIN_MAKS_ATR = 3.0     # alım bölgesi en fazla 3 ATR aşağıda aranır
YAKIN_GENIS_ATR = 0.8    # bir bölge en fazla bu kadar geniş olur (zincirleme birleşmeyi önler)
HEDEF_MIN_ATR = 1.0      # ilk hedef girişten en az 1 ATR yukarıda
STOP_PAY_ATR = 0.5       # zarar kes: bölgenin yarım ATR altı


def _yuvarla(x, adim):
    return round(round(x / adim) * adim, 4 if adim >= 1e-4 else 12) if adim else x


def yakin_seviyeler(d, n=YAKIN_PIVOT_N, bakis=YAKIN_BAKIS):
    """Fiyata yakın destek ve dirençler: son tepe/dipler, son 20 günün dibi/tepesi, 20/50/200 günlük ortalamalar.
    Yakın olanlar tek bölgede birleşir. Dönüş: (destekler yakından uzağa, dirençler yakından uzağa, atr, fiyat);
    her bölge {alt, ust, kaynak[]}. Yalnızca son kapanışa kadarki veri kullanılır."""
    from seviyeler import _pivotlar
    x = d.tail(bakis)
    h, l = x["High"].to_numpy(float), x["Low"].to_numpy(float)
    c = float(x["Close"].iloc[-1])
    a = float(d["ATR"].iloc[-1]) if "ATR" in d and np.isfinite(d["ATR"].iloc[-1]) else float((x["High"] - x["Low"]).tail(14).mean())
    aday = []
    ph, pl = _pivotlar(h, l, n)
    tarih = x.index
    aday += [(h[i], f"{tarih[i]:%d.%m} tepesi") for i in ph]
    aday += [(l[i], f"{tarih[i]:%d.%m} dibi") for i in pl]
    dip20, tepe20 = float(x["Low"].tail(20).min()), float(x["High"].tail(20).max())
    aday += [(dip20, "son 1 ayın dibi")] if dip20 < c else []
    aday += [(tepe20, "son 1 ayın tepesi")] if tepe20 > c else []
    for k, ad in (("SMA20", "20 günlük ort."), ("SMA50", "50 günlük ort."), ("SMA200", "200 günlük ort.")):
        if k in d and np.isfinite(d[k].iloc[-1]):
            aday.append((float(d[k].iloc[-1]), ad))
    aday = sorted((p, k) for p, k in aday if np.isfinite(p))
    kume = []
    for p, k in aday:
        if kume and p - kume[-1]["ust"] <= YAKIN_KUME_ATR * a and p - kume[-1]["alt"] <= YAKIN_GENIS_ATR * a:
            kume[-1]["ust"] = p
            if k not in kume[-1]["kaynak"]:
                kume[-1]["kaynak"].append(k)
        else:
            kume.append({"alt": p, "ust": p, "kaynak": [k]})
    des = sorted([m for m in kume if m["alt"] <= c], key=lambda m: -m["ust"])
    dir_ = sorted([m for m in kume if m["alt"] > c], key=lambda m: m["alt"])
    return des, dir_, a, c


def yakin_plan(d, bist=True):
    """Fiyata en yakın destekten alım planı; bolgeler() ile aynı biçimde (grafik çizgileri için alim_alt, stop, hedef1...).
    Destek 3 ATR'den uzaksa alım bölgesi yok; ilk direnç kırılım seviyesi olur."""
    des, dir_, a, c = yakin_seviyeler(d)
    from plan import fiyat_adimi
    adim = fiyat_adimi(c, bist)
    p = {"fiyat": c, "atr": a, "alim_alt": None, "alim_ust": None, "stop": None, "hedef1": None, "hedef2": None,
         "kirilim": _yuvarla(dir_[0]["alt"], adim) if dir_ else None, "risk_odul": None, "destek_kaynak": [], "direnc_kaynak": [], "engel": None}
    # yalnız ortalamadan oluşan bölge alım bölgesi sayılmaz: içinde gerçek bir tepe/dip olmalı
    s = next((m for m in des if c - m["ust"] <= YAKIN_MAKS_ATR * a and any(k.endswith(("dibi", "tepesi")) for k in m["kaynak"])),
             None)
    if s is None:
        return p
    alt, ust = s["alt"], min(max(s["ust"], s["alt"] + 0.3 * a), c)
    if dir_ and dir_[0]["alt"] < min(c, ust) + HEDEF_MIN_ATR * a:
        p["engel"] = _yuvarla(dir_[0]["alt"], adim)   # hedeften önceki ilk direnç: önce bunun geçilmesi gerekir
    p.update(alim_alt=_yuvarla(alt, adim), alim_ust=_yuvarla(ust, adim), stop=_yuvarla(alt - STOP_PAY_ATR * a, adim),
             destek_kaynak=s["kaynak"])
    ust_sinir = min(c, ust) + HEDEF_MIN_ATR * a
    hed = [m for m in dir_ if m["alt"] >= ust_sinir]
    if hed:
        p["hedef1"], p["direnc_kaynak"] = _yuvarla(hed[0]["alt"], adim), hed[0]["kaynak"]
        p["hedef2"] = _yuvarla(hed[1]["alt"], adim) if len(hed) > 1 else None
        giris = min(c, p["alim_ust"])
        if giris > p["stop"]:
            p["risk_odul"] = round((p["hedef1"] - giris) / (giris - p["stop"]), 2)
    return p


# ---------------------------------------------------------------- grafik okuması: nerede alınır, nerede satılır
# Videodaki trader gibi: fiyatın hemen altındaki ilk sağlam seviye alım yeri, hemen üstündeki ilk engel satış yeri.
# Seviyeler grafikte çizili olanlardır (renkler tv_grafik ile aynı), böylece ekrandaki çizgiyle eşleşir.
ORT_AD = {"SMA20": "20 günlük ort. (beyaz)", "SMA50": "50 günlük ort. (sarı)", "SMA100": "100 günlük ort. (yeşil)",
          "SMA200": "200 günlük ort. (kırmızı)", "BBu": "Bollinger üst bandı (mavi)", "BBl": "Bollinger alt bandı (mavi)"}
OKUMA_MAKS_ATR = 4.0     # alım/satış yeri fiyattan en fazla 4 ATR uzakta aranır


def okuma_seviyeleri(d, trend=None, n=YAKIN_PIVOT_N, bakis=YAKIN_BAKIS):
    """Grafikteki çizgilerden aday seviyeler: tepe/dipler, ortalamalar (20/50/100/200), Bollinger bantları,
    kırılmamış trend çizgileri. Yakınlar tek bölge. Dönüş: (destekler yakından uzağa, dirençler yakından uzağa, atr, fiyat)."""
    from seviyeler import _pivotlar
    x = d.tail(bakis)
    h, l = x["High"].to_numpy(float), x["Low"].to_numpy(float)
    c = float(x["Close"].iloc[-1])
    a = float(d["ATR"].iloc[-1]) if "ATR" in d and np.isfinite(d["ATR"].iloc[-1]) else float((x["High"] - x["Low"]).tail(14).mean())
    ph, pl = _pivotlar(h, l, n)
    aday = [(h[i], f"{x.index[i]:%d.%m} tepesi") for i in ph] + [(l[i], f"{x.index[i]:%d.%m} dibi") for i in pl]
    for k, ad in ORT_AD.items():
        if k in d and np.isfinite(d[k].iloc[-1]):
            aday.append((float(d[k].iloc[-1]), ad))
    for tc in trend or []:
        if not tc.get("kirildi") and np.isfinite(tc.get("bugun", np.nan)):
            aday.append((float(tc["bugun"]), "düşen trend çizgisi" if tc.get("yon", -1) < 0 else "yükselen trend çizgisi"))
    aday = sorted((p, k) for p, k in aday if np.isfinite(p) and abs(p - c) <= OKUMA_MAKS_ATR * a)
    kume = []
    for p, k in aday:
        if kume and p - kume[-1]["ust"] <= YAKIN_KUME_ATR * a and p - kume[-1]["alt"] <= YAKIN_GENIS_ATR * a:
            kume[-1]["ust"] = p
            if k not in kume[-1]["kaynak"]:
                kume[-1]["kaynak"].append(k)
        else:
            kume.append({"alt": p, "ust": p, "kaynak": [k]})
    # fiyatın tam üstünde duran bölge (fiyat içinde) iki yönde de sayılmaz: hemen altı/üstü okunur
    des = sorted([m for m in kume if m["ust"] < c], key=lambda m: -m["ust"])
    dir_ = sorted([m for m in kume if m["alt"] > c], key=lambda m: m["alt"])
    ici = [m for m in kume if m["alt"] <= c <= m["ust"]]
    if ici:   # fiyat bir bölgenin içinde: o bölge alım yeri (üstünde tutunuyor) sayılır
        des = ici + des
    return des, dir_, a, c


def _bolge_yazi(m):
    return _f(m["alt"]) if abs(m["ust"] - m["alt"]) < 1e-9 else f"{_f(m['alt'])}–{_f(m['ust'])}"


def _kaynak_yazi(m):
    """En fazla iki kaynak; grafikte gözle görülen çizgiler (ortalama, bant, trend) önce."""
    k = sorted(m["kaynak"], key=lambda x: 0 if ("ort." in x or "Bollinger" in x or "trend" in x) else 1)
    return ", ".join(k[:2])


def momentum(d):
    """RSI ve MACD histogramından kısa güç okuması: (yön, cümle). yön: 'alıcı' / 'satıcı' / 'kararsız'."""
    if "RSI" not in d or "MACDh" not in d or len(d) < 3:
        return "kararsız", "Momentum okunamadı."
    r = float(d["RSI"].iloc[-1])
    h0, h1 = float(d["MACDh"].iloc[-1]), float(d["MACDh"].iloc[-2])
    if not (np.isfinite(r) and np.isfinite(h0) and np.isfinite(h1)):
        return "kararsız", "Momentum okunamadı."
    artiyor = h0 > h1
    ek = " RSI 70 üstü: kısa vadede şişkin, geri çekilme olabilir." if r >= 70 else (
        " RSI 30 altı: aşırı satılmış, tepki gelebilir." if r <= 30 else "")
    if r > 50 and artiyor:
        return "alıcı", f"Alıcılar güçleniyor: RSI {r:.0f} (50 üstü), MACD çubukları büyüyor.{ek}"
    if r < 50 and not artiyor:
        return "satıcı", f"Satıcılar baskın: RSI {r:.0f} (50 altı), MACD çubukları aşağı gidiyor.{ek}"
    return "kararsız", (f"Kararsız: RSI {r:.0f}, MACD çubukları {'büyüyor' if artiyor else 'küçülüyor'}; "
                        f"iki gösterge aynı yönü göstermiyor.{ek}")


def ortalama_durumu(d):
    """Fiyat hangi ortalamaların üstünde/altında: tek cümle."""
    c = float(d["Close"].iloc[-1])
    ust, alt = [], []
    for k in ("SMA20", "SMA50", "SMA100", "SMA200"):
        if k in d and np.isfinite(d[k].iloc[-1]):
            (ust if c >= d[k].iloc[-1] else alt).append(k[3:])
    if not ust and not alt:
        return "Ortalamalar hesaplanamadı (veri kısa)."
    if not alt:
        return "Fiyat bütün ortalamaların üstünde: yükseliş trendi."
    if not ust:
        return "Fiyat bütün ortalamaların altında: düşüş trendi; alımda acele yok."
    ek = lambda L: f"{', '.join(L)} günlük ortalama" + ("ların" if len(L) > 1 else "nın")
    return f"Fiyat {ek(ust)} üstünde, {ek(alt)} altında: karışık."


def grafik_okuma(d, trend=None, bist=True):
    """Videodaki trader gibi okuma. Dönüş: plan (yakin_plan biçiminde; bolgeler() ve grafik çizgileri için),
    durum, momentum, senaryolar [(etiket, cümle)] ve tek satırlık 'ne yapmalı'. Yalnızca son kapanışa kadarki veri."""
    des, dir_, a, c = okuma_seviyeleri(d, trend)
    from plan import fiyat_adimi
    adim = fiyat_adimi(c, bist)
    y = lambda v: _yuvarla(v, adim)
    p = {"fiyat": c, "atr": a, "alim_alt": None, "alim_ust": None, "stop": None, "hedef1": None, "hedef2": None,
         "kirilim": None, "risk_odul": None, "destek_kaynak": [], "direnc_kaynak": [], "engel": None}
    alim = des[0] if des else None
    alim2 = des[1] if len(des) > 1 else None
    satis = dir_[0] if dir_ else None
    satis2 = dir_[1] if len(dir_) > 1 else None
    if satis:
        p["kirilim"] = y(satis["ust"])
        p["hedef1"], p["direnc_kaynak"] = y(satis["alt"]), satis["kaynak"]
        p["hedef2"] = y(satis2["alt"]) if satis2 else None
    if alim:
        p.update(alim_alt=y(alim["alt"]), alim_ust=y(min(alim["ust"], c)), destek_kaynak=alim["kaynak"],
                 stop=y(alim["alt"] - STOP_PAY_ATR * a))
        giris = min(c, p["alim_ust"])
        if p["hedef1"] and giris > p["stop"]:
            p["risk_odul"] = round((p["hedef1"] - giris) / (giris - p["stop"]), 2)
    mom_yon, mom = momentum(d)
    sen = []
    if alim and satis:
        sen.append(("Yukarı", f"{_bolge_yazi(alim)} ({_kaynak_yazi(alim)}) üstünde kaldıkça ilk hedef "
                              f"{_bolge_yazi(satis)} ({_kaynak_yazi(satis)})."))
    if satis:
        sonra = f"sıradaki hedef {_bolge_yazi(satis2)} ({_kaynak_yazi(satis2)})" if satis2 else "yukarıda yakın engel kalmıyor"
        sen.append(("Kırılım", f"{_f(satis['ust'])} üstünde günlük kapanış gelirse {sonra}."))
    if alim:
        sonra = f"{_bolge_yazi(alim2)} ({_kaynak_yazi(alim2)}) görülebilir" if alim2 else "yakında destek yok, düşüş hızlanabilir"
        sen.append(("Aşağı", f"{_f(alim['alt'])} altında günlük kapanış senaryoyu bozar; {sonra}. Zarar kes: {_f(p['stop'])}."))
    # ne yapmalı: fiyatın alım/satış yerine göre konumu
    if not alim:
        kod = "destek_yok"
        ne = "Altta yakın destek yok: düşen bıçak tutulmaz, dip oluşmasını bekle."
    elif satis and (satis["alt"] - c) <= 0.5 * a:
        kod = "satis_yakin"
        ne = f"Fiyat satış yerine ({_bolge_yazi(satis)}) yaklaştı: yeni alım için geç, elindekinde kâr almak için uygun yer."
    elif c - alim["ust"] <= 0.5 * a:
        kod = "alim_yerinde"
        ne = (f"Fiyat alım yerinde ({_bolge_yazi(alim)}). " +
              ("Momentum destekliyor; zarar kes " + _f(p["stop"]) + " ile alım düşünülebilir."
               if mom_yon == "alıcı" else "Ama momentum zayıf; burada tutunduğunu gösteren yeşil bir kapanış bekle."))
    else:
        kod = "orta"
        uz = c / alim["ust"] - 1
        ne = (f"Fiyat alım yerinin {_y(uz)} üstünde, satış yerine de varmadı: ortadasın. "
              f"Kovalamak yerine {_bolge_yazi(alim)} civarına geri çekilmeyi bekle.")
    if p["risk_odul"] is not None and p["risk_odul"] < 1.5 and alim and satis:
        ne += f" Kazanç/risk oranı zayıf (1:{_o(p['risk_odul'])})."
    return {"plan": p, "durum": ortalama_durumu(d), "momentum": mom, "mom_yon": mom_yon, "senaryolar": sen, "ne_yapmali": ne,
            "kod": kod, "alim_sinyali": kod == "alim_yerinde" and mom_yon == "alıcı",
            "alim": alim, "satis": satis, "alim2": alim2, "satis2": satis2}


# ---------------------------------------------------------------- grafik okuması v2 (PLAN.md madde 26)
# v1 (grafik_okuma) değişmez; canlı karne onu ölçer. Bütün eşikler ön kayıtta sabitlendi (commit 18c9727).
V2_BAKIS = 250           # günlük tepe/dip ve hacim profili bakışı
V2_HAFTA = 104           # haftalık tepe/dip bakışı (hafta)
V2_HAFTA_N = 2
V2_ASAGI_ATR = 4.0       # destek en fazla 4 ATR aşağıda
V2_YUKARI_ATR = 6.0      # direnç en fazla 6 ATR yukarıda
V2_SATIS_MIN_ATR = 1.0   # satış yeri fiyatın en az 1 ATR üstünde
V2_ESIK = 4              # yalnızca günlük pivotlardan oluşan bölge bu puanın altındaysa elenir
V2_TAZE = 60             # son 60 gün
V2_HACIM_KUTU_ATR = 0.5
V2_HACIM_YUZDELIK = 70
V2_STOP_PAY_ATR = 0.4
V2_STOP_MIN_ATR = 1.0
V2_DOKUNMA_ATR = 0.1
V2_IGNE = 0.40
V2_HACIM_KAT = 1.2


def haftalik(d):
    """Günlük OHLCV → haftalık (cuma kapanışlı). Son hafta o güne kadarki veriyle (yarım hafta)."""
    k = {"Open": "first", "High": "max", "Low": "min", "Close": "last"}
    if "Volume" in d:
        k["Volume"] = "sum"
    return d[list(k)].resample("W-FRI").agg(k).dropna(subset=["Close"])


def _hacim_profili(x, a):
    """Son V2_BAKIS günün hacmi tipik fiyata göre a*0,5 genişliğinde kutulara. Dönüş: (alt sınır, kutu, hacimler) ya da None."""
    if "Volume" not in x:
        return None
    v = x["Volume"].to_numpy(float)
    tp = ((x["High"] + x["Low"] + x["Close"]) / 3).to_numpy(float)
    m = np.isfinite(v) & np.isfinite(tp) & (v > 0)
    if m.sum() < 20 or not np.isfinite(a) or a <= 0:
        return None
    kutu = V2_HACIM_KUTU_ATR * a
    lo = float(tp[m].min())
    i = ((tp[m] - lo) // kutu).astype(int)
    hv = np.bincount(i, weights=v[m])
    return lo, kutu, hv


def _bolge_hacmi_yuksek(prof, alt, ust):
    if prof is None:
        return False
    lo, kutu, hv = prof
    dolu = hv[hv > 0]
    if not len(dolu):
        return False
    i0, i1 = int((alt - lo) // kutu), int((ust - lo) // kutu)
    i0, i1 = max(i0, 0), min(i1, len(hv) - 1)
    if i1 < i0:
        return False
    return float(hv[i0:i1 + 1].mean()) >= float(np.percentile(dolu, V2_HACIM_YUZDELIK))


def yuvarlak_adim(c):
    """Yuvarlak sayı adımı: 5 × 10^(basamak − 1). 317 → 50, 138 → 50, 1,29 → 0,5."""
    return 5 * 10 ** (int(np.floor(np.log10(c))) - 1) if c > 0 else None


def okuma_seviyeleri_v2(d, trend=None, yuvarlak=False):
    """v2 aday seviyeleri ve güç puanı. Dönüş: (destekler yakından uzağa, dirençler yakından uzağa, atr, fiyat, haftalık)
    Bölge: {alt, ust, kaynak[ad], tur{tür}, tepe, dip, son_pivot (gün önce), puan}. haftalık: {alt: (fiyat, ad), ust: ...}."""
    from seviyeler import _pivotlar
    x = d.tail(V2_BAKIS)
    h, l = x["High"].to_numpy(float), x["Low"].to_numpy(float)
    c = float(x["Close"].iloc[-1])
    a = float(d["ATR"].iloc[-1]) if "ATR" in d and np.isfinite(d["ATR"].iloc[-1]) else float((x["High"] - x["Low"]).tail(14).mean())
    N = len(x)
    ph, pl = _pivotlar(h, l, YAKIN_PIVOT_N)
    aday = [(h[i], f"{x.index[i]:%d.%m} tepesi", "pivot", "tepe", N - 1 - i) for i in ph]
    aday += [(l[i], f"{x.index[i]:%d.%m} dibi", "pivot", "dip", N - 1 - i) for i in pl]
    for k in ("SMA20", "SMA50", "SMA100", "SMA200"):
        if k in d and np.isfinite(d[k].iloc[-1]):
            aday.append((float(d[k].iloc[-1]), ORT_AD[k], k, None, None))
    if all(k in d for k in ("BBu", "BBl")):
        bu, bl = float(d["BBu"].iloc[-1]), float(d["BBl"].iloc[-1])
        if np.isfinite(bu) and np.isfinite(bl) and bl <= c <= bu:     # yalnızca fiyat bandın içindeyken, doğru rolde
            aday += [(bl, ORT_AD["BBl"], "BBl", None, None), (bu, ORT_AD["BBu"], "BBu", None, None)]
    for tc in trend or []:
        if not tc.get("kirildi") and np.isfinite(tc.get("bugun", np.nan)):
            aday.append((float(tc["bugun"]), "düşen trend çizgisi" if tc.get("yon", -1) < 0 else "yükselen trend çizgisi",
                         "trend", None, None))
    hf = {"alt": None, "ust": None}
    w = haftalik(d.tail(V2_HAFTA * 5 + 10)).tail(V2_HAFTA)
    if len(w) >= 2 * V2_HAFTA_N + 1:
        wh, wl = w["High"].to_numpy(float), w["Low"].to_numpy(float)
        wph, wpl = _pivotlar(wh, wl, V2_HAFTA_N)
        wd = [(wh[i], f"haftalık tepe ({w.index[i]:%d.%m.%Y} haftası)") for i in wph]
        wd += [(wl[i], f"haftalık dip ({w.index[i]:%d.%m.%Y} haftası)") for i in wpl]
        alt_ = [z for z in wd if z[0] <= c - a]       # cümle için: en az 1 ATR uzaktaki en yakın haftalık seviye
        ust_ = [z for z in wd if z[0] >= c + a]
        hf = {"alt": max(alt_) if alt_ else None, "ust": min(ust_) if ust_ else None}
        aday += [(p, ad, "haftalik", None, None) for p, ad in wd]
    if yuvarlak:            # v3 (madde 27): yuvarlak sayılar ayrı kaynak türü; v2'de kapalı
        st = yuvarlak_adim(c)
        if st:
            for k in range(int(np.floor((c - V2_ASAGI_ATR * a) / st)), int(np.ceil((c + V2_YUKARI_ATR * a) / st)) + 1):
                if k > 0:
                    aday.append((k * st, f"yuvarlak sayı {_f(k * st)}", "yuvarlak", None, None))
    aday = [z for z in aday if np.isfinite(z[0]) and c - V2_ASAGI_ATR * a <= z[0] <= c + V2_YUKARI_ATR * a]
    aday.sort(key=lambda z: z[0])
    kume = []
    for p, ad, tur, rol, yas in aday:
        if kume and p - kume[-1]["ust"] <= YAKIN_KUME_ATR * a and p - kume[-1]["alt"] <= YAKIN_GENIS_ATR * a:
            m = kume[-1]
            m["ust"] = p
        else:
            m = {"alt": p, "ust": p, "kaynak": [], "tur": set(), "tepe": 0, "dip": 0, "son_pivot": None, "dipler": []}
            kume.append(m)
        if ad not in m["kaynak"]:
            m["kaynak"].append(ad)
        m["tur"].add(tur)
        if rol == "tepe":
            m["tepe"] += 1
        elif rol == "dip":
            m["dip"] += 1
            m["dipler"].append(p)
        if yas is not None:
            m["son_pivot"] = yas if m["son_pivot"] is None else min(m["son_pivot"], yas)
    prof = _hacim_profili(x, a)
    kalan = []
    for m in kume:
        m["puan"] = (min(m["tepe"] + m["dip"], 4) + len(m["tur"])
                     + int(m["son_pivot"] is not None and m["son_pivot"] <= V2_TAZE)
                     + int(_bolge_hacmi_yuksek(prof, m["alt"], m["ust"]))
                     + int(m["tepe"] > 0 and m["dip"] > 0))
        if m["tur"] == {"pivot"} and m["puan"] < V2_ESIK:
            continue
        kalan.append(m)
    des = sorted([m for m in kalan if m["ust"] < c], key=lambda m: -m["ust"])
    dir_ = sorted([m for m in kalan if m["alt"] > c], key=lambda m: m["alt"])
    ici = [m for m in kalan if m["alt"] <= c <= m["ust"]]
    if ici:
        des = ici + des
    return des, dir_, a, c, hf


def onay_v2(d):
    """Son mumda tutunma onayı: (geçti mi, [gerekçeler]). Üç şarttan en az ikisi: boğa mumu, alt iğne ≥ %40, hacim ≥ 1,2×."""
    o, h, l, c = (float(d[k].iloc[-1]) for k in ("Open", "High", "Low", "Close"))
    boy = h - l
    gerekce = []
    if c > o:
        gerekce.append("yeşil mum")
    if boy > 0 and (min(o, c) - l) / boy >= V2_IGNE:
        gerekce.append("uzun alt iğne")
    if "Volume" in d:
        v = d["Volume"].astype(float)
        ort = v.iloc[-21:-1].mean() if len(v) > 21 else np.nan
        if np.isfinite(ort) and ort > 0 and v.iloc[-1] >= V2_HACIM_KAT * ort:
            gerekce.append("hacim yüksek")
    return len(gerekce) >= 2, gerekce


def trend_etiketi(d):
    """'trend alımı' (kapanış > SMA200 ve SMA50 > SMA200) ya da 'tepki alımı'."""
    c = float(d["Close"].iloc[-1])
    s50 = float(d["SMA50"].iloc[-1]) if "SMA50" in d else np.nan
    s200 = float(d["SMA200"].iloc[-1]) if "SMA200" in d else np.nan
    return "trend alımı" if np.isfinite(s200) and np.isfinite(s50) and c > s200 and s50 > s200 else "tepki alımı"


def grafik_okuma_v2(d, trend=None, bist=True):
    """v2 okuma (PLAN.md madde 26). Dönüş grafik_okuma ile aynı anahtarlar + etiket, onay, onay_gerekce, engel_once,
    haftalik, alim_yerinde. kod: alim_onayli / alim_onaysiz / satis_yakin / orta / destek_yok / hedef_yok."""
    des, dir_, a, c, hf = okuma_seviyeleri_v2(d, trend)
    from plan import fiyat_adimi
    adim = fiyat_adimi(c, bist)
    y = lambda v: _yuvarla(v, adim)
    p = {"fiyat": c, "atr": a, "alim_alt": None, "alim_ust": None, "stop": None, "hedef1": None, "hedef2": None,
         "kirilim": None, "risk_odul": None, "destek_kaynak": [], "direnc_kaynak": [], "engel": None}
    alim = des[0] if des else None
    alim2 = des[1] if len(des) > 1 else None
    uzak = [m for m in dir_ if m["alt"] >= c + V2_SATIS_MIN_ATR * a]
    yakin = [m for m in dir_ if m["alt"] < c + V2_SATIS_MIN_ATR * a]
    satis = uzak[0] if uzak else None
    satis2 = uzak[1] if len(uzak) > 1 else None
    engel = yakin[0] if yakin else None
    if satis:
        p["kirilim"] = y(satis["ust"])
        p["hedef1"], p["direnc_kaynak"] = y(satis["alt"]), satis["kaynak"]
        p["hedef2"] = y(satis2["alt"]) if satis2 else None
    if engel:
        p["engel"] = y(engel["ust"])
    if alim:
        giris = min(c, alim["ust"])
        dip = min(alim["dipler"]) if alim["dipler"] else alim["alt"]
        stop = min(dip - V2_STOP_PAY_ATR * a, giris - V2_STOP_MIN_ATR * a)
        p.update(alim_alt=y(alim["alt"]), alim_ust=y(min(alim["ust"], c)), destek_kaynak=alim["kaynak"], stop=y(stop))
        if p["hedef1"] and giris > p["stop"]:
            p["risk_odul"] = round((p["hedef1"] - giris) / (giris - p["stop"]), 2)
    lo = float(d["Low"].iloc[-1])
    yerinde = bool(alim and lo <= alim["ust"] + V2_DOKUNMA_ATR * a and c >= alim["alt"] and c - alim["ust"] <= 0.5 * a)
    onay, gerekce = onay_v2(d) if yerinde else (False, [])
    etiket = trend_etiketi(d)
    mom_yon, mom = momentum(d)
    sen = []
    hf_yazi = []
    if hf["ust"]:
        hf_yazi.append(f"haftalık grafikte üstte {_f(hf['ust'][0])}")
    if hf["alt"]:
        hf_yazi.append(f"altta {_f(hf['alt'][0])}")
    hf_cumle = (" Haftalık büyük seviye: " + ", ".join(hf_yazi) + ".") if hf_yazi else ""
    if alim and satis:
        on = f" Önce {_bolge_yazi(engel)} ({_kaynak_yazi(engel)}) geçilmeli." if engel else ""
        sen.append(("Yukarı", f"{_bolge_yazi(alim)} ({_kaynak_yazi(alim)}) üstünde kaldıkça hedef {_bolge_yazi(satis)} "
                              f"({_kaynak_yazi(satis)}).{on}"))
    if satis:
        sonra = f"sıradaki hedef {_bolge_yazi(satis2)} ({_kaynak_yazi(satis2)})" if satis2 else "yakında güçlü engel kalmıyor"
        sen.append(("Kırılım", f"{_f(satis['ust'])} üstünde günlük kapanış gelirse {sonra}.{hf_cumle}"))
    if alim:
        sonra = f"{_bolge_yazi(alim2)} ({_kaynak_yazi(alim2)}) görülebilir" if alim2 else "yakında güçlü destek yok"
        sen.append(("Aşağı", f"{_f(alim['alt'])} altında günlük kapanış senaryoyu bozar; {sonra}. Zarar kes: {_f(p['stop'])}."))
    if not alim:
        kod, ne = "destek_yok", "Altta güçlü destek yok: düşen bıçak tutulmaz, dip oluşmasını bekle."
    elif not satis:
        kod, ne = "hedef_yok", "Yukarıda 1 ATR'den uzakta güçlü engel yok; hedef belirsiz, plan kurulamıyor."
    elif yerinde and onay:
        kod = "alim_onayli"
        ne = (f"Fiyat güçlü alım yerinde ({_bolge_yazi(alim)}) ve tutunma onayı var ({', '.join(gerekce)}): {etiket}. "
              f"Zarar kes {_f(p['stop'])}, hedef {_bolge_yazi(satis)}.")
    elif yerinde:
        kod = "alim_onaysiz"
        ne = f"Fiyat alım yerinde ({_bolge_yazi(alim)}) ama tutunma onayı yok: yeşil mum, alt iğne ya da yüksek hacim bekle."
    elif c - alim["ust"] > 0.5 * a:
        kod = "orta"
        ne = f"Fiyat alım yerinin {_y(c / alim['ust'] - 1)} üstünde: kovalamak yerine {_bolge_yazi(alim)} civarını bekle."
    elif c < alim["alt"]:
        kod, ne = "orta", f"Fiyat alım yerinin ({_bolge_yazi(alim)}) altına sarktı; üstünde kapanış bekle."
    else:
        kod, ne = "orta", f"Fiyat alım yerinin ({_bolge_yazi(alim)}) hemen üstünde: seviyeye değip tutunmasını bekle."
    return {"plan": p, "durum": ortalama_durumu(d), "momentum": mom, "mom_yon": mom_yon, "senaryolar": sen, "ne_yapmali": ne,
            "kod": kod, "alim_sinyali": kod == "alim_onayli", "alim_yerinde": yerinde, "onay": onay, "onay_gerekce": gerekce,
            "etiket": etiket, "engel_once": engel, "haftalik": hf, "alim": alim, "satis": satis, "alim2": alim2, "satis2": satis2}


# ---------------------------------------------------------------- grafik okuması v3 (PLAN.md madde 27)
# v1 ve v2 değişmez. Eşikler ön kayıtta sabitlendi (commit fb1ee5e).
V3_GUCLU = 6             # güçlü bölge: puan ≥ 6
V3_KIRILIM_GUN = 3       # kırılım son 3 gün içinde (k = 0, 1, 2)
V3_SERT_GOVDE_ATR = 1.5
V3_SERT_DUSUS = 0.03
V3_SERT_ALT = 0.25
V3_RR_MIN = 1.5
V3_EGIM_GUN = 10


def sert_satis_mumu(d):
    """Son mum: kırmızı, (gövde ≥ 1,5 ATR ya da günlük düşüş ≥ %3), kapanış gün aralığının alt %25'inde,
    hacim ≥ 1,2 × önceki 20 gün ortalaması."""
    if len(d) < 22:
        return False
    o, h, l, c = (float(d[k].iloc[-1]) for k in ("Open", "High", "Low", "Close"))
    c0 = float(d["Close"].iloc[-2])
    a = float(d["ATR"].iloc[-1]) if "ATR" in d and np.isfinite(d["ATR"].iloc[-1]) else np.nan
    if not (c < o) or h <= l:
        return False
    buyuk = (np.isfinite(a) and o - c >= V3_SERT_GOVDE_ATR * a) or (c0 > 0 and c / c0 - 1 <= -V3_SERT_DUSUS)
    dipte = (c - l) / (h - l) <= V3_SERT_ALT
    v = d["Volume"].astype(float) if "Volume" in d else None
    ort = v.iloc[-21:-1].mean() if v is not None else np.nan
    hacim = bool(np.isfinite(ort) and ort > 0 and v.iloc[-1] >= V2_HACIM_KAT * ort)
    return bool(buyuk and dipte and hacim)


def uzun_vade_v3(d):
    """'aşağı' / 'yukarı ama bozuluyor' / 'yukarı' (madde 27)."""
    g = lambda k, i=-1: float(d[k].iloc[i]) if k in d and len(d) > abs(i) and np.isfinite(d[k].iloc[i]) else np.nan
    c, s20, s50, s200 = g("Close"), g("SMA20"), g("SMA50"), g("SMA200")
    if not np.isfinite(s200):
        return "belirsiz"
    if c < s200:
        return "aşağı"
    s50_eski = g("SMA50", -1 - V3_EGIM_GUN)
    if (np.isfinite(s20) and np.isfinite(s50) and s20 < s50) or (np.isfinite(s50_eski) and s50 < s50_eski):
        return "yukarı ama bozuluyor"
    return "yukarı"


def ilk_destek_v3(d, trend=None):
    """O günün okumasında fiyatın altındaki ya da fiyatı içeren ilk bölge (güç şartı yok): (alt, ust) ya da None."""
    des = okuma_seviyeleri_v2(d, trend, yuvarlak=True)[0]
    return (des[0]["alt"], des[0]["ust"]) if des else None


def kirilim_v3(d, onceki):
    """onceki: {k: ilk_destek(t−k)} (k = 1..3). Son 3 günde ilk destek kapanışla kırıldıysa ve geri alınmadıysa
    (alt, ust, kac_gun_once), yoksa None."""
    c = d["Close"].to_numpy(float)
    for k in range(V3_KIRILIM_GUN):              # en yeni kırılım önce
        z = onceki.get(k + 1)
        if not z or len(c) < k + 2:
            continue
        alt, ust = z
        if c[-1 - k] < alt and c[-2 - k] >= alt and c[len(c) - 1 - k:].max() <= ust:
            return alt, ust, k
    return None


TUTUNMA_BAKIS = 10       # PLAN.md 42: kırılım gününden önce bakılan kapanış sayısı
TUTUNMA_MIN = 2          # bunlardan en az kaçı bölgenin üstünde olmalı


def kirilim_turu(d, z):
    """PLAN.md 42: kırılan bölge gerçekten destek miydi? z = (alt, ust, kac_gun_once). Kırılım gününden önceki son
    TUTUNMA_BAKIS kapanışta (a) bölge dışındaki en yeni kapanış üst kenarın üstündeyse (üstten girdi) ve (b) en az
    TUTUNMA_MIN kapanış üst kenarın üstündeyse (tutundu) "destek"; değilse "direnc_donusu". z yoksa None."""
    if not z:
        return None
    alt, ust, k = z[0], z[1], int(z[2])
    c = d["Close"].to_numpy(float)
    once = c[max(0, len(c) - 1 - k - TUTUNMA_BAKIS):len(c) - 1 - k]
    dis = [x for x in once if x > ust or x < alt]
    ustten = bool(dis) and dis[-1] > ust
    return "destek" if ustten and int((once > ust).sum()) >= TUTUNMA_MIN else "direnc_donusu"


def onceki_destekler(d, trend_f=None):
    """Panel için: t−1, t−2, t−3 günlerinin ilk desteği (o günlerin verisiyle)."""
    from seviyeler import trend_cizgileri
    trend_f = trend_f or trend_cizgileri
    out = {}
    for k in range(1, V3_KIRILIM_GUN + 1):
        x = d.iloc[:-k]
        if len(x) < 60:
            continue
        try:
            tc = trend_f(x)
        except Exception:
            tc = None
        out[k] = ilk_destek_v3(x, tc)
    return out


def momentum_hacim_v3(d):
    """Kısa cümle: RSI yönü, MACD kesişimine yakınlık, hacim (ekran; ölçüme girmez)."""
    par = []
    if "RSI" in d and len(d) > 6 and np.isfinite(d["RSI"].iloc[-1]) and np.isfinite(d["RSI"].iloc[-6]):
        r, r5 = float(d["RSI"].iloc[-1]), float(d["RSI"].iloc[-6])
        par.append(f"güç göstergesi {r:.0f}, {'yükseliyor' if r > r5 + 1 else 'düşüyor' if r < r5 - 1 else 'yatay'}")
    if "MACDh" in d and "ATR" in d and len(d) > 2:
        h0, h1, a = float(d["MACDh"].iloc[-1]), float(d["MACDh"].iloc[-2]), float(d["ATR"].iloc[-1])
        if np.isfinite(h0) and np.isfinite(h1) and np.isfinite(a) and a > 0:
            if h0 < 0 and h0 > h1 and abs(h0) <= 0.05 * a:
                par.append("yukarı dönüşe (MACD kesişimi) yakın")
            elif h0 > 0 and h0 < h1 and abs(h0) <= 0.05 * a:
                par.append("aşağı dönüşe (MACD kesişimi) yakın")
            else:
                par.append("kısa vadeli ivme " + ("aşağı" if h0 < 0 else "yukarı"))
    if "Volume" in d and len(d) > 21:
        v = d["Volume"].astype(float)
        ort = v.iloc[-21:-1].mean()
        if np.isfinite(ort) and ort > 0:
            k = v.iloc[-1] / ort
            par.append(f"hacim ortalamanın {_o(k)} katı" if k >= V2_HACIM_KAT else "hacim normal")
    return ("Momentum ve hacim: " + ", ".join(par) + ".") if par else ""


def grafik_okuma_v3(d, trend=None, bist=True, onceki=None):
    """v3 okuma (PLAN.md madde 27). onceki: {k: ilk_destek_v3(t−k)}; None ise hesaplanır (panel).
    kod: kirilim_asagi / sert_mum / alim_onayli / alim_rr_zayif / alim_onaysiz / orta / destek_yok / hedef_yok."""
    des, dir_, a, c, hf = okuma_seviyeleri_v2(d, trend, yuvarlak=True)
    if onceki is None:
        onceki = onceki_destekler(d)
    from plan import fiyat_adimi
    adim = fiyat_adimi(c, bist)
    y = lambda v: _yuvarla(v, adim)
    guclu = [m for m in des if m["puan"] >= V3_GUCLU]
    alim = guclu[0] if guclu else None
    alim2 = guclu[1] if len(guclu) > 1 else None
    durak = [m for m in des if alim is None or m["ust"] > alim["ust"]][:1]
    durak = durak[0] if durak and durak[0] is not alim else None
    kir = kirilim_v3(d, onceki)
    ktur = kirilim_turu(d, kir)              # PLAN.md 42: "destek" ya da "direnc_donusu" (karar aynı, metin ayrı)
    donus = ktur == "direnc_donusu"
    if kir:   # rol değişimi: kırılan bölge ilk direnç
        kb = {"alt": kir[0], "ust": kir[1], "kaynak": ["dönülen direnç" if donus else "kırılan destek"], "tur": {"rol"},
              "puan": 0}
        dir_ = [kb] + [m for m in dir_ if m["alt"] > kir[1] or m["ust"] < kir[0]]
        dir_.sort(key=lambda m: m["alt"])
    uzak = [m for m in dir_ if m["alt"] >= c + V2_SATIS_MIN_ATR * a]
    yakin = [m for m in dir_ if m["alt"] < c + V2_SATIS_MIN_ATR * a]
    satis = uzak[0] if uzak else None
    satis2 = uzak[1] if len(uzak) > 1 else None
    engel = yakin[0] if yakin else None
    p = {"fiyat": c, "atr": a, "alim_alt": None, "alim_ust": None, "stop": None, "hedef1": None, "hedef2": None,
         "kirilim": None, "risk_odul": None, "destek_kaynak": [], "direnc_kaynak": [], "engel": None,
         "durak_alt": None, "durak_ust": None}
    if satis:
        p["kirilim"] = y(satis["ust"])
        p["hedef1"], p["direnc_kaynak"] = y(satis["alt"]), satis["kaynak"]
        p["hedef2"] = y(satis2["alt"]) if satis2 else None
    if engel:
        p["engel"] = y(engel["ust"])
    if durak:
        p["durak_alt"], p["durak_ust"] = y(durak["alt"]), y(min(durak["ust"], c))
    if alim:
        giris = min(c, alim["ust"])
        dip = min(alim["dipler"]) if alim["dipler"] else alim["alt"]
        stop = min(dip - V2_STOP_PAY_ATR * a, giris - V2_STOP_MIN_ATR * a)
        p.update(alim_alt=y(alim["alt"]), alim_ust=y(min(alim["ust"], c)), destek_kaynak=alim["kaynak"], stop=y(stop))
        if p["hedef1"] and giris > p["stop"]:
            p["risk_odul"] = round((p["hedef1"] - giris) / (giris - p["stop"]), 2)
    sert = sert_satis_mumu(d) or (len(d) > 23 and sert_satis_mumu(d.iloc[:-1]))
    lo = float(d["Low"].iloc[-1])
    yerinde = bool(alim and lo <= alim["ust"] + V2_DOKUNMA_ATR * a and c >= alim["alt"] and c - alim["ust"] <= 0.5 * a)
    onay, gerekce = onay_v2(d) if yerinde else (False, [])
    etiket, uzun = trend_etiketi(d), uzun_vade_v3(d)
    rr = p["risk_odul"]
    # senaryolar
    sen = []
    if kir:
        # ekran: aşağıdaki bölgeler sırayla, zayıflar işaretli (ölçüme girmez)
        hedefler = [f"{_bolge_yazi(m)} ({_kaynak_yazi(m)}{'' if m['puan'] >= V3_GUCLU else '; zayıf'})" for m in des[:3]]
        sen.append(("Aşağı", f"{_f(kir[0])} altında kaldıkça sırayla " + ", sonra ".join(hedefler) + " görülebilir."
                    if hedefler else f"{_f(kir[0])} altında kaldıkça yakında güçlü destek yok."))
        if alim:
            sen.append(("Tepki", f"{_bolge_yazi(alim)} bölgesinde tutunma (yeşil mum, alt iğne, hacim) gelirse tepki alımı "
                                 f"düşünülür; hedef {_bolge_yazi(satis) if satis else '—'}, zarar kes {_f(p['stop'])}."))
        if donus:
            sen.append(("Direnç aşılırsa", f"{_f(kir[1])} üstünde günlük kapanış direnci aşar; "
                                            + (f"hedef {_bolge_yazi(satis)}." if satis else "yukarı yol açılır.")))
        else:
            sen.append(("Sahte kırılım", f"{_f(kir[1])} üstünde günlük kapanış kırılımı boşa çıkarır; "
                                          + (f"hedef {_bolge_yazi(satis)}." if satis else "yukarı yol açılır.")))
    else:
        if alim and satis:
            on = f" Önce {_bolge_yazi(engel)} ({_kaynak_yazi(engel)}) geçilmeli." if engel else ""
            sen.append(("Yukarı", f"{_bolge_yazi(alim)} ({_kaynak_yazi(alim)}) üstünde kaldıkça hedef {_bolge_yazi(satis)} "
                                  f"({_kaynak_yazi(satis)}).{on}"))
        if satis:
            sonra = f"sıradaki hedef {_bolge_yazi(satis2)}" if satis2 else "yakında güçlü engel kalmıyor"
            sen.append(("Kırılım", f"{_f(satis['ust'])} üstünde günlük kapanış gelirse {sonra}."))
        if alim:
            sonra = f"{_bolge_yazi(alim2)} ({_kaynak_yazi(alim2)}) görülebilir" if alim2 else "yakında güçlü destek yok"
            sen.append(("Aşağı", (f"Önce ilk durak {_bolge_yazi(durak)} (zayıf). " if durak else "")
                                 + f"{_f(alim['alt'])} altında günlük kapanış senaryoyu bozar; {sonra}. Zarar kes: {_f(p['stop'])}."))
    if hf.get("ust") or hf.get("alt"):
        hw = [f"üstte {_f(hf['ust'][0])}" for _ in [0] if hf.get("ust")] + [f"altta {_f(hf['alt'][0])}" for _ in [0] if hf.get("alt")]
        sen.append(("Haftalık", "Haftalık grafikteki büyük seviyeler: " + ", ".join(hw) + "."))
    # karar cümlesi
    if kir:
        kod = "kirilim_asagi"
        ne = (f"Dirençten dönüş (fiyat {_f(kir[0])}–{_f(kir[1])} bölgesinin üstünde tutunamadı): {_f(kir[1])} üstünde "
              f"günlük kapanış olmadıkça alım yok." if donus else
              f"Destek kırıldı ({_f(kir[0])}–{_f(kir[1])}): {_f(kir[1])} geri alınmadıkça alım yok.")
        if sert:
            ne += " Sert satış mumu: düşen bıçak, 1–2 gün bekle."
    elif sert:
        kod, ne = "sert_mum", "Sert satış mumu (geniş gövde, dipte kapanış, yüksek hacim): düşen bıçak, 1–2 gün alım yok."
    elif not alim:
        kod, ne = "destek_yok", "Altta güçlü destek yok: düşen bıçak tutulmaz, dip oluşmasını bekle."
    elif not satis:
        kod, ne = "hedef_yok", "Yukarıda 1 ATR'den uzakta engel yok; hedef belirsiz, plan kurulamıyor."
    elif yerinde and onay and rr is not None and rr >= V3_RR_MIN:
        kod = "alim_onayli"
        ne = (f"Fiyat güçlü destekte ({_bolge_yazi(alim)}) ve tutunma onayı var ({', '.join(gerekce)}): {etiket}. "
              f"Zarar kes {_f(p['stop'])}, hedef {_bolge_yazi(satis)}.")
    elif yerinde and onay:
        kod, ne = "alim_rr_zayif", f"Fiyat güçlü destekte ve tutundu, ama risk/ödül zayıf (1:{_o(rr) if rr is not None else '?'}): kazanç, riske değmiyor."
    elif yerinde:
        kod, ne = "alim_onaysiz", f"Fiyat güçlü destekte ({_bolge_yazi(alim)}) ama tutunma onayı yok: yeşil mum, alt iğne ya da yüksek hacim bekle."
    else:
        kod = "orta"
        ne = (f"Güçlü destek {_bolge_yazi(alim)}" + (f", arada ilk durak {_bolge_yazi(durak)} (zayıf)" if durak else "")
              + ": fiyat oraya inip tutunmadan alım yok.")
    gun_deg = float(d["Close"].iloc[-1] / d["Close"].iloc[-2] - 1) if len(d) > 1 else 0.0
    return {"plan": p, "durum": ortalama_durumu(d), "mom_yon": momentum(d)[0], "momentum": momentum(d)[1],
            "momentum_hacim": momentum_hacim_v3(d), "senaryolar": sen, "ne_yapmali": ne, "kod": kod,
            "alim_sinyali": kod == "alim_onayli", "alim_yerinde": yerinde, "onay": onay, "onay_gerekce": gerekce,
            "etiket": etiket, "uzun_vade": uzun, "kirilim": kir, "kirilim_tur": ktur, "sert_mum": sert, "risk_odul": rr,
            "rr_zayif": rr is not None and rr < V3_RR_MIN, "gun_degisim": gun_deg, "sert_hareket": abs(gun_deg) >= V3_SERT_DUSUS,
            "engel_once": engel, "durak": durak, "haftalik": hf, "alim": alim, "satis": satis, "alim2": alim2, "satis2": satis2,
            "ilk_bolge": (des[0]["alt"], des[0]["ust"]) if des else None,
            "destekler": des, "direncler": dir_, "adim": adim}


# ---- v3 ekran yardımcıları (ölçüme girmez)
KONUM_CUMLE.update({
    "kirilim_asagi": "Destek kırıldı; geri alınmadıkça alım yok.",
    "direnc_donusu": "Dirençten dönüş; bölge üstünde kapanış olmadıkça alım yok.",
    "sert_mum": "Sert satış mumu: düşen bıçak, 1–2 gün alım yok.",
    "alim_onayli": "Fiyat güçlü destekte tutundu.",
    "alim_rr_zayif": "Fiyat güçlü destekte tutundu ama risk/ödül zayıf.",
    "alim_onaysiz": "Fiyat güçlü destekte; tutunma onayı yok.",
    "hedef_yok": "Yukarıda net bir hedef yok.",
})
UZUN_AD = {"yukarı": "Yukarı", "aşağı": "Aşağı", "yukarı ama bozuluyor": "Yukarı ama bozuluyor", "belirsiz": "Belirsiz"}


def harita_v3(g, gecti=False):
    """Özet kartı için v3 okumasının ekran hâli. gecti: RAPOR_26 sonucu. Geçmediyse 'alım' cümlesi harita diliyle
    yazılır. Dönüş: {ne, satirlar [(ad, değer, renk_anahtarı)], rr_uyari}."""
    p = g["plan"]
    ne = g["ne_yapmali"]
    if g["kod"] == "alim_onayli" and not gecti:
        ne = (f"Fiyat güçlü destekte tutundu ({', '.join(g['onay_gerekce'])}); {g['etiket']} haritası: zarar kes "
              f"{_f(p['stop'])}, hedef {_bolge_yazi(g['satis'])}. Bu kurulum geçmişte ölçüldü, endeksi geçmedi: "
              "tek başına alım sinyali değil.")
    bz = lambda m: _bolge_yazi(m).replace("–", " – ") if m else "—"
    satir = [("Güçlü destek", bz(g["alim"]), "poz")]
    if g.get("durak"):
        satir.append(("İlk durak (zayıf)", bz(g["durak"]), "gri"))
    if g.get("engel_once"):
        satir.append(("İlk direnç", bz(g["engel_once"]), "turuncu"))
    satir += [("Satış yeri", bz(g["satis"]), "turuncu"), ("Zarar kes", _f(p["stop"]) if p["stop"] else "—", "neg")]
    rr = g.get("risk_odul")
    if rr is not None:
        satir.append(("Risk / ödül", f"1 : {_o(rr)}", "neg" if rr < V3_RR_MIN else "poz"))
    uyari = (f"Risk/ödül zayıf (1:{_o(rr)}): hedefe kalan kazanç, zarar kese olan mesafenin 1,5 katından az."
             if rr is not None and rr < V3_RR_MIN else "")
    return {"ne": ne, "satirlar": satir, "rr_uyari": uyari}


def sert_hareket_notu(g, kod, etken_var=False):
    """|günlük değişim| ≥ %3 ise notlar listesinin başına konacak not ya da None."""
    if not g or not g.get("sert_hareket"):
        return None
    yon = "düşüş" if g["gun_degisim"] < 0 else "yükseliş"
    ek = " ve bağlı olduğu emtia / endeksi" if etken_var else ""
    return {"renk": "neg" if g["gun_degisim"] < 0 else "poz",
            "metin": f"Sert {yon} ({_y(g['gun_degisim'])} bugün): {kod} haberlerini{ek} kontrol et."}
