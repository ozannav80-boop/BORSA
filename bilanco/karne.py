"""Şirket karnesi: altı soruda şirketin durumu, sektöründeki yeri ve tek cümlelik sonucu. Yalnız aynı borsanın şirketleriyle kıyaslar. AL/SAT üretmez. Yatırım tavsiyesi değildir."""
from __future__ import annotations

import json
from functools import lru_cache

from bilanco import banka_oran, enflasyon as E, evren, olcu, tablo, usta
from bilanco.tablo import BANKA, SANAYI, SIGORTA
from kurum.bicim import s, y

IYI, ORTA, ZAYIF, YOK = "iyi", "orta", "zayif", "yok"
FIYAT = ("fk", "fd_favok", "pddd")
IYI_UCUZ = "İyi şirket, fiyatı benzerlerinden ucuz"
BUTUN = "Bütün borsa (sanayi ve hizmet)"
BASARI = {SANAYI: ("roe_gercek", "roce", "favok_marj", "net_marj", "satis_buyume", "faaliyet_kar_buyume"), BANKA: ("roe_gercek", "faiz_marji", "gider_gelir", "satis_buyume", "kar_buyume"), SIGORTA: ("roe_gercek", "net_marj", "satis_buyume", "kar_buyume")}


def lira(v: float | None, para: str = "TL") -> str:
    """Büyük tutar: 34,7 milyar TL."""
    if v is None:
        return "veri yok"
    a, i = abs(v), "−" if v < 0 else ""
    for b, ad in ((1e12, "trilyon"), (1e9, "milyar"), (1e6, "milyon"), (1e3, "bin")):
        if a >= b:
            return f"{i}{s(a / b, 0 if a / b >= 100 else 1)} {ad} {para}"
    return f"{i}{s(a, 0)} {para}"


def deg(v: float, ne: str = "") -> str:
    """'%8 arttı' / 'değişmedi' / '4 katına çıktı'."""
    if v > 2:
        return f"{s(1 + v)} katına çıktı"
    if v <= -1:
        return "eksiye döndü"
    return "aynı kaldı" if abs(v) < .005 else f"{y(abs(v))} {'arttı' if v > 0 else 'azaldı'}"


def donem_adi(d: tuple[int, int]) -> str:
    return f"{d[0]} yılı" if d[1] == 12 else f"{d[0]} ilk {d[1]} ay"


# ---------- karşılaştırma ----------
def carpanli(o: dict) -> dict:
    """Evren kaydı + kendi çarpanları (tek sözlük)."""
    return {**o, **{k: v for k, v in olcu.carpan(o, o.get("piyasa")).items() if k != "piyasa"}}


@lru_cache(maxsize=1)
def _bist(s: tuple) -> dict[str, dict]:
    return {k: {**carpanli(o), **banka_oran.al(k)} for k, o in evren.oku()["sirket"].items()}


def bist() -> dict[str, dict]:
    return _bist((evren.surum(evren.DOSYA), evren.surum(banka_oran.DOSYA)))


def akranlar(sembol: str, o: dict, hepsi: dict[str, dict], kol: str | None) -> tuple[dict[str, dict], str]:
    """Kıyas grubu: aynı iş kolundaki, aynı tablo türündeki şirketler; yeterli değilse aynı sektör, o da olmazsa borsadaki aynı tür şirketler. Yatırım ortaklığı ve küçük şirket ayrımı yapılmaz."""
    ay = {k: z for k, z in hepsi.items() if k != sembol and z["tur"] == o["tur"]}
    g = {k: z for k, z in ay.items() if kol and z.get("kol") == kol}
    if len(g) >= evren.EN_AZ:
        return g, kol or ""
    sk = (hepsi.get(sembol) or o).get("sektor")
    g = {k: z for k, z in ay.items() if sk and z.get("sektor") == sk}
    if len(g) >= evren.EN_AZ and kol not in evren.TEK_KOL:
        return g, evren.SEKTOR_TR.get(sk, sk)
    return ay, {SANAYI: BUTUN, BANKA: "Banka", SIGORTA: "Sigorta"}[o["tur"]]


def yuzdelik(v: float | None, liste: list[float | None], yon: int = 1) -> float | None:
    """100 en iyi, 0 en kötü."""
    z = [q for q in liste if q is not None]
    if v is None or len(z) < evren.EN_AZ:
        return None
    return 100 * (sum(yon * v > yon * q for q in z) + .5 * sum(v == q for q in z)) / len(z)


def puan(o: dict, grup: list[dict], olculer: tuple) -> float | None:
    p = [q for k in olculer if (q := yuzdelik(o.get(k), [z.get(k) for z in grup], evren.OLCU[k][1])) is not None]
    return sum(p) / len(p) if len(p) >= 2 else None


def sirala(sembol: str, o: dict, ak: dict[str, dict], olculer: tuple) -> tuple[int, int] | None:
    """(sıra, şirket sayısı): bütün gruptaki şirketler aynı yolla puanlanır."""
    hep = {**ak, sembol: o}
    p = {k: q for k, z in hep.items() if (q := puan(z, [w for m, w in hep.items() if m != k], olculer)) is not None}
    return (1 + sum(v > p[sembol] for v in p.values()), len(p)) if sembol in p and len(p) > evren.EN_AZ else None


@lru_cache(maxsize=4)
def greenblatt_sirasi(anahtar: str) -> dict[str, dict]:
    """Bütün borsada iki sıranın toplamı. Finans ve elektrik şirketleri dışarıda; faaliyet kârı eksi olan ve günlük işlemi çok sığ olan giremez."""
    z = {k: o for k, o in bist().items() if o["tur"] == SANAYI and o.get("kol") not in ("Elektrik ve gaz", "Yatırım ortaklığı", "Gayrimenkul", "Aracı kurum", "Leasing, faktoring ve finansman", "Holding") and (o.get("kazanc_verimi") or 0) > 0 and (o.get("roc") or 0) > 0 and (o.get("piyasa") or 0) >= 1e9}
    a = {k: n + 1 for n, k in enumerate(sorted(z, key=lambda k: -z[k]["kazanc_verimi"]))}
    b = {k: n + 1 for n, k in enumerate(sorted(z, key=lambda k: -z[k]["roc"]))}
    t = {k: n + 1 for n, k in enumerate(sorted(z, key=lambda k: a[k] + b[k]))}
    return {k: dict(verim=a[k], getiri=b[k], toplam=t[k], n=len(z)) for k in z}


def baglam(sembol: str, o: dict, c: dict, hepsi: dict[str, dict], bist_mi: bool, kol: str | None, **ek) -> dict:
    """Usta listelerinin ihtiyaç duyduğu karşılaştırma bilgisi."""
    ak, ad = akranlar(sembol, o, hepsi, kol)
    anahtar = set(evren.OLCU) | {"fvok_marj", "roe", "kazanc_verimi"}
    return dict(bist=bist_mi, kol=kol, akran=ak, akran_ad=ad, medyan={k: olcu.medyan([z.get(k) for z in ak.values()]) for k in anahtar}, buyukluk=yuzdelik(c.get("piyasa"), [z.get("piyasa") for z in hepsi.values()]),
                greenblatt=greenblatt_sirasi(evren.oku()["cekim"] or "").get(sembol) if bist_mi else None, **ek)


# ---------- altı soru ----------
def _kar(o: dict, x: dict) -> dict:
    r = o.get("roe_gercek")
    if (o.get("net") or 0) < 0:
        return dict(durum=ZAYIF, cumle="Hayır, son 12 ayda zarar yazdı.", sayi=lira(o["net"], x["para"]))
    if r is None:
        return dict(durum=YOK, cumle="Özkaynağı eksi ya da verisi eksik; kârlılığı ölçülemiyor.", sayi="veri yok")
    es = (.10, .03) if x["bist"] else (.15, .08)
    en = " (dolar ya da avro bazlı tablosuna göre)" if o.get("dovizli") else " (enflasyon düşüldükten sonra)" if x["bist"] else ""
    return dict(durum=IYI if r >= es[0] else ORTA if r >= es[1] else ZAYIF, sayi=y(r),
                cumle=f"Ortakların 100 lirasıyla son 12 ayda {s(100 * r, 0 if r >= .1 else 1)} lira kazandı{en}.{' Oranın bu kadar yüksek çıkması, özkaynağının kârına göre küçük kalmasındandır; satıştan kalan paya da bak.' if r > .8 else ''}" if r >= 0 else f"Kâr yazdı ama enflasyonun gerisinde: ortakların 100 lirası gerçekte {s(100 + 100 * r, 0)} liraya indi.")


def _sektor(sembol: str, o: dict, x: dict) -> dict:
    sr = sirala(sembol, o, x["akran"], BASARI[o["tur"]])
    if not sr:
        return dict(durum=YOK, cumle="Kıyaslanacak yeterli şirket yok.", sayi="veri yok")
    i, n = sr
    p = (n - i) / (n - 1)
    ust = "en iyisi" if i == 1 else "en iyilerden" if p >= 2 / 3 else "ortalarda" if p >= 1 / 3 else "gerilerde"
    return dict(durum=IYI if p >= 2 / 3 else ORTA if p >= 1 / 3 else ZAYIF, sayi=f"{i} / {n}", cumle=f"Kârlılık ve büyümede {'borsadaki ' + str(n) + ' sanayi ve hizmet şirketi' if x['akran_ad'] == BUTUN else x['akran_ad'] + ' grubundaki ' + str(n) + ' şirket'} içinde {i}. sırada: {ust}.")


def _buyume(o: dict, x: dict) -> dict:
    a, f = o.get("satis_buyume"), o.get("faaliyet_kar_buyume") if o["tur"] == SANAYI else o.get("kar_buyume")
    if a is None:
        return dict(durum=YOK, cumle="Büyümesini ölçecek veri yok.", sayi="veri yok")
    ne = "gelirleri" if o["tur"] == BANKA else "prim üretimi" if o["tur"] == SIGORTA else "satışı"
    k = "" if f is None else f" {'Faaliyet kârı' if o['tur'] == SANAYI else 'Net kârı'} ise {deg(f)}."
    on = f"Enflasyon düşüldüğünde {ne} geçen yılın aynı dönemine göre " if x["bist"] else f"{x.get('buyume_donemi', 'Geçen yıla göre')} {ne} "
    es = .05 if x["bist"] else .08
    ters = f is not None and f < -.1 and a > 0
    return dict(durum=ORTA if ters else IYI if a >= es else ORTA if a >= (-.05 if x["bist"] else 0) else ZAYIF, sayi=y(a, 0, True), cumle=f"{on}{deg(a)}.{k}".replace("  ", " "))


def _borc(o: dict, x: dict) -> dict:
    if o["tur"] == BANKA:
        v, m = o.get("ozkaynak_aktif"), x["medyan"].get("ozkaynak_aktif")
        sy, sm = o.get("syr"), x["medyan"].get("syr")
        if sy is not None:                                                        # doğrudan ölçü varsa o konuşur; özkaynak payı yanında yazar
            return dict(durum=ORTA if sm is None else IYI if round(sy, 3) >= round(sm, 3) else ORTA if sy >= sm - .02 else ZAYIF, sayi=y(sy, 1),
                        cumle=f"Riskli varlıklarının her 100 lirasına karşı {s(100 * sy)} lira sermayesi var" + (f"; öteki bankalarda {s(100 * sm)}" if sm else "") + f" ({banka_oran.donem_soz()}, {banka_oran.KAYNAK})." + (f" Varlıklarının {y(v, 1)} kadarı kendi parası." if v is not None else ""))
        if v is None:
            return dict(durum=YOK, cumle="Veri yok.", sayi="veri yok")
        return dict(durum=IYI if m and v >= m else ORTA if v >= .07 else ZAYIF, sayi=y(v, 1), cumle=f"Varlıklarının {y(v, 1)} kadarı kendi parası" + (f"; öteki bankalarda {y(m, 1)}." if m else ".") + " Bankada borç işin hammaddesidir, bu yüzden özkaynak payına bakılır.")
    if o["tur"] == SIGORTA:
        v = o.get("ozkaynak_aktif")
        return dict(durum=YOK if v is None else IYI if v >= .25 else ORTA if v >= .12 else ZAYIF, sayi="veri yok" if v is None else y(v), cumle="Veri yok." if v is None else f"Varlıklarının {y(v)} kadarı kendi parası; kalanı çoğunlukla sigortalılara karşı ayırdığı karşılık.")
    nb, k, q = o.get("net_borc"), o.get("net_borc_favok"), o.get("cari")
    if nb is None:
        return dict(durum=YOK, cumle="Borç verisi yok.", sayi="veri yok")
    if nb <= 0:
        return dict(durum=IYI, sayi="net nakit", cumle=f"Evet: borcunu bugün kapatsa kasasında {lira(-nb, x['para'])} kalır.")
    ek = f" Bir yıl içinde ödenecek 1 lirasına karşı {s(q, 2)} lira dönen varlığı var." if q is not None else ""
    if k is None:
        return dict(durum=ZAYIF, sayi=lira(nb, x["para"]), cumle="Ana işi para kazandırmadığı için borcunu kazancıyla ödeyemiyor." + ek)
    if k > 20:
        return dict(durum=ZAYIF, sayi="20 yıldan çok", cumle="Ana işinin kazancı, borcunun yanında yok denecek kadar az." + ek)
    if k < .1:
        return dict(durum=IYI, sayi="borcu çok az", cumle="Borcu ile kasasındaki para neredeyse eşit: rahat." + ek)
    return dict(durum=IYI if k < 1.5 else ORTA if k <= 3.5 else ZAYIF, sayi=f"{s(k)} yıl", cumle=f"Net borcunu ana işinin {s(k)} yıllık kazancıyla kapatır: {'rahat' if k < 1.5 else 'taşınabilir' if k <= 3.5 else 'ağır'}." + ek)


def _yan_kazanc(o: dict) -> str:
    return "faiz, kur, iştirak ya da enflasyon" if o.get("endeksli") else "faiz, kur ya da iştirak"


def _gercek_kar(o: dict, x: dict) -> dict:
    if o["tur"] != SANAYI:
        tg, tm = o.get("tga"), x["medyan"].get("tga")
        if o["tur"] == BANKA and tg is not None:
            tk, kr = o.get("tga_karsilik"), o.get("karsilik_orani")
            return dict(durum=ORTA if tm is None else IYI if round(tg, 3) <= round(tm, 3) else ORTA if tg <= 1.3 * tm else ZAYIF, sayi=y(tg, 1),
                        cumle=f"Verdiği kredilerin {y(tg, 1)} kadarı ödenmeyip takibe düşmüş" + (f"; öteki bankalarda {y(tm, 1)}" if tm else "") + f" ({banka_oran.donem_soz()}, {banka_oran.KAYNAK})." + (f" Bunların {y(tk)} kadarı için şimdiden para ayırmış." if tk is not None else "") + (f" Son 12 ayda batma riski için kredilerinin {y(kr, 1)} kadarını ayırdı." if kr is not None else ""))
        z, m = (o.get("karsilik_orani"), x["medyan"].get("karsilik_orani")) if o["tur"] == BANKA else (o.get("hasar_prim"), x["medyan"].get("hasar_prim"))
        if z is None:
            return dict(durum=YOK, cumle="Veri yok.", sayi="veri yok")
        ad = "Kredilerinin batma riski için yılda ayırdığı pay" if o["tur"] == BANKA else "100 liralık primin hasara giden kısmı"
        return dict(durum=ORTA if m is None else IYI if z <= m else ORTA if z <= 1.3 * m else ZAYIF, sayi=y(z, 1), cumle=f"{ad} {y(z, 1)}" + (f"; benzerlerinde {y(m, 1)}." if m else "."))
    n, fp, sb = o.get("nakit_donusum"), o.get("faaliyet_payi"), o.get("serbest")
    if n is None:
        return dict(durum=YOK if (o.get("favok") or 0) >= 0 else ZAYIF, cumle="Ana işi zarar yazıyor; nakde dönecek bir kazanç yok." if (o.get("favok") or 0) < 0 else "Nakit verisi yok.", sayi="ana iş zararda" if (o.get("favok") or 0) < 0 else "veri yok")
    m = "Kasaya, kâğıt üstündeki kazancından çok daha fazla nakit girdi; bir kerelik tahsilat olabilir." if n > 2 else f"Kâğıt üstündeki kazancının (FAVÖK) {y(n)} kadarı kasaya girdi." if n >= 0 else "Kâr yazsa bile ana işinden nakit girmedi, çıktı." if (o.get("net") or 0) > 0 else "Ana işinden nakit girmedi, çıktı."
    d = IYI if n >= .7 else ORTA if n >= .4 else ZAYIF
    if fp is not None and fp < .5 and (o.get("net") or 0) > 0:
        m += (" Ama ana işi zarar yazdı; net kâr" if fp <= 0 else f" Vergi öncesi kârının yalnız {y(fp)} kadarı ana işinden; kalanı") + f" {_yan_kazanc(o)} kazancından geldi."
        d = ORTA if d == IYI else d
    elif sb is not None and sb < 0 and n >= 0:
        m += " Yatırım harcaması bunu aştığı için serbest nakdi eksi."
        d = ORTA if d == IYI else d
    if (o.get("net") or 0) < 0 and n >= 0:                                        # zarar eden şirkette "kârı gerçek" diye yeşil yakılmaz
        m, d = "Ortada kâr yok, zarar var; yine de ana işinden nakit giriyor. " + m, ORTA if d == IYI else d
    return dict(durum=d, sayi="2 katından çok" if n > 2 else "eksi" if n < -1 else y(n), cumle=m)


UCUZ, PAHALI = "ucuz", "pahali"


def _fiyat(o: dict, c: dict, x: dict) -> dict:
    v = {**o, **c}
    p = puan(v, list(x["akran"].values()), FIYAT)
    if p is None:
        return dict(durum=YOK, cumle="Kâr etmediği için fiyat oranları hesaplanamıyor." if (o.get("net") or 0) <= 0 else "Fiyatını kıyaslayacak yeterli veri yok.", sayi="veri yok", ucuzluk=None)
    m = x["medyan"]
    adlar = (("fk", "F/K"), ("fd_favok", "FD/FAVÖK"), ("pddd", "PD/DD"))
    para = [f"{ad} {s(c[k])} ({f'benzerlerinde {s(m[k])}' if m.get(k) else 'kıyaslanacak yeterli benzeri yok'})" for k, ad in adlar if c.get(k)]
    alt, ust = ([ad for k, ad in adlar if c.get(k) and m.get(k) and yon(c[k] / m[k])] for yon in (lambda q: q < .9, lambda q: q > 1.1))      # ekranda görünen ölçülerden benzerlerinin altında ve üstünde kalanlar
    tek = [q for k in FIYAT if (q := yuzdelik(v.get(k), [z.get(k) for z in x["akran"].values()], evren.OLCU[k][1])) is not None]
    lehte, karsi = (alt, ust) if p >= 60 else (ust, alt) if p <= 40 else ([], [])
    if 40 < p < 60 and (max(tek) >= 65 and min(tek) <= 35 or alt and ust) or karsi and len(karsi) >= len(lehte):      # bir ölçü ucuz, öteki pahalı diyor: ortalaması tek söz olarak yazılmaz (26.12.2026: ASELS "pahalı" derken FD/FAVÖK'ü benzerlerinin yarısıydı)
        return dict(durum=ORTA, sayi="karışık", ucuzluk=p, cumle=f"Ölçüler birbirini tutmuyor, ucuz ya da pahalı denemez: {', '.join(para)}.")
    ad = "ucuz" if p >= 60 else "pahalı" if p <= 40 else "benzerleri kadar"
    kim = "Borsa İstanbul'daki" if x["bist"] else "ABD borsasındaki"
    g = x.get("fk_gecmis")
    ek = f" Kendi geçmişindeki F/K ortası {s(g)}." if g and c.get("fk") else ""
    return dict(durum=UCUZ if p >= 60 else PAHALI if p <= 40 else ORTA, sayi=ad, ucuzluk=p, cumle=f"{kim} benzerlerine göre {('çoğu ölçüde ' if karsi else '') + ad if p >= 60 or p <= 40 else ('ortalamada ' if alt or ust else '') + 'ne ucuz ne pahalı'}: {', '.join(para)}.{f" {' ve '.join(karsi)} ise tersini söylüyor." if karsi else ''}{ek}")


@lru_cache(maxsize=1)
def sinav_notu() -> str:
    """RAPOR_51'in tek cümlesi; rakam değil hüküm, kayıtlı sonuçtan okunur."""
    p = evren.SONUC / "birlesik.json"
    if not p.exists():
        return "Yüksek puanın kazandırdığı ölçülmedi."
    j = json.loads(p.read_text(encoding="utf-8"))
    g, n = j["t18"]["sonuc"] != "GEÇMEDİ", sum(v > 0 for v in j["t18"]["spye_gore"])
    return ("ABD'de 2012–2026'da sınandı: iyi ve ucuz şirketleri altı ay tutmak " + ("üç dönemde de endeksi geçti, ama batan şirketler veride yok." if g else f"üç dönemin {('hiçbirinde', 'yalnız birinde', 'ikisinde', 'üçünde')[n]} endeksi geçti; sınavı geçemedi." if n else "üç dönemin hiçbirinde endeksi geçemedi.") + " Teknik alım yerini beklemek" +
            (" sonucu iyileştirdi." if j["t19b"]["sonuc"] == "KATIYOR" else " de güvenilir bir katkı vermedi.") + " " + bist_notu())


def bist_kisa() -> str:
    """Karnenin altındaki tek cümle; ayrıntısı "Puan nasıl hesaplandı?" bölümündedir."""
    return "Yüksek puan BIST'in geçmişinde fazladan kazandırmadı." if "geçmedi" in bist_notu() else ""


@lru_cache(maxsize=1)
def bist_notu() -> str:
    """RAPOR_53'ün hükmü; kayıtlı sonuçtan okunur."""
    p = evren.SONUC / "temel_bist.json"
    if not p.exists():
        return "BIST'te sınanmadı."
    j = json.loads(p.read_text(encoding="utf-8"))
    n = sum(v > 0 for v in j["t21"]["evrene_gore"])
    if j["t21"]["sonuc"] != "GEÇMEDİ":
        return "BIST'in geçmişinde (2018–2026) puanı yüksek olanlar üç dönemde de öndeydi; ama borsadan çıkan şirketler veride yok."
    return f"BIST'in geçmişinde de sınandı (2018–2026), geçmedi: puanı yüksek hisseler üç dönemin {('hiçbirinde', 'yalnız birinde', 'ikisinde', 'üçünde')[n]} ortalamanın önündeydi. Puan şirketi tanıtır, tek başına alım nedeni değildir."


# ---------- temel puan ----------
IYI_SINIR, ORTA_SINIR = 65, 40                                                     # bizim seçtiğimiz sınırlar; ABD'de ve BIST'te sınandı, geçmedi (RAPOR_51, 53)
AGIRLIK = {SANAYI: (("Kârlılık", 25), ("Büyüme", 15), ("Borç", 15), ("Nakit", 15), ("F-Skoru", 15), ("Fiyat", 15)), BANKA: (("Kârlılık", 30), ("Büyüme", 15), ("Sermaye", 15), ("Kredi kalitesi", 15), ("Tutumluluk", 10), ("Fiyat", 15)),
           SIGORTA: (("Kârlılık", 35), ("Büyüme", 15), ("Sermaye", 15), ("Hasar", 20), ("Fiyat", 15))}


def _olcek(v: float | None, sifir: float, yuz: float) -> float | None:
    """v'yi iki uç arasında 0–100'e çevirir; arası doğrusal, dışı kırpılır."""
    return None if v is None else max(0.0, min(100.0, 100 * (v - sifir) / (yuz - sifir)))


def _ort(*v: float | None) -> float | None:
    z = [q for q in v if q is not None]
    return sum(z) / len(z) if z else None


def temel_puan(o: dict, c: dict, x: dict) -> dict:
    """100 üzerinden tek puan: {puan, kalite (fiyatsız), parca: [(ad, ağırlık, 0-100 not ya da None, dayanak)]}.
    Her not açık bir kuraldan çıkar; verisi olmayan parçanın ağırlığı ötekilere dağılır, yarısından çoğu eksikse puan verilmez."""
    tr, bi, t = {**o, **c}, x["bist"], o["tur"]
    yz = lambda k: yuzdelik(tr.get(k), [z.get(k) for z in x["akran"].values()], evren.OLCU[k][1])
    r, zarar = o.get("roe_gercek"), (o.get("net") or 0) < 0
    n = {"Kârlılık": (0.0, "son 12 ayda zarar") if zarar else (_olcek(r, *((-.10, .10) if t != SANAYI and bi else (0, .20) if bi else (0, .30))), None if r is None else f"özkaynak kârlılığı {y(r, 0 if abs(r) >= .1 else 1)}")}
    a, f = o.get("satis_buyume"), o.get("faaliyet_kar_buyume") if t == SANAYI else o.get("kar_buyume")
    n["Büyüme"] = (_ort(_olcek(a, -.10, .15), _olcek(f, -.20, .30)), ", ".join(q for q in (a is not None and f"{'gelir' if t == BANKA else 'prim' if t == SIGORTA else 'satış'} {y(a, 0, True)}", f is not None and f"{'faaliyet kârı' if t == SANAYI else 'net kâr'} " + (y(f, 0, True) if -1 < f <= 2 else deg(f))) if q) or None)
    p = puan(tr, list(x["akran"].values()), FIYAT)
    n["Fiyat"] = (p, None if p is None else f"benzerlerinin %{s(p, 0)} kadarından ucuz")
    if t == SANAYI:
        nb, k, nd, fs = o.get("net_borc"), o.get("net_borc_favok"), o.get("nakit_donusum"), o.get("f")
        n["Borç"] = (100.0, "borcundan çok nakdi var") if nb is not None and nb <= 0 else (_olcek(k, 4, 0), f"net borç, yıllık FAVÖK'ün {s(k)} katı") if k is not None else (0.0, "borcu var, ana işi kazandırmıyor") if nb is not None else (None, None)
        nn = _olcek(nd, .2, .9) if nd is not None else 0.0 if (o.get("favok") or 0) < 0 else None
        if nn is not None and not zarar and o.get("faaliyet_payi") is not None and o["faaliyet_payi"] < .5:
            nn = min(nn, 60.0)                                                    # kârın çoğu ana işten değilse nakit notu tavanlıdır
        n["Nakit"] = (nn, None if nn is None else "ana işi zararda" if nd is None else f"FAVÖK'ün {y(nd)} kadarı nakde döndü" if 0 <= nd <= 2 else "nakit çıktı" if nd < 0 else "FAVÖK'ten çok nakit girdi")
        n["F-Skoru"] = (100 * fs["puan"] / fs["soru"], f"{fs['puan']} / {fs['soru']} ({fs['yil']} yılı)") if fs else (None, None)
    else:
        v = o.get("ozkaynak_aktif")
        n["Sermaye"] = (_olcek(v, *((.05, .12) if t == BANKA else (.10, .35))), None if v is None else f"varlıkların {y(v, 1)} kadarı özkaynak")
        for ad, k in (("Kredi kalitesi", "karsilik_orani"), ("Tutumluluk", "gider_gelir")) if t == BANKA else (("Hasar", "hasar_prim"),):
            n[ad] = (yz(k), None if o.get(k) is None else f"{evren.OLCU[k][0].lower()} {y(o[k], 1)}")
        if t == BANKA:                                                            # Bankalar Birliği'nin doğrudan ölçüleri varsa ikisinin ortalaması; yoksa not eskisi gibi
            for ad, k, soz in (("Sermaye", "syr", "sermaye yeterliliği"), ("Kredi kalitesi", "tga", "takipteki kredi")):
                if o.get(k) is not None and yz(k) is not None:
                    n[ad] = (_ort(n[ad][0], yz(k)), ", ".join(q for q in (n[ad][1], f"{soz} {y(o[k], 1)}") if q))
    l = [(ad, w, *(n[ad] if n[ad][0] is not None else (None, "veri yok"))) for ad, w in AGIRLIK[t]]

    def topla(ps):
        var = [(w, v) for _, w, v, _ in ps if v is not None]
        return sum(w * v for w, v in var) / sum(w for w, _ in var) if sum(w for w, _ in var) >= .6 * sum(w for _, w, *_ in ps) else None
    return dict(puan=topla(l), kalite=topla([q for q in l if q[0] != "Fiyat"]), parca=l)


SORU = (("kar", "Para kazanıyor mu?"), ("sektor", "Sektöründe başarılı mı?"), ("buyume", "Büyüyor mu?"), ("borc", "Borcu rahat mı?"), ("gercek", "Kârı gerçek mi?"), ("fiyat", "Fiyatı nasıl?"))


def karne(sembol: str, o: dict, c: dict, x: dict) -> dict:
    """{sorular: [{kod, soru, durum, sayi, cumle}], kalite, sonuc: (başlık, cümle, renk)}"""
    z = dict(kar=_kar(o, x), sektor=_sektor(sembol, {**o, **c}, x), buyume=_buyume(o, x), borc=_borc(o, x), gercek=_gercek_kar(o, x), fiyat=_fiyat(o, c, x))
    if o["tur"] == BANKA:
        ad = {**dict(SORU), "borc": "Sermayesi yeterli mi?", "gercek": "Kredileri sağlam mı?"}
    elif o["tur"] == SIGORTA:
        ad = {**dict(SORU), "borc": "Sermayesi yeterli mi?", "gercek": "Hasarı kontrol altında mı?"}
    else:
        ad = dict(SORU)
    for v in z.values():
        v["cumle"] = usta.para_dili(v["cumle"], x["bist"])
    pu = temel_puan(o, c, x)
    return dict(sorular=[dict(kod=k, soru=ad[k], **z[k]) for k, _ in SORU], kalite=None if pu["kalite"] is None else pu["kalite"] / 100, puan=pu, sonuc=_sonuc(pu["kalite"], z, o))


def _sonuc(kal: float | None, z: dict, o: dict) -> tuple[str, str, str]:
    f = z["fiyat"]["durum"]
    if kal is None:
        return "Karar verecek kadar veri yok", "Şirketin tabloları eksik; kendi bilançosuna KAP'tan bak.", "gray"
    k = "iyi" if kal >= IYI_SINIR else "orta" if kal >= ORTA_SINIR else "zayif"
    if o.get("net") is not None and o["net"] < 0:
        k = "zayif" if k != "iyi" else "orta"
    ad = {"iyi": "İyi şirket", "orta": "Orta halli şirket", "zayif": "Zayıf şirket"}[k]
    fa = "fiyatı için ölçüler karışık" if z["fiyat"]["sayi"] == "karışık" else {UCUZ: "fiyatı benzerlerinden ucuz", PAHALI: "fiyatı benzerlerinden pahalı", ORTA: "fiyatı benzerleri kadar", YOK: "fiyatı kıyaslanamıyor"}[f]
    a = {("iyi", UCUZ): "Ustaların aradığı durum budur; önce ucuzluğun geçici bir kârdan gelmediğine bak.", ("iyi", ORTA): "Şirket sağlam, fiyatı da olağan. Soru, bu başarının sürüp sürmeyeceği.", ("iyi", PAHALI): "Şirket iyi ama fiyata bu zaten yansımış; beklenti tutmazsa düşüş sert olur.",
         ("orta", UCUZ): "Ucuzluğun bir nedeni olabilir: aşağıda sarı ve kırmızı olan sorulara bak.", ("orta", ORTA): "Öne çıkan bir üstünlüğü de fiyat avantajı da görünmüyor.", ("orta", PAHALI): "Rakamları fiyatını taşımıyor; fiyat gelecekteki bir iyileşmeyi bekliyor.",
         ("zayif", UCUZ): "Değer tuzağı olabilir: fiyat ucuz görünür ama şirket bozuluyordur.", ("zayif", ORTA): "Rakamları zayıf; fiyatı bunu telafi edecek kadar ucuz değil.", ("zayif", PAHALI): "Rakamları zayıf, fiyatı yüksek; beklenti rakamların çok önünde."}
    if z["fiyat"]["sayi"] == "karışık":
        return f"{ad}, {fa}", "Bir ölçü ucuz, öteki pahalı diyor. Fiyatı bölümünde üçüne yan yana bak; çoğu zaman nedeni borç ya da geçici kârdır.", {"iyi": "green", "orta": "orange", "zayif": "red"}[k]
    return f"{ad}, {fa}", a.get((k, f), "Fiyat oranı hesaplanamadığı için yalnız şirketin durumuna bakıldı."), {"iyi": "green", "orta": "orange", "zayif": "red"}[k]


# ---------- bilançoyu birlikte okuma ----------
def okuma(t: dict, o: dict, x: dict) -> list[dict]:
    """Bilançonun adım adım okunuşu: {baslik, bak (nereye bakılır), gor (bu şirkette ne görünüyor)}. Rakamlar olcu.py'den gelir."""
    p, bi = x["para"], x["bist"]
    don = donem_adi(o["donem"]) if bi else "Son 12 ay"
    gr = "enflasyon düşüldüğünde " if bi else ""
    out = []

    def ekle(baslik, bak, *gor):
        g = " ".join(q for q in gor if q)
        if g:
            out.append(dict(baslik=baslik, bak=usta.para_dili(bak, bi), gor=usta.para_dili(g, bi)))
    a, f, k = o.get("satis_buyume"), o.get("faaliyet_kar_buyume"), o.get("kar_buyume")
    if o["tur"] == BANKA:
        ekle("Gelir", "Bankanın iki geliri vardır: faiz farkı ve komisyon. Faiz farkı daralıyorsa kâr da daralır.", o.get("net_faiz") is not None and f"Son 12 ayda net faiz geliri {lira(o['net_faiz'], p)}; varlıklarının {y(o['faiz_marji'], 1)} kadarı.", a is not None and f"Toplam geliri {gr}{deg(a)}.",
             o.get("komisyon_gider") is not None and f"Komisyonları giderinin {y(o['komisyon_gider'])} kadarını karşılıyor.")
        ekle("Gider", "Az harcayan banka zor yılda da kazanır.", o.get("gider_gelir") is not None and f"100 liralık gelir için {s(100 * o['gider_gelir'], 0)} lira harcıyor.")
        ekle("Krediler", "Hızlı büyüyen kredi ilk yıllarda kâr, sonra batık getirebilir.", o.get("kredi_buyume") is not None and f"Kredileri {gr}{deg(o['kredi_buyume'])}.", o.get("kredi_mevduat") is not None and f"Topladığı 100 lira mevduata karşı {s(100 * o['kredi_mevduat'], 0)} lira kredi vermiş.", o.get("karsilik_orani") is not None and f"Batma riski için kredilerinin {y(o['karsilik_orani'], 1)} kadarını gider yazdı.")
    elif o["tur"] == SIGORTA:
        ekle("Prim ve hasar", "Sigortacı primi önce alır, hasarı sonra öder. Topladığından az ödüyorsa ana işi kârlıdır.", a is not None and f"Prim üretimi {gr}{deg(a)}.", o.get("hasar_prim") is not None and f"Kazandığı 100 liralık primin {s(100 * o['hasar_prim'], 0)} lirası hasara gitti.")
        ekle("Kârın kaynağı", "Türkiye'de sigorta kârının büyük kısmı topladığı parayı faizde çalıştırmasından gelir; faiz düşerse azalır.", o.get("yatirim_gelir") is not None and f"Son 12 ayda yatırım geliri {lira(o['yatirim_gelir'], p)}, net kârı {lira(o.get('net'), p)}.")
    else:
        ekle("1. Satış", "İlk satır her şeyin başıdır. " + ("Yüksek enflasyonda satışın artması yetmez, enflasyondan hızlı artması gerekir." if bi else "Satış büyümüyorsa kâr ancak kısıntıyla artar."), a is not None and f"{don}: {lira(t['donem'][t['son']].get('satis'), p)} satış; {gr}{deg(a)}.",
             o.get("ihracat_pay") and o["ihracat_pay"] >= .05 and f"Satışının {y(o['ihracat_pay'])} kadarı yurt dışına.")
        bm, bo = o.get("brut_marj"), olcu.medyan(list((o.get("brut_marj_yillar") or {}).values()))
        ekle("2. Brüt kâr marjı", "Satıştan malın maliyeti çıkınca kalan pay. Düşüyorsa maliyet artışını fiyata yansıtamıyordur.", bm is not None and f"100 liralık satışta {s(100 * bm, 1)} lira kalıyor" + ("." if bo is None else f"; kendi son yıllarının ortası {s(100 * bo, 1)} lira" + (", yani marjı genişlemiş." if bm > bo + .01 else ", yani marjı daralmış." if bm < bo - .01 else ", marjını korumuş.")))
        ekle("3. Faaliyet kârı", "Ana işin kârı: faiz, kur ve enflasyon kazancı burada yoktur. Şirketin asıl karnesi bu satırdır.", o.get("fvok") is not None and f"Son 12 ayda {lira(o['fvok'], p)}.", f is not None and f"{'Enflasyon düşüldüğünde' if bi else 'Geçen yıla göre'} {deg(f)}" + ("." if f <= -1 or a is None or abs(f - a) <= .05 else (", satıştan hızlı: verimlilik iyileşiyor." if f > 0 else ", satıştan daha az: kâr marjı genişledi.") if f > a else ", satıştan yavaş: giderler satıştan hızlı artıyor." if f > 0 else ", satıştan daha kötü: giderler kârı yiyor."))
        fp = o.get("faaliyet_payi")
        ekle("4. Net kâr nereden geldi?", "Net kâr en çok konuşulan ama en kolay yanıltan satırdır. " + ("Enflasyon muhasebesinde borçlu şirkete kasaya girmeyen bir 'parasal kazanç' yazılır." if t.get("endeksli") else "Bir kerelik satış ya da kur kazancı onu şişirebilir."), o.get("net") is not None and f"Son 12 ayda {lira(abs(o['net']), p)} {'kâr' if o['net'] >= 0 else 'zarar'}.",
             fp is not None and (f"Ana işi zarar yazdı; kâr {_yan_kazanc(o)} kazancından geldi." if fp <= 0 else f"Vergi öncesi kârın {y(fp)} kadarı ana işinden." if fp < .8 else "Kârın tamamına yakını ana işinden." if fp <= 1.2 else "Ana işi daha çok kazandırmış; faiz ve kur giderleri kârı aşağı çekmiş."), t.get("endeksli") and o.get("finansman_arti") and "Finansman satırı artıda: bu, faiz geliri kadar enflasyon kazancı da içeriyor.")
        ekle("5. Nakit", "Kâr bir görüştür, nakit gerçektir. İşletme nakdinden yatırım harcaması çıkınca ortağa kalan para (serbest nakit) bulunur.", o.get("isletme_nakit") is not None and f"Ana işinden {lira(abs(o['isletme_nakit']), p)} nakit {'girdi' if o['isletme_nakit'] >= 0 else 'çıktı'}.", o.get("capex") is not None and f"{lira(-o['capex'], p)} yatırım yaptı.", o.get("serbest") is not None and f"Geriye {lira(o['serbest'], p)} serbest nakit kaldı." if (o.get("serbest") or 0) >= 0 else f"Yatırım nakdi aştı: serbest nakit {lira(o.get('serbest'), p)}.")
        nb = o.get("net_borc")
        ekle("6. Borç", "Borcun büyüklüğüne değil, kazancına oranına bakılır. Kısa vadeli borç uzun vadeliden risklidir.", nb is not None and (f"Net borcu {lira(nb, p)}." if nb > 0 else f"Borcundan {lira(-nb, p)} fazla nakdi var."), o.get("net_borc_favok") is not None and nb > 0 and f"Bu, ana işinin {s(o['net_borc_favok'])} yıllık kazancı.",
             o.get("faiz_karsilama") is not None and nb > 0 and ("Ana işi zararda olduğu için faizini kazancıyla ödeyemiyor." if o["faiz_karsilama"] < 0 else f"Faaliyet kârı, finansman giderinin {s(o['faiz_karsilama'])} katı."), o.get("kur_pozisyon") is not None and abs(o["kur_pozisyon"]) >= .1 and (f"Döviz borcu döviz varlığından özkaynağının {y(abs(o['kur_pozisyon']))} kadarı fazla: kur sıçrarsa zarar yazar." if o["kur_pozisyon"] < 0 else f"Döviz varlığı döviz borcundan özkaynağının {y(o['kur_pozisyon'])} kadarı fazla: kur artışı lehine."))
        sb, al = o.get("stok_buyume"), o.get("alacak_buyume")
        ekle("7. Stok ve alacak", "İkisi de satıştan hızlı büyüyorsa mal satılmıyor ya da parası toplanamıyor olabilir.", sb is not None and f"Stok {gr}{deg(sb)}.", al is not None and f"Müşteriden alacak {deg(al)}.", None not in (sb, a) and (sb > a + .15) and "Stok satıştan belirgin hızlı büyümüş; nedenini faaliyet raporunda ara." or None)
    r = o.get("roe_gercek")
    ob = o.get("oz_buyume")
    ekle(f"{'8. ' if o['tur'] == SANAYI else ''}Özkaynak", "Ortakların şirketteki parası. Uzun vadede hissenin değeri bunun büyümesini izler.", o.get("ozkaynak") is not None and f"{lira(o['ozkaynak'], p)}.", ob is not None and f"Bir yılda {gr}{deg(ob)}.", r is not None and (o.get("net") or 0) >= 0 and f"Kârlılığı {y(r, 1)}{' (döviz bazlı)' if o.get('dovizli') else ' (enflasyon düşülmüş)' if bi else ''}.")
    return out


BANKALI_HOLDING = {"KCHOL.IS", "SAHOL.IS"}


def dikkat(sembol: str, o: dict, c: dict, x: dict) -> list[str]:
    """Rakamların yanıltabileceği yerler, en önemlisi başta. Her satır eldeki bir ölçüye dayanır."""
    m, bi = [], x["bist"]
    k, f, a = o.get("kar_buyume"), o.get("faaliyet_kar_buyume"), o.get("satis_buyume")
    if (o.get("net") or 0) < 0:
        m.append("Şirket zararda: F/K hesaplanmaz, ucuz görünen PD/DD zararın sürmesi hâlinde eriyebilir.")
    elif o.get("faaliyet_payi") is not None and o["faaliyet_payi"] < .5:
        m.append(("Ana işi zarar yazdı; net kârın tamamı" if o["faaliyet_payi"] <= 0 else "Kârın yarısından azı ana işinden geliyor. Kalanı") + f" {_yan_kazanc(o)} kazancı; her yıl tekrarlanmayabilir.")
    if k is not None and k > 1:
        m.append("Net kârı bir yılda iki katından fazla oldu. Kalıcı mı, bir kerelik mi bak; bir kerelikse F/K olduğundan ucuz görünür." + (" Döngüsel bir işte bu, kârın tepesi de olabilir." if x.get("kol") in usta.DONGUSEL | {"Rafineri"} else ""))
    if None not in (a, f) and a > 0 and f < -.1:
        m.append("Satışı artarken ana işinin kârı azaldı: maliyeti fiyatına yansıtamıyor olabilir.")
    sb, al = o.get("stok_buyume"), o.get("alacak_buyume")
    if None not in (a, sb) and sb > a + .2 and (o.get("stok_pay") is None or o["stok_pay"] >= .05) and x.get("kol") not in ("Gayrimenkul", "İnşaat ve taahhüt", "Holding"):      # orada stok, yapılmakta olan projedir
        m.append("Stokları satışından belirgin hızlı artıyor; mal elde kalıyor olabilir.")
    if None not in (a, al) and al > a + .3:
        m.append("Müşterilerden alacağı satışından belirgin hızlı artıyor; parasını geç topluyor olabilir.")
    sy = list((o.get("serbest_yillar") or {}).values())
    if len(sy) >= 4 and sum(v < 0 for v in sy) >= 3:
        m.append(f"Son {len(sy)} yılın {sum(v < 0 for v in sy)} tanesinde serbest nakdi eksi: büyümesini kendi nakdiyle karşılayamıyor.")
    if (o.get("kur_pozisyon") or 0) < -.25:
        m.append(f"Döviz borcu döviz varlığından, özkaynağının {y(-o['kur_pozisyon'])} kadarı fazla. Kur sıçrarsa zarar yazar; satışı dövizle ise etkisi azalır.")
    if o.get("para_istedi"):
        m.append(f"{', '.join(map(str, o['para_istedi']))} yılında ortaklarından yeni para aldı; hisse başı değer sulanmış olabilir.")
    if sembol in BANKALI_HOLDING:
        m.append("Holdingin banka ve finans iştirakleri var; borç ve kâr marjı sanayi şirketleriyle bire bir kıyaslanamaz.")
    if (c.get("temettu_verimi") or 0) > .12:
        m.append("Temettü verimi çok yüksek görünüyor; geçen yılın bir kerelik dağıtımı olabilir.")
    return [usta.para_dili(q, bi) for q in m[:5]]


def notlar(t: dict, o: dict) -> list[str]:
    """Tabloyu yanlış okumamak için bilinmesi gerekenler."""
    n = []
    if t.get("para", "TRY") != "TRY":
        if "SEC" in (t.get("kaynak") or ""):
            n.append("Rakamlar şirketin SEC'e verdiği resmî bildirimlerden. Faaliyet kârı bildirildiği hâliyledir: bir kerelik büyük gider ya da satış kazancı da içinde olabilir; ayrı yazmayan şirkette vergi ve faiz öncesi kâr kullanılır.")
            if t.get("yahoo_kalem"):
                n.append(f"SEC bildiriminde ayrı etiketlenmediği için Yahoo'dan alınan satırlar: {', '.join(t['yahoo_kalem'])}.")
        else:
            n.append("Bu şirketin güncel tablosu SEC'in açık verisinde bulunamadı ya da SEC o an yanıt vermedi; rakamlar Yahoo Finance'ten.")
        if t.get("geride"):
            g = t["geride"].split("-")
            n.append(f"Şirket daha yeni bir çeyrek açıkladı ama kaynağın tabloları henüz güncellenmedi; buradaki rakamların bir kısmı {g[2]}.{g[1]}.{g[0]} tarihli.")
        return n
    if t["endeksli"]:
        n.append("Bu şirket enflasyon muhasebesi (TMS 29) uyguluyor: geçen yılın rakamları bugünkü parayla yeniden yazılmış. Buradaki büyüme oranları bu yüzden gerçek büyümedir.")
    elif o["tur"] == BANKA:
        n.append("Bankalar enflasyon muhasebesi uygulamaz (BDDK kararı). Kârlılık olduğundan yüksek görünür; burada enflasyon ayrıca düşüldü.")
    elif o["tur"] == SIGORTA:
        n.append("Sigorta şirketleri enflasyon muhasebesi uygulamaz (SEDDK genelgesi). Burada enflasyon ayrıca düşüldü.")
    else:
        n.append("Bu şirketin geçen yılki rakamları enflasyonla yeniden yazılmamış: tablosunu dolar ya da avroyla tutuyor olabilir. Satış ve kâr büyümesinden enflasyon ayrıca düşüldü ama kur etkisi karışır; Bilanço bölümünde Dolar görünümüne de bak. Özkaynak kârlılığı döviz bazlı bir orandır, ondan enflasyon düşülmedi.")
    if (o.get("sermaye") or 0) and o.get("para_istedi"):
        n.append(f"Şirket {', '.join(map(str, o['para_istedi']))} yılında ortaklarından yeni para aldı; hisse başı rakamlar bundan etkilenir.")
    b = tablo.son_ceyrek()
    if o["donem"] < b:
        n.append(f"Eldeki son bilanço {donem_adi(o['donem'])}; {donem_adi(b)} bilançosu henüz gelmedi.")
    return n


__all__ = ["karne", "okuma", "notlar", "baglam", "usta", "E"]


@lru_cache(maxsize=2)
def toplu(anahtar: str) -> dict[str, dict]:
    """Bütün borsa: {sembol: {kalite, ucuzluk, baslik, renk, ustalar: {ad: (olumlu, soru)}}}. Geçmiş fiyat isteyen sorular burada boş kalır; hisse sayfasındaki sayı bu yüzden biraz farklı olabilir."""
    h = bist()
    out = {}
    for k, o in h.items():
        c = olcu.carpan(o, o.get("piyasa"))
        x = baglam(k, o, c, h, True, o.get("kol"), para="TL")
        z = karne(k, o, c, x)
        out[k] = dict(kalite=z["kalite"], puan=z["puan"]["puan"], f=(o.get("f") or {}).get("puan"), ucuzluk=next(q for q in z["sorular"] if q["kod"] == "fiyat").get("ucuzluk"), baslik=z["sonuc"][0], renk=z["sonuc"][2], ustalar={u["anahtar"]: (u["evet"], u["soru"]) for u in usta.hepsi(o, c, x)}, green=(x["greenblatt"] or {}).get("toplam"))
    return out
