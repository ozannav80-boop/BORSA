"""Şirket olayları: sermaye artırımı ve temettü (İş Yatırım'ın KAP'tan derlediği tablo) ile haberlere düşen KAP duyuruları (geri alım, yeni iş, bedelli, birleşme, dava).

KAP'ın sitesi otomatik okumaya kapalıdır; resmî servisi abonelik ve anahtar ister. Bu yüzden duyurular haber başlığından okunur: eksik olabilir, aslı kap.org.tr'dedir.
Olay iyi ya da kötü diye PUANLANMAZ; yalnız ne olduğu ve neye bakılacağı yazılır.
"""
from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from xml.etree import ElementTree

from kurum.bicim import adet, f, s, y

ADRES = "https://www.isyatirim.com.tr/_layouts/15/IsYatirim.Website/StockInfo/CompanyInfoAjax.aspx/GetSermayeArttirimlari"
# (kod, ad, başlıkta aranan, neye bakılır). Sıra önemlidir: ilk uyan alınır.
TUR = (("geri_alim", "Pay geri alımı", r"geri al(ım|ın)", "Şirket kendi payını alıyor. Karar almak ile gerçekten almak ayrıdır; ne kadar alındığına bak."),
       ("bedelli", "Bedelli sermaye artırımı", r"\bbedelli\b", "Ortaklardan yeni para isteniyor. Katılmayanın payı küçülür; paranın nereye gideceğine bak."),
       ("bedelsiz", "Bedelsiz sermaye artırımı", r"\bbedelsiz\b", "Pay sayısı artar, fiyat aynı oranda bölünür; şirketin değeri değişmez."),
       ("temettu", "Temettü", r"temett[üu]|kâr pay[ıi]|kar pay[ıi] (dağıt|öde)", "Ödeme günü fiyat yaklaşık temettü kadar düşük açılır."),
       ("birlesme", "Birleşme, satış ya da satın alma", r"birleşme|satın al(dı|ıyor|acak|ma|ım)|devral|pay devri|hisse devri|bölünme", "Ödenen ya da alınan tutarı şirketin değeriyle kıyasla."),
       ("borc", "Kredi ya da borçlanma", r"kredi (sözleşme|anlaşma)|sendikasyon|eurobond|tahvil ihra|bono ihra|kira sertifika", "Şirket borç para buldu. Faizine, vadesine ve ne için kullanılacağına bak."),
       ("is", "Yeni iş ya da sözleşme", r"yeni iş ilişkisi|sipariş|ihale(yi|si| )|sözleşme imza|anlaşma imza|iş ald[ıi]|milyon(luk)? .*sözleşme|milyar(lık)? .*sözleşme", "Tutarı şirketin yıllık satışıyla kıyasla; işin kaç yıla yayıldığına bak."),
       ("hukuk", "Dava, ceza ya da inceleme", r"soruşturma|dava|ceza|kayyum|konkordato|işlem yasağı|tedbir karar", "Kesinleşti mi, tutarı ne kadar, ona bak."))
# aracı kurum işlemleri, hedef fiyat ve genel listeler olay değildir
GURULTU = re.compile(r"hedef fiyat|yüklü (alım|satış)|model portföy|bofa|hisse (analiz|yorum)|teknik analiz|bilanço (analiz|yorum)|potansiyel|beklenti|tahmin|öngör|fırsat|ne zaman|nedir|nasıl|ödeme tarihi|verimi ve geçmiş|\b\d+ şirket|bu hafta|günün|en çok|hangi hisse|takvim|al[ıi]m sat[ıi]mlar[ıi]", re.I)
SORGU = "(\"geri alım\" OR \"geri alınması\" OR \"yeni iş ilişkisi\" OR sipariş OR ihale OR sözleşme OR bedelli OR bedelsiz OR temettü OR \"satın alma\" OR birleşme OR soruşturma)"
HABER_GUN = 45


def kucuk(m: str) -> str:
    return m.replace("İ", "i").replace("I", "ı").lower()


def tur(baslik: str) -> tuple | None:
    m = kucuk(baslik)
    return None if GURULTU.search(m) else next((t for t in TUR if re.search(t[2], m)), None)


def tutar(baslik: str) -> tuple[float, str] | None:
    """"15 milyar TL'lik" -> (15e9, "TL"). Başlıkta tek tutar yoksa None."""
    l = re.findall(r"(\d{1,3}(?:[.,]\d+)?)\s*(milyar|milyon)\s*(tl|lira|dolar|usd|\$|euro|avro)", kucuk(baslik))
    if len(l) != 1:
        return None
    n, b, p = l[0]
    return float(n.replace(",", ".")) * (1e9 if b == "milyar" else 1e6), "TL" if p in ("tl", "lira") else "USD" if p in ("dolar", "usd", "$") else "EUR"


def ilgili(baslik: str, kod: str, adlar: tuple[str, ...]) -> bool:
    """Başlık bu şirketten mi söz ediyor? Kod ya da bilinen adı geçmeli; ikiden çok kod sayan listeler sayılmaz."""
    if len(set(re.findall(r"\*([A-Z]{4,5})\*", baslik)) - {kod}) >= 1:
        return False
    return bool(re.search(rf"(?<![A-Z]){kod}(?![A-Z])", baslik)) or any(a in kucuk(baslik) for a in adlar if len(a) >= 3)


def haberden(l: list[dict], kod: str, adlar: tuple[str, ...], bugun: date, gun: int = HABER_GUN) -> list[dict]:
    """l: [{baslik, link, kaynak, zaman}]. Aynı olayın tekrarları (aynı tür, 5 gün içinde) tek satır olur; en erken haber kalır, kaç haber olduğu yazılır."""
    z = []
    for h in l:
        t = tur(h["baslik"])
        if t and h.get("zaman") and ilgili(h["baslik"], kod, adlar) and 0 <= (bugun - h["zaman"].date()).days <= gun:
            z.append(dict(tarih=h["zaman"].date(), kod=t[0], ad=t[1], baslik=re.sub(r"\*+", "", h["baslik"]).strip(), bak=t[3], link=h.get("link"), kaynak=h.get("kaynak") or "", tutar=tutar(h["baslik"]), n=1))
    out: list[dict] = []
    for h in sorted(z, key=lambda q: (q["tarih"], q["tutar"] is None)):
        o = next((q for q in out if q["kod"] == h["kod"] and (h["tarih"] - q["tarih"]).days <= 5), None)
        if o is None:
            out.append(h)
        else:
            o["n"] += 1
            o["tutar"] = o["tutar"] or h["tutar"]
    return out[::-1]


def haber_adresi(kod: str, ad: str | None = None, gun: int = HABER_GUN) -> str:
    return "https://news.google.com/rss/search?" + urllib.parse.urlencode({"q": f'({kod}{f" OR {chr(34)}{ad}{chr(34)}" if ad else ""}) {SORGU} when:{gun}d', "hl": "tr", "gl": "TR", "ceid": "TR:tr"})


def haber_coz(ham: bytes) -> list[dict]:
    """Google Haberler RSS -> [{baslik, link, kaynak, zaman}]."""
    out = []
    for it in ElementTree.fromstring(ham).iter("item"):
        b, k = (it.findtext("title") or "").strip(), (it.findtext("source") or "").strip()
        try:
            t = parsedate_to_datetime(it.findtext("pubDate") or "").astimezone(timezone(timedelta(hours=3)))
        except (TypeError, ValueError):
            t = None
        out.append(dict(baslik=b.removesuffix(" - " + k), link=it.findtext("link"), kaynak=k, zaman=t))
    return out


def haber_al(kod: str, ad: str | None = None) -> list[dict]:
    r = urllib.request.Request(haber_adresi(kod, ad), headers={"User-Agent": "Mozilla/5.0"})
    return haber_coz(urllib.request.urlopen(r, timeout=10).read())


def sermaye_al(kod: str) -> list[dict]:
    r = urllib.request.Request(ADRES, data=json.dumps(dict(hisseKodu=kod, hisseTanimKodu="", yil=0, zaman="HEPSI", endeksKodu="09", sektorKodu="")).encode(), headers={"Content-Type": "application/json; charset=utf-8", "User-Agent": "Mozilla/5.0"})
    return json.loads(json.load(urllib.request.urlopen(r, timeout=15))["d"])


def sermayeden(l: list[dict], kod: str, bugun: date, yil: int = 3) -> list[dict]:
    """Kaynağın satırları -> olaylar. Tutarlar TL; oranlar yüzdedir."""
    out = []
    for q in l:
        if q.get("SHHE_HS_KODU") != kod or not q.get("SHHE_TARIH"):
            continue
        g = datetime.fromtimestamp(q["SHHE_TARIH"] / 1000, timezone(timedelta(hours=3))).date()
        if (bugun - g).days > 366 * yil:
            continue
        v = lambda k: float(q.get(k) or 0)
        ser = v("HSP_BOLUNME_ONCESI_SERMAYE")
        ekle = lambda k, ad, m, **ek: out.append(dict(tarih=g, kod=k, ad=ad, metin=m, **ek))
        if v("SHHE_NAKIT_TM_TUTAR"):
            ekle("temettu", "Temettü", f"Toplam {_tl(v('SHHE_NAKIT_TM_TUTAR'))}" + (f", pay başına brüt {f(round(v('SHHE_NAKIT_TM_ORAN') / 100, 4))} TL" if v("SHHE_NAKIT_TM_ORAN") else "") + ".", tutar=v("SHHE_NAKIT_TM_TUTAR"))
        if v("SHHE_BDLI_ORAN"):
            ekle("bedelli", "Bedelli sermaye artırımı", f"Sermayenin {y(v('SHHE_BDLI_ORAN') / 100)} kadarı yeni pay çıkarıldı; ortaklardan para istendi.", tutar=v("SHHE_BDLI_TUTAR"))
        if v("SHHE_RHK_ORAN"):
            ekle("tahsisli", "Yeni pay (başkasına satıldı)", f"Sermayenin {y(v('SHHE_RHK_ORAN') / 100, 1)} kadarı yeni pay çıkarıldı ve eski ortaklara sunulmadı" + (f" (alan: {str(q['SHHE_ACIKLAMA'])[:60]})" if q.get("SHHE_ACIKLAMA") else "") + "; eski ortağın payı küçüldü.", tutar=v("SHHE_RHK_TUTAR"))
        bz = v("SHHE_BDSZ_IK_ORAN") + v("SHHE_BDSZ_TM_ORAN") + v("SHHE_BDSZ_BU_ORAN")
        if bz:
            ekle("bedelsiz", "Bedelsiz pay", f"%{adet(round(bz))} bedelsiz: 100 pay {adet(round(100 + bz))} pay oldu, fiyat aynı oranda bölündü.", tutar=ser * bz / 100)
    return sorted(out, key=lambda q: q["tarih"], reverse=True)


def _tl(v: float) -> str:
    return f"{s(v / 1e9)} milyar TL" if v >= 1e9 else f"{adet(round(v / 1e6))} milyon TL"


def kiyas(o: dict, piyasa: float | None, satis: float | None, kur: dict[str, float | None]) -> str:
    """Haberdeki tutarın şirkete göre büyüklüğü; hesaplanamıyorsa boş."""
    if not o.get("tutar"):
        return ""
    v, p = o["tutar"]
    k = 1.0 if p == "TL" else kur.get(p)
    if not k:
        return ""
    if o["kod"] == "is":
        return f"Tutar, şirketin son 12 aylık satışının {y(v * k / satis, 1)} kadarı." if satis and satis > 0 else ""
    return f"Tutar, şirketin bugünkü piyasa değerinin {y(v * k / piyasa, 1)} kadarı." if piyasa else ""
