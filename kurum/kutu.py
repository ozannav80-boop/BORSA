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
    ne = "şart geldi" if p.get("calisti") or p.get("son_calisti") else f"{f(p['tetik'])} üstünde hacimli kapanış gelirse" if p["kod"] == "yukari" else f"{f(p['tetik'])} civarına yeniden inip o gün yükselerek üstünde kapanırsa" if p.get("yer_hali") == "yeni" else f"{f(p['tetik'])} seviyesine (fiyat zaten burada) değip o gün yükselerek üstünde kapanırsa" if p["orada"] else f"{f(p['tetik'])} civarına inip o gün yükselerek üstünde kapanırsa"
    hal = {"yeni": "; bu yer son gün oluştu, o günkü yükseliş şart sayılmaz", "eksik": f"; şart son gün geldi ama eksik var: {a['karar']['neden'] if a else ''}"}.get(p.get("yer_hali"), "")
    engel += hal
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
    return (f"**Erken uyarı:** fiyat 20 ve 50 günlük ortalamasının altında ama ana yön hâlâ yukarı. Geçmişte 20 günde endeksin {s(100 * k[0])}–{s(100 * k[-1])} puan gerisinde kaldı; "
            f"ama 10 uyarıdan yalnız {round(10 * min(d))}–{round(10 * max(d))} tanesinde yön döndü." + (" Günün kapanışıyla kesinleşir." if a["canli"] else ""))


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


@pazar.metin
@cumle.dogrula
def trade(a: dict) -> str:
    """Karttaki kısa vade satırı (27.12.2026, kullanıcı isteği: "tepki yükselişi ya da trade fırsatı varsa kartta söylesin"). Plan varsa onu gösterir; ana yön aşağıysa tepkinin olup olmadığını, nerede bittiğini ve
    geçmişte ne olduğunu yazar. Karar değiştirmez, alım yeri vermez (RAPOR_52: geçmedi)."""
    pazar.ayarla(a)
    if not a["gecerli"]:
        return ""
    tr, t = a["anlam"]["trade"], a["anlam"]["tepki"]
    if tr:                                                                       # kartta TEK plan: Plan bölümünün ilk satırıyla aynı fiyatlar (BRSAN 29.12.2026: kartta iki ayrı alış yeri vardı, şartı gelen planın fiyatı yazmıyordu)
        p = tr[0]
        en = f"en çok {f(p['giris_ust'])}"
        al = {"geldi": f"ertesi açılışta {en}", "bolgede": f"{f(p['giris'])} civarından dönerse {en}", "sisti": f"dinlenip {f(p['giris'])} civarından dönerse {en}", "gec": f"{f(p['giris'])} civarına inip dönerse {en}",
              "kirilim": f"{f(p['tetik'])} üstünde {'hacimli ' if pazar.hacimli() else ''}kapanırsa {en}", "alti": f"{f(p['giris'])} üstüne dönerse {en}"}[p["hal"]]
        return f"**Trade planı:** {al} · stop {f(p['stop'])} · satış {f(p['h1'])} / {f(p['h2'])}."
    if not t:
        return ""
    e, r = f(yorum.sn_fiyat(t["esik"])), olasilik.tepki_sinavi()
    if not t["var"]:
        return f"**Tepki yükselişi yok.** İlk işareti {e} üstünde günlük kapanış ({y(max(0.0, t['esik'] / a['fiyat'] - 1), 1, True)})."
    m = f"**Tepki yükselişi var** ({t['gun']} gündür); {e} altında kapanırsa tepki biter."
    if r and (a["anlam"]["sebep"] or {}).get("hal") == "firsat":                 # hemen üstteki "Alım sebepleri" satırı aynı günlerin geçmişini zaten yazıyor
        return m
    if r:
        k, n = [round(10 * v["kazanan"]) for v in r["donem"].values()], [v["net"] for v in r["donem"].values()]
        m += (f" Geçmişte 10 tepkiden {min(k)}{'' if min(k) == max(k) else '–' + str(max(k))} tanesi kazandırdı, ortalama {'eksi' if max(n) < 0 else 'artı' if min(n) > 0 else 'karışık'}: "
              + ("alım yeri değil." if not r["gecti"] else "yine de alım kararı değildir."))
    return m


@pazar.metin
@cumle.dogrula
def kisaca(a: dict) -> str:
    """Kartta ekran analisti gibi tek söyleyiş (30.12.2026, kullanıcı: "bizim motoru da analiste benzetsene"): önce tek kapı, sonra elinde olan için tek fiyat. Fiyatlar ve hal a["anlam"]'dan; yeni fiyat ya da karar üretmez."""
    pz = pazar.ayarla(a)
    if not a["gecerli"] or pz.get("alinmaz"):
        return ""
    n = a["anlam"]
    ge, d = n["gorus"], n["kilit"]["alt"]
    if n["trade"]:
        p = n["trade"][0]
        g = f(p["giris"])
        m = {"geldi": f"Şart geldi; {f(p['giris_ust'])} üstünde açılırsa kovalamam.", "bolgede": f"Fiyat alış yerinde, ama {g} civarından döndüğünü görmeden almam.", "sisti": f"Fiyat alış yerinde ama çok hızlı yükseldi; {g} civarında dinlenmeden almam.",
             "gec": f"Kovalamam, {g} civarına inmesini beklerim.", "alti": f"{g} üstüne dönmeden bu plan çalışmaz.",
             "kirilim": f"{f(p['tetik'])} {'hacimle ' if pazar.hacimli() else ''}geçilmeden alım yok; geçerse bakacağım yer {f(p['h1'])}."}[p["hal"]]
        iki = next((q for q in n["trade"][1:] if q["kod"] != "yukari"), None) if p["hal"] == "kirilim" else None      # iki yol varsa ikisi de söylenir (TOASO 30.12.2026)
        if iki:
            m = f"{f(p['tetik'])} {'hacimle ' if pazar.hacimli() else ''}geçilirse bakacağım yer {f(p['h1'])}; geçilmezse {f(iki['giris'])} civarından dönüş beklerim."
    elif n["planlar"]:
        m = "Yakında alım yeri yok, acele etmem."
    else:
        yer = None if not ge else ge["kalkar"] if yorum.kalkar_soz(ge) else ge["fiyat"] if ge["yon"] > 0 else None      # Plan bölümündeki "o zaman yeniden bakarım" fiyatı
        m = "Alım sinyali yok" + (f"; {f(yer)} üstünde kapanmadan yeniden bakmam." if yer is not None else ".")
    if d and n["alis_altta"] is None and n["satis_yeri"] != "plan":              # planın alışı uyarının altındaysa ya da plan başladıysa ikinci bir çıkış fiyatı söylenmez
        m += f" Elimde olsa {f(d['fiyat'])} altındaki kapanışta yeniden düşünürdüm."
    return f"**Kısaca:** {m}"


SEBEP_SOZ = {"uzak": ", ama fiyat çok uzaklaştı: kovalamak riskli.", "olaysiz": ", ama fiyatta yeni alıcı işareti yok.", "az": f" (fırsat için en az {SB.FIRSAT})."}


@pazar.metin
@cumle.dogrula
def sebep(a: dict) -> str:
    """Karttaki tek satır (29.12.2026, kullanıcı: "sadece yükselirken mi alacağız, sebepleri çeşitlendir, fırsat oluşursa söyle"). 200 günlük ortalamaya bakmayan sekiz sebebi sayar; karar ve plan değişmez."""
    pazar.ayarla(a)
    q = a["anlam"]["sebep"] if a["gecerli"] else None
    if not q:
        return ""
    if q["hal"] == "yok":
        return f"**Alım sebebi yok (0/{len(SB.KOD)}).**"
    if q["hal"] != "firsat":                                                     # sebeplerin adı, günü ve fiyatı aşağıdaki bölümde
        return f"**Alım sebepleri {q['n']}/{len(SB.KOD)}**{SEBEP_SOZ[q['hal']]}"
    m = f"**Alım sebepleri {q['n']}/{len(SB.KOD)}: fırsat gözlemi.**"
    if a["karar"]["karar"] == "UZAK DUR":
        ne = "bu sebepler düşen hissede geçmişte sonucu düzeltmedi" if a["okuma"]["ana"] < 0 and olasilik.sebep_sinavi().get("T26", {}).get("hukum") == "GEÇMEDİ" else a["karar"]["neden"]
        return f"{m} Karar yine UZAK DUR: {ne}."
    return m + " Geçmişte endeksi geçmedi."                                     # sayıları aşağıdaki bölümde


def sebep_gecmisi(a: dict) -> str:
    """Böyle günlerin geçmiş sonucu, ölçüm dosyasından (RAPOR_55). Ana yönü aşağı hissede yalnız öyle hisselerin sonucu yazılır."""
    r = olasilik.sebep_sinavi()
    if not r:
        return "Bu kural geçmişte sınanmadı."
    asagi = a["okuma"]["ana"] < 0
    t = r["T26" if asagi else "T25"]
    k, z = sorted(round(10 * v["kazanan"]) for v in t["donem"].values()), sorted(v["fazla"] for v in t["donem"].values())
    pay = f"{k[0]}{'' if k[0] == k[-1] else '–' + str(k[-1])}"
    son = f"ortalama endeksin {s(-100 * z[-1])}–{s(-100 * z[0])} puan gerisinde" if z[-1] < 0 else "sonuç endeksten iyiydi" if z[0] > 0 else "sonuç endekse göre dönemden döneme değişti"
    return f"Geçmişte {'ana yönü aşağıyken ' if asagi else ''}en az {SB.FIRSAT} sebeple alınan 10 hissenin {pay} tanesi 10 günde kazandırdı, {son}."


@pazar.metin
@cumle.dogrula
def sebep_kutusu(a: dict) -> list[tuple[bool, str]]:
    """Grafiğin altındaki "Alım sebepleri" kutusu: var olan her sebebin günü ve fiyatı, son satırda henüz olmayanlar. [(var mı, satır)]"""
    pazar.ayarla(a)
    q = a["anlam"]["sebep"] if a["gecerli"] else None
    if not q:
        return []
    h, k, d, r = a["sebep"], a["anlam"]["kirilim"], a["anlam"]["ilk_destek"], a["anlam"]["ilk_direnc"]
    g = {z: "bugün" if z in h["bugun"] and a["canli"] else f"{t:%d.%m} günü" for z, t in h["gun"].items()}
    th = lambda z: " (gün sonu tahmini)" if z in h["bugun"] and a["canli"] else ""
    yer = {z: f(adima_yuvarla(v)) for z, v in h["yer"].items()}
    if "kirilim" in yer and k and k["tarih"] == h["gun"]["kirilim"] and abs(k["seviye"] - h["yer"]["kirilim"]) <= .5 * a["okuma"]["atr"] and a["fiyat"] > k["seviye"]:      # fiyat o seviyenin altına indiyse kırılıp tutulan yer ötekidir (AKSEN 21.12.2026: 62,75 tutuldu, 64,15 tutulamadı)
        yer["kirilim"] = f(k["seviye"])                                          # aynı günkü aynı kırılım iki kutuda iki fiyatla yazılmaz (BIMAS 29.12.2026: 399,25 ve 399,75)
    ne = {"destek": lambda: f"{g['destek']} {yer['destek']} desteğinden", "kirilim": lambda: f"{g['kirilim']} {yer['kirilim']} üstüne, hacim {s(h['kat']['kirilim'])} kat{th('kirilim')}",
          "alici": lambda: f"{g['alici']} {y(h['artis'], 1, True)}, hacim {s(h['kat']['alici'])} kat{th('alici')}", "donus": lambda: f"{g['donus']} 20 ve 50 günlük ortalamasının üstüne çıktı",
          "momentum": lambda: f"RSI son 10 günde en düşük {s(h['rsi'][0], 0)}, şimdi {s(h['rsi'][1], 0)}", "yapi": lambda: f"son iki dip {f(adima_yuvarla(h['dipler'][0]))} ve {f(adima_yuvarla(h['dipler'][1]))}",
          "goreli": lambda: f"20 günde {s(100 * h['fark'], 0)} puan önde", "piyasa": lambda: f"BIST 100 {g['piyasa']} {y(h['piyasa'], 1, True)}"}
    yok = {"destek": "destekten dönüş" + (f" ({bolge(d)})" if d else ""), "kirilim": "hacimli kırılım" + (f" ({f(r['ust'])} üstü)" if r else ""), "alici": "güçlü alıcı günü", "donus": "kısa vadede yeni dönüş", "momentum": "satış yorgunluğu (RSI 35 altından dönüş)",
           "yapi": "yükselen dip", "goreli": f"endeksten {100 * SB.GORELI:.0f} puan önde olma", "piyasa": f"borsanın genelinde %{100 * SB.PIYASA_GUN:.0f} yükseliş"}
    return [(True, f"**{SB.AD[z][0].upper()}{SB.AD[z][1:]}:** {ne[z]()}.") for z in q["var"]] + ([(False, f"**Henüz yok:** {', '.join(yok[z] for z in q['eksik'])}.")] if q["eksik"] else [])


YER_SOZ = {"alis": "Fiyat şu an alış tarafında", "satis": "Fiyat şu an satış tarafında, almak için geç", "orta": "Fiyat şu an ortada"}


@pazar.metin
@cumle.dogrula
def al_sat_aralik(a: dict) -> str:
    """Kısa trade: nereden alınır, nerede satılır (27.12.2026, kullanıcı: "trade benim için CCOLA'yı 74,50'den alıp 77,50'den satmak"). İlk destek ve ilk direncin kendisidir; karar değiştirmez, adet vermez.
    Planın alım yeri zaten bu destekse yinelenmez. Destekten alımın geçmiş sonucu aynı satırda yazar."""
    pazar.ayarla(a)
    q = a["anlam"]["aralik"] if a["gecerli"] else None
    if not q or a["anlam"]["trade"]:                                              # plan varsa ikinci bir alış yeri yazılmaz; aralığın kendisi Tarayıcı'daki "Alış tarafındakiler"de durur
        return ""
    if q["dar"]:
        return f"**Kısa trade aralığı riske değmez:** alış **{bolge(q['alis'])}**, satış **{bolge(q['satis'])}**."
    m = (f"**Kısa trade aralığı:** alış **{bolge(q['alis'])}**, satış **{bolge(q['satis'])}**, en iyi hâlde {y(q['kar'], 1, True)}. {YER_SOZ[q['yer']]}; "
         f"{f(q['alis']['alt'])} altında kapanırsa aralık bozulur.")
    r = olasilik.aralik_sinavi(a["pazar"], a["sembol"])
    return m + (" Bu pazarda sınanmadı: gözlemdir." if not r else f" Geçmişte ortalama sonucu {'zarardı' if all(v['ort'] < 0 for v in r['donem'].values()) else 'rastgele günden iyi değildi' if r['hukum'] == 'GEÇMEDİ' else 'kârdı'}: gözlemdir.")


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
        ne = {"gun_ici": f"fiyat bugün {p} üstüne çıktı; kapanış da üstünde olmalı.", "gun_alti": f"{t} günü kırılan {p} direncinin şu an altında; gün de altında biterse kırılım bozulur.",
              "yalanci": f"{t} günü kırılan {p} direncinin üstünde kalamadı, ilk {DENEME_GUN} günde altında kapanış geldi.", "bozuldu": f"{t} günü kırılan {p} direncinin yeniden altına indi.",
              "yeniden": f"{t} günü kırılan {p} direncinin altında bir kez kapanış geldi, fiyat şimdi yeniden üstünde.",
              "belirsiz": f"{p} direnci {t} günü kırıldı; " + (f"{DENEME_GUN} günlük denemenin {g}. günü geride." if g else f"{DENEME_GUN} günlük deneme yeni başlıyor."),
              "tuttu": f"{p} direnci {t} günü kırıldı, sonraki {g} günde altında kapanış gelmedi."}[k["hal"]]
        if k["hal"] in ("belirsiz", "yeniden", "tuttu"):
            ne += " Altında kapanırsa " + ("yalancı." if k["hal"] == "belirsiz" else "geçersiz.")
        out.append(f"**{KIRILIM_BAS[k['hal']]}:** {ne}")
        if k["hacim_hal"] and k["hal"] != "gun_ici":
            out.append(f"**Hacim:** kırıldığı gün ortalamanın {s(k['hacim'])} katıydı; {'kırılımı destekliyordu ama yetmedi' if k['hacim_hal'] == 'destek' and k['hal'] in ('yalanci', 'bozuldu') else HACIM_SOZ[k['hacim_hal']]}.")
    if u:
        out.append(f"**{'Sıradaki kırılım yeri' if k else 'Beklenen kırılım yeri'} {f(u['fiyat'])}:** gün içinde geçmesi yetmez; kapanış{f' ve en az {s(HACIM_KAT)} kat hacim' if pazar.hacimli() else ''} aranır.")
    return out


def kirilim_notu(a: dict) -> str:
    """Geçmişte kaç kırılım yalancı çıktı (RAPOR_6; hisselerde ölçüldü). Kutunun altında küçük yazı."""
    r = olasilik.kirilim_sinavi()
    if not r or a["pazar"] not in ("bist", "abd"):
        return ""
    k = {ad: sorted({round(10 * v) for v in r[ad]}) for ad in ("hepsi", "hacimli")}
    say = {ad: f"{v[0]}{'' if len(v) == 1 else '–' + str(v[-1])}" for ad, v in k.items()}
    return (f"Geçmişte 10 kırılımdan yaklaşık {say['hepsi']} tanesi {DENEME_GUN} günde geri döndü (1,5 kat hacimlide {say['hacimli']} tanesi)."
            + ("" if r["kazandi"] else " Hacimlisi de endeksten fazla kazandırmadı."))


@pazar.metin
@cumle.dogrula
def elinde(a: dict) -> list[str]:
    """"Elinde varsa" bölümü (27.12.2026, kullanıcı isteği; 26.12 sadeleşmesinde ekrandan düşmüştü). Yeni fiyat üretmez: aşağıdaki ilk kilit fiyat, görüş fiyatı ve ilk direnç."""
    pazar.ayarla(a)
    if not a["gecerli"]:
        return []
    n, k = a["anlam"], a["karar"]
    d = n["kilit"]["alt"]
    ek = ("**Ekleme:** şimdi yapma" + ("; yalnız kısa trade planı izlenir." if n["trade"] else ".") if k["karar"] == "UZAK DUR" else f"**Ekleme:** {f(n['trade'][0]['giris_ust'])} üstünden yapma." if n["trade"] and n["trade"][0]["hal"] == "geldi" else "**Ekleme:** ancak plandaki şart gelirse." if n["trade"] else "**Ekleme:** yakında uygun yer yok." if n["planlar"] else "**Ekleme:** kazancı riskine değen bir yer yok.")
    out = [f"**Zararı sınırla:** {f(d['fiyat'])} altında günlük kapanışta." if d else "**Zararı sınırla:** altta kayıtlı destek yok; sınırını kendin belirle."]
    b = n["ilk_direnc"]                                                          # görüşün değiştiği fiyat "Düşerse" kutusunda yazar, burada yinelenmez
    if n["satis_yeri"] == "plan":                                                # plan başladıysa satış yeri planınkidir: hemen üstteki direnç "sat" diye okunmasın (BRSAN 29.12.2026: 722'ye bak, plan 758'de sat diyordu)
        p = n["trade"][0]
        return out + [f"**Kârdaysan:** planın satış yerleri {f(p['h1'])} ve {f(p['h2'])}.", ek]
    return out + [f"**Kârdaysan:** ilk direnç {bolge(b)} ({y(max(0.0, b['alt'] / a['fiyat'] - 1), 1, True)})." if b else "**Kârdaysan:** üstte kayıtlı direnç yok.", ek]


def elde_hesabi(a: dict, maliyet: float | None, adet_: float | None) -> list[str]:
    """Kullanıcının kendi maliyetiyle hesap: şu an, aşağıdaki kilit fiyatta ve ilk dirençte sonuç. Masraf hariç; yalnız aritmetik."""
    if not a["gecerli"] or not maliyet or maliyet <= 0:
        return []
    pz = pazar.ayarla(a)
    tl = lambda v: "" if not adet_ or adet_ <= 0 else f", {'+' if v > maliyet else '−' if v < maliyet else ''}{f(round(abs(v - maliyet) * adet_))} {pz['para']}"
    soz = lambda v: f"{y(v / maliyet - 1, 1, True)}{tl(v)}"
    n = a["anlam"]
    d, b, p = n["kilit"]["alt"], n["ilk_direnc"], next(iter(n["trade"]), None)
    u, fy = p["alti"] if p else n["destek_alti"], a["fiyat"]
    kes = [(d["fiyat"], "altında günlük kapanışta")] if d else []
    kes += [(p["stop"], "plan stopu")] if p and p["kod"] != "yukari" else []
    kes += [(u["fiyat"], "desteğin altı")] if u else []
    sat = [(b["alt"], "ilk direnç")] if b else []
    sat += [(p["h1"], "1. satış"), (p["h2"], "2. satış")] if p else []
    yaz_ = lambda l, ters: "; ".join(f"{f(v)} ({ne}) {soz(v)}" for v, ne in sorted({f(v): (v, ne) for v, ne in reversed(l)}.values(), reverse=ters))
    kes, sat = [q for q in kes if q[0] < fy], [q for q in sat if q[0] > fy]
    out = [f"**Şu an** ({f(fy)}): {soz(fy)}"]
    if kes:
        out.append(f"**Nerede kesersin:** {yaz_(kes, True)}.")
    if sat:
        out.append(f"**Nerede satarsın:** {yaz_(sat, False)}.")
    if p and p["kod"] != "yukari" and p["stop"] < maliyet < p["h1"]:
        from kurum.risk import _oran
        out.append(f"**Aldığın fiyata göre:** {f(p['stop'])} stopla 1 {pz['para']} riske {s(_oran(maliyet, p['stop'], p['h1'], p['h2']))} {pz['para']} kazanç yeri" + ("." if maliyet <= p["giris_ust"] + 1e-9 else f"; planın en çok alış fiyatının ({f(p['giris_ust'])}) üstünde almışsın."))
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
        out.append("**Alım:** şu an yok." + ("" if not gr else f" {gr}, o zaman yeniden bakarım." if not ks else f" {ks[0].upper() + ks[1:]}; {gr}." if ge["doner"] else f" {gr}; {ks}, o zaman yeniden bakarım."))
    if d:
        out.append(f"**Satım (elinde varsa):** {f(d['fiyat'])} {ASAGI[d['rol']]}" + sirada(d, a["fiyat"]))
    return out + [_bolgeler(a, "destek"), _bolgeler(a, "direnc")]


@pazar.metin
@cumle.dogrula
def icinde(a: dict) -> str:
    """Seviye tablosunun altındaki tek satır: fiyat bir bölgenin içindeyse ilk destek ile ilk direnç aynı bölgenin iki yarısıdır (30.12.2026: 603 hissenin 190'ı)."""
    pazar.ayarla(a)
    q = a.get("icinde") if a["gecerli"] else None
    return f"Fiyat {bolge(q)} bölgesinin içinde: ilk destek ile ilk direnç bitişik, aynı bölgenin iki yarısı." if q else ""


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


BASLIK = {"geldi": "Alım şartı geldi, ama bu kural geçmişte kazandırmadı", "bolgede": "Alış bölgesinde, dönüş bekleniyor", "sisti": "Alış yerinde ama çok hızlı yükseldi", "gec": "Fiyat alış yerinden uzaklaştı", "alti": "Fiyat planın stopunun altında", "uzakta": "Alım yeri uzakta"}
PLAN_NEDENI = ("alım yeri", "yeni yer bekleniyor", "alım şartı", "kazancı riskine", "kazanç yeri")      # başlık ve Plan bunu zaten söylüyor


def baslik(a: dict) -> str:
    """Kartın büyük yazısı. Bekleyen plan varsa nerede olduğumuzu söyler; yoksa kararın nedeni (BIMAS 30.12.2026: başlık "yeni yer bekleniyor", plan "alış bölgesinde" diyordu)."""
    h, p = a["anlam"]["baslik"], next(iter(a["anlam"]["trade"]), None)
    m = f"Kırılım bekleniyor: {f(p['tetik'])} üstü" if h == "kirilim" else BASLIK.get(h) or a["karar"]["neden"]
    return m[0].upper() + m[1:]


def eksik(a: dict) -> str:
    """Kararın AL olmaması için plandan başka ne eksik? Başlıkta yazan yinelenmez; başka pazarda hiç ölçülmeyen göreli güç "eksik" sayılmaz."""
    k = a["karar"]
    if k["karar"] != "BEKLE":
        return ""
    l = [q for q in dict.fromkeys([k["neden"], *k.get("eksik", [])]) if not any(z in q for z in PLAN_NEDENI) and (a["anlam"]["baslik"] != "neden" or q != k["neden"]) and ("göreli" not in q or a["pazar"] == "bist") and not ("uzaklaştı" in q and (a["anlam"]["baslik"] == "sisti" or "uzaklaştı" in yorum.oz(a)))]
    return f"**Eksik:** {'; '.join(l)}." if l else ""


TRADE_HAL = {"geldi": "alım şartı geldi", "bolgede": "alış bölgesinde, dönüş bekliyor", "sisti": "alış yerinde ama çok hızlı yükseldi", "gec": "fiyat kaçtı, inmesi beklenir", "kirilim": "kırılım bekleniyor", "alti": "stopun altında"}


@pazar.metin
@cumle.dogrula
def trade_kartlari(a: dict) -> list[list[str]]:
    """Plan bölümü (29.12.2026, kullanıcı: "planlama trade için uygun hale gelsin"): her plan için alış, stop ve satış yüzdeleriyle; onay; şimdi alınırsa ne olur; dikkat. Sırası a["anlam"]["trade"] ile aynı."""
    pazar.ayarla(a)
    if not a["gecerli"]:
        return []
    out, para = [], "TL" if a["pazar"] in ("bist", "gram", "kur") else pazar.etkin()["para"]
    for p in a["anlam"]["trade"]:
        g, yz = p["giris"], lambda v: y(v / p["giris"] - 1, 1, True)
        al = f"en çok {f(p['giris_ust'])}" if p["hal"] == "geldi" or f(g) == f(p["giris_ust"]) else f"{f(p['tetik'])} üstü, en çok {f(p['giris_ust'])}" if p["kod"] == "yukari" else f"{f(g)}–{f(p['giris_ust'])}"
        l = [f"**Alış** {al} · **Stop** {f(p['stop'])} ({yz(p['stop'])}) · **Satış** {f(p['h1'])} ({yz(p['h1'])}) ve {f(p['h2'])} ({yz(p['h2'])})"]
        if p["hal"] == "geldi":
            l.append(f"**Onay geldi:** giriş ertesi açılış, {f(p['giris_ust'])} üstünde açılırsa girilmez.")
        elif p["kod"] == "yukari":
            l.append(f"**Onay:** {f(p['tetik'])} üstünde günlük kapanış ve ortalamanın en az {s(HACIM_KAT)} katı hacim." if pazar.hacimli() else f"**Onay:** {f(p['tetik'])} üstünde günlük kapanış.")
        else:
            l.append(f"**Onay:** {f(p['tetik'])} civarına {'yeniden ' if p.get('yer_hali') == 'yeni' else ''}inip o gün yükselerek üstünde kapanış" + ("; bu yer son gün oluştu, o günkü yükseliş sayılmaz." if p.get("yer_hali") == "yeni" else ("; son gün geldi ama karttaki eksik yüzünden sayılmadı." if eksik(a) else f"; son gün geldi ama eksik var: {a['karar']['neden']}.") if p.get("yer_hali") == "eksik" else "."))
        if p["simdi"] is not None:
            l.append(f"**Şimdi ({f(a['fiyat'])}) alınırsa:** 1 {para} riske {s(max(p['simdi'], 0))} {para} kazanç yeri" + ("; fiyat alış bölgesinde ama onay yok." if p["hal"] == "bolgede" else "; fiyat çok hızlı yükseldi, kovalamak riskli." if p["hal"] == "sisti" else "."))      # "fiyat kaçtı, inmesi beklenir" planın adının yanında yazıyor
        b, u = ilk_engel(a, p), p["alti"]
        dk = ([f"yolda önce {bolge(b)} direnci var"] if b else []) + ([f"stop {bolge(u['bolge'])} desteğinin içinde, desteğin altı {f(u['fiyat'])} ({yz(u['fiyat'])})"] if u and u["ic"] else [])
        if dk:
            m = "; ".join(dk)
            l.append(f"**Dikkat:** {m}.")
        out.append(l)
    return out


@pazar.metin
@cumle.dogrula
def plansiz(a: dict) -> str:
    """Bugünün planı yokken Plan bölümü. Yalnız uzakta bir plan varsa nerede olduğunu söyler."""
    pazar.ayarla(a)
    pl = a["anlam"]["planlar"] if a["gecerli"] else []
    if pl and not a["anlam"]["trade"]:
        p = min(pl, key=lambda q: abs(q["uzaklik"]))
        return f"Bugün için plan yok. En yakın yer uzakta: {p['ad'].lower()} {f(p['tetik'])} ({y(p['uzaklik'], 1, True)})."
    return next((m for m in satirlar(a) if m.startswith("**Alım:**")), "")


@pazar.metin
@cumle.dogrula
def senaryolar(a: dict) -> list[tuple[str, str]]:
    """Üç kısa senaryo: iki kilit fiyat (kilit.satirlar, aynı söz) ve arası. Yeni fiyat üretmez."""
    pazar.ayarla(a)
    if not a["gecerli"]:
        return []
    k, ge, al = a["anlam"]["kilit"], a["gecersizlik"], a["anlam"]["alis_altta"]
    ust, alt = kilit_satirlari(a)
    out = [("Yükselirse", ust), ("Düşerse", (alt if al is None else f"{alt.removesuffix('.')} (planın alış yeri)." if k["alt"]["hedef"] is not None and f(k["alt"]["hedef"]) == f(al) else f"{alt.removesuffix('.')}; planın alış yeri {f(al)} bunun altında.") + (f" Görüş {f(ge['fiyat'])} altında günlük kapanışla {ge['fiil']}." if ge and ge["yon"] < 0 and (not k["alt"] or ge["fiyat"] != k["alt"]["fiyat"]) else ""))]
    if k["ust"] and k["alt"]:
        out.append(("Arada kalırsa", (f"plan sürer, stop {f(a['anlam']['trade'][0]['stop'])}." if a["anlam"]["trade"] and a["anlam"]["trade"][0]["hal"] == "geldi" else "plandaki şart beklenir." if a["anlam"]["trade"] else "yeni alım aranmaz.")))
    return out
