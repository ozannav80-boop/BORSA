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
    g5 = a.guc.get("guncel", {}) or {}
    return (f"{_t(a.tarih)} kapanışında {_kod(a)} {_f(a.fiyat)} TL; son 1 ayda XU100'e göre {_y(g5.get('rs1'))}, "
            f"son gün hacim 20 günlük ortalamanın {_f(x['hacim_orani'], 1)} katı ve günlük oynaklık (ATR: ortalama gün içi "
            f"hareket) {_f(a.atr)} TL.")


def _anlami(a):
    yg, yh = a.yapi["gunluk"], a.yapi["haftalik"]
    kr = a.kurulum
    return (f"Günlük yapı {YON_AD.get(yg['yon'])}, haftalık yapı {YON_AD.get(yh['yon'])}; bugünkü durum "
            f"\"{KURULUM_AD[kr['tur']]}\" sayılır ve piyasa ışığı {a.piyasa.get('isik_ad')} "
            f"(BIST 50'de 200 günlük ortalama üstündeki hisse {_y(a.piyasa.get('genislik200'), 0, False)}).")


def _guc(a):
    g = a.guc
    if g.get("puan") is None:
        return "Hisse gücü hesaplanamadı (en az 1 yıllık veri gerekir)."
    p = g["parcalar"]
    return (f"Hisse gücü {g['puan']:.0f}/100 ({g['etiket']}, {g['adet']} hisse içinde {g['sira']}.): son 3 ayda "
            f"XU100'e göre {_y(p.get('rs3'))}, 12 ayda {_y(p.get('rs12'))}.")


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
    r, k = a.risk, a.karar
    if r["hedef"] is None:
        return (f"Yukarı senaryo: {_f(a.yapi['gunluk'].get('tetik_yukari'))} üstünde günlük kapanış gelirse üstte "
                f"%20 içinde güçlü direnç yok; hedef tanımsız olduğu için R/Ö hesaplanamaz.")
    return (f"Yukarı senaryo: {_f(r['giris'])} girişte ilk güçlü engel {_f(r['hedef'])} "
            f"(R/Ö {_f(r['ro'], 1)}: kazanılabilecek/kaybedilebilecek oranı)"
            + (f", ama önce {_f(r['atlanan'][0]['alt'])} ara direnci var" if r["atlanan"] else "") + ".")


def _asagi(a):
    k = a.karar
    sd = a.seviyeler["destekler"]
    alt = f", sonraki destek {_f(sd[1]['ust'])}" if len(sd) > 1 else ""
    return (f"Aşağı senaryo: {_f(k['iptal_kisa'])} altında günlük kapanış kısa vadeli planı bozar{alt}; "
            + (f"{_f(k['iptal_uzun'])} altında haftalık kapanış uzun vadeli yapıyı bozar." if k.get("iptal_uzun")
               else "haftalık yapı zaten yükselişte değil."))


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
