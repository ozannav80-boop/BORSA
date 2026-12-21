"""Kapanışa sabitlenen gözlemler. Analiz nesnesini ve geçmiş test tanımlarını değiştirmez."""
from math import isfinite
import pandas as pd

from analiz_motoru import net_ro, RO_MIN
from tepki_motoru import _f, TETIK_HACIM


def planlar(a):
    """Referans hedefi ile arada kalan ilk engeli ayır. Yapay hedefi direnç sayma."""
    if not a.veri.get("yeterli") or not a.kisa_vade:
        return {}
    # Yalnız fiyat dönüşü, kırılan tepe veya güçlü küme. Tek başına Fibonacci bir direnç sayılmaz.
    ust = a.seviyeler["tum_ust"] + [
        b for b in a.kisa_vade.get("bolgeler", {}).get("ust", [])
        if b["guclu"] or {"donus", "eski_tepe"}.intersection(b["turler"])
    ]
    sonuc = {}
    for p in a.kisa_vade.get("planlar", []):
        g = p["giris"]
        # Bölge içinde kalan eşik için direnç bölgesinin çıkışı da bir engel.
        aday = [(b["alt"] if b["alt"] > g else b["ust"], b) for b in ust if b["ust"] > g]
        engel, kaynak = min(aday, key=lambda x: x[0], default=(None, {}))
        ilk = min(engel, p["hedef1"]) if engel else p["hedef1"]
        sonuc[p["kod"]] = dict(p, ilk=ilk, engel=engel, kaynak=kaynak.get("neden"),
                                oran=net_ro(g, p["zarar_kes"], ilk, a.sembol.endswith(".IS")))
    return sonuc


def engel(p, kapanis, acilis, hacim=None, dip=None, gun_acilis=None):
    """Bir sonraki tam günün koşulları ve onu izleyen açılış. Sinyal üretmez."""
    g, z, h = p["giris"], p["zarar_kes"], p["ilk"]
    if not all(isfinite(x) and x > 0 for x in (kapanis, acilis)):
        return "Geçerli bir kapanış ve açılış fiyatı gerekiyor."
    if p["kod"] == "tetik":
        if kapanis <= g:
            return f"Kırılım yok. Günün {_f(g)} TL üzerinde bitmesi gerekir."
        if hacim is None or not isfinite(hacim) or hacim < TETIK_HACIM:
            return f"Fiyat eşiği geçti ama hacim teyidi yok. En az {_f(TETIK_HACIM, 1)} kat gerekiyor."
    else:
        b = p["bolge"]
        if dip is None or gun_acilis is None or not (0 < dip <= min(kapanis, gun_acilis)):
            return "Günün en düşük fiyatı açılıştan veya kapanıştan yüksek olamaz."
        if kapanis < b["alt"]:
            return "Bölgenin altında kapanış tepki beklentisini bozar."
        if dip > b["ust"]:
            return "Fiyat bölgeye inmedi. Tepki gözlenmedi."
        if kapanis <= max(g, gun_acilis):
            return "Tepki teyitsiz. Kapanış hem bölgenin hem de açılışın üzerinde olmalı."
    if acilis <= z:
        return "Ertesi açılış risk sınırında veya altında. Bu senaryo geçersiz."
    if acilis < g:
        return "Açılış teyit seviyesinin altına döndü. Önceki hesap geçerli sayılmaz."
    if max(acilis, kapanis) >= h:
        return "İlk seviyeye zaten ulaşıldı. Eski hedefle oran hesaplanamaz."
    oran = net_ro(acilis, z, h)
    if oran is None or oran <= 0:
        return "İlk seviyeye kalan mesafe masrafları karşılamıyor."
    return None


def dene(p, kapanis, acilis, hacim=None, dip=None, gun_acilis=None):
    sorun = engel(p, kapanis, acilis, hacim, dip, gun_acilis)
    if sorun:
        return sorun
    h = p["ilk"]
    oran = net_ro(acilis, p["zarar_kes"], h)
    return (f"Kapanış koşulu sağlandı. {_f(acilis)} TL açılış varsayımıyla ilk seviyeye ({_f(h)} TL) kadar "
            f"masraf sonrası her 1 TL riske {_f(oran)} TL olası kazanç düşüyor. "
            + ("Panelin 1,5 sınırının altında." if oran < RO_MIN else "Oran tek başına işlem gerekçesi sunmaz."))


def ozet(a):
    if not a.veri.get("yeterli"):
        return [a.veri.get("neden") or "Kapanış verisi yetersiz."]
    k = a.kisa()
    sonuc = [f"Günlük yön {k['yon_g']}, haftalık yön {k['yon_h']}. " + a.hacim["metin"].split("Günlük oynaklık")[0].strip()]
    for ad, baslik in (("direncler", "Yukarıda"), ("destekler", "Aşağıda")):
        bolgeler = a.seviyeler[ad]
        if bolgeler:
            b = bolgeler[0]
            aralik = _f(b["alt"]) + ("–" + _f(b["ust"]) if b["ust"] != b["alt"] else "")
            sonuc.append(f"{baslik} {aralik} TL öne çıkıyor. Fiyat burada {b['neden']}.")
    # Örnek plan bulunmadığında da mevcut haritanın iki yönü okunabilsin.
    if not (a.kisa_vade or {}).get("planlar"):
        for ad, kenar, yon in (("direncler", "ust", "üzerinde"), ("destekler", "alt", "altında")):
            b = a.seviyeler[ad]
            if b:
                diger = "alt" if kenar == "ust" else "ust"
                devam = (f"sıradaki bölge {_f(b[1][diger])} TL seviyesinde başlıyor."
                         if len(b)>1 else "yakında başka doğrulanmış bölge yok.")
                sonuc.append(f"{_f(b[0][kenar])} TL {yon} kapanış olursa {devam}")
    if k["iptal_kisa"]:
        sonuc.append(f"{_f(k['iptal_kisa'])} TL altındaki günlük kapanış kısa vadeli beklentiyi bozar.")
    return sonuc


def mali_ozet(v, goruldu, an):
    """Yalnız o anda erişilmiş yıllık tablolar. Tarihsel fiyata veya karara bağlanmaz."""
    if not v or goruldu is None or goruldu > an:
        return []
    fin = v.get("fin")
    if fin is None or fin.empty:
        return []
    def donemler(df):
        if df is None or df.empty:
            return {}
        return {pd.Timestamp(c).date(): c for c in df.columns
                if pd.notna(c) and pd.Timestamp(c).date() <= goruldu.date()}
    def oku(df, tarih, *adlar):
        col = donemler(df).get(tarih)
        if col is None:
            return None
        for ad in adlar:
            if ad in df.index:
                try:
                    x = float(df.at[ad, col])
                    if isfinite(x):
                        return x
                except (TypeError, ValueError):
                    continue
        return None
    def satis(t):
        return oku(fin, t, "Total Revenue", "Operating Revenue")
    def kar(t):
        return oku(fin, t, "Net Income", "Net Income Common Stockholders")
    tarihler = sorted(donemler(fin), reverse=True)
    t = next((d for d in tarihler if kar(d) is not None or satis(d) is not None), None)
    if t is None:
        return []
    once = next((d for d in tarihler if 350 <= (t-d).days <= 380), None)
    s, k = satis(t), kar(t)
    para = (v.get("info") or {}).get("financialCurrency") or "para birimi belirtilmemiş"
    satir = [f"{t:%d.%m.%Y} dönem sonu · {para} · Yahoo Finance · {goruldu:%d.%m.%Y %H:%M} tarihinde erişildi."]
    if s is not None and s > 0 and once and (satis(once) or 0) > 0:
        fark = (s / satis(once) - 1) * 100
        satir.append(f"Yıllık satış değişimi %{_f(fark, 1)}. Enflasyon etkisi ayrıca ayrıştırılmadı.")
    if k is None:
        return satir + ["Net kâr bilgisi eksik."]
    satir.append(f"Şirket {_f(abs(k)/1e6, 1)} milyon {('kâr' if k > 0 else 'zarar')} açıkladı." if k else "Net sonuç sıfır.")
    if (v.get("info") or {}).get("sector") == "Financial Services":
        return satir + ["Finans şirketlerinde sanayi şirketlerinin nakit ve marj karşılaştırması uygulanmadı."]
    if s is not None and s > 0:
        m = 100*k/s
        metin = f"Her 100 birim satışın net sonucu {_f(m,1)} birim."
        if once and (satis(once) or 0) > 0 and kar(once) is not None:
            metin += f" Önceki yıl {_f(100*kar(once)/satis(once),1)} birimdi."
        satir.append(metin)
    nakit = oku(v.get("cf"), t, "Operating Cash Flow", "Cash Flow From Continuing Operating Activities")
    if nakit is None:
        satir.append("Aynı dönemin faaliyet nakdi bulunamadı.")
    else:
        satir.append(f"Faaliyetlerden gelen net nakit {_f(nakit/1e6,1)} milyon."
                     + (" Kâra rağmen faaliyetler nakit tüketmiş." if k > 0 > nakit else
                        " Faaliyet nakdi net kârın altında." if 0 <= nakit < k else ""))
        if k > 0 and nakit >= 0:
            satir.append(f"Her 100 birim net kâra karşılık {_f(100*nakit/k,1)} birim faaliyet nakdi oluşmuş.")
    def net_borc(d):
        bs = v.get("bs")
        borc = oku(bs, d, "Total Debt")
        kasa = oku(bs, d, "Cash And Cash Equivalents")
        return borc-kasa if borc is not None and kasa is not None else None
    net = net_borc(t)
    if net is not None:
        onceki = net_borc(once) if once else None
        metin = ("Nakit borçtan" if net < 0 else "Borç nakitten") + f" {_f(abs(net)/1e6,1)} milyon fazla."
        if onceki is not None and net != onceki:
            metin += f" Net borç bir yılda {_f(abs(net-onceki)/1e6,1)} milyon " + ("arttı." if net>onceki else "azaldı.")
        satir.append(metin if net else "Nakit ve borç dengede.")
    return satir
