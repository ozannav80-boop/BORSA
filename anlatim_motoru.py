"""Analiz nesnesinden en çok 8 cümlelik sade anlatım (SARTNAME.md madde 5). Yalnız Analiz'i okur, hesap yapmaz.

Sıra: ne oldu, anlamı, hisse gücü, BOS/CHoCH, en önemli seviye ve nedeni, yukarı senaryo, aşağı senaryo, karşı argüman ve
ne beklenir. Her cümlede bu hisseye özel bir sayı ya da olay vardır. Terimler ilk geçtiğinde parantez içinde açıklanır.
Yatırım tavsiyesi değildir.
"""
import pandas as pd

from analiz_motoru import KURULUM_AD, YON_AD, _f, _t, _y


def _kod(a):
    return a.sembol.replace(".IS", "")


def tek_cumle(a):
    k = a.karar
    ek = f" ({k['etiket']})" if k.get("etiket") else ""
    bek = f"; beklenen fiyat {k['beklenen_metin']}" if k["giris"] == "BEKLE" and k.get("beklenen_metin") else ""
    return (f"{_kod(a)} {_f(a.fiyat)}: hisse {k['hisse']}, giriş {k['giris']}{ek}{bek}; "
            f"kısa vade iptal {_f(k['iptal_kisa'])} altında günlük kapanış.")


def _ne_oldu(a):
    x = a.hacim
    g = a.guc.get("guncel", {}) or {}
    rs1 = g.get("rs1")
    yon = "endeksten iyi" if (rs1 or 0) > 0.02 else "endeksten kötü" if (rs1 or 0) < -0.02 else "endeksle aynı yönde"
    yer = x.get("kapanis_yeri") or 0.5
    gun = "günün tepesine yakın" if yer >= 0.66 else "günün dibine yakın" if yer <= 0.33 else "günün ortasında"
    hac = ("yüksek hacimle" if (x["hacim_orani"] or 1) >= 1.3 else "zayıf hacimle" if (x["hacim_orani"] or 1) <= 0.7
           else "olağan hacimle")
    ort = "20 günlük ortalamanın üstünde" if a.fiyat > x["sma20"] else "20 günlük ortalamanın altında"
    return (f"{_t(a.tarih)} kapanışında {_kod(a)} {_f(a.fiyat)} TL ile {gun} ve {hac} kapandı ({_f(x['hacim_orani'], 1)} kat); "
            f"fiyat {ort}, bugüne kadarki son 1 ayda {yon} ({_y(rs1)}), günlük oynaklık (ATR: ortalama gün içi hareket) {_f(a.atr)} TL.")


def _anlami(a):
    yg, yh = a.yapi["gunluk"], a.yapi["haftalik"]
    kr = a.kurulum
    return (f"Günlük yapı {YON_AD.get(yg['yon'])}, haftalık yapı {YON_AD.get(yh['yon'])}; bugünkü durum "
            f"\"{KURULUM_AD[kr['tur']]}\" sayılır ve piyasa ışığı {a.piyasa.get('isik_ad')} "
            f"(BIST 50'de 200 günlük ortalama üstündeki hisse {_y(a.piyasa.get('genislik200'), 0, False)}).")


def _guc(a):
    from analiz_motoru import GUC_PARCA
    g = a.guc
    if g.get("puan") is None:
        return "Hisse gücü hesaplanamadı (en az 1 yıllık veri gerekir)."
    yz = {k: v for k, v in (g.get("yuzdelik") or {}).items() if v is not None}
    en_iyi = max(yz, key=yz.get) if yz else None
    en_kotu = min(yz, key=yz.get) if yz else None
    p = g["parcalar"]
    sk = a.sektor
    skm = (f"{sk['ad']} sektörü 3 ayda XU100'e göre {_y(sk['3a']['sektor_xu100'])}" if sk.get("yeterli")
           else f"{sk['ad']} sektöründe karşılaştırma için yeterli hisse yok")
    return (f"Hisse gücü {g['puan']:.0f}/100 ({_t(g['liste_tarihi'])} ay sonu listesi: {g['adet']} hisse içinde "
            f"{g['sira']}., {g['etiket']}); o tarihte en güçlü yanı "
            f"{GUC_PARCA.get(en_iyi, '—')} ({_y(p.get(en_iyi), 1, en_iyi != 'konum52')}), en zayıf yanı "
            f"{GUC_PARCA.get(en_kotu, '—')} ({_y(p.get(en_kotu), 1, en_kotu != 'konum52')}); {skm}.")


def _bos(a):
    son = a.yapi["gunluk"]["son_olay"]
    if son is None:
        return "Günlük grafikte henüz yapı kırılımı (BOS/CHoCH) olayı yok."
    tur = {"BOS": "BOS (yapı yönünde kırılım: trend sürüyor)",
           "CHoCH": "CHoCH (yapıya ters ilk kırılım: dönüşün ilk işareti)",
           "KIRILIM": "kırılım (yön belirsizken seviye aşıldı)"}[son["tur"]]
    gd = son.get("geri_dondu")
    return (f"Son günlük olay {_t(son['tarih'])} tarihli {'yukarı' if son['yon'] > 0 else 'aşağı'} {tur}; "
            f"{_f(son['seviye'])} seviyesi {'3 gün içinde geri alındı' if gd else 'korunuyor' if son['gecerli'] else 'artık geçerli değil'}.")


def _seviye(a):
    sv = a.seviyeler
    d = sv["destekler"][0] if sv["destekler"] else None
    r = sv["ilk_guclu_direnc"] or (sv["direncler"][0] if sv["direncler"] else None)
    adaylar = [b for b in (d, r) if b is not None]
    if not adaylar:
        return "Fiyatın %20 yakınında belirgin destek ya da direnç yok."
    b = min(adaylar, key=lambda z: abs(z["orta"] - a.fiyat))
    ne = "destek" if b is d else "direnç"
    return (f"En önemli seviye {_f(b['alt'])}–{_f(b['ust'])} {ne} bölgesi ({b['rol']}): {b['neden']}.")


def _yukari(a):
    r = a.risk
    if r["hedef"] is None:
        return (f"Yukarı senaryo: {_f(a.yapi['gunluk'].get('tetik_yukari'))} üstünde günlük kapanış {_kod(a)} için "
                f"yolu açar; üstte %20 içinde güçlü direnç olmadığından hedef ve R/Ö tanımsız.")
    e = r["ilk_guclu"]
    yeter = "yeterli" if (r["ro"] or 0) >= 1.5 else "yetersiz"
    if yeter == "yeterli" and a.karar["giris"] != "ŞARTLAR TAMAM":
        yeter += f" ama karar {a.karar['giris']}: R/Ö tek başına yetmez"
    return (f"Yukarı senaryo: {_f(r['giris'])} girişte ilk güçlü engel {_f(r['hedef'])} ({e['rol']}, "
            f"{len(e['uyeler'])} dönüş noktası, en son {_t(e['son_tarih'])}); R/Ö (kazanç/zarar oranı) {_f(r['ro'], 1)} ile "
            f"{yeter}" + (f", üstelik önce {_f(r['atlanan'][0]['alt'])} ara direnci geçilmeli" if r["atlanan"] else "") + ".")


def _asagi(a):
    k = a.karar
    sd = a.seviyeler["destekler"]
    yh = a.yapi["haftalik"]
    ip = k["iptal_kisa"]
    ust = [b for b in sd if b["alt"] > ip]
    alt = [b for b in sd if b["ust"] < ip]
    once = (f"fiyat önce {_f(ust[0]['alt'])}–{_f(ust[0]['ust'])} {ust[0]['rol']} bölgesine iner; " if ust else "")
    sonra = (f", o zaman sıradaki destek {_f(alt[0]['alt'])}–{_f(alt[0]['ust'])}" if alt else "")
    uz = (f"haftalık {YON_AD.get(yh['yon'])} yapısında uzun vade {_f(k['iptal_uzun'])} altında haftalık kapanışla bozulur"
          if k.get("iptal_uzun") else f"haftalık grafikte altta teyitli dip yok")
    return f"Aşağı senaryo: {once}{_f(ip)} altında günlük kapanış kısa vadeli planı bozar{sonra}; {uz}."


def _karsi(a):
    k = a.karar
    uy = a.uyarilar
    if uy:
        karsi = uy[0]["metin"].split(":")[0]
        ek = f"Karşı argüman: {karsi.lower()}"
    elif a.hacim["kovalama"]:
        ek = f"Karşı argüman: fiyat 20 günlük ortalamanın {_f(a.hacim['sma20_uzaklik_atr'], 1)} ATR üstünde (kovalama)"
    elif a.benzer.get("yeterli"):
        ek = (f"Karşı argüman: benzer {a.benzer['sayi']} geçmiş durumda 20 günde XU100'e göre en kötü %10 "
              f"{_y(a.benzer['kotu10_20'])}")
    else:
        ek = f"Karşı argüman: bu motorun eşikleri henüz ölçülmedi ve {k['plan_testi'].split(';')[0].lower()}"
    if k["giris"] == "BEKLE":
        ne = f"beklenen: {k['beklenen_metin']}"
    elif k["giris"] == "ŞARTLAR TAMAM":
        ne = f"beklenen: {_f(a.risk['en_fazla'])} üstüne çıkmadan giriş, {_f(k['iptal_kisa'])} iptal"
    else:
        ne = "beklenen: kurulum oluşana kadar uzak durmak"
    return f"{ek}; {ne}."


def anlatim(a):
    cumleler = [_ne_oldu(a), _anlami(a), _guc(a), _bos(a), _seviye(a), _yukari(a), _asagi(a), _karsi(a)]
    return [c for c in cumleler if c][:8]
