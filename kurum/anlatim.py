"""Analist anlatımı: grafiğin başında oturan birinin konuşması gibi, neden-sonuç kuran 1 dakikalık metin; ve karara giden 13 adım.

Yalnız motorun nesnesini okur: burada yeni fiyat, yüzde ya da karar üretilmez. Cümle kalıbı hisseye ve güne göre değişir ama aynı veri hep aynı metni verir.
"""
from __future__ import annotations

import zlib

from kurum import cumle, pazar
from kurum import yorum
from kurum.anlam import ara_direncler
from kurum.bicim import bolge, direncler, f, s, y
from kurum.veri_motoru import adima_yuvarla
from kurum.yapi import AD as YAPI_AD

ORT = (("S20", "20 günlük"), ("K21", "Kaufman"), ("S50", "50 günlük"), ("S100", "100 günlük"), ("S200", "200 günlük"))


def _sec(a: dict, tuz: str, *m: str) -> str:
    """Aynı anlamın farklı söylenişleri; seçim hisseye ve güne bağlıdır, rastgele değildir."""
    return m[zlib.crc32(f"{tuz}{a['sembol']}{a['tarih']:%Y%m%d}".encode()) % len(m)]


def _ve(l: list[str]) -> str:
    return l[0] if len(l) == 1 else ", ".join(l[:-1]) + " ve " + l[-1]


def merdiven(a: dict) -> dict:
    """Ortalamalar fiyatın hangi yanında: analistin ilk baktığı şey. ust/alt: [(ad, fiyat)], yakından uzağa."""
    pazar.ayarla(a)
    o, fy = a["okuma"]["ort"], a["fiyat"]
    l = sorted((o[k], ad) for k, ad in ORT)                                     # yanı ham değer belirler: 0,9549 ekranda 0,95 yazılınca 0,9521'in altına düşmüş sayılıyordu (LIDFA)
    return dict(ust=[(ad, adima_yuvarla(v)) for v, ad in l if v > fy], alt=[(ad, adima_yuvarla(v)) for v, ad in reversed(l) if v <= fy])


def _ortalama(a: dict) -> str:
    m = merdiven(a)
    u, d = m["ust"], m["alt"]
    if not u:
        return f"Bütün ortalamaların üstünde; en yakını {d[0][0]} ortalama, {f(d[0][1])}. Yani {'trend' if a['okuma']['ana'] > 0 else 'kısa vadede üstünlük'} alıcıdan yana, geri çekilirse ilk bakacağım çizgi orası."
    if not d:
        return f"Baktığım ortalamaların hepsi tepesinde; en yakını {u[0][0]} ortalama, {f(u[0][1])}. " + _sec(a, "tepe", "Bu yüzden her yükseliş önce bir engele çarpacak.", "Yani yukarı giden yol basamak basamak engelli.", "Fiyat bu çizgilerden ilkini geri almadan toparlanma demem.")
    if len(d) > len(u):
        son = "alıcılar toparlanmayı büyük ölçüde başarmış, eksik olan bu son engel" if len(u) == 1 else "toparlanma sürüyor ama önü tamamen açık değil"
        return f"{_ve([q[0] for q in d])} ortalamanın üstünde, önünde {_ve([q[0] + ' (' + f(q[1]) + ')' for q in u[:2]])} var: {son}."
    return f"Yalnız {_ve([q[0] for q in d])} ortalamanın üstünde; {_ve([q[0] + ' (' + f(q[1]) + ')' for q in u[:2]])} hâlâ tepesinde, o yüzden {'bu yükselişe henüz tam güvenmem' if a['x']['Close'].iloc[-1] > a['x']['Close'].iloc[-6] else 'yukarısı henüz açık değil'}." if a["okuma"]["kisa"] >= 0 or a["momentum"]["oy"] > 0 \
        else f"Yalnız {_ve([q[0] for q in d])} ortalamanın üstünde; {_ve([q[0] + ' (' + f(q[1]) + ')' for q in u[:2]])} yukarıda bekliyor, baskı satıcıda."


def _guc(a: dict, gun_hacmi: bool = True) -> str:
    """Momentum ile hacmi ve endeksi neden-sonuç içinde bağlar."""
    mo, hc, g = a["momentum"]["oy"], a["hacim"]["oy"], a["goreli"]
    al, sat = mo > .25, mo < -.25
    hk, art = a["anlam"]["hacim_kat"], a["x"]["Close"].iloc[-1] > a["x"]["Close"].iloc[-2]
    yeni = bool(hk and art and al and hc is not None and -.25 <= hc <= .25 and a["momentum"]["rsi"] >= 50)      # hacim desteği yalnız son günde görünüyor
    hiz = {"hızlanıyor": "artıyor", "yavaşlıyor": "azalıyor", "hızlanıyordu ama son gün hız kesti": "artıyordu ama son gün zayıfladı", "yavaşlıyordu ama son gün yeniden hızlandı": "azalıyordu ama son gün yeniden arttı"}.get(a["momentum"]["degisim"], "dengede")
    if hc is None:
        r_ = a["momentum"]["rsi"]
        m = ("Satışın hızı kesiliyor ama alıcı üstünlüğü henüz almadı" if al and r_ < 50 else "Yükselişin hızı kesiliyor ama satıcı da üstün değil" if sat and r_ > 50
             else f"Hareketin gücü {'alıcıda' if al else 'satıcıda' if sat else 'ortada'}") + "; hacim verisi yetersiz olduğu için bunu doğrulayamıyorum"
    elif al and a["momentum"]["rsi"] < 50:                                         # hız iyileşiyor ama üstünlük hâlâ satıcıda: "güç alıcıda" denmez
        m = "Satışın hızı kesiliyor ama alıcı üstünlüğü henüz almadı" + (", hacim de hâlâ satıcıdan yana" if hc < -.25 else ", hacim alıcıya dönmeye başlamış" if hc > .25 else "")
    elif sat and a["momentum"]["rsi"] > 50:
        m = "Yükselişin hızı kesiliyor ama satıcı da üstün değil" + (f", {yorum.hacim_soz(a['hacim']).replace('hacim', 'hacim ise', 1)}" if hc < -.25 else ", hacim hâlâ alıcıdan yana" if hc > .25 else "")
    elif al:
        m = f"Güç alıcıda ve {hiz}" + (f", {yorum.hacim_soz(a['hacim']).replace('hacim', 'hacim de', 1)}" if hc > .25 else f", ama {yorum.hacim_soz(a['hacim'])}; yükselişin arkası henüz kalabalık değil" if hc < -.25 else f"; hacim desteği son gün geldi: olağanın {yorum.s(hk)} katı, sürmesi gerekir" if yeni else ", ama hacim henüz net destek vermiyor")
    elif sat:
        m = f"Güç satıcıda ve {hiz}" + (", hacim de satışı doğruluyor" if hc < -.25 else f"; buna karşın {yorum.hacim_soz(a['hacim'])}, düşüşte toplayan olabilir ama kimin aldığını bu veri göstermez" if hc > .25 else ", hacim ise iki tarafa da yakın")
    else:
        m = "Alıcı da satıcı da üstün değil" + (", hacim yavaş yavaş alıcıya dönüyor" if hc > .25 else ", hacim satıcıdan yana" if hc < -.25 else "")
    if g["var"]:
        k = g["fark"][60]
        if abs(k) >= .05:
            iyi = k > 0
            ters = abs(mo) > .25 and iyi != (mo > 0)
            m += f". {'Yine de üç' if ters else 'Üç'} aydır endeksten {y(abs(k), 0)} {'daha iyi' if iyi else 'geride'}"
    return m + "." + (f" Son günün hacmi olağanın {yorum.s(hk)} katı; ama tek gün yön söylemez." if hk and not yeni and gun_hacmi else "")


def _yer(a: dict) -> str:
    """Fiyatın hemen yanındaki bölge ve neden önemli olduğu."""
    n = a["anlam"]
    r1, d1 = n["ilk_direnc"], n["ilk_destek"]
    if n["yer"] == "bos":
        u = [f"üstte {bolge(r1)}" if r1 else "", f"altta {bolge(d1)}" if d1 else ""]
        return f"Hemen yanında bir bölge yok; {_ve([q for q in u if q])} en yakın yerler, yani hareket alanı var." if r1 or d1 else "Hemen yanında kayıtlı bir bölge yok."
    iki = f"Fiyat {bolge(d1)} desteği ile {bolge(r1)} direnci arasına sıkışmış. " if n["yer"] == "arada" else ""
    b = (d1 if a["momentum"]["oy"] <= 0 else r1) if iki else r1 if n["yer"] == "direnc" else d1
    ad = "dirence" if b["yon"] > 0 else "desteğe"
    ger = yorum.gecmis(b)
    son = ("burayı kapanışla geçmeden acele etmem" if b["yon"] > 0 else "tutunursa alıcı burayı savunuyor derim") if b["tepki"] else ("bu yüzden tek başına bir engel sayılmaz" if b["yon"] > 0 else "bu yüzden buraya tek başına güvenmem")
    return f"{iki}{'Direnç' if b['yon'] > 0 else 'Destek'} {ger}; {son}." if iki else f"Şu an {bolge(b)} {'seviyesindeki' if b['alt'] == b['ust'] else 'aralığındaki'} {ad} çok yakın: {ger}; {son}."


def _senaryo(a: dict) -> list[str]:
    b, k, sn = a["birincil"], a["ikincil"], a["senaryo"]
    out = []
    yk, asg = next((q for q in (b, k) if q and q["yon"] > 0), None), next((q for q in (b, k) if q and q["yon"] < 0), None)
    ge, son_ = a["gecersizlik"], ""
    if yk:
        ayni = not ge or ge["yon"] < 0 or abs(ge["fiyat"] - yk["tetik"]) < 1e-9      # kısa yorumdaki "görüşüm ... değişir" fiyatıyla aynı söz
        ad_ = "Asıl kapı" if b is yk else ("Fikrimi değiştirecek yer" if ge["doner"] else "Fikrimi yumuşatacak yer") if ge and ge["yon"] > 0 and ayni else "İlk toparlanma işareti"
        son_ = "" if ayni or b is yk else f" Ana görüşüm ise {f(ge['fiyat'])} üstünde kapanışla {ge['fiil']}."
        son_ += f" {yorum.kalkar_soz(ge, bas=True)}." if yorum.kalkar_soz(ge) and ge["doner"] and b is not yk else ""
        bas = a["fiyat"] if yk["tur"] == "calisan" else yk["tetik"]
        yol = ara_direncler(a, bas, yk["hedef"][0]) if yk["hedef"] else []
        if yk["ara"]:
            hd = f"bakacağım yer {f(yk['hedef'][0])}" if yk["hedef"] else "üstte kayıtlı bir engel yok, önü açılır"
            ilk_ = f"İlk engel {f(yk['tetik'])}: üstünde günlük kapanış {'görürsem ' + hd if yk['hedef'] else 'gelirse önü açılır, üstte kayıtlı bir engel yok'}" if yk["tur"] == "kirilim" else f"Yakındaki yer {f(yk['tetik'])}: oraya gelip alıcı bulursa {hd}"
            out.append(f"{ilk_}. Asıl plan yeri {f(yk['asil'])} ise bugünkü fiyattan {y(abs(yk['asil'] / a['fiyat'] - 1), 0)} uzakta, şimdilik onu beklemem.")
        elif yk["tur"] == "kirilim" and yk["dar"]:
            out.append(f"{f(yk['tetik'])} üstünde hacimli kapanış gelse bile hemen üstünde {f(yk['hedef'][0])} var; kırılımın yeri dar" + (f", asıl {f(yk['hedef'][1])} önünü açar" if len(yk["hedef"]) > 1 else "") + ".")
        elif yk["tur"] == "kirilim" and yk["uzak"]:
            once = [bolge(z) for z in a["seviyeler"]["direnc"] if z["ust"] < yk["tetik"]]
            out.append(f"{ad_} {f(yk['tetik'])}, bugünkü fiyattan {y(yk['tetik'] / a['fiyat'] - 1, 0)} uzakta" + (f"; ondan önce {once[0]} geçilmeli" if once else "") + f". Oranın üstünde kapanırsa bakacağım yer {f(yk['hedef'][0])}.")
        elif yk["tur"] == "kirilim":
            out.append(f"{ad_} {f(yk['tetik'])}: üstünde hacimli bir günlük kapanış görürsem bakacağım yer {f(yk['hedef'][0])}" + (f", arada {direncler(yol)} var" if yol else "") + ".")
        elif yk["tur"] == "cekilme" and not a["anlam"]["planlar"] and a["anlam"]["durus"].startswith("uzak"):            # kartta plan yokken yorum alım yeri vermez
            out.append(f"{f(yk['tetik'])} civarı alıcı bulabilecek bir yer, ama hisse zayıf grupta olduğu için orada da yeni alım düşünmem.")
        elif yk["tur"] == "cekilme" and not any(p["kod"] == "cekilme" for p in a["anlam"]["planlar"]):      # kazancı riskine değmeyen yer alım yeri gibi anlatılmaz (SPY 16.09.2025: oran 1,48)
            out.append(f"{f(yk['tetik'])} civarı alıcı bulabilecek bir yer, ama oradan alımın kazancı riskine değmiyor; yalnız izlerim.")
        elif yk["tur"] == "cekilme" and yk["dar"]:
            out.append(f"{f(yk['tetik'])} civarı alıcı bulabilecek bir yer ama hemen üstünde {f(yk['hedef'][0])} direnci var; " + (f"orası aşılmadan kazanç yeri dar, asıl yol {f(yk['hedef'][1])} yönünde açılır" if len(yk["hedef"]) > 1 else "kazanç yeri dar") + f". Stop {f(yk['iptal'])}: fiyat oraya değerse bu fikir biter.")
        elif yk["tur"] == "cekilme":
            out.append((f"Fiyat beklediğim yerde ({f(yk['tetik'])}); gün içinde buraya değip yükselerek üstünde kapanırsa" if (a["senaryo"]["cekilme"] or {}).get("orada") else f"Peşinden koşmam; {f(yk['tetik'])} civarına gelip orada alıcı bulursa") + f" ilk bakacağım yer {f(yk['hedef'][0])}, stop {f(yk['iptal'])}: fiyat oraya değerse bu fikir biter." + (" İlk satışta kazanç yeri dar, asıl iş ikinci hedefe kalıyor." if a["anlam"]["alim"] and a["anlam"]["alim"]["ilk_dar"] else ""))
        else:
            out.append(f"Kuralın alım yeri çalıştı: ilk bakılacak yer {f(yk['hedef'][0])}" + (f" (önce {direncler(yol)} geçilmeli)" if yol else "") + f", stop {f(yk['iptal'])}: fiyat oraya değerse bu fikir biter.")
    if son_ and out:
        out[-1] += son_
    yp = a["anlam"]["izle"]
    if yp:
        out.append((f"Yakındaki {f(yp['tetik'])} desteğinde alıcı göründü:" if yp["son_calisti"] else f"Fiyat zaten {f(yp['tetik'])} civarında; burada alıcı çıkar mı diye izlerim:" if yp["orada"] else f"Geri çekilirse {f(yp['tetik'])} civarında alıcı çıkar mı diye izlerim:") + f" satış yerleri {f(yp['h1'])} ve {f(yp['h2'])}, stop {f(yp['stop'])} (sınavı geçmedi, yalnız gözlem).")
    tb = a.get("yeni_taban")
    if tb:
        out.append(f"Son günlerde dipler {bolge(tb)} arasında tutunuyor; yeni bir taban olabilir ama henüz onaylanmadı.")
    if asg:
        ayni_ = yk and yk["iptal"] is not None and yk["iptal_yon"] < 0 and abs(yk["iptal"] - asg["tetik"]) < 1e-9 and yk["tur"] != "kirilim" and not a["anlam"]["durus"].startswith("uzak")      # aynı fiyat az önce "bu fikir biter" diye söylendi
        ilk = "Orası da kırılırsa " if out and ayni_ else f"{f(asg['tetik'])} altında kapanırsa " if out else f"İzlediğim yer {f(asg['tetik'])}: altında kapanırsa "
        g_ = f(asg["tetik"])                                                     # hangi fiyat olduğu açık yazılır: "en yakını 38,30; gözden geçirme yeri orasıdır" %33 aşağıyı gösteriyordu (ULKER 25.12.2026)
        son_soz = _sec(a, "asagi", f"; elinde olan için gözden geçirme fiyatı {g_}.", f"; elimde olsa {g_} kırılınca yeniden düşünürdüm.", f"; {g_} kırılırsa iyimser fikri bırakırım.")
        if asg["uzak"]:
            d0 = a["anlam"]["ilk_destek"]
            if a["anlam"]["yakin_destek"]:                                       # yakında destek varken "destek yok" denmez (THYAO 21.12.2026: 325,50–330,25)
                out.append(f"En yakın destek {bolge(d0)}; asıl uyarı {f(asg['tetik'])} altında kapanışta gelir, orası {y(1 - asg['tetik'] / a['fiyat'], 0)} aşağıda.")
            else:
                yr = d0["ust"] if d0 else asg["tetik"]
                out.append(f"{'Onun altında onaylı' if tb else 'Altta'} yakın bir destek yok; ilk belirgin yer {bolge(d0) if d0 else f(yr)}, {y(1 - yr / a['fiyat'], 0)} aşağıda. Düşüş sürerse nerede duracağını önceden bilemem.")
        elif asg["bosluk"]:
            out.append(ilk + f"arada tutunacak yakın bir yer yok, en yakını {f(asg['hedef'][0])}" + son_soz)
        else:
            out.append(ilk + (f"bakacağım sonraki destek {f(asg['hedef'][0])}" if asg["hedef"] else "altta tutunacak belli bir yer göremiyorum") + son_soz)
    return out


def _yarin(a: dict) -> str:
    dr, ds = a["seviyeler"]["direnc"][:1], a["seviyeler"]["destek"][:1]
    if a["okuma"]["kisa"] >= 0 and dr:
        return f"Sonraki seansta ilk bakacağım şey: {f(dr[0]['ust'])} üstünde kapanabiliyor mu?"
    return f"Sonraki seansta ilk bakacağım şey: {f(ds[0]['alt'])} altına inmeden kapanabiliyor mu?" if ds else "Sonraki seansta ilk bakacağım şey: satış yavaşlıyor mu?"


@pazar.metin
@cumle.dogrula
def oz(a: dict) -> list[str]:
    """İlk sayfadaki anlatım: yalnız NEDEN (ortalamalar, güç ve hacim, yakındaki yerin geçmişi). Ne yapılacağı ve fiyatlar kartta ve Kısa plan'da; uzun hali anlat(a) "Ayrıntılı analiz"de durur (25.12.2026, kullanıcı isteği)."""
    pazar.ayarla(a)
    if not a["gecerli"]:
        return []
    n = a["anlam"]
    out = [cumle.BOL.split(_ortalama(a))[0], _guc(a, False), yorum.bollinger_soz(a)]
    b = None if n["yer"] == "bos" else (n["ilk_destek"] if a["momentum"]["oy"] <= 0 else n["ilk_direnc"]) if n["yer"] == "arada" else n["ilk_direnc"] if n["yer"] == "direnc" else n["ilk_destek"]
    if b and b["gelis"] and not b["yeni"] and not b["eski"]:                     # hiç sınanmamış yer kutuda zaten öyle yazıyor
        out.append(f"{bolge(b)} {'direnci' if b['yon'] > 0 else 'desteği'} {yorum.gecmis(b)}.")
    return [m for m in out if m]


@pazar.metin
@cumle.dogrula
def anlat(a: dict) -> list[str]:
    """Paragraflar. 1 dakikada okunur (yaklaşık 110-190 kelime)."""
    if not a["gecerli"]:
        return [yorum.kisa(a)]
    c = a["x"]["Close"]
    d, z = float(c.iloc[-1] / c.iloc[-2] - 1), zlib.crc32(f"{a['sembol']}{a['tarih']:%Y%m%d}".encode()) % 3
    gun = f"{y(abs(d), 1)} {'artıda' if d > 0 else 'ekside'}" if abs(d) >= .001 else "yerinde"
    tp = yorum.temettu_payi(a)
    gun += f" ({y(tp, 1)} kadarı temettü)" if tp >= .01 and d < 0 else ""
    gir = [f"{a['ad']} günü {f(a['fiyat'])} liradan, {gun} kapattı.", f"{a['ad']}: son kapanış {f(a['fiyat'])}, gün {gun}.", f"{a['ad']} tarafında kapanış {f(a['fiyat'])}, {gun}."][z]
    dur = yorum._durum(a)
    dur = dur[len(a["ad"]) + 1:] if dur.startswith(a["ad"] + " ") else dur
    p1 = f"{gir} Hisse {dur} {_ortalama(a)}"
    gn = a["genislik"]
    pys = "" if not gn or gn["durum"] == "karışık" else _sec(a, "piyasa", " Piyasanın geneli de güçlü; bu hareketi kolaylaştırır.", " Borsanın geneli de destekliyor, rüzgâr arkadan.") if gn["durum"] == "geniş katılım" else _sec(a, "piyasa", " Piyasanın geneli zayıf; böyle ortamda iyi görünen hisse bile zorlanır.", " Borsanın geneli de zayıf, yani rüzgâr karşıdan esiyor.", " Hisselerin çoğu da kendi ortalamasının altında, ortam zor.")
    p2 = " ".join(q for q in (_guc(a) + pys, yorum.bollinger_soz(a), _yer(a)) if q)
    an, k = a["anlik"], a["karar"]
    if k["karar"] == "UZAK DUR":
        son = "Yeni alım için bakmam: hisse BIST 50 içinde en zayıf üçte birde." if k["neden"].startswith("hisse") else _sec(a, "uzak", "Ben bu tabloda yeni alım düşünmem; önce hissenin kendini göstermesi gerekir.", "Ana yön aşağıyken dipten almaya çalışmam; dönüşü görmek benim için daha ucuz.", "Ucuz görünmesi alım nedeni değil; yön dönmeden kenarda dururum.")
    elif k["karar"] == "AL" and a["senaryo"]["cekilme"]:                          # şart geldi: tek risk planın stopudur ("Şu anki fiyat avantajlı mı?" cevabıyla aynı iki oran)
        p = a["senaryo"]["cekilme"]
        son = f"Şart geldi: planın ilk hedefine {y(p['h1'] / a['fiyat'] - 1, 1)} yer, stopuna {y(1 - p['stop'] / a['fiyat'], 1)} risk var."
        son += "" if k["kanitli"] else " Ama bu kural geçmişte kazandırmadı, o yüzden al demiyorum, izliyorum."
    elif an and an["oran"] < 1:
        son = f"Bugünkü fiyattan bakınca {yorum.yer_soz(a)}, aşağıda ise {y(an['kayip'], 1)} risk var; bu yüzden ortadan alım bana cazip gelmiyor."
    elif an and an["oran"] >= 1.5:
        son = f"Bugünkü fiyattan {yorum.yer_soz(a)}, aşağıda {y(an['kayip'], 1)} risk var; " + ("ama hemen üstte ara direnç var ve şart gelmeden işlem yok." if a["anlam"]["ara_yakin"] else "oran fena değil ama şart gelmeden işlem yok.")
    else:
        son = "Şart gelmeden işlem yok; beklemek de bir karardır."
    out = [p1, p2, " ".join(_senaryo(a)), f"{son} {_yarin(a)}"]
    if pys and sum(yorum._kelime(m) for m in out) > 200:                          # çok uyarılı günde piyasa cümlesi düşer; aynı bilgi ayrıntılı analizde durur
        out[1] = p2.replace(pys, "", 1)
    return out


@pazar.metin
def zincir(a: dict) -> list[dict]:
    """Şartname bölüm 4'teki sırayla 13 adım: ne bulundu, karara ne yaptı. etki: '+', '-', '=' (nötr) ya da '!' (kararı belirledi)."""
    pazar.ayarla(a)
    if not a["gecerli"]:
        return []
    o, k, kn, vr, z, oy = a["okuma"], a["karar"], a["kanit"]["oylar"], a["veri"], a["zaman"], a["oynaklik"]
    isr = lambda v: "=" if v is None or abs(v) < .25 else "+" if v > 0 else "-"
    e = a["yapi"]["gunluk"]["son"]
    dr, ds = (next((b for b in a["seviyeler"][q] if b["sinif"] >= 1), None) for q in ("direnc", "destek"))
    lk, an, b, ge = a["likidite"], a["anlik"], a["birincil"], a["gecersizlik"]
    yon = {1: "yukarı", 0: "kararsız", -1: "aşağı"}
    dz_ = [next((q["sinif"] for q in reversed(a["yapi"]["gunluk"]["dizi"]) if q["yon"] == y_), None) for y_ in (1, -1)]
    gy = yon[a["yapi"]["gunluk"]["yon"]] if a["yapi"]["gunluk"]["yon"] or dz_ not in (["LH", "LL"], ["HH", "HL"]) else "dönüş denemesinde"     # dizi hâlâ eski yönde, son kırılım ters
    cp = vr.get("capraz")
    out = [("Veri kalitesi", f"{vr['kalite']}; {vr['gun']} kapanmış gün" + (f", günlük ve saatlik fiyat {cp['uyusan']}/{cp['gun']} günde uyuşuyor" if cp else ""), "-" if vr["kalite"] == "zayıf" else "="),
           ("Piyasa rejimi", f"{a['rejim']['ad']}: {a['rejim']['neden']}", {1: "+", 0: "=", -1: "-"}[o["ana"]]),
           ("Üst zaman dilimi", "aylık ve haftalık " + yon[z["ust"]], {1: "+", 0: "=", -1: "-"}[z["ust"]]),
           ("Ana piyasa yapısı", f"haftalık {yon[a['yapi']['haftalik']['yon']]}, günlük {gy}" + (f"; son olay {YAPI_AD[e['tur']].split(':')[0]}, {yon[e['yon']]}" if e else ""), isr(kn.get("yapi"))),
           ("Destek ve dirençler", " · ".join(q for q in (f"destek {bolge(ds)}" if ds else "", f"direnç {bolge(dr)}" if dr else "") if q) or "belirgin bölge yok", "="),
           ("Trend", f"{a['trend']['guc']}, eğimi {yorum.EGIM[a['trend']['hiz']]}", isr(kn.get("trend"))),
           ("Momentum", f"RSI {s(a['momentum']['rsi'], 0)}, {a['momentum']['degisim']}", isr(kn.get("momentum"))),
           ("Hacim", "veri yetersiz" if kn.get("hacim") is None else "alıcıdan yana" if kn["hacim"] >= .25 else "satıcıdan yana" if kn["hacim"] <= -.25 else "iki tarafa yakın", isr(kn.get("hacim"))),
           ("Likidite", f"üstte {len(lk['ust'])}, altta {len(lk['alt'])} olası emir yeri; karara girmez", "="),
           ("Oynaklık", f"günlük olağan oynama {y(oy['atr_yuzde'], 1)}" + (", sıkışma var" if oy["sikisma"] else ", olağan dışı" if oy["anormal"] else ""), "="),
           ("Risk ve getiri", f"bugünkü fiyattan 1 lira riske {s(an['oran'])} lira" if an else "ölçülemedi", "=" if not an else "+" if an["oran"] >= 1.5 else "-"),
           ("İşlem senaryosu", f"{b['ad'].lower()}: {b['kosul']}" if b else "yok", "="),
           ("Geçersizlik koşulu", f"{f(ge['fiyat'])} {'altında' if ge['yon'] < 0 else 'üstünde'} günlük kapanış" if ge else "belirlenemedi", "=")]
    r = [dict(ad=x_, bulgu=y_, etki=z_) for x_, y_, z_ in out]
    r.append(dict(ad="Karar", bulgu=f"{k['etiket']}: {k['neden']}", etki="!"))
    return r
