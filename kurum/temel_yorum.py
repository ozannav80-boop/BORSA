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
    if v > 3:
        return f"{s(1 + v)} katına çıktı (bu kadar büyük bir sıçrama bir kerelik olabilir)"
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


def _borc_neden(a: dict) -> str:
    """Borç emsalin gerisindeyse hangi ölçü yüzünden olduğunu söyler; 'rahat' sözüyle çelişki kalmasın."""
    if a["gruplar"].get("borc", 50) > 40:
        return ""
    ad = {"net_borc_favok": "net borç", "cari": "kısa vadeli borcu ödeme gücü", "faiz_karsilama": "faizi karşılama gücü"}
    z = [f"{ad[r['kod']]} ({s(r['deger'])}, emsalde {s(r['emsal'])})" for r in a["satirlar"] if r["kod"] in ad and r["sira"] is not None and r["sira"] < 40]
    return f"Emsalinin gerisinde kaldığı yer: {', '.join(z)}." if z else ""


@pazar.metin
def kisa(a: dict) -> str:
    """Yaklaşık 20 saniye: sağlık, en iyi ve en zayıf yan, değer, son bilanço, en önemli uyarı."""
    n = a["sembol"].replace(".IS", "")
    m = [{"güçlü": f"{n} mali olarak emsallerinden sağlam duruyor.", "orta": f"{n} mali olarak emsallerine yakın, ortalama bir şirket.",
          "zayıf": f"{n} mali olarak emsallerinin gerisinde.", None: f"{n} için mali sağlık notu verecek kadar veri yok."}[a["saglik_ad"]]]
    g = {k: v for k, v in a["gruplar"].items() if k != "deger"}
    if len(g) >= 2:
        gb = _v("gelir_buyume", a)["deger"]
        tek = " (tek çeyreklik büyük bir satış sıçramasından geliyor)" if gb is not None and gb > 3 and max(g, key=g.get) == "buyume" else ""
        i, z = max(g, key=g.get), min(g, key=g.get)
        if g[i] >= 60 and g[z] <= 40:
            m.append(f"En iyi yanı {GRUP[i]}{tek}, en zayıf yanı {GRUP[z]}.")
        elif g[i] >= 60:
            m.append(f"Öne çıkan yanı {GRUP[i]}{tek}.")
        elif g[z] <= 40:
            m.append(f"En zayıf yanı {GRUP[z]}.")
    m.append(_deger(a))
    b = a["bilanco"]
    if b:
        q = b["son"]["surpriz"]
        m.append("Son bilançosunda kâr analist beklentisiyle hemen hemen aynı geldi." if abs(q) < .5 else f"Son bilançosunda kâr analist beklentisinin {y(abs(q) / 100)} {'üstünde' if q > 0 else 'altında'} geldi.")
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
    ekle("Para kazanma gücü", [r["deger"] is not None and r["deger"] > .8 and "Aşağıdaki oran, şirketin özkaynağı kârına göre çok küçük olduğu için bu kadar yüksek; asıl kârlılık için satıştan kalan paya bak.",
                               r["deger"] is not None and f"Ortakların 100 lirasıyla yılda {s(100 * r['deger'], 0)} lira {'kâr ediyor' if r['deger'] > 0 else 'sonuç üretiyor, yani zarar ediyor'}" + (f"; emsalde {s(100 * r['emsal'], 0)} lira." if r["emsal"] is not None else "."),
                               nm["deger"] is not None and (f"Son 12 ayda satışının {y(nm['deger'], 1)} kadarı net kâr olarak kaldı." if nm["deger"] >= 0 else f"Son 12 ayda satışının {y(-nm['deger'], 1)} kadarı büyüklüğünde zarar yazdı."),
                               fm["deger"] is not None and fm["emsal"] is not None and f"Ana işinin kârlılığı (FAVÖK marjı) {y(fm['deger'], 1)}, emsalde {y(fm['emsal'], 1)}.",
                               "Yüksek enflasyonda kârlılık rakamları olduğundan yüksek görünebilir; bu yüzden emsalle karşılaştırmak daha doğru." if r["deger"] is not None and a["pazar"] == "bist" else ""])
    if a["finansal"]:
        ekle("Borç", ["Banka ve finans şirketinde borç, işin hammaddesidir; sanayi şirketinin borç ölçüleri burada kullanılmadı."])
    else:
        nb, fk = _v("net_borc_favok", a)["deger"], _v("faiz_karsilama", a)["deger"]
        ekle("Borç", [nb is not None and ("Nakdi borcundan fazla; borç baskısı yok." if nb <= 0 else f"Net borcu, ana işinden kazandığı yıllık paranın (FAVÖK) {s(nb)} katı: {'rahat' if nb < 1.5 else 'yönetilebilir' if nb <= 3 else 'yüksek'}."),
                      fk is not None and (f"Faaliyet kârı faiz giderini {s(fk)} kez karşılıyor." if fk >= 1 else "Faaliyet kârı faiz giderine yetmiyor."),
                      _borc_neden(a)])
    gb, kb = _v("gelir_buyume", a)["deger"], _v("kar_buyume", a)["deger"]
    ekle("Büyüme", [gb is not None and f"Son çeyrekte satışlar geçen yılın aynı çeyreğine göre {_degisim(gb)}.", kb is not None and f"{'Aynı çeyrekte' if gb is not None else 'Son çeyrekte'} kâr {_degisim(kb)}{'' if gb is not None else ' (geçen yılın aynı çeyreğine göre)'}.",
                    kb is not None and kb > 0 and nm["deger"] is not None and nm["deger"] < 0 and "Yine de son 12 ayın toplamı zarar; tek çeyrek durumu düzeltmeye yetmemiş.", a["pazar"] == "bist" and (gb is not None or kb is not None) and "Enflasyon muhasebesi yıllar arası karşılaştırmayı bozabilir; bu rakamlara tek başına güvenme."])
    if a["f_skor"]:
        q = a["f_skor"]
        ek = [TERS[k] for k, v in q["maddeler"].items() if not v]
        ekle("Sağlık kontrolü", [f"{q['yil']} tablolarında {q['soru']} sorudan {q['puan']} tanesi olumlu (Piotroski kontrol listesi).", ek and f"Olumsuzlar: {', '.join(ek)}.",
                                 a["saglik_ad"] == "zayıf" and q["puan"] / q["soru"] > .7 and "Bu liste şirketi kendi geçen yılıyla kıyaslar: şirket toparlanıyor ama benzerlerinin hâlâ gerisinde.",
                                 "zarar etti" in ek and (nm["deger"] or 0) > 0 and f"{q['yil']} yılı zararla kapandı; yukarıdaki kâr son 12 ayındır."])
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
