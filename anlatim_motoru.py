"""Analiz nesnesinden kısa, sade anlatım (SARTNAME.md madde 5, GOREV_10 madde 4). Yalnız Analiz'i okur, hesap yapmaz.

En çok 8 cümle, en çok 110 kelime, cümlede en çok 2 sayı. Okuyan borsa bilmiyor: "şu fiyatın üstünde kapanırsa şuraya
gidebilir" dili; terim kullanılmaz. Sıra: ne oldu, hissenin gücü, yukarı senaryo, aşağı senaryo, iptal, hisseye özel zayıf nokta,
karar ve nedeni. Yukarı senaryo yön anlatır, alım yeri demek değildir; alım yeri yalnız kapılardan gelir.
Yatırım tavsiyesi değildir.
"""
from analiz_motoru import _f, _t

AY = ("ocak", "şubat", "mart", "nisan", "mayıs", "haziran", "temmuz", "ağustos", "eylül", "ekim", "kasım", "aralık")
AY_DE = ("ocakta", "şubatta", "martta", "nisanda", "mayısta", "haziranda", "temmuzda", "ağustosta", "eylülde", "ekimde",
         "kasımda", "aralıkta")
GUC_SOZ = {"rs1": "son bir aydaki", "rs3": "son üç aydaki", "rs6": "son altı aydaki", "rs12": "son bir yıldaki"}


def _kod(a):
    return a.sembol.replace(".IS", "")


def _yuzde(x):
    return "%" + f"{abs(x) * 100:.2f}".replace(".", ",")


def aylar(tarihler):
    """[10.11, 04.12] → 'kasım ve aralıkta' (en çok son üç ay)."""
    m = []
    for t in tarihler:
        if t.month not in m:
            m.append(t.month)
    m = m[-3:]
    ad = [AY[i - 1] for i in m[:-1]] + [AY_DE[m[-1] - 1]]
    return ad[0] if len(ad) == 1 else ", ".join(ad[:-1]) + " ve " + ad[-1]


def yonlu_aylar(b, tur):
    """Seviyenin yalnız o yöndeki dönüşleri: tur 'dip' = oradan yukarı, 'tepe' = oradan aşağı döndü. Yoksa None."""
    t = sorted(u["tarih"] for u in b["uyeler"] if u["tur"] == tur)
    return aylar(t) if t else None


def donus_alttan(b):
    """Fiyatın altındaki seviye: düşüşü durdurduysa 'yukarı döndü'; yalnız tepe olduysa bunu saklamaz."""
    dip = yonlu_aylar(b, "dip")
    return f"{dip} oradan yukarı döndü" if dip else f"{yonlu_aylar(b, 'tepe')} oradan aşağı dönmüştü{', sonra aşıldı' if b['rol'] == 'destek' else ''}"


def inis_dibi_kirar(a):
    """Alım yeri son dibin altındaysa o dip tutarı, değilse None: oraya inen fiyat yapıyı da bozar, karar yeniden hesaplanır."""
    g, t = a.seviyeler["kapilar"]["geri_cekilme"], a.yapi["gunluk"]["tetik_asagi"]
    return t if g["uygun"] and not g["onay"] and t is not None and g["ust"] < t < a.fiyat else None


def kisa_alim(a):
    """Alım yeri için tek kısa cümle (bütün ekranlarda aynı)."""
    g, kp = a.karar["giris"], a.seviyeler["kapilar"]
    if g == "UZAK DUR":
        return "alım yeri aranmıyor"
    if g == "VERİ YETERSİZ":
        return "alım yeri hesaplanmadı"
    if not kp["uygunlar"]:
        return "şu an ne aşağıda ne yukarıda uygun alım yeri var"
    p = []
    for z in kp["uygunlar"]:
        p.append(f"{_f(z['ust'])} fiyatına inip yeşil kapanış" if z["ad"] == "geri_cekilme" else f"{_f(z['bolge']['ust'])} üstünde hacimli kapanış")
    ek = ", inerse karar yeniden hesaplanır" if inis_dibi_kirar(a) is not None else ""
    return "alım için " + " ya da ".join(p) + " beklenir" + ek if g == "BEKLE" else f"alım şartı bugün oluştu ({p[0]})"


def tek_cumle(a):
    k = a.karar
    ek = f" ({k['etiket']})" if k.get("etiket") else ""
    izle = ", borsa zayıf, yalnız izlenir" if k["giris"] == "BEKLE" and a.seviyeler["kapilar"]["uygunlar"] and a.piyasa.get("isik") == "kirmizi" else ""
    return (f"{_kod(a)} {_f(a.fiyat)}: hisse {k['hisse']}, karar {k['giris']}{ek}; {kisa_alim(a)}{izle}; iptal {_f(k['iptal_kisa'])} altında "
            "günlük kapanış.")


def _ne_oldu(a):
    c, o, d = a.fiyat, a.gun["onceki"], a.gun["degisim"]
    bas = (f"{_kod(a)} son işlem gününde " + ("yerinde saydı" if abs(d) < 0.0005 else f"{_yuzde(d)} {'yükseldi' if d > 0 else 'düştü'}"))
    gecis = []
    for b in a.seviyeler["hepsi"]:
        if b["guclu"] and o <= b["ust"] < c:
            gecis.append((0, abs(b["ana"] - c), f"{'yeniden ' if b['rol'] == 'destek' else ''}{_f(b['ana'])} seviyesinin üstüne çıktı"))
        elif b["guclu"] and o >= b["alt"] > c:
            gecis.append((0, abs(b["ana"] - c), f"{_f(b['ana'])} seviyesinin altına indi"))
    for gun, ad in ((50, "orta"), (200, "uzun")):
        p = a.seviyeler["ortalama"].get(gun)
        if p is None:
            continue
        if o <= p < c:
            gecis.append((1, abs(p - c), f"{ad} vadeli ortalamasının ({_f(p)}) üstüne çıktı"))
        elif o >= p > c:
            gecis.append((1, abs(p - c), f"{ad} vadeli ortalamasının ({_f(p)}) altına indi"))
    if gecis:
        return f"{bas} ve {min(gecis)[2]}."
    ic = a.seviyeler["icinde"]
    if ic is not None and ic["guclu"]:
        return f"{bas}; fiyat {_f(ic['ana'])} seviyesinde duruyor ({aylar(ic['tarihler'])} döndü)."
    yer = a.hacim.get("kapanis_yeri") or 0.5
    return f"{bas} ve günü {'en yüksek fiyatına yakın' if yer >= 0.8 else 'en düşük fiyatına yakın' if yer <= 0.2 else 'gün aralığının üst yarısında' if yer >= 0.6 else 'gün aralığının alt yarısında' if yer <= 0.4 else 'gün aralığının ortasında'} kapattı."


def _guc(a, borsa=True):
    """Hissenin ve sektörün gücü. borsa=False: ekranda borsanın durumu 6 şart listesinde yazdığı için burada yazılmaz."""
    et, p = a.guc.get("etiket"), a.guc.get("parcalar") or {}
    yz = {k: v for k, v in (a.guc.get("yuzdelik") or {}).items() if v is not None and k in GUC_SOZ}
    pz = {"yesil": "borsanın geneli de güçlü", "sari": "borsanın geneli kararsız", "kirmizi": "borsanın geneli zayıf"}.get(
        a.piyasa.get("isik"), "borsanın geneli için veri yok")
    if et not in ("GÜÇLÜ", "ORTA", "ZAYIF") or not yz:
        return f"Hissenin gücü ölçülemedi, veri yok; {pz}." if borsa else "Hissenin gücü ölçülemedi, veri yok."
    iyi, kotu = max(yz, key=yz.get), min(yz, key=yz.get)
    from analiz_motoru import ay_sonu_adi
    ad = (f"Hisse {ay_sonu_adi(a.guc.get('liste_tarihi'))} sıralamasında "
          + {"GÜÇLÜ": "endeksten güçlü", "ORTA": "endekse göre orta güçte", "ZAYIF": "endeksten zayıf"}[et])
    neden = (f"en iyi sırası {GUC_SOZ[iyi]} getiride" if et != "ZAYIF" else f"en kötü sırası {GUC_SOZ[kotu]} getiride")
    sk = a.sektor
    sm, geride, esit = "", False, False
    if sk.get("yeterli") and (sk.get("3a") or {}).get("sektor_xu100") is not None:
        sf = sk["3a"]["sektor_xu100"]
        esit = abs(sf) < 0.01                                          # yüzde 1'den küçük fark 'önde' sayılmaz
        sm = f"{sk['ad']} sektörü üç ayda {'endeksle başa baş' if esit else 'önde' if sf > 0 else 'geride'}, "
        geride = sf <= 0
    if a.karar["giris"] == "UZAK DUR" and any("Hisse endeksten zayıf" in n for n in a.karar["nedenler"]):
        # Kararın nedeni zaten "hisse de borsa da zayıf": aynı bilgi ikinci kez yazılmaz, yalnız ayrıntısı verilir
        return f"Hissenin {ay_sonu_adi(a.guc.get('liste_tarihi'))} listesindeki {neden}" + (f"; {sm.rstrip(', ')}." if sm else ".")
    # "ama" yalnız zıt iki şeyi bağlar: hemen önceki söz (sektör, yoksa hisse) iyiyken borsa zayıf ya da tersi
    ayni = (geride if sm else et == "ZAYIF") == (a.piyasa.get("isik") == "kirmizi")
    if not borsa:
        return f"{ad}, {neden}" + (f"; {sm.rstrip(', ')}." if sm else ".")
    return f"{ad}, {neden}; {sm}{pz if ayni or esit else 'ama ' + pz}."


def yukari(a):
    """Yukarı senaryo: ilk güçlü direncin ÜST ucu aşılırsa sıradaki güçlü direnç. Alım yeri demek değildir."""
    sv = a.seviyeler
    ust = [b for b in ([sv["icinde"]] if sv["icinde"] else []) + sv["tum_ust"] if b["guclu"]]
    if not ust:
        t = a.yapi["gunluk"].get("tetik_yukari")
        return ((f"Yukarıda son bir yılda dönüş görülen güçlü bir direnç yok; {_f(t)} üstünde kapanırsa yükseliş sürebilir, hedef "
                 "verilemiyor.") if t and t > a.fiyat else
                "Yukarıda son bir yılda dönüş görülen güçlü bir direnç yok; yükseliş sürebilir ama hedef verilemiyor.")
    ilk, sira = ust[0], (ust[1] if len(ust) > 1 else None)
    nere = "bulunduğu bandın üst ucu" if ilk is sv["icinde"] else (
        f"{yonlu_aylar(ilk, 'tepe')} aşağı döndüğü direnç" if yonlu_aylar(ilk, "tepe") else f"{yonlu_aylar(ilk, 'dip')} yukarı döndüğü, sonra kırılan seviye")
    if sira is None:
        return f"{_f(ilk['ust'])} üstünde kapanırsa ({nere}) yükseliş güçlenir; daha yukarıda güçlü direnç yok, hedef verilemiyor."
    dar, kz = sira["alt"] - ilk["ust"] < a.atr, sv["kapilar"]["kirilim"]
    kapi_dar = kz["kod"] == "dar" and kz["kod_bolge"] is ilk
    return (f"{_f(ilk['ust'])} üstünde kapanırsa ({nere}) {_f(sira['ana'])} seviyesine gidebilir"
            + ("; iki direnç birbirine yakın, yer dar." if dar else "; kazanç yeri dar." if kapi_dar else "."))


def asagi(a):
    """Aşağı senaryo: en yakın güçlü destek ve neden önemli olduğu."""
    sv = a.seviyeler
    if sv["destekler"]:
        b = sv["destekler"][0]
        ad = f"destek {_f(b['ana'])}" if b["rol"] == "destek" else f"seviye {_f(b['ana'])}"      # denenmediği merdivende yazar
        e = a.yapi["gunluk"]["son_olay"]                                  # seviye yakında aşağı kırıldıysa saklanmaz
        kirik = e and e["yon"] < 0 and b["alt"] <= e["seviye"] <= b["ust"] and e["kapanis"] < b["alt"]
        return f"Düşerse ilk güçlü {ad}; fiyat {donus_alttan(b)}" + (f", {e['tarih']:%d.%m.%Y} günü altında da kapandı." if kirik else ".")
    if sv["uzak_destek"]:
        return f"Düşerse ilk güçlü seviye %{_f((1 - sv['uzak_destek']['ana'] / a.fiyat) * 100, 0)} aşağıda, düşüş hızlı olabilir."
    ne = "sürerse" if a.yapi["gunluk"]["yon"] == "dusus" else "başlarsa"
    if sv["zayif_destek"]:
        return f"Düşerse önünde yalnız zayıf bir ara destek var ({_f(sv['zayif_destek']['ana'])}); düşüş hızlı olabilir."
    return f"Düşüş {ne} hızlı olabilir."                                  # destek olmadığı ekranda merdivende yazar


def _engel(a):
    """Uygun alım yeri yokken iki yönün kısa nedeni (kapıların neden kodundan okunur, yeni hesap yapmaz)."""
    kp, c = a.seviyeler["kapilar"], a.fiyat
    n, alt = kp["geri_cekilme"]["kod"], kp["geri_cekilme"]["kod_bolge"]
    if n == "denenmedi":
        s = "aşağıdaki seviye henüz denenmedi"
    elif n == "uzak":
        s = f"aşağıdaki {'destek' if alt['rol'] == 'destek' else 'seviye'} {_yuzde(1 - alt['ana'] / c)} uzakta"
    elif n == "hedefsiz":
        s = "desteğin üstünde hedef olacak direnç yok"
    elif n == "dar":
        s = "desteğin üstünde kazanç yeri dar"
    else:
        s = "aşağıda güçlü destek yok"
    n, ust = kp["kirilim"]["kod"], kp["kirilim"]["kod_bolge"]
    if n == "hacimsiz":
        y = "bugünkü aşma hacimsiz kaldı"
    elif n == "dar":
        y = f"{_f(ust['ust'])} üstünde yer dar"
    elif n == "hedefsiz":
        y = "yukarıda ikinci bir direnç yok"
    else:
        y = "yukarıda yakında güçlü direnç yok"
    return f"{s}, {y}"


def asagi_ve_iptal(a):
    """Düz metinde aşağı senaryo ile iptal tek cümle: destek ve onu bozan fiyat birlikte okunur."""
    sv, ip = a.seviyeler, f"{_f(a.karar['iptal_kisa'])} altında kapanırsa kısa vadeli görünüm bozulur"
    if sv["destekler"]:
        b = sv["destekler"][0]
        ad, ek = ("destek", "") if b["rol"] == "destek" else ("seviye", ", son çıkıştan sonra denenmedi")
        return f"Düşerse ilk güçlü {ad} {_f(b['ana'])} ({donus_alttan(b).replace('oradan ', '')}{ek}); {ip}."
    n = a.karar.get("iptal_kisa_neden") or ""
    if sv["zayif_destek"]:
        return f"Yakında güçlü destek yok, yalnız zayıf bir ara destek var; {ip}."
    if "son dibin" in n:
        return f"Yakında belirgin destek yok, tek dayanak son dip; {ip}."
    if not sv["uzak_destek"]:
        return f"Yakında belirgin destek yok; {ip}."
    return f"Yakında belirgin destek yok; {asagi(a)[:-1].replace('Düşerse', 'düşerse')}; {ip}."


def iptal(a):
    return f"{_f(a.karar['iptal_kisa'])} altında kapanırsa kısa vadeli görünüm bozulur."


def _zayif_nokta(a):
    """Karşı argüman: bu hisseye özel zayıflık."""
    u = {z["tur"]: z for z in a.uyarilar}
    yz = {k: v for k, v in (a.guc.get("yuzdelik") or {}).items() if v is not None and k in GUC_SOZ}
    h = a.hacim
    yazilan = " ".join(a.karar["nedenler"]) if a.karar["giris"] == "UZAK DUR" else ""     # kararın nedeni burada tekrar edilmez
    if "tutunamayıp" in yazilan:
        u = {k: v for k, v in u.items() if k not in ("basarisiz_yukari", "seviye_tutunamadi")}
    if "basarisiz_yukari" in u:
        return f"Zayıf nokta: {_f(u['basarisiz_yukari']['seviye'])} üstüne çıkış tutmadı, fiyat geri döndü."
    if "seviye_tutunamadi" in u:
        return f"Zayıf nokta: {_f(u['seviye_tutunamadi']['seviye'])} üstüne çıkış tutmadı, fiyat geri döndü."
    # Seviyenin altına bugün inildiyse bunu ilk cümle zaten söyler; aynı olay ikinci kez yazılmaz
    if "asagi_geritest" in u and _f(u["asagi_geritest"]["seviye"]) not in _ne_oldu(a):
        return f"Zayıf nokta: fiyat, kısa süre önce altına düştüğü {_f(u['asagi_geritest']['seviye'])} seviyesine dayandı."
    if h["kovalama"]:
        return "Zayıf nokta: fiyat kısa sürede çok yükseldi, buradan almak geç kalmak olabilir."
    hacim_yazildi = a.karar["giris"] == "BEKLE" and not a.seviyeler["kapilar"]["uygunlar"] and a.seviyeler["kapilar"]["kirilim"]["kod"] == "hacimsiz"
    if a.gun["degisim"] > 0.01 and (h["hacim_orani"] or 1) < 1 and not hacim_yazildi:
        return f"Zayıf nokta: yükselişe katılım az, işlem hacmi olağanın {_f(h['hacim_orani'], 1)} katı."
    if "obv_negatif" in u:
        return "Zayıf nokta: kapanışlar yeni tepe yaptı ama hacim bunu desteklemedi."
    if a.yapi["haftalik"]["yon"] == "dusus" and "alçalıyor" not in yazilan:
        return "Zayıf nokta: haftalık grafikte tepeler ve dipler hâlâ alçalıyor."
    if a.gun["degisim"] < -0.01 and (h["hacim_orani"] or 0) >= 1.3:
        return f"Zayıf nokta: düşüş yüksek hacimle geldi, işlem hacmi olağanın {_f(h['hacim_orani'], 1)} katı."
    if yz:
        k = min(yz, key=yz.get)
        v = (a.guc.get("guncel") or {}).get(k)                       # ay sonu değil, bugünkü sayı
        if v is not None and v < 0:
            return f"Zayıf nokta: {GUC_SOZ[k]} getirisi bugün endeksin {_yuzde(v)} gerisinde."
    sv = a.seviyeler
    if sv["direncler"] and sv["direncler"][0]["alt"] - a.fiyat < a.atr:
        return f"Zayıf nokta: ilk güçlü direnç yalnız {_yuzde(sv['direncler'][0]['alt'] / a.fiyat - 1)} yukarıda başlıyor."
    if sv["destekler"]:
        ad = "destek" if sv["destekler"][0]["rol"] == "destek" else "seviye"
        return f"Zayıf nokta: ilk güçlü {ad} {_yuzde(1 - sv['destekler'][0]['ana'] / a.fiyat)} aşağıda, arada tutunacak yer az."
    if yz:
        return "Zayıf nokta: altında yakın bir destek yok, düşüş başlarsa sert olabilir."
    return "Zayıf nokta: yeterli veri olmadığı için tablo eksik."


def _karar(a):
    k = a.karar
    if k["giris"] == "UZAK DUR":
        return f"Karar UZAK DUR: {k['nedenler'][0][0].lower().replace('i̇', 'i')}{k['nedenler'][0][1:]}"
    if k["giris"] == "VERİ YETERSİZ":
        return k["nedenler"][0]
    ek = "; borsa zayıfken alım yapılmaz, yalnız izlenir" if (a.seviyeler["kapilar"]["uygunlar"] and a.piyasa.get("isik") == "kirmizi") else ""
    if k["giris"] == "BEKLE" and not a.seviyeler["kapilar"]["uygunlar"]:
        ek = f"; {_engel(a)}"
    return f"Karar {k['giris']}: {kisa_alim(a)}{ek}."


def parcalar(a):
    """{ad: cümle}; ekran cümleleri yerlerine dağıtır, metin çıktıları (Telegram, PDF) sırayla yazar."""
    return {"ne_oldu": _ne_oldu(a), "guc": _guc(a), "yukari": yukari(a), "asagi": asagi(a), "iptal": iptal(a),
            "zayif": _zayif_nokta(a), "karar": _karar(a)}


def anlatim(a):
    p = parcalar(a)
    return [p["ne_oldu"], p["guc"], p["yukari"], asagi_ve_iptal(a), p["zayif"], p["karar"]]
