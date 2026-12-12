"""Sade dille anlatım: net karar etiketi, teknik analiz maddeleri ve analist notu.

Hedef okuyucu: borsaya yeni başlayan biri. Her madde üç şey söyler:
  ne ölçülüyor, şu an değeri ne, bu ne demek (basitçe).
Bu modül hesap yapmaz; gostergeler.gostergeler() ve plan.islem_plani() çıktısını yorumlar.
"""
import json
import math
from pathlib import Path

OLUMLU, OLUMSUZ, NOTR = "olumlu", "olumsuz", "nötr"


def f(x):
    return "—" if x is None or (isinstance(x, float) and not math.isfinite(x)) else f"{x:,.2f}"


def yuzde(x, isaret=True):
    if x is None or not math.isfinite(x):
        return "—"
    if not isaret:
        return f"%{x * 100:.1f}"
    return f"{'+' if x >= 0 else '-'}%{abs(x) * 100:.1f}"


def _son(d, k):
    try:
        v = float(d[k].iloc[-1])
        return v if math.isfinite(v) else None
    except Exception:
        return None


# ---------------------------------------------------------------- trend
def trend_durumu(d):
    """('yükselen' | 'düşen' | 'yatay', açıklama)."""
    c, s50, s200 = _son(d, "Close"), _son(d, "SMA50"), _son(d, "SMA200")
    if s200 is None or s50 is None:
        return "belirsiz", "Trendi söylemek için en az 200 günlük veri gerekir."
    if c > s200 and s50 > s200:
        return "yükselen", "Fiyat ve 50 günlük ortalama, 200 günlük ortalamanın üstünde: ana yön yukarı."
    if c < s200 and s50 < s200:
        return "düşen", "Fiyat ve 50 günlük ortalama, 200 günlük ortalamanın altında: ana yön aşağı."
    return "yatay", "Kısa ve uzun ortalamalar birbirine karışmış: net bir yön yok."


# ---------------------------------------------------------------- teknik maddeler
def teknik_maddeler(d, endeks_getiri_3ay=None, para=""):
    """Her gösterge için {baslik, deger, ne, yorum, durum}. d: gostergeler() çıktısı."""
    m = []
    c = _son(d, "Close")
    if c is None:
        return m

    # 1. Ana trend
    s200 = _son(d, "SMA200")
    if s200:
        fark = c / s200 - 1
        ust = c > s200
        m.append(dict(
            baslik="Ana trend (200 günlük ortalama)", deger=f"Fiyat {f(c)} · ortalama {f(s200)} ({yuzde(fark)})",
            ne="Son 200 işlem gününün (yaklaşık 10 ay) ortalama fiyatı. Uzun vadeli yönü gösterir.",
            yorum=("Fiyat ortalamanın üstünde: son aylarda alanlar çoğunlukla kârda, büyük resim olumlu."
                   if ust else "Fiyat ortalamanın altında: son aylarda alanlar çoğunlukla zararda, büyük resim zayıf."),
            durum=OLUMLU if ust else OLUMSUZ))

    # 2. Orta vade trend
    s20, s50 = _son(d, "SMA20"), _son(d, "SMA50")
    if s20 and s50:
        if c > s20 > s50:
            y, du = "Fiyat > 20 günlük > 50 günlük ortalama: son haftalarda yükseliş düzenli.", OLUMLU
        elif c < s20 < s50:
            y, du = "Fiyat < 20 günlük < 50 günlük ortalama: son haftalarda düşüş düzenli.", OLUMSUZ
        else:
            y, du = "Ortalamalar karışık sırada: son haftalarda fiyat bir aşağı bir yukarı gidiyor.", NOTR
        m.append(dict(baslik="Kısa/orta trend (20 ve 50 günlük ortalama)", deger=f"20g {f(s20)} · 50g {f(s50)}",
                      ne="Son 1 ay ve son 2,5 ayın ortalama fiyatı. Yakın dönemdeki yönü gösterir.", yorum=y, durum=du))

    # 3. RSI
    r = _son(d, "RSI")
    if r is not None:
        if r >= 70:
            y, du = ("70'in üstü 'aşırı alınmış' sayılır: kısa sürede çok yükseldi, soluklanma (geri çekilme) gelebilir. "
                     "Güçlü trendlerde uzun süre bu bölgede kalabilir, tek başına satış nedeni değildir."), NOTR
        elif r <= 30:
            y, du = ("30'un altı 'aşırı satılmış' sayılır: kısa sürede çok düştü, tepki yükselişi gelebilir. "
                     "Düşen trendde uzun süre burada kalabilir, tek başına alım nedeni değildir."), NOTR
        elif r >= 50:
            y, du = "50 ile 70 arası: alıcılar biraz daha güçlü, aşırılık yok.", OLUMLU
        else:
            y, du = "30 ile 50 arası: satıcılar biraz daha güçlü, aşırılık yok.", OLUMSUZ
        m.append(dict(baslik="RSI (güç endeksi, 14 gün)", deger=f"{r:.0f} / 100",
                      ne="Son 14 günde yükselişlerin düşüşlere göre ne kadar güçlü olduğunu 0–100 arası ölçer.", yorum=y, durum=du))

    # 4. MACD
    mc, ms, mh = _son(d, "MACD"), _son(d, "MACDs"), _son(d, "MACDh")
    if mc is not None and ms is not None:
        try:
            onceki = float(d["MACDh"].iloc[-2])
        except Exception:
            onceki = mh
        if mc > ms:
            y = "MACD sinyal çizgisinin üstünde: ivme yukarı."
            y += " Fark büyüyor, ivme artıyor." if mh is not None and mh > onceki else " Fark küçülüyor, ivme yavaşlıyor."
            du = OLUMLU
        else:
            y = "MACD sinyal çizgisinin altında: ivme aşağı."
            y += " Fark küçülüyor, düşüş ivmesi azalıyor." if mh is not None and mh > onceki else " Fark büyüyor, düşüş hızlanıyor."
            du = OLUMSUZ
        m.append(dict(baslik="MACD (ivme)", deger=f"MACD {mc:.2f} · sinyal {ms:.2f}",
                      ne="Kısa ve uzun ortalamanın farkı. Fiyatın hızlanıp yavaşladığını gösterir.", yorum=y, durum=du))

    # 5. ADX
    adx, pdi, mdi = _son(d, "ADX"), _son(d, "PDI"), _son(d, "MDI")
    if adx is not None:
        yon = "yukarı" if (pdi or 0) > (mdi or 0) else "aşağı"
        if adx >= 25:
            y = f"25'in üstü: güçlü bir trend var ve yönü {yon}. Trend yönünde işlem daha mantıklı."
            du = OLUMLU if yon == "yukarı" else OLUMSUZ
        elif adx < 20:
            y, du = "20'nin altı: belirgin trend yok, fiyat bir aralıkta gidip geliyor. Destek/direnç daha önemli.", NOTR
        else:
            y, du = f"20–25 arası: trend yeni oluşuyor olabilir (yönü {yon}).", NOTR
        m.append(dict(baslik="ADX (trend gücü)", deger=f"{adx:.0f}",
                      ne="Bir trendin ne kadar güçlü olduğunu ölçer (yönünü değil).", yorum=y, durum=du))

    # 6. Hacim
    v, vo = _son(d, "Volume"), _son(d, "HACIM_ORT")
    if v and vo:
        oran = v / vo
        gun = _son(d, "Close") - float(d["Close"].iloc[-2]) if len(d) > 1 else 0
        if oran >= 1.5:
            y = f"Son gün hacim ortalamanın {oran:.1f} katı: büyük oyuncular hareketli. "
            y += "Yükselişle gelen yüksek hacim alıcıların güçlü olduğunu gösterir." if gun >= 0 else \
                "Düşüşle gelen yüksek hacim satış baskısının güçlü olduğunu gösterir."
            du = OLUMLU if gun >= 0 else OLUMSUZ
        elif oran <= 0.6:
            y, du = f"Son gün hacim ortalamanın %{oran * 100:.0f}'i: ilgi düşük, hareketler güvenilir değil.", NOTR
        else:
            y, du = "Hacim normal seviyede.", NOTR
        m.append(dict(baslik="Hacim (işlem miktarı)", deger=f"Son gün {v:,.0f} · 20 gün ort. {vo:,.0f}",
                      ne="Ne kadar alım-satım yapıldı. Fiyat hareketinin arkasında ne kadar para olduğunu gösterir.",
                      yorum=y, durum=du))

    # 7. Oynaklık (ATR)
    a = _son(d, "ATR")
    if a:
        ap = a / c
        y = (f"Fiyat bir günde ortalama {f(a)} {para} (%{ap * 100:.1f}) oynuyor. 10.000 {para}'lik pozisyon günde ortalama "
             f"{10000 * ap:,.0f} {para} inip çıkabilir. ")
        y += "Oynaklık yüksek: zarar kes seviyesi daha geniş tutulmalı, pozisyon küçük olmalı." if ap > 0.035 else \
            "Oynaklık makul." if ap > 0.015 else "Oynaklık düşük: sakin bir varlık."
        m.append(dict(baslik="Oynaklık (ATR)", deger=f"{f(a)} ({yuzde(ap, False)})",
                      ne="Bir günde ortalama ne kadar fiyat aralığı oluştuğu. Riskin ölçüsüdür.", yorum=y, durum=NOTR))

    # 8. 52 hafta konumu
    if len(d) >= 120:
        y52, d52 = float(d["High"].tail(252).max()), float(d["Low"].tail(252).min())
        kon = (c - d52) / (y52 - d52) if y52 > d52 else 0.5
        if kon >= 0.85:
            y, du = "Fiyat son 1 yılın zirvesine yakın: güçlü görünüm, ama zirve bölgesi satışların gelebileceği yerdir.", OLUMLU
        elif kon <= 0.15:
            y, du = "Fiyat son 1 yılın dibine yakın: zayıf görünüm; dip bölgesi tutunursa tepki gelebilir.", OLUMSUZ
        else:
            y, du = f"Fiyat son 1 yıllık aralığın %{kon * 100:.0f}'inde (0 = dip, 100 = zirve).", NOTR
        m.append(dict(baslik="Son 1 yıldaki yeri", deger=f"Dip {f(d52)} · zirve {f(y52)}",
                      ne="Fiyatın son 1 yılın en düşüğü ile en yükseği arasında nerede durduğu.", yorum=y, durum=du))

    # 9. Endekse göre güç
    if endeks_getiri_3ay is not None and len(d) > 63:
        g = c / float(d["Close"].iloc[-64]) - 1
        fark = g - endeks_getiri_3ay
        y = (f"Son 3 ayda bu sembol {yuzde(g)}, endeks {yuzde(endeks_getiri_3ay)}. "
             + ("Piyasadan güçlü: para buraya akıyor." if fark > 0.02 else
                "Piyasadan zayıf: piyasa yükselse bile geride kalıyor." if fark < -0.02 else "Piyasayla benzer gidiyor."))
        m.append(dict(baslik="Piyasaya göre güç (3 ay)", deger=f"Fark {yuzde(fark)}",
                      ne="Genel piyasa endeksine göre daha iyi mi kötü mü gittiği.", yorum=y,
                      durum=OLUMLU if fark > 0.02 else OLUMSUZ if fark < -0.02 else NOTR))
    return m


def puan_ozeti(maddeler):
    n = {OLUMLU: 0, OLUMSUZ: 0, NOTR: 0}
    for x in maddeler:
        n[x["durum"]] += 1
    return n


# ---------------------------------------------------------------- karne yorumu
BUZULME_N = 100


def karne_yorumu(k, sembol="", evren=None):
    """Planın geçmiş karnesini tek cümle + iyi mi bayrağıyla döndürür."""
    if not k or not k.get("n"):
        return "Bu kural bu sembolde geçmişte hiç tetiklenmedi; geçmiş karnesi yok.", None
    ad = sembol.replace(".IS", "")
    s = (f"Bu kural {ad} için son {k['yil']:.0f} yılda {k['n']} kez işleme girdi. Hedefe ulaşan: %{k['hedef_orani'] * 100:.0f}, "
         f"zarar kesilen: %{k['stop_orani'] * 100:.0f}. İşlem başına ortalama sonuç {yuzde(k['ortalama'])} "
         f"(komisyon ve kayma düşülmüş, ortalama {k['ort_sure']:.0f} gün).")
    if k.get("taban") is not None:
        s += f" Karşılaştırma: herhangi bir günde alıp aynı süre tutmak {yuzde(k['taban'])}."
    if k["n"] < 20:
        return s + " İşlem sayısı az, karne güvenilir değil.", None
    ort = k["ortalama"]
    ev = evren if evren is not None else ((ekler_oku().get("plan") or {}).get("dogrulama") or {}).get("ort")
    if ev is not None and k["n"] < BUZULME_N:
        # küçük örnek: hissenin karnesi evren ortalamasına doğru çekilir (tek hissede şans payı büyüktür)
        ort = (k["n"] * ort + BUZULME_N * ev) / (k["n"] + BUZULME_N)
        s += f" İşlem sayısı az olduğu için tüm hisselerin ortalamasıyla dengelenmiş tahmin: {yuzde(ort)}."
    iyi = ort > 0 and (k.get("taban") is None or ort > k["taban"])
    return s + (" Kural bu sembolde rastgele alımdan daha iyi çalışmış." if iyi else
                " Kural bu sembolde rastgele alımdan daha iyi çalışmamış."), iyi


# ---------------------------------------------------------------- net karar
def net_karar(p, karne_iyi, trend):
    """Tek, net etiket. Dönüş: {etiket, renk, cumle, elinde}.
    Kurallar (sırayla):
      plan yok                                   -> BEKLE
      düşen trend ve karne iyi değil             -> UZAK DUR
      risk/ödül < 1,5                            -> BEKLE (bölge altını ya da kırılımı bekle)
      fiyat alım bölgesinde                      -> AL
      bölgeye yakın / uzak                       -> LİMİT EMİRLE AL
    """
    if not p or p.get("durum_kod") == "yok" or p.get("alim_ust") is None:
        k = p.get("kirilim") if p else None
        return dict(etiket="BEKLE", renk="ai",
                    cumle="Yakında güçlü bir destek yok, mantıklı bir alım noktası hesaplanamadı."
                          + (f" {f(k)} üzerinde günlük kapanış gelirse kırılım alımı düşünülebilir." if k else ""),
                    elinde="Elinde varsa: son dipler kırılırsa çık; yeni destek oluşana kadar ekleme yapma.")
    ust, alt, stop, h1 = p["alim_ust"], p["alim_alt"], p["stop"], p["hedef1"]
    elinde = (f"Elinde varsa: fiyat {f(stop)} altına inerse SAT (zararı kes). {f(h1)} seviyesinde kârın yarısını SAT, "
              f"kalanı için zarar kesi alış fiyatına çek.")
    if trend == "düşen" and karne_iyi is not True:
        return dict(etiket="UZAK DUR", renk="neg",
                    cumle=(f"Ana trend aşağı ve bu kuralın bu semboldeki geçmişi güven vermiyor. Düşen bıçak tutulmaz: "
                           f"{f(p.get('kirilim'))} üzerinde kapanış görmeden alım yapma." if p.get("kirilim") else
                           "Ana trend aşağı ve bu kuralın bu semboldeki geçmişi güven vermiyor; alım yapma."),
                    elinde=elinde)
    if p["risk_odul"] < 1.5:
        return dict(etiket="BEKLE", renk="ai",
                    cumle=(f"Risk/ödül 1:{p['risk_odul']:.1f}: hedefe kadar kazanç, zarar kese kadar kayıptan yeterince büyük değil. "
                           f"Alım için {f(alt)} civarına inmesini" +
                           (f" ya da {f(p['kirilim'])} üzerinde kapanış yapmasını" if p.get("kirilim") else "") + " bekle."),
                    elinde=elinde)
    ek = (" Bu sembolde kuralın geçmişi zayıf: pozisyonu normalin yarısı kadar tut." if karne_iyi is False else "")
    if p["durum_kod"] == "bolgede":
        return dict(etiket="AL", renk="poz",
                    cumle=f"Fiyat alım bölgesinde ({f(alt)}–{f(ust)}). Alım yapılabilir; {f(stop)} altına inerse zararı kes, "
                          f"ilk hedef {f(h1)}." + ek,
                    elinde=elinde)
    return dict(etiket="LİMİT EMİRLE AL", renk="poz",
                cumle=f"Şu anki fiyattan değil, {f(ust)} seviyesinden alım emri ver (fiyat şu an bunun %{(p['fiyat'] / ust - 1) * 100:.1f} "
                      f"üstünde). Emir gerçekleşirse zarar kes {f(stop)}, ilk hedef {f(h1)}. 10 iş günü içinde gerçekleşmezse emri iptal "
                      f"et ve planı yenile." + ek,
                elinde=elinde)


EKLER_DOSYA = Path(__file__).with_name("olcum") / "sonuclar" / "ekler.json"
ALIM = ("AL", "LİMİT EMİRLE AL")


def ekler_oku(dosya=EKLER_DOSYA):
    """olcum/ek_modul_testi.py'nin yazdığı kanıt etiketleri. Dosya yoksa hiçbir ek modül kanıtlı sayılmaz."""
    try:
        return json.loads(Path(dosya).read_text(encoding="utf-8"))
    except Exception:
        return {}


def _kanitli(ekler, *yol):
    x = ekler or {}
    for k in yol:
        x = x.get(k) if isinstance(x, dict) else None
    return bool(isinstance(x, dict) and x.get("kanitli"))


def karari_ayarla(nk, etken=None, py_uyarilar=None, py_istatistik=None, ekler=None):
    """Fiyat planından çıkan kararı dış etkenler ve büyük oyuncu iziyle düzeltir. Yeni sözlük döner; 'neden' anahtarı
    düzeltmenin gerekçesidir (yoksa None).
      Alım kararı + etken baskısı (ör. rafineri hissesinde petrol sert düştü)       -> BEKLE
      Alım kararı + son 3 günde mal boşaltma izi ve geçmişte bu izden sonra düşmüş -> BEKLE
    Bu düzeltmeler yalnızca ilgili modül evren genelinde kanıtlıysa uygulanır (olcum/RAPOR_4_EKLER.md); değilse
    bilgi notu olarak eklenir. ekler=None: ekler.json okunur.
    Kararı asla AL'a yükseltmez: olumlu etkenler sadece not olarak eklenir."""
    ekler = ekler_oku() if ekler is None else ekler
    nk = dict(nk)
    nk["neden"] = None
    alim = nk["etiket"] in ALIM
    notlar = []
    if etken and etken.get("durum") == "olumsuz" and alim and not _kanitli(ekler, "etken"):
        notlar.append(f"Not: {etken['ozet']} (Dış etkenlerin hisseyi sonraki hafta yönlendirdiği testlerde kanıtlanamadı; "
                      "kararı değiştirmez.)")
    elif etken and etken.get("durum") == "olumsuz" and alim:
        nk.update(etiket="BEKLE", renk="ai", neden="etken",
                  cumle=f"Fiyat planı alım diyor ama dış etken ters: {etken['ozet']} Alım planı aşağıda hazır; "
                        f"etken sakinleşince (birkaç gün yatay seyir) uygula.")
        alim = False
    elif etken and etken.get("durum") == "olumlu":
        notlar.append(etken["ozet"])
    for u in py_uyarilar or []:
        if u.get("tur") != "dagitim":
            continue
        st_ = (py_istatistik or {}).get("dagitim") or {}
        s10 = st_.get(10) or {}
        kotu = (st_.get("n", 0) >= 8 and s10.get("ort") is not None and s10.get("taban_ort") is not None
                and s10["ort"] - s10["taban_ort"] <= -0.01)
        if alim and kotu and _kanitli(ekler, "piyasa_yapici", "dagitim"):
            nk.update(etiket="BEKLE", renk="ai", neden="dagitim",
                      cumle="Son günlerde yüksek hacimli satış (mal boşaltma) izi var ve bu hissede geçmişte bu izden sonra fiyat "
                            "çoğunlukla zayıf gitmiş. Satış baskısı bitene kadar alım planını beklet.")
            alim = False
        elif kotu:
            notlar.append("Son günlerde mal boşaltma izi var; bu hissede geçmişte bu izden sonra fiyat zayıf gitmiş.")
    if notlar:
        nk["cumle"] = nk["cumle"] + " " + " ".join(notlar)
    return nk


def motorla_uzlastir(nk, mk=None, karne_iyi=None, ekler=None):
    """Tek gerçek kaynak (PLAN.md değişmez kuralı): üst etiket motor.karar()'ın söylediğini aşamaz.
      motor bir vadede SAT, hiçbir vadede AL değil         -> SAT (plan bilgi olarak kalır)
      plan alım diyor ama motor AL demiyor ve plan kuralı
      evren genelinde kanıtlı değil (ya da bu hissede
      karnesi kötü)                                       -> BEKLE; plan 'koşullu plan' olarak gösterilir
      diğer durumlar                                       -> plan etiketi aynen (motor AL ise plan uygulanabilir)
    Etiketi asla AL'a yükseltmez. Dönüş yeni sözlük; 'kosullu' True ise plan kanıtsız koşullu plandır."""
    ekler = ekler_oku() if ekler is None else ekler
    nk = dict(nk)
    nk["kosullu"] = False
    sinyaller = [mk[v]["sinyal"] for v in ("kisa", "uzun") if mk and v in mk]
    motor_al, motor_sat = "AL" in sinyaller, "SAT" in sinyaller and "AL" not in sinyaller
    plan_yetkili = _kanitli(ekler, "plan") and karne_iyi is not False
    if motor_sat:
        nk.update(etiket="SAT", renk="neg", kosullu=nk["etiket"] in ALIM,
                  cumle="İstatistik motoru satış yönünde sinyal veriyor (ayrıntı aşağıda). Fiyat planı bu durumda uygulanmaz; "
                        "elinde varsa zarar kes seviyesine sadık kal.")
    elif nk["etiket"] in ALIM and not (motor_al or plan_yetkili):
        plan_cumle = nk["cumle"]
        nk.update(etiket="BEKLE", renk="ai", kosullu=True,
                  cumle=("İstatistik motoru iki vadede de kanıtlı bir alım sinyali görmüyor ve alım bölgesi kuralı da testlerde "
                         "rastgele alımdan ya da endeksten daha iyi çıkmadı (olcum/RAPOR_4_EKLER.md). Aşağıdaki sayılar yalnızca "
                         "koşullu bir plandır, öneri değildir. Plan şunu söylüyor: " + plan_cumle))
    return nk


# ---------------------------------------------------------------- analist notu
def analist_notu(ad, p, karar, karne_cumle, trend_ac, maddeler, mk=None, flags=None, para=""):
    """Kısa, sade paragraflar (liste). Sıfırdan başlayan birine anlatır gibi."""
    out = []
    n = puan_ozeti(maddeler)
    out.append(f"**Genel tablo.** {trend_ac} İncelenen {len(maddeler)} teknik göstergenin {n[OLUMLU]} tanesi olumlu, {n[OLUMSUZ]} tanesi olumsuz, "
               f"{n[NOTR]} tanesi nötr.")
    if p and p.get("alim_ust") is not None:
        kaynak = ", ".join(p.get("destek_kaynak_ad") or [])
        out.append(
            f"**Neden bu seviyeler?** {f(p['alim_alt'])}–{f(p['alim_ust'])} bölgesi bir **destek**: fiyatın geçmişte düşerken durup "
            f"geri döndüğü bir taban" + (f" (burada {kaynak} üst üste geliyor)" if kaynak else "") + ". "
            f"Zarar kes {f(p['stop'])}, bu desteğin bir günlük ortalama oynaklık kadar altı: fiyat buraya inerse destek kırılmış "
            f"demektir ve beklemenin anlamı kalmaz. İlk hedef {f(p['hedef1'])} bir **direnç**: fiyatın yükselirken takıldığı tavan.")
        out.append(
            f"**Hesap.** {f(p['alim_ust'])}'den alırsan zarar kese kadar kaybın {yuzde(p['stop_yuzde'])}, ilk hedefe kadar kazancın "
            f"{yuzde(p['hedef1_yuzde'])}. Yani risk/ödül 1:{p['risk_odul']:.1f}: riske attığın her 1 {para or 'birim'} için "
            f"{p['risk_odul']:.1f} kazanç hedefleniyor. 1,5'in altı zayıf sayılır.")
        if p.get("kirilim"):
            out.append(f"**Plan B (kırılım).** Fiyat {f(p['kirilim'])} direncinin üstünde bir günü kapatırsa tavan delinmiş olur; "
                       f"o zaman alınabilir, zarar kes {f(p['kirilim_stop'])}, hedef {f(p['kirilim_hedef'])}.")
    out.append(f"**Geçmiş karnesi.** {karne_cumle}")
    if mk:
        k, u = mk["kisa"], mk["uzun"]
        out.append(f"**İstatistik motoru.** Ayrıca test edilen istatistik motoru kısa vadede {k['sinyal']}, uzun vadede {u['sinyal']} diyor"
                   + ("; geçmiş testlerde bu vadeler için kazanç kanıtlanamadığından AL/SAT vermiyor. Bu, yukarıdaki fiyat planının "
                      "garanti olmadığını hatırlatır." if not (k.get("guvenilir") or u.get("guvenilir")) else "."))
    kritik = [x for s, x in (flags or []) if s == "KRİTİK"]
    orta = [x for s, x in (flags or []) if s == "ORTA"]
    if kritik:
        out.append(f"**Şirketin mali durumu.** Bilançoda kritik risk var ({kritik[0]}). Teknik görünüm ne olursa olsun pozisyonu küçük tut.")
    elif orta:
        out.append(f"**Şirketin mali durumu.** Bilançoda {len(orta)} orta düzey uyarı var (ör. {orta[0].lower()}). Kritik sorun yok.")
    out.append("**Unutma.** Bu hesaplar geçmiş fiyatlardan çıkarılır; haber, bilanço açıklaması ya da piyasa şoku planı bozabilir. "
               "Zarar kes seviyesine sadık kalmak planın en önemli parçasıdır.")
    return out


def adet_hesabi(sermaye, risk_yuzde, giris, stop, kesirli=False):
    """Zarar kese gelindiğinde sermayenin en çok risk_yuzde'si kaybedilecek kadar adet."""
    if not (giris and stop) or stop >= giris or sermaye <= 0:
        return None
    adet = sermaye * risk_yuzde / 100 / (giris - stop)
    sinirli = adet * giris > sermaye
    if sinirli:
        adet = sermaye / giris
    adet = round(adet, 6) if kesirli else int(adet)
    return {"adet": adet, "tutar": adet * giris, "kayip": adet * (giris - stop), "sinirli": sinirli}
