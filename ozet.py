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
