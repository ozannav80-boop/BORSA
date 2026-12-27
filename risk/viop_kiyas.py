"""Hisse mi, VİOP mu? Teknik'in planını aynı sayıda pay için iki yoldan hesaplar ve VİOP bilmeyen birine anlatır.

Yeni fiyat, karar ya da sinyal ÜRETMEZ: giriş, stop ve satış yerleri Teknik'in planıdır (a["anlam"]["planlar"]). O planın kuralı geçmiş sınavı geçmediği için
en iyi sonuç bile "gözlem"dir. Kaldıraç kötü bir planı iyi yapmaz, yalnız kazancı ve kaybı büyütür.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Callable

import numpy as np

from kurum import pazar
from kurum.bicim import adet, f, y
from kurum.islem_plani import SURE
from olcum.maliyet import KOMISYON
from risk.viop import TEMINAT_KULLANIM, viop_risk_hesabi

TEMINAT = 0.15                                                                   # varsayım; oranı Takasbank ve aracı kurum belirler, ekranda değiştirilir
STANDART = 100                                                                   # Borsa İstanbul: bir standart sözleşme 100 pay
SON_GUNLER = 5                                                                   # vadesine bundan az iş günü kalan sözleşme seçilmez
INCE = 100                                                                       # son günde bundan az sözleşme el değiştirdiyse "az işlem görüyor" denir (varsayım)
AYKIRI = 0.25                                                                    # vadeli ile hisse arası bundan açıksa sayı güvenilmez (işlenmemiş sermaye işlemi olabilir)
SIRA = ("var", "kapanis", "bekle", "yok")
TAVSIYE = "Yatırım tavsiyesi değildir."
KANITSIZ = "Bu alım kuralı geçmiş sınavı geçemedi. VİOP onu düzeltmez; tutmazsa kaybı da büyütür."


def is_gunu(bas: date, son: date) -> int:
    """Kalan iş günü (resmî tatiller hariç tutulmaz: yaklaşık)."""
    return int(np.busday_count(bas, son))


def sec(l: list[dict], bugun: date) -> dict | None:
    """Plana uyan sözleşme: planın süresinden sonra biten ilk vade; o az işlem görüyorsa kalanların en çok işlem göreni."""
    acik = [c for c in l if is_gunu(bugun, c["vade"]) >= SON_GUNLER]
    uzun = next((c for c in acik if is_gunu(bugun, c["vade"]) >= SURE), None)
    if uzun and uzun["miktar"] >= INCE:
        return uzun
    return max(acik, key=lambda c: c["miktar"]) if acik else None


def fark(c: dict, spot: float | None, gun: date, bugun: date) -> float | None:
    """Vadeli / hisse oranı, bugüne taşınmış. spot: hissenin bülten günündeki kapanışı. Fark vadeye doğru eriyerek sıfıra iner."""
    if not spot or spot <= 0:
        return None
    o, kalan = c["fiyat"] / spot - 1, (c["vade"] - gun).days
    if abs(o) > AYKIRI or kalan <= 0:
        return None
    return 1 + o * max(0, (c["vade"] - bugun).days) / kalan


def _deger(p: dict) -> tuple[float, float]:
    """(giriş, en geç giriş): Teknik'in planında da, akşam listesinin kısa planında da aynı."""
    g = p.get("giris") or (p["tetik"] + pazar.fiyat_adimi(p["tetik"]) if p["kod"] == "yukari" else p["tetik"])
    return g, p.get("giris_ust") or p.get("ust") or g


def hesap(p: dict, oran: float, c: dict, bugun: date, para: float, teminat: float = TEMINAT, risk: float = .01, carpan: float = 1.0, kalan: float | None = None, engel: str | None = None) -> dict:
    """Planın VİOP ve hisse karşılığı. oran: vadeli / hisse (fark). carpan, kalan, engel: risk.boyut.sinirla çıktısı (fren, açık işlemlerin payı, sektör sınırı).
    adet sığmıyorsa sayılar 1 sözleşme içindir (sigar=False). Kötü durum: en geç giriş ve planın sonuna kadar eriyen vade farkı."""
    g, ust = _deger(p)
    gun = max(1, (c["vade"] - bugun).days)
    bekle = min(gun, (np.busday_offset(bugun, SURE, roll="forward").astype(date) - bugun).days)
    gec = 1 + (oran - 1) * (1 - bekle / gun)                                       # planın son günündeki vadeli / hisse oranı
    buyukluk = c["carpan"] or STANDART
    pay = para * risk * carpan
    pay = max(0.0, pay if kalan is None else min(pay, kalan))
    v = viop_risk_hesabi(para, g, p["stop"], p["h1"], p["h2"], carpan=buyukluk, teminat_orani=teminat, risk=pay / para if pay > 0 else 1e-9, fark=oran, yari=True, giris_ust=ust, gec_fark=gec)
    n = v["sozlesme"]
    tek = v["tek"]
    m = n or 1
    N = m * buyukluk
    s1 = m - m // 2                                                                # yarısı ilk satışta; tek sözleşme bölünmez, hepsi ilk satışta
    s2 = m - s1
    top = lambda a, b: float(tek[a]) * s1 + float(tek[b]) * s2
    pazar.ayarla("bist")
    net = lambda a, b: float(pazar.net_getiri(a, b)) * (a + pazar.fiyat_adimi(a)) * (1 + KOMISYON) * buyukluk
    kayip1 = float(tek["kayip"])
    ayni = (g * oran - p["stop"] * gec) * buyukluk * m + float(tek["masraf"]) * m      # geç sonuçlanan kayıp, kazançla AYNI girişten: ikisi böyle kıyaslanır
    enaz = max(kayip1 / risk, float(tek["teminat"]) / float(TEMINAT_KULLANIM))
    return dict(sigar=n > 0, engel=engel, n=m, adet=N, buyukluk=buyukluk, giris=g, ust=ust, stop=p["stop"], h1=p["h1"], h2=p["h2"], oran=oran, gun=gun, sozlesme=c, pay=pay, para=para, enaz=enaz, bekle=bekle,
                vade_kisa=is_gunu(bugun, c["vade"]) < SURE, teminat_orani=teminat, tek_satis=m == 1, teminat_siniri=any("Teminat sınırına" in q for q in v["notlar"]),
                viop=dict(bagli=float(tek["teminat"]) * m, kazanc=top("k1", "k2"), kazanc_gec=top("k1_gec", "k2_gec"), kayip=float(tek["kayip_hizli"]) * m, kayip_gec=kayip1 * m, kayip_gec_plan=ayni),
                hisse=dict(bagli=ust * N, kazanc=net(g, p["h1"]) * s1 + net(g, p["h2"]) * s2, kayip=-net(ust, p["stop"]) * m),
                sok=.1 * ust * N, fark_tl=(oran - 1) * g * N)


def engeller(h: dict) -> list[str]:
    """Bu plan neden VİOP'a uymuyor? Boşsa sayılar sığıyor demektir; "kazandırır" demek değildir."""
    l = [h["engel"][0].upper() + h["engel"][1:] + "."] if h["engel"] else []
    if not h["sigar"] and not h["engel"]:
        l.append(f"**Paran 1 sözleşmeye yetmiyor.** En küçük işlem {adet(h['buyukluk'])} pay; ters giderse {tl(h['viop']['kayip_gec'])} kayıp. Senin bu işlemde göze alabileceğin {tl(h['pay'])}. "
                 f"Bu plan için VİOP'ta en az yaklaşık **{tl(h['enaz'], 1000)}** gerekir. Hissede ise istediğin kadar az pay alabilirsin.")
    if pahali(h):
        l.append(f"**Beklemek kazancı yiyor.** Fiyat hedefe planın son günlerinde varırsa VİOP'ta {'kazanç ' + tl(h['viop']['kazanc_gec']) if h['viop']['kazanc_gec'] > 0 else 'kazanç kalmıyor'}; o günlerde stopa inerse kayıp {tl(h['viop']['kayip_gec_plan'])}. "
                 "Kazanç yeri riskten küçük kalıyor. Hissede bu bedel yok.")
    if h["sozlesme"]["miktar"] < INCE:
        l.append(f"**Az işlem görüyor.** Son günde yalnız {adet(h['sozlesme']['miktar'])} sözleşme el değiştirdi; istediğin fiyattan çıkamayabilirsin.")
    return l


def pahali(h: dict) -> bool:
    """Plan geç sonuçlanırsa vade farkı yüzünden kazanç yeri riskin altına iniyor mu?"""
    return h["viop"]["kazanc_gec"] < h["viop"]["kayip_gec_plan"]


def tl(v: float, yuvarla: int = 1) -> str:
    """12345,6 -> "12.346 TL"; en az tutar gibi yaklaşık sayılar yukarı yuvarlanır."""
    v = np.ceil(v / yuvarla) * yuvarla if yuvarla > 1 else round(v)
    return ("−" if v < 0 else "") + adet(abs(int(v))) + " TL"


def hukum(h: dict | None) -> tuple[str, str]:
    """(kod, başlık). "gozlem" bile AL demek değildir."""
    if h is None:
        return "yok", "VİOP'ta şimdi işlem yok"
    if h["engel"]:
        return "engel", "Şimdi yeni işlem yok"
    if not h["sigar"]:
        return "sigmaz", "Paran bu VİOP işlemine küçük geliyor; hisse daha uygun"
    if pahali(h):
        return "hisse", "Bu planda hisse, VİOP'tan daha mantıklı"
    if h["sozlesme"]["miktar"] < INCE:
        return "ince", "Bu sözleşme az işlem görüyor; hisse daha uygun"
    return "gozlem", "Gözlem: plan VİOP'a sığıyor, ama kural kanıtlı değil"


KISA = {"sigmaz": "paran 1 sözleşmeye küçük, hisse daha uygun", "hisse": "beklemenin bedeli kazancı yiyor, hisse daha mantıklı", "ince": "sözleşme az işlem görüyor, hisse daha uygun"}


def firsat(h: dict | None, geldi: bool = False, canli: bool = False) -> tuple[str, str, str]:
    """VİOP sekmesinin tek cevabı: (kod, etiket, neden). kod: var | kapanis | bekle | yok. Yeni kural kurmaz: şart Teknik'in, uygunluk hukum()'undur.
    canli: gün bitmeden okunan şart kesin değildir, "var" denmez. "var" da AL değildir; kural sınavı geçmediği için gözlem yazılır."""
    k = hukum(h)[0]
    if k == "yok":
        return "yok", "FIRSAT YOK", "Teknik'te alım planı yok"
    if k != "gozlem":
        return "yok", "VİOP'TA FIRSAT YOK", h["engel"] if k == "engel" else KISA[k]
    if not geldi:
        return "bekle", "HENÜZ FIRSAT YOK, ŞART BEKLENİYOR", "plan VİOP'a uyuyor; şart gelirse fırsat olur"
    if canli:
        return "kapanis", "ŞART ŞU AN TAMAM, KAPANIŞI BEKLE", "gün bitmeden kesinleşmez; kapanışta bozulabilir"
    return "var", "FIRSAT VAR (gözlem)", "şart son kapanışta geldi ve plan VİOP'a uyuyor"


def emir(h: dict) -> str:
    """Fırsatın tek satırlık özeti."""
    c, o = h["sozlesme"], h["oran"]
    v = lambda x: f(round(x * o, 2))
    return (f"**{c['kod']}** alış (uzun), en çok {h['n']} sözleşme. Giriş ertesi açılış, hisse {f(h['ust'])} (vadeli ≈{v(h['ust'])}) üstündeyse girme. Hedef {f(h['h1'])}" + ("" if h["tek_satis"] else f" ve {f(h['h2'])}")
            + f", stop {f(h['stop'])} (vadeli ≈{v(h['stop'])}). Teminat yaklaşık {tl(h['viop']['bagli'])}, ters giderse en çok yaklaşık {tl(h['viop']['kayip_gec'])}; stop atlanırsa daha fazla.")


def ongoru(kod: str, fiyat: float, h: dict, sart: str) -> str:
    """Planın tek paragraflık anlatımı."""
    return (f"{kod} şu an {f(fiyat)}. Teknik'in planı: {f(h['giris'])} civarından girilirse yukarıda **{f(h['h1'])}** ve **{f(h['h2'])}** var ({y(h['h1'] / h['giris'] - 1, 1, True)} ve {y(h['h2'] / h['giris'] - 1, 1, True)}). "
            f"Yanılırsa **{f(h['stop'])}** fiyatında çıkılır ({y(h['stop'] / h['giris'] - 1, 1, True)}). Şart: {sart}.")


def tablo(h: dict) -> list[tuple[str, str, str]]:
    """(satır adı, hisse, VİOP): aynı sayıda pay, aynı fiyatlar."""
    a, b, isaret = h["hisse"], h["viop"], lambda v: ("+" if v > 0 else "") + tl(v)
    yz = lambda v, q: y(v / q["bagli"], 0, True)
    return [("Bağlanan para", tl(a["bagli"]), tl(b["bagli"])),
            ("Hedef, hemen", isaret(a["kazanc"]), isaret(b["kazanc"])),
            ("Hedef, geç", isaret(a["kazanc"]), isaret(b["kazanc_gec"])),
            ("Stop, hemen", isaret(-a["kayip"]), isaret(-b["kayip"])),
            ("Stop, geç", isaret(-a["kayip"]), isaret(-b["kayip_gec"])),
            ("Kazanç oranı", yz(a["kazanc"], a), yz(b["kazanc"], b)),
            ("Kayıp oranı", yz(-a["kayip"], a), yz(-b["kayip"], b)),
            ("%10 ani düşüş", tl(-h["sok"]), tl(-h["sok"]))]


TABLO_NOTU = "Aynı sayıda pay, aynı fiyatlar. Hemen: ilk günlerde; geç: planın son gününde (20 iş günü). Oranlar bağladığın paraya göre, iş hemen sonuçlanırsa. %10 ani düşüş: fiyat stopu atlayıp açılırsa. Kazanç planın girişinden, kayıp planın izin verdiği en yüksek girişten; komisyonlar içinde, VİOP'ta alış satış farkı hariç."


def neden(h: dict) -> list[str]:
    """Tablonun okunuşu. Her cümle h'nin sayılarından kurulur."""
    a, b, c = h["hisse"], h["viop"], h["sozlesme"]
    l = [f"**VİOP daha çok kazandırmıyor, daha az para bağlatıyor.** İki tarafta da {adet(h['adet'])} pay var, o yüzden iş hemen sonuçlanırsa lira olarak kazanç ve kayıp birbirine yakındır. "
         f"Yüzdenin büyük görünmesi {tl(a['bagli'])} yerine {tl(b['bagli'])} yatırmandan. Aynı büyütme zarar için de geçerli."]
    if h["fark_tl"] > 0:
        l.append(f"**Beklemenin bedeli var.** Vadeli fiyat hisseden {y(h['oran'] - 1, 1)} pahalı ({f(round(h['giris'] * h['oran'], 2))} / {f(h['giris'])}). Hisse yerinde sayarsa vade sonuna kadar {tl(h['fark_tl'])} kaybedersin. "
                 "Hissede bu yok; buna karşılık VİOP'ta bağlamadığın para faizde durabilir.")
    elif h["fark_tl"] < 0:
        l.append(f"Vadeli fiyat hisseden {y(1 - h['oran'], 1)} ucuz. Bunun nedeni çoğu zaman beklenen temettüdür; bedava kazanç değildir.")
    l.append(f"**Teminat biterse iş bitmez.** Hisse yaklaşık {y(h['teminat_orani'], 0)} düşerse yatırdığın teminatın tamamı gider. Ondan önce aracı kurum ek para ister; yatırmazsan pozisyonu kapatır ve zarar kesinleşir. Kayıp yatırdığın parayı aşabilir.")
    if h["tek_satis"]:
        l.append("Tek sözleşme ikiye bölünmez: \"yarısını ilk hedefte sat\" kuralı uygulanamaz. Hesap, hepsi ilk hedefte satılmış gibi yapıldı.")
    if h["vade_kisa"]:
        l.append(f"Sözleşme {c['vade']:%d.%m.%Y} günü bitiyor, plan ise {SURE} iş gününe kadar sürebilir. O güne kadar sonuçlanmazsa kapatıp sonraki vadeye geçmek gerekir; bu ek masraftır.")
    return l


def adimlar(h: dict) -> list[str]:
    c = h["sozlesme"]
    son = c["vade"] - timedelta(days=1)
    while son.weekday() >= 5:
        son -= timedelta(days=1)
    return ["Şart kapanışta gelmeden girme; giriş en erken ertesi gün.", f"Sözleşme: **{c['kod']}**, yön **alış (uzun)**, " + (f"en çok **{h['n']}** sözleşme." if h["sigar"] and not h["engel"] else "adet yazılmadı (yukarıdaki neden)."),
            f"Girer girmez zarar kes emrini koy: hisse {f(h['stop'])}, vadelide yaklaşık {f(round(h['stop'] * h['oran'], 2))}.",
            f"En geç {son:%d.%m.%Y} günü kapat. Vade sonunda ({c['vade']:%d.%m.%Y}) açık kalırsa payların tamamını satın alman gerekir (fiziki teslimat).",
            "Teminatın dışında hesapta boş para bırak."]


def tanit(kod: str, fiyat: float, c: dict, oran: float, teminat: float) -> str:
    """Plan yokken: 1 sözleşme ne demek?"""
    n = c["carpan"] or STANDART
    d = fiyat * oran * n
    return (f"1 {kod} sözleşmesi {adet(n)} pay demek: değeri yaklaşık {tl(d)}, bağlanan para yaklaşık {tl(d * teminat)}. Hisse %1 oynarsa {tl(d * .01)}, %10 oynarsa {tl(d * .1)} kazanır ya da kaybedersin.")


def satirlar(liste: dict | None, bulten: dict | None, bugun: date, para: float, teminat: float = TEMINAT, risk: float = .01, kapanis: Callable[[str, date], float | None] | None = None,
             sinir: Callable[[str], dict] | None = None) -> list[dict]:
    """BIST 50 listesindeki planların VİOP karşılığı, hisse başına en yakın plan. Önce fırsatlar, sonra şartı beklenenler, sonra uymayanlar.
    kapanis(sembol, gün): liste ile bülten ayrı gündense hissenin bülten günündeki kapanışı. sinir(sembol): {carpan, kalan, engel}, açık işlemler ve kayıp freni."""
    out = []
    if not liste or not bulten:
        return out
    ayni = date.fromisoformat(liste["tarih"]) == bulten["tarih"] and not liste.get("canli")
    for z in liste["kararlar"]:
        kod = z["sembol"].removesuffix(".IS")
        l = [p for p in z.get("planlar") or [] if p["geldi"] or p["yakin"]]
        c = sec(bulten["pay"].get(kod) or [], bugun)
        if z["etiket"] == "UZAK DUR" or not l or not c:
            continue
        o = fark(c, z["fiyat"] if ayni else kapanis(z["sembol"], bulten["tarih"]) if kapanis else None, bulten["tarih"], bugun)
        if o is None:
            continue
        p = min(l, key=lambda q: (not q["geldi"], abs(q["uzak"])))
        h = hesap(p, o, c, bugun, para, teminat, risk, **(sinir(z["sembol"]) if sinir else {}))
        out.append(dict(kod=kod, fiyat=z["fiyat"], plan=p, h=h, hukum=hukum(h)[0], firsat=firsat(h, p["geldi"], bool(liste.get("canli")))))
    return sirala(out)


def sirala(l: list[dict]) -> list[dict]:
    return sorted(l, key=lambda q: (SIRA.index(q["firsat"][0]), abs(q["plan"]["uzak"]), q["kod"]))


# ---------------------------------------------------------------- altın, gümüş, dolar ve endeks vadelileri
def diger(onek: str, c: dict, a: dict | None, usd: float | None, bugun: date, teminat: float = TEMINAT) -> dict | None:
    """Hisse dışındaki bir sözleşmenin TL karşılığı ve Teknik'in o varlık için söylediği. a: Teknik'in analiz nesnesi; usd: dolar/TL (fiyatı dolar olanlar için).
    Yeni karar üretmez. Motorun kuralları bu varlıklarda sınanmadığı için en iyi cevap "şart geldi (gözlem)"dir, "fırsat var" denmez."""
    from risk.viop_bulten import DIGER
    ad, sembol, buyukluk, birim, para = DIGER[onek]
    kur = 1.0 if para == "TL" else usd
    if not a or not a["gecerli"] or not kur:
        return None
    oran = c["fiyat"] / a["fiyat"]
    if abs(oran - 1) > AYKIRI:
        return None
    pazar.ayarla(a)
    deger = c["fiyat"] * buyukluk * kur
    pl = [p for p in a["anlam"]["planlar"] if p["yakin"] or p.get("calisti") or p.get("son_calisti")]
    p = pl[0] if pl else None
    geldi = bool(p and (p.get("calisti") or p.get("son_calisti")))
    kod = "geldi" if geldi else "bekle" if p else "yok"
    uzun = f"{ad} sözleşmesinde " + {"geldi": "planın şartı geldi (gözlem)", "bekle": "henüz fırsat yok, şart bekleniyor", "yok": "şu an fırsat yok"}[kod]
    k1 = lambda v: (v - p["giris"]) * oran * buyukluk * kur
    return dict(onek=onek, ad=ad, sembol=sembol, buyukluk=buyukluk, birim=birim, para=para, sozlesme=c, fiyat=a["fiyat"], vadeli=c["fiyat"], fark=oran - 1, gun=max(1, (c["vade"] - bugun).days), deger=deger, teminat=deger * teminat,
                yuzde1=deger * .01, bekleme=(c["fiyat"] - a["fiyat"]) * buyukluk * kur, neden=a["karar"]["neden"], kod=kod, baslik=uzun, plan=p and dict(ad=p["ad"], tetik=p["tetik"], stop=p["stop"], h1=p["h1"], kazanc=k1(p["h1"]), kayip=k1(p["stop"])))


def diger_soz(h: dict) -> list[str]:
    """Sözleşmenin sade anlatımı; sayılar 1 sözleşme içindir."""
    b = "" if h["birim"] == "x endeks" else f" ({adet(h['buyukluk'])} {h['birim']})"
    pb = {"dolar": " dolar", "TL": " TL"}[h["para"]] if h["birim"] != "x endeks" else ""
    m = [f"**1 sözleşme{b}:** yaklaşık {tl(h['deger'])} değerinde; bağlanan teminat yaklaşık {tl(h['teminat'])}. Fiyat %1 oynarsa {tl(h['yuzde1'])} kazanır ya da kaybedersin.",
         f"**Vadeli fiyat** {f(h['vadeli'])}{pb}, şimdiki fiyat {f(h['fiyat'])}{pb}: vadeli {y(abs(h['fark']), 1)} daha {'pahalı' if h['fark'] >= 0 else 'ucuz'}. "
         + (f"Fiyat {h['gun']} gün yerinde sayarsa sözleşme başına yaklaşık {tl(h['bekleme'])} kaybedersin." if h["bekleme"] > 0 else "Bu fark vadeye doğru kapanır.")]
    p = h["plan"]
    if p:
        m.append(f"**Teknik'in planı:** {p['ad'].lower()}, {f(p['tetik'])}. İlk satış yeri {f(p['h1'])} (sözleşme başına yaklaşık +{tl(p['kazanc'])}), stop {f(p['stop'])} (yaklaşık {tl(p['kayip'])}). Vade farkının erimesi bu sayılara katılmadı.")
    else:
        m.append(f"**Teknik:** {h['neden']}; alım planı yok. Kaldıraç, olmayan bir planı iyi yapmaz.")
    if h["sozlesme"]["miktar"] < INCE:
        m.append(f"**Az işlem görüyor:** son günde {adet(h['sozlesme']['miktar'])} sözleşme el değiştirdi.")
    return m


def diger_tablo(l: list[dict]) -> list[dict]:
    return [{"Sözleşme": h["ad"], "Son gün": f"{h['sozlesme']['vade']:%d.%m.%Y}", "Fırsat": {"geldi": "Şart geldi (gözlem)", "bekle": "Şart bekleniyor", "yok": "Yok"}[h["kod"]], "Neden": h["neden"], "Vadeli": f(h["vadeli"]), "Şimdiki fiyat": f(h["fiyat"]),
             "Fark": y(h["fark"], 1, True), "1 sözleşme değeri": tl(h["deger"]), "1 sözleşme teminatı": tl(h["teminat"]), "%1 oynarsa": tl(h["yuzde1"])} for h in l]
