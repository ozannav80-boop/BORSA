"""Grafiğin hemen altındaki kısa plan: analistin ağzından alım, stop, satım, destek, direnç (23.12.2026, kullanıcı isteği).

Yeni fiyat ya da karar ÜRETMEZ: planlar a["anlam"]["planlar"], bölgeler a["seviyeler"], uyarı fiyatları a["anlam"]["kilit"] ve a["anlam"]["gorus"].
UZAK DUR'da alım yeri yazmaz. Her satır cumle.py'de ham fiyatla ve planın kendisiyle ayrıca sınanır; tutmayan satır ekrana çıkmaz.
"""
from __future__ import annotations

from kurum import cumle, olasilik, pazar, sebep as SB, yorum
from kurum.anlam import DENEME_GUN
from kurum.bicim import bolge, f, s, y
from kurum.kilit import ASAGI, satirlar as kilit_satirlari, sirada
from kurum.plan_denetim import ilk_engel
from kurum.teknik import HACIM_KAT
from kurum.veri_motoru import adima_yuvarla

EN_COK, PLAN = 3, 2                                                              # yazılan bölge ve plan sayısı; kalanı aşağıdaki kartlarda ve tabloda


def _soz(a: dict, pl: list[dict]) -> str:
    k, an, ad = a["karar"], a["anlik"], a["ad"]
    if k["karar"] == "UZAK DUR":
        return f"{ad} için şu an yeni alım düşünmem: {k['neden']}."
    if any(p.get("calisti") or p.get("son_calisti") for p in pl):
        return f"{ad} için beklediğim şart son kapanışta geldi. Bu kural geçmişte kazandırmadığı için yalnız izlerim."
    if not pl:
        return f"{ad} için acele etmem: kazancı riskine değen bir alım yeri yok."
    return f"{ad} için bugünkü fiyattan ({f(a['fiyat'])}) almam, şartı beklerim" + (f": {yorum.yer_soz(a)}, aşağıda {y(an['kayip'], 1)} risk var." if an else ".")


def _plan(p: dict, a: dict | None = None) -> str:
    uzak = "" if p["yakin"] or p.get("calisti") or p.get("son_calisti") else f" Burası uzak: bugünkü fiyatın {y(abs(p['uzaklik']))} {'üstünde' if p['uzaklik'] > 0 else 'altında'}."
    b = a and ilk_engel(a, p)                                                    # ilk satıştan önceki direnç kutuda da söylenir (TOASO 24.12.2026: girişin 0,50 TL üstündeydi)
    engel = f"; yolda önce {bolge(b)} direnci var" if b else ""
    ne = "şart geldi" if p.get("calisti") or p.get("son_calisti") else f"{f(p['tetik'])} üstünde hacimli kapanış gelirse" if p["kod"] == "yukari" else f"{f(p['tetik'])} seviyesine (fiyat zaten burada) değip o gün yükselerek üstünde kapanırsa" if p["orada"] else f"{f(p['tetik'])} civarına inip o gün yükselerek üstünde kapanırsa"
    return f"**Alım ({p['ad'].lower()}):** {ne}, ertesi açılışta en çok {f(p['giris_ust'])}; **stop** {f(p['stop'])}; **satım** yarısı {f(p['h1'])}, kalanı {f(p['h2'])}{engel}.{uzak}"


def _yazilan(pl: list[dict]) -> list[dict]:
    """Kutuda yazılan planlar: yakında plan varken uzaktaki yazılmaz."""
    return ([p for p in pl if p["yakin"] or p.get("calisti")] or pl)[:PLAN]


@pazar.metin
@cumle.dogrula
def erken(a: dict) -> str:
    """Karttaki erken uyarı (PLAN.md 59, RAPOR_50): ana yön yukarıyken bozulma başladı. Boş alarmların çok olduğu aynı satırda yazar."""
    pazar.ayarla(a)
    if not a["gecerli"] or not a["anlam"]["erken"]:
        return ""
    e = olasilik.erken_sinavi()
    k, d = sorted(-v["uyari"] for v in e["donem"].values()), [v["dondu"] for v in e["tarif"].values()]
    return (f"**Erken uyarı:** fiyat 20 ve 50 günlük ortalamasının altında ama ana yön hâlâ yukarı. Geçmişte böyle hisseler sonraki 20 günde endeksin ortalama {s(100 * k[0])}–{s(100 * k[-1])} puan gerisinde kaldı; "
            f"yine de her 10 uyarıdan yalnız {round(10 * min(d))}–{round(10 * max(d))} tanesinde ana yön 60 gün içinde aşağı döndü." + (" Günün kapanışıyla kesinleşir." if a["canli"] else ""))


@pazar.metin
@cumle.dogrula
def aralik(a: dict) -> str:
    """Karttaki tek satır: 20 günlük olağan aralık ve bunun dışında kalan satış yerleri. Sınav 20 gün SONRAKİ kapanışa baktı (PLAN 47 T6), aradaki günlere değil; öyle yazılır. Yalnız sınavı geçtiği pazarda çıkar."""
    pazar.ayarla(a)
    if not a["gecerli"] or 20 not in a["bant"] or not olasilik.bant_gecti(20):
        return ""
    alt, ust = (yorum.sn_fiyat(v) for v in a["bant"][20])
    uzak = [f(v) for v in dict.fromkeys(v for p in _yazilan(a["anlam"]["planlar"]) for v in (p["h1"], p["h2"])) if v > ust]
    return f"**20 günlük olağan aralık {f(alt)}–{f(ust)}** (geçmişte 20 gün sonraki kapanış, 3 kerenin yaklaşık 2'sinde böyle bir aralıkta kaldı; yön söylemez)." + (f" Kısa plandaki satış yeri {' ve '.join(uzak)} bunun üstünde." if uzak else "")


def _ilk_direnc(a: dict) -> str:
    b = a["anlam"]["ilk_direnc"]
    return f"Önündeki ilk direnç {bolge(b)} ({y(max(0.0, b['alt'] / a['fiyat'] - 1), 1, True)})." if b else "Üstte kayıtlı direnç yok."


@pazar.metin
@cumle.dogrula
def trade(a: dict) -> str:
    """Karttaki kısa vade satırı (27.12.2026, kullanıcı isteği: "tepki yükselişi ya da trade fırsatı varsa kartta söylesin"). Plan varsa onu gösterir; ana yön aşağıysa tepkinin olup olmadığını, nerede bittiğini ve
    geçmişte ne olduğunu yazar. Karar değiştirmez, alım yeri vermez (RAPOR_52: geçmedi)."""
    pazar.ayarla(a)
    if not a["gecerli"]:
        return ""
    pl, t = _yazilan(a["anlam"]["planlar"]), a["anlam"]["tepki"]
    if pl:
        p = next((q for q in pl if q["yakin"] or q.get("calisti") or q.get("son_calisti")), pl[0])
        if p.get("calisti") or p.get("son_calisti"):
            return f"**Trade planı:** {p['ad'].lower()} şartı geldi. Alım kuralı geçmişte kazandırmadığı için yalnız izlenir; fiyatlar aşağıda, Plan bölümünde."
        if not p["yakin"]:                                                       # ENERY 27.12.2026: plan %11 aşağıdaydı, kart "trade planı var" diyordu
            return f"**Trade planı uzak:** {p['ad'].lower()} yeri {f(p['tetik'])}, bugünkü fiyattan {y(abs(p['uzaklik']), 1)} {'yukarıda' if p['uzaklik'] > 0 else 'aşağıda'}. Fiyat oraya gelmeden yapılacak bir şey yok."
        yk = [q for q in pl if q["yakin"]]
        b = a["birincil"]
        ciz = next((q for q in yk if b and abs(q["tetik"] - b["tetik"]) < 1e-9), None) if len(yk) > 1 else None      # AMZN 28.12.2026: kart kırılımı yazıyor, grafik geri çekilmeyi çiziyordu
        return ("**Trade planı var, şartı bekleniyor:** " + " ya da ".join(f"{q['ad'].lower()}, {f(q['tetik'])} ({y(q['uzaklik'], 1, True)})" for q in yk) + "."
                + (f" Grafikte önce {ciz['ad'].lower()} çizili." if ciz else "") + " Stop ve satış yerleri aşağıda, Plan bölümünde.")
    if not t:
        return ""
    e, r = f(yorum.sn_fiyat(t["esik"])), olasilik.tepki_sinavi()
    if not t["var"]:
        return f"**Tepki yükselişi yok.** İlk işareti {e} üstünde günlük kapanış olur ({y(max(0.0, t['esik'] / a['fiyat'] - 1), 1, True)})."
    m = f"**Tepki yükselişi var** ({t['gun']} gündür): ana yön aşağı ama fiyat 20 ve 50 günlük ortalamasının üstünde. {_ilk_direnc(a)} {e} altında kapanırsa tepki işareti kalkar."
    if r and (a["anlam"]["sebep"] or {}).get("hal") == "firsat":                 # hemen üstteki "Alım sebepleri" satırı aynı günlerin geçmişini zaten yazıyor
        return m + " Alım yeri değil, izleme bilgisidir."
    if r:
        k, n = [round(10 * v["kazanan"]) for v in r["donem"].values()], [v["net"] for v in r["donem"].values()]
        m += (f" Geçmişte böyle 10 tepkiden {min(k)}{'' if min(k) == max(k) else '–' + str(max(k))} tanesi 10 günde kazandırdı, ortalama sonuç {'eksiydi' if max(n) < 0 else 'artıydı' if min(n) > 0 else 'karışıktı'}: "
              + ("alım yeri değil, izleme bilgisidir." if not r["gecti"] else "yine de alım kararı değildir."))
    return m


SEBEP_SOZ = {"uzak": "Sebep çok ama fiyat ortalamasından çok uzaklaştı: buradan kovalamak riskli.", "olaysiz": "Sebep çok ama fiyatın kendisinden yeni bir alıcı işareti gelmedi.",
             "az": f"Fırsat gözlemi için en az {SB.FIRSAT} sebep ve fiyatta yeni bir alıcı işareti aranır."}


@pazar.metin
@cumle.dogrula
def sebep(a: dict) -> str:
    """Karttaki tek satır (29.12.2026, kullanıcı: "sadece yükselirken mi alacağız, sebepleri çeşitlendir, fırsat oluşursa söyle"). 200 günlük ortalamaya bakmayan sekiz sebebi sayar; karar ve plan değişmez."""
    pazar.ayarla(a)
    q = a["anlam"]["sebep"] if a["gecerli"] else None
    if not q:
        return ""
    if q["hal"] == "yok":
        return f"**Alım sebebi yok (0/{len(SB.KOD)}):** trend dışındaki sekiz işaretin hiçbiri şu an yok."
    m = f"**Alım sebepleri {q['n']}/{len(SB.KOD)}{', fırsat gözlemi' if q['hal'] == 'firsat' else ''}:** {', '.join(SB.AD[k] for k in q['var'])}."
    if q["hal"] != "firsat":
        return f"{m} {SEBEP_SOZ[q['hal']]}"
    duzelmedi = a["okuma"]["ana"] < 0 and olasilik.sebep_sinavi().get("T26", {}).get("hukum") == "GEÇMEDİ"
    return m + (f" Karar yine UZAK DUR: {'geçmişte bu sebepler, ana yönü aşağı hisselerde sonucu düzeltmedi' if duzelmedi else a['karar']['neden']}." if a["karar"]["karar"] == "UZAK DUR" else "") + f" {sebep_gecmisi(a)}".rstrip()


def sebep_gecmisi(a: dict) -> str:
    """Böyle günlerin geçmiş sonucu, ölçüm dosyasından (RAPOR_55). Ana yönü aşağı hissede yalnız öyle hisselerin sonucu yazılır."""
    r = olasilik.sebep_sinavi()
    if not r:
        return "Bu kural geçmişte sınanmadı: gözlemdir, alım emri değildir."
    asagi = a["okuma"]["ana"] < 0
    t = r["T26" if asagi else "T25"]
    k, z = sorted(round(10 * v["kazanan"]) for v in t["donem"].values()), sorted(v["fazla"] for v in t["donem"].values())
    pay = f"{k[0]}{'' if k[0] == k[-1] else '–' + str(k[-1])}"
    son = f"sonuç endeksin ortalama {s(-100 * z[-1])}–{s(-100 * z[0])} puan gerisinde kaldı" if z[-1] < 0 else "sonuç endeksten iyiydi" if z[0] > 0 else "sonuç endekse göre dönemden döneme değişti"
    return f"Geçmişte {'ana yönü aşağıyken ' if asagi else ''}böyle günlerde alınan 10 hissenin {pay} tanesi 10 günde kazandırdı, {son}: gözlemdir, alım emri değildir."


def _sebep_eksik(a: dict, k: str) -> str:
    """Olmayan sebep ne olursa gelir."""
    d, r = a["anlam"]["ilk_destek"], a["anlam"]["ilk_direnc"]
    return {"destek": f"{bolge(d)} desteğine inip yükselerek dönmesi gerekir" if d else "altta kayıtlı destek yok", "kirilim": f"{f(r['ust'])} üstünde, ortalamanın en az {s(HACIM_KAT)} katı hacimle kapanması gerekir" if r else "üstte kırılacak direnç yok",
            "alici": "tek günde hacimli, sert bir yükseliş gerekir", "donus": "birkaç gün altında kaldıktan sonra 20 ve 50 günlük ortalamasının üstüne yeni çıkması gerekir", "momentum": "RSI 35 altını gördükten sonra 40 üstüne dönmesi gerekir",
            "yapi": "son dibin bir öncekinden yüksek olması ve fiyatın onun üstünde kalması gerekir", "goreli": "20 günde endeksten en az 5 puan iyi olması gerekir", "piyasa": "BIST 100 bir günde en az %2 yükselmesi ve bunu geri vermemesi gerekir"}[k]


@pazar.metin
@cumle.dogrula
def sebep_kutusu(a: dict) -> list[tuple[bool, str]]:
    """Grafiğin altındaki "Alım sebepleri" kutusu: her sebep grafikte nerede, hangi gün; olmayan ne olursa gelir. [(var mı, satır)]"""
    pazar.ayarla(a)
    q = a["anlam"]["sebep"] if a["gecerli"] else None
    if not q:
        return []
    h = a["sebep"]
    g = {k: "bugün" if k in h["bugun"] and a["canli"] else f"{t:%d.%m} günü" for k, t in h["gun"].items()}
    th = lambda k: " (gün sonu tahmini)" if k in h["bugun"] and a["canli"] else ""
    yer = {k: f(adima_yuvarla(v)) for k, v in h["yer"].items()}
    ne = {"destek": lambda: f"{g['destek']} {yer['destek']} desteğine inip yükselerek üstüne çıktı", "kirilim": lambda: f"{g['kirilim']} {yer['kirilim']} direncini olağanın {s(h['kat']['kirilim'])} katı hacimle geçti{th('kirilim')}",
          "alici": lambda: f"{g['alici']} olağanın {s(h['kat']['alici'])} katı hacimle {y(h['artis'], 1)} yükseldi{th('alici')}", "donus": lambda: f"{g['donus']} 20 ve 50 günlük ortalamasının üstüne çıktı, hâlâ üstünde",
          "momentum": lambda: f"RSI son 10 günde en düşük {s(h['rsi'][0], 0)}, şimdi {s(h['rsi'][1], 0)}", "yapi": lambda: f"son iki dip {f(adima_yuvarla(h['dipler'][0]))} ve {f(adima_yuvarla(h['dipler'][1]))}, ikincisi daha yüksek",
          "goreli": lambda: f"son 20 günde endeksten {s(100 * h['fark'], 0)} puan iyi", "piyasa": lambda: f"BIST 100 {g['piyasa']} {y(h['piyasa'], 1)} yükseldi ve bunu koruyor"}
    bas = lambda k: SB.AD[k][0].upper() + SB.AD[k][1:]
    return [(True, f"**{bas(k)}:** {ne[k]()}.") for k in q["var"]] + [(False, f"**{EKSIK_AD[k]}:** {_sebep_eksik(a, k)}.") for k in q["eksik"]]


EKSIK_AD = {"destek": "Destekten dönüş yok", "kirilim": "Hacimli kırılım yok", "alici": "Güçlü alıcı günü yok", "donus": "Kısa vadede yeni dönüş yok", "momentum": "Satış yorgunluğu işareti yok", "yapi": "Dipler yükselmiyor",
            "goreli": "Endeksten belirgin güçlü değil", "piyasa": "Borsanın genelinde güçlü gün yok"}


YER_SOZ = {"alis": "Fiyat şu an alış tarafında", "satis": "Fiyat şu an satış tarafında, almak için geç", "orta": "Fiyat şu an ortada, alış tarafına inmesi beklenir"}


@pazar.metin
@cumle.dogrula
def al_sat_aralik(a: dict) -> str:
    """Kısa trade: nereden alınır, nerede satılır (27.12.2026, kullanıcı: "trade benim için CCOLA'yı 74,50'den alıp 77,50'den satmak"). İlk destek ve ilk direncin kendisidir; karar değiştirmez, adet vermez.
    Planın alım yeri zaten bu destekse yinelenmez. Destekten alımın geçmiş sonucu aynı satırda yazar."""
    pazar.ayarla(a)
    q = a["anlam"]["aralik"] if a["gecerli"] else None
    if not q or any(p["kod"] != "yukari" and q["alis"]["alt"] - 1e-9 <= p["tetik"] <= q["alis"]["ust"] + 1e-9 for p in _yazilan(a["anlam"]["planlar"])):
        return ""
    if q["dar"]:
        if any(p["yakin"] for p in a["anlam"]["planlar"]):                        # yakın plan zaten yazıyor; değmeyen aralık kalabalık yapar
            return ""
        return (f"**Kısa trade aralığı dar:** alış tarafı **{bolge(q['alis'])}**, satış tarafı **{bolge(q['satis'])}**. En dipten alıp en tepede satılsa bile "
                + ("masrafı çıkarmıyor" if q["kar"] <= 0 else f"masraf sonrası yalnız {y(q['kar'], 1, True)}") + ": bu aralık trade'e değmez.")
    m = (f"**Kısa trade aralığı:** alış tarafı **{bolge(q['alis'])}**, satış tarafı **{bolge(q['satis'])}**. En dipten alıp en tepede satılsa masraf sonrası {y(q['kar'], 1, True)}. {YER_SOZ[q['yer']]}. "
         f"{f(q['alis']['alt'])} altında kapanırsa aralık bozulur" + (f", sıradaki destek {f(q['sonra'])}." if q["sonra"] is not None else ", altında kayıtlı destek yok."))
    g = aralik_gecmisi(a["pazar"], a["sembol"])
    return m + (f" {g} Gözlemdir, alım emri değildir." if g else " Bu pazarda sınanmadı: gözlemdir, alım emri değildir.")


def aralik_gecmisi(pazar_kodu: str, sembol: str = "") -> str:
    """Bu aralığın o pazardaki geçmiş sonucu, ölçüm dosyasından (RAPOR_54). Ölçülmediyse boş."""
    r = olasilik.aralik_sinavi(pazar_kodu, sembol)
    if not r:
        return ""
    q = r["donem"].values()
    k, n = sorted(round(10 * v["isabet"]) for v in q), sorted((v["ort"] for v in q), reverse=True)
    pay = f"{k[0]}{'' if k[0] == k[-1] else '–' + str(k[-1])}"
    if n[0] < 0:
        u, w = y(n[0], 1, True), y(n[-1], 1, True)
        return f"Geçmişte bu aralıktan alım 10 denemenin {pay} tanesinde kazandırdı, ama ortalama sonuç zarardı (masraftan sonra işlem başına {u if u == w else u + ' ile ' + w + ' arası'})."
    return f"Geçmişte bu aralıktan alım 10 denemenin {pay} tanesinde kazandırdı, ortalama sonuç {'kârdı ama rastgele günden belirgin iyi değildi' if r['hukum'] == 'GEÇMEDİ' else 'kârdı'}."


KIRILIM_BAS = {"gun_ici": "Gün bitmedi, belli değil", "gun_alti": "Gün bitmedi, belli değil", "yalanci": "Yalancı çıktı", "bozuldu": "Artık geçersiz", "yeniden": "Şüpheli", "belirsiz": "Henüz belli değil", "tuttu": "Şimdilik tuttu"}
HACIM_SOZ = {"destek": "kırılımı destekliyor", "olagan": "olağan, destek sayılmaz", "zayif": "zayıf, şüpheyi artırır"}


@pazar.metin
@cumle.dogrula
def kirilim(a: dict) -> list[str]:
    """"Kırılım gerçek mi?" kutusu (27.12.2026, kullanıcı: "bu kırılma belki de yalancı, nereden bileceğiz"). Anlamı a["anlam"]["kirilim"], sıradaki yer kilit fiyatın kendisidir; karar ve plan değişmez."""
    pazar.ayarla(a)
    if not a["gecerli"]:
        return []
    k, u, out = a["anlam"]["kirilim"], a["anlam"]["kilit"]["ust"], []
    if k:
        p, g, t = f(k["seviye"]), k["gun"], f"{k['tarih']:%d.%m}"
        ne = {"gun_ici": f"fiyat bugün {p} üstüne çıktı; kapanış da üstünde olmazsa kırılım sayılmaz.", "gun_alti": f"{t} günü kırılan {p} direncinin şu an altında; gün de altında biterse kırılım bozulur.",
              "yalanci": f"{t} günü kırılan {p} direncinin üstünde kalamadı, ilk {DENEME_GUN} günde altında kapanış geldi.", "bozuldu": f"{t} günü kırılan {p} direncinin yeniden altına indi.",
              "yeniden": f"{t} günü kırılan {p} direncinin altında bir kez kapanış geldi, fiyat şimdi yeniden üstünde.",
              "belirsiz": f"{p} direnci {t} günü kırıldı; " + (f"{DENEME_GUN} günlük denemenin {g}. günü geride, altında kapanış gelmedi." if g else f"{DENEME_GUN} günlük deneme yeni başlıyor."),
              "tuttu": f"{p} direnci {t} günü kırıldı, sonraki {g} günde altında kapanış gelmedi."}[k["hal"]]
        out.append(f"**{KIRILIM_BAS[k['hal']]}:** {ne}")
        if k["hacim_hal"] and k["hal"] != "gun_ici":
            out.append(f"**Hacim:** kırıldığı gün önceki 20 gün ortalamasının {s(k['hacim'])} katıydı; {'kırılımı destekliyordu ama yetmedi' if k['hacim_hal'] == 'destek' and k['hal'] in ('yalanci', 'bozuldu') else HACIM_SOZ[k['hacim_hal']]}.")
        if k["hal"] in ("belirsiz", "yeniden", "tuttu"):
            out.append(f"**Nerede bozulur:** {p} altında günlük kapanışta" + (" yalancı sayılır." if k["hal"] == "belirsiz" else " kırılım geçersiz olur."))
    if u:
        out.append(f"**{'Sıradaki kırılım yeri' if k else 'Beklenen kırılım yeri'} {f(u['fiyat'])}:** gün içinde geçmesi yetmez. Üstünde günlük kapanış ve ortalamanın en az {s(HACIM_KAT)} katı hacim aranır; sonraki {DENEME_GUN} günde altında kapanırsa yalancı sayılır.")
    return out


def kirilim_notu(a: dict) -> str:
    """Geçmişte kaç kırılım yalancı çıktı (RAPOR_6; hisselerde ölçüldü). Kutunun altında küçük yazı."""
    r = olasilik.kirilim_sinavi()
    if not r or a["pazar"] not in ("bist", "abd"):
        return ""
    k = {ad: sorted({round(10 * v) for v in r[ad]}) for ad in ("hepsi", "hacimli")}
    say = {ad: f"{v[0]}{'' if len(v) == 1 else '–' + str(v[-1])}" for ad, v in k.items()}
    return (f"Geçmişte yatay bandını yukarı kıran 10 hisseden yaklaşık {say['hepsi']} tanesi {DENEME_GUN} gün içinde geri döndü; yüksek hacimle (1,5 kat) kıranlarda {say['hacimli']} tanesi. "
            + ("" if r["kazandi"] else "Hacimli kırılımı almak da endeksten fazla kazandırmadı: gözlemdir."))


@pazar.metin
@cumle.dogrula
def elinde(a: dict) -> list[str]:
    """"Elinde varsa" bölümü (27.12.2026, kullanıcı isteği; 26.12 sadeleşmesinde ekrandan düşmüştü). Yeni fiyat üretmez: aşağıdaki ilk kilit fiyat, görüş fiyatı ve ilk direnç."""
    pazar.ayarla(a)
    if not a["gecerli"]:
        return []
    n, k = a["anlam"], a["karar"]
    d, ge = n["kilit"]["alt"], n["gorus"]
    ek = (f"**Ekleme:** şimdi yapma; {k['neden']}." if k["karar"] == "UZAK DUR" else "**Ekleme:** ancak Plan bölümündeki şart gelirse düşünülür." if n["planlar"] else "**Ekleme:** kazancı riskine değen bir yer yok; bekle.")
    out = [f"**Zararı sınırla:** {f(d['fiyat'])} {ASAGI[d['rol']]}" + sirada(d, a["fiyat"]) if d else "**Zararı sınırla:** altta kayıtlı destek yok; ne kadar kayba razı olduğunu kendin belirle."]
    if ge and ge["yon"] < 0 and (not d or f(ge["fiyat"]) != f(d["fiyat"])):
        out.append(f"**Fikir değişir:** bu görüş {f(ge['fiyat'])} altında günlük kapanışla {ge['fiil']}.")
    return out + [f"**Kârdaysan:** {_ilk_direnc(a)}" + (" Kârın bir kısmını almayı düşünen buraya bakar; dirençte döneceği kesin değildir." if n["ilk_direnc"] else ""), ek]


def elde_hesabi(a: dict, maliyet: float | None, adet_: float | None) -> list[str]:
    """Kullanıcının kendi maliyetiyle hesap: şu an, aşağıdaki kilit fiyatta ve ilk dirençte sonuç. Masraf hariç; yalnız aritmetik."""
    if not a["gecerli"] or not maliyet or maliyet <= 0:
        return []
    pz = pazar.ayarla(a)
    tl = lambda v: "" if not adet_ or adet_ <= 0 else f", {'+' if v > maliyet else '−' if v < maliyet else ''}{f(round(abs(v - maliyet) * adet_))} {pz['para']}"
    soz = lambda v: f"{y(v / maliyet - 1, 1, True)}{tl(v)}"
    d, b = a["anlam"]["kilit"]["alt"], a["anlam"]["ilk_direnc"]
    out = [f"Şu an ({f(a['fiyat'])}): **{soz(a['fiyat'])}**"]
    if d:
        out.append(f"{f(d['fiyat'])} fiyatından çıkarsan: {soz(d['fiyat'])}")
    if b and b["alt"] > a["fiyat"]:
        out.append(f"{f(b['alt'])} fiyatına giderse: {soz(b['alt'])}")
    return out


def _bolgeler(a: dict, yan: str) -> str:
    ne = lambda b: f"yeni {b['uc']}, henüz sınanmadı" if b["yeni"] else "henüz sınanmadı" if b["uc"] == "bos" else "bir yıldan eski" if b["eski"] else b["guc"]
    l = [f"{bolge(b)} ({ne(b)})" for b in a["seviyeler"][yan][:EN_COK]]
    ad = "**Destek:** " if yan == "destek" else "**Direnç:** "
    if not l:
        return ad + ("altta kayıtlı destek yok." if yan == "destek" else "üstte kayıtlı direnç yok.")
    return ad + (f"önce {l[0]}, sonra {' ve '.join(l[1:])}." if len(l) > 1 else f"{l[0]}.")


@pazar.metin
@cumle.dogrula
def satirlar(a: dict) -> list[str]:
    """İlk satır söz, sonra alım planları (yakından uzağa), satım, destek ve direnç."""
    pazar.ayarla(a)
    if not a["gecerli"]:
        return []
    n = a["anlam"]
    pl, d, ge = n["planlar"], n["kilit"]["alt"], n["gorus"]
    out = [_soz(a, pl)]
    if pl:
        out += [_plan(p, a) for p in _yazilan(pl)]
    else:
        ks, gr = yorum.kalkar_soz(ge), f"{f(ge['fiyat'])} üstünde günlük kapanış ana görüşü {'değiştirir' if ge['doner'] else 'yumuşatır'}" if ge and ge["yon"] > 0 else ""
        out.append("**Alım:** şu an yok." + ("" if not gr else f" {gr}, o zaman yeniden bakarım." if not ks else f" {ks[0].upper() + ks[1:]}; {gr}, alım yerini o zaman ararım." if ge["doner"] else f" {gr}; {ks}, o zaman yeniden bakarım."))
    if d:
        out.append(f"**Satım (elinde varsa):** {f(d['fiyat'])} {ASAGI[d['rol']]}" + sirada(d, a["fiyat"]))
    return out + [_bolgeler(a, "destek"), _bolgeler(a, "direnc")]


def ekran(a: dict) -> list[str]:
    """Ekrandaki hali: kartın başında zaten yazan karar ve nedeni bir daha söylenmez. PDF ve denetim satirlar(a)'yı okur."""
    m = satirlar(a)
    if not m or a["anlam"]["planlar"]:
        return m
    return m[1:]


def plan_kartlari(a: dict) -> list[tuple[dict, list[str]]]:
    """Plan bölümü: her planın denetlenmiş satırı (satirlar) maddelere ayrılır; yeni söz ya da fiyat eklenmez."""
    l = [m for m in satirlar(a) if m.startswith("**Alım (")]
    pl = _yazilan(a["anlam"]["planlar"]) if a["gecerli"] else []
    if len(l) != len(pl):                                                        # denetçi bir satırı attıysa hangi planın kaldığı belirsizdir: hiçbiri yazılmaz, uyarı ekranda çıkar
        return []
    return [(p, [q[0].upper() + q[1:] if not q.startswith("**") else f"**{q[2].upper()}{q[3:]}" for q in m.split("; ")]) for p, m in zip(pl, l)]


def plansiz(a: dict) -> str:
    return next((m for m in satirlar(a) if m.startswith("**Alım:**")), "")


@pazar.metin
@cumle.dogrula
def senaryolar(a: dict) -> list[tuple[str, str]]:
    """Üç kısa senaryo: iki kilit fiyat (kilit.satirlar, aynı söz) ve arası. Yeni fiyat üretmez."""
    pazar.ayarla(a)
    if not a["gecerli"]:
        return []
    k, ge = a["anlam"]["kilit"], a["gecersizlik"]
    ust, alt = kilit_satirlari(a)
    out = [("Yükselirse", ust), ("Düşerse", alt + (f" Bu görüş {f(ge['fiyat'])} altında günlük kapanışla {ge['fiil']}." if ge and ge["yon"] < 0 and (not k["alt"] or ge["fiyat"] != k["alt"]["fiyat"]) else ""))]
    if k["ust"] and k["alt"]:
        out.append(("Arada kalırsa", f"{f(k['alt']['fiyat'])} ile {f(k['ust']['fiyat'])} arasında kapandıkça tablo değişmez" + ("; plandaki şart gelmedikçe beklenir." if a["anlam"]["planlar"] else ", yeni alım aranmaz.")))
    return out
