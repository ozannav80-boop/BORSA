"""Temel analizin konuşma dili: temel.analiz sözlüğünü okur, hesap yapmaz, AL/SAT demez. Yatırım tavsiyesi değildir."""
from __future__ import annotations

from datetime import date

from kurum import pazar
from kurum.bicim import f, s, y

GRUP = {"kalite": "kârlılık", "borc": "borç durumu", "buyume": "büyüme", "deger": "fiyatın ucuzluğu"}


TERS = {"Şirket kâr etti": "zarar etti", "Faaliyetten nakit girdi": "ana işinden nakit girmedi", "Varlık kârlılığı arttı": "varlık kârlılığı düştü",
        "Nakit, kârdan büyük (kâr gerçek)": "kârın tamamı nakde dönmedi", "Uzun vadeli borç payı azaldı": "uzun vadeli borç payı arttı",
        "Kısa vadeli ödeme gücü arttı": "kısa vadeli ödeme gücü düştü", "Yeni pay çıkarmadı": "pay sayısı arttı", "Brüt marj arttı": "brüt marj düştü", "Varlıklar daha verimli": "varlıklar daha az verimli kullanıldı"}


def _yak(v: float) -> str:
    """Hesap sonucu fiyat: kuruş hassasiyeti yokmuş gibi yuvarlanır."""
    return f(round(v)) if v >= 100 else s(v, 1)


def _degisim(v: float) -> str:
    return "değişmedi" if abs(v) < .005 else f"{y(abs(v))} {'arttı' if v > 0 else 'azaldı'}"


def _tarih(t: str) -> str:
    return f"{date.fromisoformat(t[:10]):%d.%m.%Y}"


def _v(k: str, a: dict):
    return next(r for r in a["satirlar"] if r["kod"] == k)


def olcu(v: float | None, bicim: str) -> str:
    return "veri yok" if v is None else y(v, 1) if bicim == "y" else s(v, 1)


def _deger(a: dict) -> str:
    kim = "Sektöründeki benzer şirketlere" if a["dar_emsal"] else "Sektöründe yeterli şirket olmadığı için genel listeye"
    return {"emsaline göre ucuz": f"{kim} göre fiyatı düşük görünüyor.", "emsaline göre pahalı": f"{kim} göre fiyatı yüksek görünüyor.", "emsaline yakın": f"{kim} göre fiyatı olağan görünüyor.",
            "belirsiz": "Değerleme yöntemleri farklı şeyler söylüyor; ucuz ya da pahalı demek doğru olmaz.", None: "Fiyatının ucuz mu pahalı mı olduğunu söyleyecek kadar veri yok."}[a["deger_ad"]]


@pazar.metin
def kisa(a: dict) -> str:
    """Yaklaşık 20 saniye: sağlık, en iyi ve en zayıf yan, değer, son bilanço, en önemli uyarı."""
    n = a["sembol"].replace(".IS", "")
    m = [{"güçlü": f"{n} mali olarak emsallerinden sağlam duruyor.", "orta": f"{n} mali olarak emsallerine yakın, ortalama bir şirket.",
          "zayıf": f"{n} mali olarak emsallerinin gerisinde.", None: f"{n} için mali sağlık notu verecek kadar veri yok."}[a["saglik_ad"]]]
    g = {k: v for k, v in a["gruplar"].items() if k != "deger"}
    if len(g) >= 2:
        i, z = max(g, key=g.get), min(g, key=g.get)
        if g[i] >= 60 and g[z] <= 40:
            m.append(f"En iyi yanı {GRUP[i]}, en zayıf yanı {GRUP[z]}.")
        elif g[i] >= 60:
            m.append(f"Öne çıkan yanı {GRUP[i]}.")
        elif g[z] <= 40:
            m.append(f"En zayıf yanı {GRUP[z]}.")
    m.append(_deger(a))
    b = a["bilanco"]
    if b:
        q = b["son"]["surpriz"]
        m.append(f"Son bilançosunda kâr analist beklentisinin {y(abs(q) / 100)} {'üstünde' if q > 0 else 'altında'} geldi.")
    if a["sonraki"]:
        m.append(f"Sıradaki bilanço için beklenen tarih {_tarih(a['sonraki'])}.")
    uy = [u for u in a["uyari"] if not u.startswith("Değerleme")]              # değerleme çelişkisi yukarıda söylendi
    if uy:
        m.append("Dikkat: " + uy[0].replace("İ", "i", 1)[0].lower() + uy[0][1:].replace(": ", ", "))
    return " ".join(m)


@pazar.metin
def bolumler(a: dict) -> list[dict]:
    out = []

    def ekle(b, p):
        t = " ".join(q for q in p if q)
        if t:
            out.append(dict(baslik=b, metin=t))

    r, nm, fm = _v("roe", a), _v("net_marj", a), _v("favok_marj", a)
    ekle("Para kazanma gücü", [r["deger"] is not None and f"Ortakların 100 lirasıyla yılda {s(100 * r['deger'], 0)} lira {'kâr ediyor' if r['deger'] > 0 else 'sonuç üretiyor, yani zarar ediyor'}" + (f"; emsalde {s(100 * r['emsal'], 0)} lira." if r["emsal"] is not None else "."),
                               nm["deger"] is not None and f"Satışının {y(nm['deger'], 1)} kadarı net {'kâra' if nm['deger'] >= 0 else 'zarara'} dönüyor.",
                               fm["deger"] is not None and fm["emsal"] is not None and f"Ana işinin kârlılığı (FAVÖK marjı) {y(fm['deger'], 1)}, emsalde {y(fm['emsal'], 1)}.",
                               "Yüksek enflasyonda kârlılık rakamları olduğundan yüksek görünebilir; bu yüzden emsalle karşılaştırmak daha doğru." if r["deger"] is not None and a["pazar"] == "bist" else ""])
    if a["finansal"]:
        ekle("Borç", ["Banka ve finans şirketinde borç, işin hammaddesidir; sanayi şirketinin borç ölçüleri burada kullanılmadı."])
    else:
        nb, fk = _v("net_borc_favok", a)["deger"], _v("faiz_karsilama", a)["deger"]
        ekle("Borç", [nb is not None and ("Nakdi borcundan fazla; borç baskısı yok." if nb <= 0 else f"Net borcu, ana işinden kazandığı yıllık paranın (FAVÖK) {s(nb)} katı: {'rahat' if nb < 1.5 else 'yönetilebilir' if nb <= 3 else 'yüksek'}."),
                      fk is not None and (f"Faaliyet kârı faiz giderini {s(fk)} kez karşılıyor." if fk >= 1 else "Faaliyet kârı faiz giderine yetmiyor.")])
    gb, kb = _v("gelir_buyume", a)["deger"], _v("kar_buyume", a)["deger"]
    ekle("Büyüme", [gb is not None and f"Satışlar bir yılda {_degisim(gb)}.", kb is not None and f"Kâr {_degisim(kb)}.", a["pazar"] == "bist" and (gb is not None or kb is not None) and "Enflasyon muhasebesi yıllar arası karşılaştırmayı bozabilir; bu rakamlara tek başına güvenme."])
    if a["f_skor"]:
        q = a["f_skor"]
        ek = [TERS[k] for k, v in q["maddeler"].items() if not v]
        ekle("Sağlık kontrolü", [f"{q['yil']} tablolarında {q['soru']} sorudan {q['puan']} tanesi olumlu (Piotroski kontrol listesi).", ek and f"Olumsuzlar: {', '.join(ek)}."])
    ekle("Değer", [_deger(a), len(a["bant"]) >= 2 and "Yöntemlerin verdiği fiyatlar: " + ", ".join(f"{b['ad']} {_yak(b['fiyat'])}" for b in a["bant"]) + ". Bunlar hedef fiyat değil, 'benzer şirketler gibi fiyatlansaydı' hesabıdır."])
    h = a["hedef"]
    if h:
        ekle("Analist beklentisi", [f"{h['n']} analistin hedef ortalaması {_yak(h['ort'])} (en düşük {_yak(h['alt'])}, en yüksek {_yak(h['ust'])}); bugünkü fiyata göre {y(h['fark'], 0, True)}." if h["alt"] and h["ust"] else f"{h['n']} analistin hedef ortalaması {_yak(h['ort'])}.",
                                    "Hedefler yüksek enflasyon nedeniyle çoğu zaman yukarıdadır ve sık değişir; tek başına alım nedeni değildir." if a["pazar"] == "bist" else "Hedefler sık değişir ve çoğu zaman iyimserdir; tek başına alım nedeni değildir."])
    b = a["bilanco"]
    if b:
        ekle("Bilanço karnesi", [f"Beklenti bilinen son {b['n']} açıklamanın {b['ustunde']} tanesinde kâr beklentiyi aştı.", f"Son açıklama {_tarih(b['son']['tarih'])}: beklenen {f(b['son']['beklenen'])}, gelen {f(b['son']['gerceklesen'])} (hisse başı kâr).",
                                 "Beklentiyi aşan bilançonun sonradan kazandırdığını kendi ölçümümüzde kanıtlayamadık: son yıllarda yeterli kayıt yok."])
    ekle("Uyarılar", a["uyari"])
    return out
