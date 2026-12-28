"""Hisseyi etkileyen dış etkenler: petrol, dolar, altın, endeks...

Örnek: petrol düşerse havayolu hissesi (yakıt maliyeti azalır) genelde olumlu, rafineri hissesi olumsuz etkilenir.
Bu modül iki şeyi birlikte yapar:
  1. Beklenen ilişki: sektör bilgisinden gelen hikâye (ETKEN_HARITASI).
  2. Ölçülen ilişki: son 2 yılın haftalık getirilerinden beta ve korelasyon. Hikâye veriyle uyuşmuyorsa
     bu açıkça söylenir; ekranda ölçülen değer esas alınır.
Ayrıca geçmiş test: etken bir haftada sert hareket ettiğinde, hisse SONRAKİ hafta aynı yönde gitti mi?
Bu test geleceği görmez: beta ve "sert hareket" eşiği her hafta yalnızca o haftadan önceki veriyle hesaplanır.

Streamlit'e bağımlı değildir; veri indirme panelde yapılır, burada sadece hesap vardır.
"""
import math

import numpy as np
import pandas as pd

AD = {
    "BZ=F": "Brent petrol", "CL=F": "Ham petrol (WTI)", "NG=F": "Doğalgaz", "GC=F": "Altın (ons)", "SI=F": "Gümüş",
    "HG=F": "Bakır", "HRC=F": "Çelik (sıcak hadde)", "USDTRY=X": "Dolar/TL", "EURTRY=X": "Euro/TL",
    "XU100.IS": "BIST 100", "XBANK.IS": "BIST Banka", "^GSPC": "S&P 500", "^TNX": "ABD 10 yıllık faiz",
    "DX-Y.NYB": "Dolar endeksi", "^VIX": "Korku endeksi (VIX)",
}

# (etken, beklenen yön, neden). Yön: +1 etken artınca hisse artar, -1 etken artınca hisse düşer.
_HAVA = [("BZ=F", -1, "yakıt en büyük gider kalemi: petrol artarsa maliyet artar"),
         ("USDTRY=X", +1, "gelirin çoğu döviz: dolar artarsa TL geliri artar")]
_HAVALIMANI = [("EURTRY=X", +1, "gelirin çoğu euro: euro artarsa TL geliri artar")]        # uçak işletmez, yakıt gideri yoktur (28.12.2026)
_RAFINERI = [("BZ=F", +1, "petrol artınca stok değeri ve ürün fiyatları artar")]
_BANKA = [("XBANK.IS", +1, "banka endeksiyle birlikte hareket eder"),
          ("USDTRY=X", -1, "kur artışı genelde faiz ve risk baskısı demektir")]
_CELIK = [("HRC=F", +1, "çelik fiyatı satış fiyatını belirler")]
_ALTIN = [("GC=F", +1, "altın fiyatı doğrudan gelirini belirler")]
_IHRACAT = [("EURTRY=X", +1, "satışların büyük kısmı Avrupa'ya, euro artınca TL geliri artar")]
_GUBRE = [("NG=F", -1, "doğalgaz ana hammadde: artarsa maliyet artar")]
_PERAKENDE = [("USDTRY=X", -1, "kur artışı alım gücünü ve marjı düşürür")]

ETKEN_HARITASI = {
    **{k: _HAVA for k in ("THYAO.IS", "PGSUS.IS")},
    **{k: _HAVALIMANI for k in ("TAVHL.IS", "CLEBI.IS")},
    **{k: _RAFINERI for k in ("TUPRS.IS", "PETKM.IS", "AYGAZ.IS")},
    **{k: _BANKA for k in ("AKBNK.IS", "GARAN.IS", "ISCTR.IS", "YKBNK.IS", "HALKB.IS", "VAKBN.IS", "TSKB.IS", "SKBNK.IS",
                           "ALBRK.IS", "QNBTR.IS")},
    **{k: _CELIK for k in ("EREGL.IS", "KRDMD.IS", "ISDMR.IS")},
    **{k: _ALTIN for k in ("KOZAL.IS", "KOZAA.IS", "IPEKE.IS", "TRALT.IS")},
    **{k: _IHRACAT for k in ("FROTO.IS", "TOASO.IS", "DOAS.IS", "OTKAR.IS", "ARCLK.IS", "VESTL.IS", "SISE.IS", "TTRAK.IS")},
    **{k: _GUBRE for k in ("GUBRF.IS", "HEKTS.IS", "BAGFS.IS")},
    **{k: _PERAKENDE for k in ("BIMAS.IS", "MGROS.IS", "SOKM.IS")},
}

# Yahoo'nun sektör/sanayi bilgisinden (haritada olmayan hisseler için)
_SANAYI = [("airline", [("CL=F", -1, "yakıt en büyük gider kalemi: petrol artarsa maliyet artar")]),
           ("oil & gas refining", [("CL=F", +1, "petrol artınca ürün fiyatları artar")]),
           ("oil & gas", [("CL=F", +1, "petrol fiyatı gelirini belirler")]),
           ("gold", [("GC=F", +1, "altın fiyatı gelirini belirler")]),
           ("steel", [("HRC=F", +1, "çelik fiyatı satış fiyatını belirler")]),
           ("copper", [("HG=F", +1, "bakır fiyatı gelirini belirler")]),
           ("bank", [("^TNX", +1, "faiz artınca kredi marjı genişler")]),
           ("semiconductor", [("^TNX", -1, "faiz artınca büyüme hisselerinin değeri düşer")]),
           ("software", [("^TNX", -1, "faiz artınca büyüme hisselerinin değeri düşer")])]


def adaylar(sembol, info=None):
    """[(ticker, beklenen_yon, neden)]: önce sektör etkenleri, sonra piyasa etkenleri (endeks, kur)."""
    out = list(ETKEN_HARITASI.get(sembol, []))
    if not out and info:
        metin = f"{info.get('industry', '')} {info.get('sector', '')}".lower()
        for anahtar, liste in _SANAYI:
            if anahtar in metin:
                out = [(t if not sembol.endswith(".IS") else {"CL=F": "BZ=F"}.get(t, t), y, n) for t, y, n in liste]
                break
    if sembol.endswith(".IS"):
        out += [("XU100.IS", +1, "genel piyasa yönü"), ("USDTRY=X", 0, "kur hareketi")]
    else:
        out += [("^GSPC", +1, "genel piyasa yönü"), ("^TNX", 0, "faiz hareketi")]
    gor, tekil = set(), []
    for t, y, n in out:
        if t not in gor and t != sembol:
            gor.add(t)
            tekil.append((t, y, n))
    return tekil


def _haftalik(c):
    c = c.dropna()
    if getattr(c.index, "tz", None) is not None:
        c = c.tz_localize(None)
    c.index = pd.DatetimeIndex(c.index).normalize()
    return c.resample("W-FRI").last().dropna()


def _getiri(c):
    return np.log(c).diff()


def iliski(hisse_c, etken_c, hafta=104):
    """Son `hafta` haftanın haftalık getirilerinden beta, korelasyon. Etken %1 değişince hisse ortalama beta*% değişir."""
    h, e = _getiri(_haftalik(hisse_c)), _getiri(_haftalik(etken_c))
    x = pd.concat([h, e], axis=1, join="inner").dropna().tail(hafta)
    if len(x) < 30:
        return None
    hs, es = x.iloc[:, 0], x.iloc[:, 1]
    v = float(es.var())
    if v <= 0:
        return None
    return {"beta": float(hs.cov(es) / v), "korelasyon": float(hs.corr(es)), "n": len(x)}


def degisim(c, gun):
    c = c.dropna()
    if len(c) <= gun:
        return None
    return float(c.iloc[-1] / c.iloc[-1 - gun] - 1)


def kapanistan_beri(etken_c, hisse_son_tarih):
    """Hissenin son kapanış gününden sonra etken ne kadar değişti? (Ör. BIST kapandıktan sonra petrol düştüyse
    ertesi gün açılışta etkisi görülebilir.)"""
    c = etken_c.dropna()
    if c.empty:
        return None
    idx = pd.DatetimeIndex(c.index)
    idx = idx.tz_localize(None) if idx.tz is not None else idx
    t = pd.Timestamp(hisse_son_tarih)
    t = t.tz_localize(None) if t.tzinfo is not None else t
    once = c[idx.normalize() <= t.normalize()]
    if once.empty or len(once) == len(c):
        return None
    return float(c.iloc[-1] / once.iloc[-1] - 1)


def degisim_tarihe(c, tarih, gun):
    """`tarih` gününe kadar (dahil) son `gun` işlem gününün değişimi. Hisse ile aynı pencereyi kullanmak için."""
    c = c.dropna()
    idx = pd.DatetimeIndex(c.index)
    idx = idx.tz_localize(None) if idx.tz is not None else idx
    t = pd.Timestamp(tarih)
    t = t.tz_localize(None) if t.tzinfo is not None else t
    c = c[idx.normalize() <= t.normalize()]
    if len(c) <= gun:
        return None
    return float(c.iloc[-1] / c.iloc[-1 - gun] - 1)


def takip_testi(hisse_c, etken_c, pencere=104, esik=1.0, tur="takip"):
    """Geçmiş test; beta ve oynaklık her hafta yalnızca o haftadan önceki `pencere` haftayla hesaplanır.
    tur="takip":   etken bir haftada sert hareket ettiğinde (|getiri| > esik × oynaklığı), hisse SONRAKİ hafta
                   beta işaretinin söylediği yönde gitti mi?
    tur="yetisme": hisse bir hafta etkenin söylediğinden belirgin farklı gittiğinde (fark > esik × farkların oynaklığı),
                   SONRAKİ hafta farkı kapatma yönünde gitti mi?
    Dönüş: {n, isabet, taban} veya None. taban: bilgisiz tahminin beklenen isabeti (yükselen hafta oranına göre)."""
    h, e = _getiri(_haftalik(hisse_c)), _getiri(_haftalik(etken_c))
    x = pd.concat([h, e], axis=1, join="inner").dropna()
    x.columns = ["h", "e"]
    if len(x) < pencere + 20:
        return None
    hv, ev = x["h"].to_numpy(float), x["e"].to_numpy(float)
    # Bütün pencereler tek seferde (her satır t: t'den önceki `pencere` hafta). Eskiden her hafta ayrı np.cov/corrcoef
    # çağrılıyordu (panelde ~2-3 sn); sonuç aynı (tests/test_hiz.py).
    from numpy.lib.stride_tricks import sliding_window_view
    son = len(x) - 1 - pencere
    H, E = sliding_window_view(hv, pencere)[:son], sliding_window_view(ev, pencere)[:son]
    Hm, Em = H - H.mean(axis=1, keepdims=True), E - E.mean(axis=1, keepdims=True)
    kov = (Hm * Em).sum(axis=1) / (pencere - 1)
    S = E.std(axis=1)
    B = kov / np.where(S > 0, S ** 2, np.nan)
    with np.errstate(invalid="ignore", divide="ignore"):
        R = kov / np.sqrt(H.var(axis=1, ddof=1) * E.var(axis=1, ddof=1))
    P = (H > 0).mean(axis=1)
    isabet, beklenen = [], []
    for i in range(son):
        t = i + pencere
        s = S[i]
        if s <= 0:
            continue
        b = B[i]
        if abs(R[i]) < 0.2:                   # NaN (sabit pencere) eskisi gibi elenmez
            continue
        if tur == "takip":
            if abs(ev[t]) <= esik * s:
                continue
            yon = np.sign(b * ev[t])
        else:
            artik = H[i] - b * E[i]
            fark = b * ev[t] - hv[t]          # pozitif: hisse etkenin söylediğinden geride kaldı
            if abs(fark) <= esik * artik.std():
                continue
            yon = np.sign(fark)
        if yon == 0 or hv[t + 1] == 0:
            continue
        isabet.append(np.sign(hv[t + 1]) == yon)
        p_yukari = float(P[i])
        beklenen.append(p_yukari if yon > 0 else 1 - p_yukari)
    if len(isabet) < 8:
        return None
    return {"n": len(isabet), "isabet": float(np.mean(isabet)), "taban": float(np.mean(beklenen))}


def _yuzde(x):
    if x is None or not math.isfinite(x):
        return "—"
    return f"{'+' if x >= 0 else '-'}%{abs(x) * 100:.1f}"


def _f(x):
    return f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _ond(x):
    return f"{x:.2f}".replace(".", ",")


def etken_satiri(sembol, ticker, beklenen, neden, hisse_df, etken_df):
    """Bir etken için tüm ölçümler + sade cümle."""
    if etken_df is None or etken_df.empty or hisse_df is None or hisse_df.empty:
        return None
    ec, hc = etken_df["Close"], hisse_df["Close"]
    il = iliski(hc, ec)
    if il is None:
        return None
    son_t = hisse_df.index[-1]
    d5, d20 = degisim_tarihe(ec, son_t, 5), degisim_tarihe(ec, son_t, 20)   # hisseyle aynı pencere
    gece = kapanistan_beri(ec, hisse_df.index[-1])
    s50 = ec.dropna().rolling(50).mean()
    trend = None
    if len(s50.dropna()):
        trend = "yukarı" if float(ec.dropna().iloc[-1]) > float(s50.iloc[-1]) else "aşağı"
    b, r = il["beta"], il["korelasyon"]
    ad = AD.get(ticker, ticker)
    kod = sembol.replace(".IS", "")
    anlamli = abs(r) >= 0.25
    etki5 = b * d5 if (d5 is not None and anlamli) else None
    etki_gece = b * gece if (gece is not None and anlamli) else None
    test = takip_testi(hc, ec)
    yetisme = takip_testi(hc, ec, tur="yetisme") if anlamli else None

    # sade anlatım
    if anlamli:
        yon_m = "aynı yönde" if b > 0 else "ters yönde"
        cumle = (f"Son 2 yılda {kod}, {ad} ile {yon_m} hareket etmiş: {ad} %1 değişince {kod} ortalama "
                 f"%{_ond(abs(b))} {'aynı' if b > 0 else 'ters'} yönde değişmiş (ilişki gücü {_ond(abs(r))}; 0 = yok, 1 = tam).")
    else:
        cumle = f"Son 2 yılda {kod} ile {ad} arasında belirgin bir ilişki yok (ilişki gücü {_ond(abs(r))})."
    if beklenen and anlamli and np.sign(b) != np.sign(beklenen):
        cumle += f" Dikkat: beklenen ilişki ({neden}) son 2 yılın verisinde tersine dönmüş; veri esas alındı."
    elif beklenen and not anlamli:
        cumle += f" Sektör hikâyesi ({neden}) var ama fiyatlara yansımamış."
    elif beklenen:
        cumle += f" Nedeni: {neden}."
    if d5 is not None:
        cumle += f" {ad} son 1 haftada {_yuzde(d5)}"
        cumle += f", son 1 ayda {_yuzde(d20)}." if d20 is not None else "."
    if etki5 is not None and abs(etki5) >= 0.005:
        cumle += f" Bu hareket geçmiş ilişkiye göre {kod} için yaklaşık {_yuzde(etki5)} {'destek' if etki5 > 0 else 'baskı'} demek."
    if etki_gece is not None and abs(gece) >= 0.01:
        cumle += (f" {kod} son kapanışından beri {ad} {_yuzde(gece)} değişti: açılışta {kod} için yaklaşık "
                  f"{_yuzde(etki_gece)} {'olumlu' if etki_gece > 0 else 'olumsuz'} etki beklenebilir.")
    test_cumle = None
    if test:
        test_cumle = (f"Geçmiş test: {ad} bir haftada sert hareket ettiğinde ({test['n']} kez), {kod} sonraki hafta beklenen yönde "
                      f"%{test['isabet'] * 100:.0f} oranında gitmiş (şans eseri beklenen %{test['taban'] * 100:.0f}).")
        if test["isabet"] - test["taban"] >= 0.08:
            test_cumle += " Yani bu etken hisseyi önceden haber vermeye yatkın."
        elif test["isabet"] - test["taban"] <= 0:
            test_cumle += " Yani etken haftalık hareketi hisseyi önceden haber vermiyor; hisse aynı hafta içinde tepkisini veriyor."
        else:
            test_cumle += " Önceden haber verme gücü zayıf."
    return {"ticker": ticker, "ad": ad, "beklenen": beklenen, "neden": neden, "beta": b, "korelasyon": r, "n": il["n"],
            "anlamli": anlamli, "d5": d5, "d20": d20, "gece": gece, "trend": trend, "etki5": etki5, "etki_gece": etki_gece,
            "test": test, "yetisme": yetisme, "cumle": cumle, "test_cumle": test_cumle}


def yetisme_kanitli(y):
    """Geride kalan hissenin sonraki hafta farkı kapatması geçmişte şanstan belirgin iyi mi?"""
    return bool(y and y["n"] >= 15 and y["isabet"] - y["taban"] >= 0.05)


def etken_analizi(sembol, hisse_df, etken_veri, info=None):
    """etken_veri: {ticker: OHLC DataFrame}. Dönüş: {satirlar, net5, gece, hisse5, ozet, durum}.
    durum: 'olumsuz' | 'olumlu' | 'nötr'."""
    satirlar = []
    for t, y, n in adaylar(sembol, info):
        s = etken_satiri(sembol, t, y, n, hisse_df, etken_veri.get(t))
        if s:
            satirlar.append(s)
    # sektör etkenleri önce, sonra ilişki gücüne göre
    satirlar.sort(key=lambda s: (not s["beklenen"] or s["ticker"] in ("XU100.IS", "^GSPC"), -abs(s["korelasyon"])))
    anlamli = [s for s in satirlar if s["anlamli"]]
    # endeks ve sektör etkenleri birbirine bağlı olabilir: toplam yerine en güçlü sektör etkeni + endeks ayrı tutulur
    sektor = next((s for s in anlamli if s["ticker"] not in ("XU100.IS", "^GSPC")), None)
    net5 = sektor["etki5"] if sektor and sektor["etki5"] is not None else 0.0
    gece = sektor["etki_gece"] if sektor and sektor["etki_gece"] is not None else 0.0
    hisse5 = degisim(hisse_df["Close"], 5)
    c = hisse_df["Close"].dropna()
    atrp = float((hisse_df["High"] - hisse_df["Low"]).tail(20).mean() / c.iloc[-1]) if len(c) > 20 else 0.02
    kod = sembol.replace(".IS", "")
    durum, ozet = "nötr", "Dış etkenlerden belirgin bir baskı ya da destek yok."
    if sektor:
        toplam = net5 + gece
        if toplam <= -atrp:
            durum = "olumsuz"
            ozet = (f"{sektor['ad']} hareketi {kod} için olumsuz: geçmiş ilişkiye göre yaklaşık {_yuzde(toplam)} baskı. "
                    f"Bu etken dengelenmeden alım riskli.")
        elif toplam >= atrp:
            durum = "olumlu"
            ozet = f"{sektor['ad']} hareketi {kod} için olumlu: geçmiş ilişkiye göre yaklaşık {_yuzde(toplam)} destek."
        if hisse5 is not None and sektor["etki5"] is not None and abs(sektor["etki5"]) >= 0.01:
            fark = hisse5 - sektor["etki5"]
            y = sektor.get("yetisme")
            kanit = (f" Geçmişte böyle bir fark oluştuğunda {kod} sonraki hafta farkı kapatma yönünde %{y['isabet'] * 100:.0f} "
                     f"oranında gitmiş (şans eseri %{y['taban'] * 100:.0f}, {y['n']} olay)." if y else "")
            if sektor["etki5"] < 0 and fark >= atrp:
                ozet += (f" {kod} son 1 haftada {_yuzde(hisse5)} gitti, yani {sektor['ad']}'deki düşüşe henüz tepki vermemiş "
                         f"görünüyor." + kanit + (" Geride kalan düşüş riski ciddiye alınmalı." if yetisme_kanitli(y) else
                                                   " Bu farkın kapanacağı geçmişte kanıtlanmadı; yine de dikkat."))
            elif sektor["etki5"] > 0 and fark <= -atrp:
                ozet += (f" {kod} son 1 haftada {_yuzde(hisse5)} gitti, {sektor['ad']}'deki desteği henüz fiyatlamamış "
                         f"görünüyor." + kanit)
    return {"satirlar": satirlar, "sektor": sektor, "net5": net5, "gece": gece, "hisse5": hisse5, "durum": durum,
            "ozet": ozet, "atrp": atrp}


# ------------------------------------------------------------------ haber ile etken bağlantısı
HABER_SORGU = {"BZ=F": "petrol fiyatları Brent", "CL=F": "petrol fiyatları", "NG=F": "doğalgaz fiyatları",
               "GC=F": "altın fiyatları", "USDTRY=X": "dolar TL kur", "EURTRY=X": "euro TL kur", "HRC=F": "çelik fiyatları",
               "HG=F": "bakır fiyatları", "^TNX": "Fed faiz", "XBANK.IS": "bankacılık hisseleri"}
