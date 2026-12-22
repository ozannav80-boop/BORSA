"""Temel analiz: şirketin kalitesi, borcu, büyümesi, bilanço karnesi ve değeri; hep emsallerine göre.

Kurum yöntemi: sanayi şirketinde çarpanlar (F/K, FD/FAVÖK, PD/DD) + nakit akışı duyarlılığı; bankada PD/DD'nin özkaynak kârlılığıyla ilişkisi.
Uydurma yok: verisi olmayan ölçü "veri yok" kalır ve puana girmez. Enflasyon muhasebesi (TMS 29) yüzünden yıllar arası tutarlar
karşılaştırılmaz, yalnız oranlar karşılaştırılır. AL/SAT üretmez. Yatırım tavsiyesi değildir.
"""
from __future__ import annotations

import json
from datetime import date

import numpy as np

from kurum import pazar
from kurum.temel_veri import DOSYA, DOSYA_ABD
from risk.sektor import sektor

SEKTOR_TR = {"Technology": "Teknoloji", "Financial Services": "Finans", "Healthcare": "Sağlık", "Consumer Cyclical": "Tüketim (dönemsel)", "Consumer Defensive": "Temel tüketim",
             "Communication Services": "İletişim", "Industrials": "Sanayi", "Energy": "Enerji", "Utilities": "Elektrik ve su", "Basic Materials": "Hammadde", "Real Estate": "Gayrimenkul"}
FIN = {"Banka", "Finans/Sigorta"}
UCUZ, PAHALI = 0.15, -0.15
REEL_ISKONTO, REEL_BUYUME = (0.08, 0.10, 0.12), (0.00, 0.02, 0.04)        # varsayım; ekranda varsayım diye yazılır
# ölçü: (ad, yön, biçim, grup)
OLCU = {"roe": ("Özkaynak kârlılığı", 1, "y", "kalite"), "net_marj": ("Net kâr marjı", 1, "y", "kalite"), "favok_marj": ("FAVÖK marjı", 1, "y", "kalite"),
        "net_borc_favok": ("Net borç / FAVÖK", -1, "k", "borc"), "cari": ("Dönen varlık / kısa borç", 1, "k", "borc"), "faiz_karsilama": ("Faizi kaç kez karşılıyor", 1, "k", "borc"),
        "gelir_buyume": ("Satış büyümesi (son çeyrek)", 1, "y", "buyume"), "kar_buyume": ("Kâr büyümesi (son çeyrek)", 1, "y", "buyume"),
        "fk": ("F/K", -1, "k", "deger"), "ileri_fk": ("Beklenen F/K", -1, "k", "deger"), "fd_favok": ("FD/FAVÖK", -1, "k", "deger"), "pddd": ("PD/DD", -1, "k", "deger"),
        "nakit_verimi": ("Serbest nakit verimi", 1, "y", "deger")}
FIN_DISI = {"favok_marj", "net_borc_favok", "cari", "faiz_karsilama", "fd_favok", "nakit_verimi"}


FINANSMAN_KOLU = {"F", "GM", "DE", "CAT"}                                       # müşteriye kredi veren iştirak (Ford Credit, GM Financial, John Deere Financial, Cat Financial) borcu büyütür
BANKALI_HOLDING = {"KCHOL.IS", "SAHOL.IS"}                                       # Yapı Kredi ve Akbank iştirakleri tabloya karışır


def oku_dosya() -> dict:
    return json.loads(DOSYA.read_text(encoding="utf-8")) if DOSYA.exists() else {"tarih": None, "hisseler": {}}


def oku_abd() -> dict:
    return json.loads(DOSYA_ABD.read_text(encoding="utf-8")) if DOSYA_ABD.exists() else {"hisseler": {}}


def _b(a, b):
    return a / b if a is not None and b else None


def carpanlar(h: dict) -> tuple[float | None, float | None]:
    """(F/K, beklenen F/K), yalnız akla uygunsa. Yahoo bölünen hissede eski hisse başı kârı bırakabiliyor: FROTO beklenen F/K 0,3, YKBNK F/K 527 görünüyordu.
    F/K, piyasa değeri / son 12 ay kârıyla (net marj × satış) iki kattan fazla ayrışıyorsa atılır. Beklenen F/K en az 1,5 ve bugünkünün beşte biri ile 5 katı arasında olmalı."""
    fk = h.get("fk") if h.get("fk") and h["fk"] > 0 else None
    kar = h["net_marj"] * h["gelir"] if h.get("net_marj") and h.get("gelir") and h["net_marj"] > 0 else None
    if fk and h.get("piyasa_degeri") and h.get("tablo_para") == h.get("para"):
        if not kar or not .5 < fk / (h["piyasa_degeri"] / kar) < 2:
            fk = None
    i = h.get("ileri_fk") if h.get("ileri_fk") and h["ileri_fk"] >= 1.5 else None
    yakin = bool(i and fk and .2 < i / fk < 5)
    if i and not yakin and (i > 100 or (fk and fk <= 100)):                 # bugünkü F/K'ya yakınsa yüksek olabilir (TSLA); değilse 100 üstü bozuk sayılır
        i = None
    return fk, i


def olculer(h: dict) -> dict:
    """Ham kayıttan ölçüler. Tablo parası TL değilse fiyat çarpanları güvenilmez sayılır."""
    fin = sektor(h["sembol"]) in FIN or h.get("sektor_y") == "Financial Services"
    kur = bool(h.get("tablo_para") and h.get("para") and h["tablo_para"] != h["para"])
    o = {k: h.get(k) for k in ("roe", "net_marj", "favok_marj", "gelir_buyume", "kar_buyume", "cari")}
    c = h.get("ceyrek_kar")                                                 # kaynağın hazır büyüme rakamı kendi çeyrek tablosuyla ters yöndeyse kullanılmaz
    t = c[0] / c[1] - 1 if c and c[1] > 0 else None
    o["kar_celiski"] = bool(t is not None and o["kar_buyume"] is not None and t * o["kar_buyume"] < 0 and abs(t - o["kar_buyume"]) > .05)
    if o["kar_celiski"]:
        o["kar_buyume"] = None
    o["fk"], o["ileri_fk"] = carpanlar(h)
    o["pddd"] = h.get("pddd") if h.get("pddd") and h["pddd"] > 0 else None
    o["fd_favok"] = h.get("fd_favok") if h.get("fd_favok") and h["fd_favok"] > 0 else None
    nb = h["borc"] - h["nakit"] if h.get("borc") is not None and h.get("nakit") is not None else None
    o["net_borc"] = nb
    o["net_borc_favok"] = nb / h["favok"] if nb is not None and h.get("favok") and h["favok"] > 0 else None
    o["nakit_verimi"] = _b(h.get("nakit_akisi"), h.get("piyasa_degeri"))
    y = list(h.get("yillik", {}).values())
    s = y[-1] if y else {}
    o["faiz_karsilama"] = s["faaliyet"] / abs(s["faiz"]) if s.get("faaliyet") is not None and s.get("faiz") else None
    if kur:
        for k in ("fk", "ileri_fk", "pddd", "fd_favok", "nakit_verimi"):
            o[k] = None
    if fin:
        for k in FIN_DISI:
            o[k] = None
    o["finansal"], o["kur_uyusmaz"] = fin, kur
    return o


def f_skor(h: dict) -> dict | None:
    """Piotroski F-skoru: son iki yıllık tablodan dokuz evet/hayır sorusu; yalnız cevaplanabilenler sayılır."""
    y = list(h.get("yillik", {}).items())
    if len(y) < 2 or sektor(h["sembol"]) in FIN or h.get("sektor_y") == "Financial Services":
        return None
    (_, a), (yil, b) = y[-2:]
    o = lambda t, p, q: _b(t.get(p), t.get(q))

    def art(p, q, yon=1):
        u, v = o(b, p, q), o(a, p, q)
        return None if u is None or v is None else yon * (u - v) > 0

    s = {"Şirket kâr etti": b["kar"] > 0, "Faaliyetten nakit girdi": None if b.get("isletme_nakit") is None else b["isletme_nakit"] > 0,
         "Varlık kârlılığı arttı": art("kar", "aktif"), "Nakit, kârdan büyük (kâr gerçek)": None if b.get("isletme_nakit") is None else b["isletme_nakit"] > b["kar"],
         "Uzun vadeli borç payı azaldı": art("uzun_borc", "aktif", -1), "Kısa vadeli ödeme gücü arttı": art("donen", "kisa_borc"),
         "Yeni pay çıkarmadı": None if not a.get("pay") or not b.get("pay") else b["pay"] <= a["pay"] * 1.005, "Brüt marj arttı": art("brut", "gelir"), "Varlıklar daha verimli": art("gelir", "aktif")}
    v = {k: q for k, q in s.items() if q is not None}
    return dict(puan=sum(v.values()), soru=len(v), maddeler=v, yil=yil[:4]) if len(v) >= 6 else None


def emsaller(sembol: str, hepsi: dict) -> tuple[dict, str]:
    """Aynı sektörden en az 3 başka hisse; yoksa finans dışı bütün BIST 50 (bankaysa yalnız finans)."""
    fin = olculer(hepsi[sembol])["finansal"]
    if pazar.bul(sembol) == "abd":                                               # ABD: Yahoo'nun sektör adı
        sy = hepsi[sembol].get("sektor_y")
        ay = {s: h for s, h in hepsi.items() if s != sembol and sy and h.get("sektor_y") == sy}
        if len(ay) >= 3:
            return ay, f"{SEKTOR_TR.get(sy, sy)} ({len(ay)} büyük ABD şirketi)"
        ge = {s: h for s, h in hepsi.items() if s != sembol and olculer(h)["finansal"] == fin}
        return ge, f"büyük ABD şirketleri ({len(ge)})"
    sk = sektor(sembol)
    ay = {s: h for s, h in hepsi.items() if s != sembol and sektor(s) == sk and sk != "Diğer"}
    if len(ay) >= 3:
        return ay, f"{sk} ({len(ay)} şirket)"
    ge = {s: h for s, h in hepsi.items() if s != sembol and olculer(h)["finansal"] == fin}
    return ge, f"BIST 50 {'finans' if fin else 'finans dışı'} ({len(ge)} şirket)"


def deger_bandi(sembol: str, h: dict, o: dict, em: dict, genis: dict, fiyat: float) -> list[dict]:
    """Her yöntem ayrı bir 'emsaline göre fiyat' verir. Çarpan = emsal ortancası; sektörde o çarpan 3'ten az şirkette varsa geniş grup.
    Fiyatın beşte birinden az ya da beş katından çok çıkan sonuç anlamsız sayılır (kâr sıfıra yakınken çarpan bozulur)."""
    out = []
    oe = {s: olculer(z) for s, z in em.items()}
    ge = {s: olculer(z) for s, z in genis.items()}
    sk = sektor(sembol)

    def med(k):
        for g in (oe, ge):
            v = [z[k] for z in g.values() if z[k] is not None]
            if len(v) >= 3:
                return float(np.median(v))
        return None

    def ekle(ad, f, nasil):
        if f is not None and np.isfinite(f) and 0.2 * fiyat <= f <= 5 * fiyat:
            out.append(dict(ad=ad, fiyat=float(f), nasil=nasil))

    if o["kur_uyusmaz"]:
        return out
    if o["finansal"]:
        n = [(z["roe"], z["pddd"]) for z in oe.values() if z["roe"] and z["pddd"]]
        if len(n) >= 5 and o["roe"] and h.get("defter"):
            x, y = map(np.array, zip(*n))
            b, a = np.polyfit(x, y, 1)
            if b > 0 and x.min() * .8 <= o["roe"] <= x.max() * 1.2:
                ekle("Özkaynak kârlılığına göre PD/DD", (a + b * o["roe"]) * h["defter"], f"{len(n)} finans şirketinde kârlılık arttıkça ödenen PD/DD çizgisi")
    if (o["finansal"] or sk in ("Holding", "Gayrimenkul (GYO)")) and med("pddd") and h.get("defter"):
        ekle("Emsal PD/DD", med("pddd") * h["defter"], f"emsal ortancası {med('pddd'):.2f}".replace(".", ","))
    if med("fk") and o["fk"] and h.get("eps") and h["eps"] > 0:
        ekle("Emsal F/K", med("fk") * h["eps"], f"emsal ortancası {med('fk'):.1f}".replace(".", ","))
    if med("ileri_fk") and o["ileri_fk"] and h.get("ileri_eps") and h["ileri_eps"] > 0:
        ekle("Emsal beklenen F/K", med("ileri_fk") * h["ileri_eps"], f"emsal ortancası {med('ileri_fk'):.1f}".replace(".", ","))
    if not o["finansal"] and sk not in ("Holding", "Gayrimenkul (GYO)") and med("fd_favok") and h.get("favok") and h["favok"] > 0 and o["net_borc"] is not None and h.get("piyasa_degeri") and h.get("fd"):
        # azınlık payı gibi kalemler Yahoo'nun firma değerinde: köprü = FD - piyasa değeri
        kopru = h["fd"] - h["piyasa_degeri"]
        ekle("Emsal FD/FAVÖK", (med("fd_favok") * h["favok"] - kopru) / (h["piyasa_degeri"] / (h.get("fiyat") or fiyat)), f"emsal ortancası {med('fd_favok'):.1f}".replace(".", ","))
    return out


def nakit_duyarlilik(h: dict, o: dict) -> dict | None:
    """İNA'nın en yalın hali: olağan serbest nakit marjı × son 12 ay satış, sabit reel büyüme. Tek fiyat değil, tablo verir."""
    if o["finansal"] or o["kur_uyusmaz"] or not h.get("gelir") or not h.get("piyasa_degeri") or not h.get("fd") or not h.get("fiyat"):
        return None
    m = [y["serbest"] / y["gelir"] for y in h["yillik"].values() if y.get("serbest") is not None and y.get("gelir")]
    if len(m) < 3 or np.mean(m) <= 0 or sum(z > 0 for z in m) < len(m) - 1 or np.std(m) > np.mean(m):
        return None                                                         # nakit akışı düzensizse tablo yanıltır
    f0, pay, kopru = float(np.mean(m)) * h["gelir"], h["piyasa_degeri"] / h["fiyat"], h["fd"] - h["piyasa_degeri"]
    t = [[(f0 * (1 + g) / (r - g) - kopru) / pay for g in REEL_BUYUME] for r in REEL_ISKONTO]
    return dict(tablo=t, iskonto=REEL_ISKONTO, buyume=REEL_BUYUME, marj=float(np.mean(m)), yil=len(m))


def bilanco_karnesi(h: dict) -> dict | None:
    b = [z for z in h.get("bilanco", []) if z["surpriz"] is not None]
    if not b:
        return None
    if (date.today() - date.fromisoformat(b[-1]["tarih"][:10])).days > 200:     # kaynakta yeni kayıt yok: eski bilanço güncelmiş gibi gösterilmez
        return None
    s = b[-8:]
    y = next((z for z in h["bilanco"][:-1] if 330 <= (date.fromisoformat(b[-1]["tarih"][:10]) - date.fromisoformat(z["tarih"][:10])).days <= 400), None)
    return dict(son=b[-1], n=len(s), ustunde=sum(z["surpriz"] > 0 for z in s), gun_once=(date.today() - date.fromisoformat(b[-1]["tarih"][:10])).days,
                yil_once=y["gerceklesen"] if y else None, liste=s)


def _deger_adi(fark, dagnik, oranlar):
    """Ucuz/pahalı ancak bütün yöntemler aynı yanı gösteriyorsa denir."""
    if fark is None:
        return None
    if dagnik or (fark >= UCUZ and min(oranlar) < .95) or (fark <= PAHALI and max(oranlar) > 1.05):
        return "belirsiz"
    return "emsaline göre ucuz" if fark >= UCUZ else "emsaline göre pahalı" if fark <= PAHALI else "emsaline yakın"


def analiz(sembol: str, fiyat: float | None = None, dosya: dict | None = None) -> dict | None:
    """Bütün temel okuma. fiyat: güncel kapanış (çarpanlar ona göre yeniden ölçeklenir)."""
    abd = pazar.bul(sembol) == "abd"
    if dosya is None:
        dosya = oku_abd() if abd else oku_dosya()
    hep = {s: h for s, h in dosya["hisseler"].items() if h.get("piyasa_degeri")}
    if sembol not in hep:
        return None
    h = dict(hep[sembol])
    fiyat = float(fiyat or h.get("fiyat") or 0)
    if not fiyat:
        return None
    k = fiyat / h["fiyat"] if h.get("fiyat") else 1.0
    if 0.5 < k < 2:                                                         # veri dosyasından sonra fiyat değiştiyse çarpanlar da değişir
        eski_pd = h["piyasa_degeri"]
        for a in ("fk", "ileri_fk", "pddd", "piyasa_degeri"):
            h[a] = h[a] * k if h.get(a) else h.get(a)
        if h.get("fd") and h.get("fd_favok"):
            yeni = h["fd"] + eski_pd * (k - 1)
            h["fd_favok"], h["fd"] = h["fd_favok"] * yeni / h["fd"], yeni
        h["fiyat"] = fiyat
    o = olculer(h)
    em, em_ad = emsaller(sembol, hep)
    oe = [olculer(z) for z in em.values()]
    satir, grup = [], {}
    for a, (ad, y, bic, g) in OLCU.items():
        v = o.get(a)
        e = [z[a] for z in oe if z.get(a) is not None]
        r = dict(kod=a, ad=ad, deger=v, bicim=bic, grup=g, emsal=float(np.median(e)) if len(e) >= 3 else None, sira=None, yon=y)
        if v is not None and len(e) >= 3:
            r["sira"] = 100 * (np.mean([y * v > y * z for z in e]) + .5 * np.mean([v == z for z in e]))
            grup.setdefault(g, []).append(r["sira"])
        satir.append(r)
    gp = {g: float(np.mean(v)) for g, v in grup.items()}
    fs = f_skor(h)
    if fs:
        gp["kalite"] = float(np.mean([gp.get("kalite", 50), 100 * fs["puan"] / fs["soru"]]))
    sag = [gp[g] for g in ("kalite", "borc", "buyume") if g in gp]
    genis = {s: z for s, z in hep.items() if s != sembol and olculer(z)["finansal"] == o["finansal"]}
    bant = deger_bandi(sembol, h, o, em, genis, fiyat)
    ort = float(np.median([b["fiyat"] for b in bant])) if len(bant) >= 2 else None
    fark = ort / fiyat - 1 if ort else None
    dagnik = bool(ort and max(b["fiyat"] for b in bant) > 2.5 * min(b["fiyat"] for b in bant))
    bk = bilanco_karnesi(h)
    hedef = dict(ort=h["hedef"], alt=h.get("hedef_alt"), ust=h.get("hedef_ust"), n=int(h["analist"]), fark=h["hedef"] / fiyat - 1) if h.get("hedef") and (h.get("analist") or 0) >= 3 and 1 / 3 < h["hedef"] / fiyat < 3 else None
    uyari = []
    if o["net_marj"] is not None and o["net_marj"] < 0:                          # en önemli bilgi: kısa yorumda da ilk uyarı olarak çıkar
        uyari.append("Şirket son 12 ayda zarar yazdı.")
    if o["kur_uyusmaz"]:
        uyari.append(f"Şirket tablolarını {h['tablo_para']} ile yayımlıyor; fiyat çarpanları hesaplanmadı.")
    if dagnik:
        uyari.append("Değerleme yöntemleri birbirinden çok farklı sonuç veriyor; ucuz ya da pahalı denemez.")
    if o["kar_buyume"] is not None and o["kar_buyume"] > 1:
        uyari.append("Son çeyreğin kârı geçen yılın aynı çeyreğinin iki katından fazla: geçici gelir olabilir, F/K olduğundan ucuz görünebilir.")
    if o["fk"] and o["ileri_fk"] and o["ileri_fk"] > 1.8 * o["fk"]:
        uyari.append("Analistler kârın düşmesini bekliyor (beklenen F/K bugünkünden çok yüksek).")
    if h.get("nakit_akisi") is not None and h["nakit_akisi"] < 0 and not o["finansal"]:
        uyari.append(f"Serbest nakit akışı eksi{' (' + h['nakit_kaynak'] + ')' if h.get('nakit_kaynak') else ''}: kâr nakde dönmüyor ya da yatırım yükü ağır.")
    if (o["net_borc_favok"] or 0) > 3:
        uyari.append("Net borç, yıllık FAVÖK'ün 3 katından fazla.")
    if sembol in FINANSMAN_KOLU:
        uyari.append("Borcun önemli bölümü müşteriye kredi veren finansman koluna ait; borç oranı öteki sanayi şirketleriyle bire bir karşılaştırılamaz.")
    if sembol in BANKALI_HOLDING:
        uyari.append("Holdingin banka ve finans iştirakleri var: borç oranı ve kâr marjı sanayi şirketleriyle bire bir karşılaştırılamaz.")
    if h.get("gelir") and h.get("gelir_4c") and not o["finansal"] and not o["kur_uyusmaz"] and not .6 < h["gelir"] / h["gelir_4c"] < 1.6:
        uyari.append("Kaynağın yıllık satış rakamı kendi çeyreklik tablosuyla uyuşmuyor; bu şirketin kârlılık ve borç oranlarına temkinli bak.")
    if h.get("hedef") and not 1 / 3 < h["hedef"] / fiyat < 3:
        uyari.append("Kaynaktaki analist hedefi bugünkü fiyattan çok kopuk (bölünmeden önceki fiyat olabilir); gösterilmedi.")
    if o["kar_celiski"]:
        uyari.append("Kâr büyümesinde kaynağın iki rakamı birbirini tutmuyor; bu yüzden kullanılmadı. Doğrusu için şirketin " + ("resmî bilançosuna bak." if abd else "KAP bildirimine bak."))
    yas = (date.today() - date.fromisoformat(h["cekim"])).days
    if yas > 10:
        uyari.append(f"Temel veri {yas} gün önce alındı.")
    sp = float(np.mean(sag)) if len(sag) >= 2 else None
    return dict(pazar=pazar.bul(sembol), sembol=sembol, ad=h.get("ad"), fiyat=fiyat, emsal=em_ad, dar_emsal=not em_ad.startswith(("BIST 50", "büyük ABD")), satirlar=satir, gruplar=gp, saglik=sp, saglik_ad=None if sp is None else "güçlü" if sp >= 60 else "zayıf" if sp < 40 else "orta",
                bant=bant, orta_deger=ort, deger_fark=fark, deger_ad=_deger_adi(fark, dagnik, [b["fiyat"] / fiyat for b in bant]),
                f_skor=fs, bilanco=bk, sonraki=h.get("sonraki"), hedef=hedef, nakit=nakit_duyarlilik(h, o), uyari=uyari, cekim=h["cekim"], finansal=o["finansal"], ham=h)
