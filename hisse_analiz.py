"""Hisse / kripto analiz aracı (kural tabanlı, yfinance verisiyle).

Kurulum:  pip install yfinance pandas numpy
Kullanım: python hisse_analiz.py AAPL
          python hisse_analiz.py THYAO.IS      (Borsa İstanbul için sonuna .IS)
          python hisse_analiz.py BTC-USD       (kripto)

Not: Çıktı mekanik bir hesaplamadır, yatırım tavsiyesi değildir.
"""
import sys
from datetime import datetime

import numpy as np
import pandas as pd
import yfinance as yf

import gostergeler

YOK = "Güncel veri doğrulanamadı"


# ---------- yardımcılar ----------
def ok(x):
    return x is not None and not (isinstance(x, float) and np.isnan(x))


def f(x, d=2, suffix=""):
    return f"{x:,.{d}f}{suffix}" if ok(x) else YOK


def buyuk(x):
    """-5404714000 → '-5,4 milyar' (okunur büyük sayı)."""
    if not ok(x):
        return YOK
    for b, ad in ((1e12, "trilyon"), (1e9, "milyar"), (1e6, "milyon")):
        if abs(x) >= b:
            return f"{x / b:.1f} {ad}".replace(".", ",")
    return f"{x:,.0f}".replace(",", ".")


def pct(x):
    return f"{x * 100:.1f}%" if ok(x) else YOK


def val(df, names, i=0):
    """Tablodan i. en yeni dönemin değerini döndürür (0 = en yeni)."""
    if df is None or df.empty:
        return None
    cols = sorted(df.columns, reverse=True)
    if i >= len(cols):
        return None
    for n in names:
        if n in df.index and pd.notna(df.loc[n, cols[i]]):
            return float(df.loc[n, cols[i]])
    return None


def growth(a, b):
    return (a - b) / abs(b) if ok(a) and ok(b) and b != 0 else None


def ratio(a, b):
    return a / b if ok(a) and ok(b) and b != 0 else None


def guvenli(fn):
    try:
        return fn()
    except Exception:
        return None


# ---------- veri toplama ----------
def veri_topla(sembol):
    # Beş istek birbirinden bağımsız: aynı anda yapılır (her biri kendi Ticker nesnesiyle; sırayla ~1-2 sn sürüyordu).
    from concurrent.futures import ThreadPoolExecutor
    isler = {"hist": lambda: yf.Ticker(sembol).history(period="1y"), "info": lambda: yf.Ticker(sembol).info,
             "fin": lambda: yf.Ticker(sembol).financials, "bs": lambda: yf.Ticker(sembol).balance_sheet,
             "cf": lambda: yf.Ticker(sembol).cashflow}
    with ThreadPoolExecutor(max_workers=len(isler)) as ex:
        f = {k: ex.submit(guvenli, fn) for k, fn in isler.items()}
        sonuc = {k: x.result() for k, x in f.items()}
    hist = sonuc["hist"]
    if hist is not None and "Close" in hist:
        hist = hist[hist["Close"].notna()]  # Yahoo bazen son günü fiyatsız döndürür
    if hist is None or hist.empty:
        raise SystemExit(f"'{sembol}' için fiyat verisi bulunamadı. Sembolü kontrol et.")
    return {"info": sonuc["info"] or {}, "hist": hist, "fin": sonuc["fin"], "bs": sonuc["bs"], "cf": sonuc["cf"]}


def teknik(hist):
    c, h, l = hist["Close"], hist["High"], hist["Low"]
    fiyat = float(c.iloc[-1])
    # Göstergeler gostergeler.py'den gelir. RSI burada basit ortalamalı (sma) sürümdür: Aşama 0'da davranış korunuyor.
    rsi = float(gostergeler.rsi(c, 14, yontem="sma").iloc[-1])
    atr14 = gostergeler.atr(hist, 14)
    return {
        "fiyat": fiyat,
        "sma50": float(c.rolling(50).mean().iloc[-1]) if len(c) >= 50 else None,
        "sma200": float(c.rolling(200).mean().iloc[-1]) if len(c) >= 200 else None,
        "rsi": rsi if ok(rsi) else None,
        "atr": float(atr14.iloc[-1]),
        "low20": float(l.tail(20).min()), "high20": float(h.tail(20).max()),
        "low60": float(l.tail(60).min()), "high60": float(h.tail(60).max()),
        "low52": float(l.min()), "high52": float(h.max()),
    }


def para_uyusmaz(info):
    """Şirket tablolarını fiyattan başka parayla mı yayımlıyor? Öyleyse o para birimi, değilse None. (THYAO: fiyat TL, tablo USD. 24.12.2026'da nakit akışı değeri 3,55 TL
    ve "fiyata göre %-99" yazıyordu.)"""
    p, t = (info or {}).get("currency"), (info or {}).get("financialCurrency")
    return t if p and t and p.upper() != t.upper() else None


def para_notu(info):
    t = para_uyusmaz(info)
    return (f"Şirket tablolarını {t} ile yayımlıyor, fiyat ise {info['currency']}. Kaynak bu ikisini çevirmediği için fiyatı bilançoyla kıyaslayan ölçüler "
            "(FD/FAVÖK, PD/DD, nakit akışı değeri, rakip çarpanları) hesaplanmadı.") if t else None


def favok(fin, n):
    """FAVÖK = faaliyet kârı + amortisman. Kaynağın hazır 'EBITDA' satırı enflasyon düzeltmesi kazancını (TMS 29) da içerir; iki kalemden biri yoksa ona dönülür (kurum/temel_veri.favok_hesapla ile aynı tanım)."""
    f_, a = val(fin, ["Operating Income"], n), val(fin, ["Reconciled Depreciation"], n)
    return f_ + a if ok(f_) and ok(a) else val(fin, ["EBITDA", "Normalized EBITDA"], n)


def duzgun_bilgi(info, m):
    """Yahoo özetinin BIST'te yanlış çıkan FAVÖK alanları yerine tablodan kurulanlar; rakip karşılaştırması bunu okur."""
    return {**(info or {}), "ebitda": m.get("favok"), "enterpriseToEbitda": m.get("ev_ebitda"), **({"priceToBook": None} if para_uyusmaz(info) else {})} if m else dict(info or {})


def temel(v):
    fin, bs, cf, info = v["fin"], v["bs"], v["cf"], v["info"]
    ayri = para_uyusmaz(info)
    m = {}
    rev0 = val(fin, ["Total Revenue", "Operating Revenue"], 0)
    rev1 = val(fin, ["Total Revenue", "Operating Revenue"], 1)
    gp0, gp1 = val(fin, ["Gross Profit"], 0), val(fin, ["Gross Profit"], 1)
    ni0, ni1 = val(fin, ["Net Income", "Net Income Common Stockholders"], 0), val(
        fin, ["Net Income", "Net Income Common Stockholders"], 1)
    ebitda = favok(fin, 0)

    ocf = val(cf, ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"], 0)
    capex = val(cf, ["Capital Expenditure"], 0)
    fcf = val(cf, ["Free Cash Flow"], 0)
    if fcf is None and ok(ocf) and ok(capex):
        fcf = ocf + capex  # capex genelde negatif gelir

    debt = val(bs, ["Total Debt"], 0)
    cash = val(bs, ["Cash And Cash Equivalents",
                    "Cash Cash Equivalents And Short Term Investments"], 0)
    # ekranda yazan borç ve nakdin farkı; kaynağın "Net Debt" satırı kiralama borcunu saymaz (THYAO 24.12.2026: "net 15,8 milyar borçlu, 0,1x" yazıyordu)
    netdebt = debt - cash if ok(debt) and ok(cash) else val(bs, ["Net Debt"], 0)

    inv_g = growth(val(bs, ["Inventory"], 0), val(bs, ["Inventory"], 1))
    rec_g = growth(val(bs, ["Accounts Receivable", "Receivables"], 0),
                   val(bs, ["Accounts Receivable", "Receivables"], 1))

    # son yılın FAVÖK marjı × son 12 ay satışı; firma değeri = piyasa değeri + borç - nakit
    mali = info.get("sector") == "Financial Services"
    g12, pd_, b12, n12 = (info.get(k) for k in ("totalRevenue", "marketCap", "totalDebt", "totalCash"))
    marj = ratio(ebitda, rev0)
    favok12 = None if ayri or mali or not ok(marj) else marj * (g12 if ok(g12) else rev0)
    fd_favok = ratio(pd_ + (b12 if ok(b12) else 0) - (n12 if ok(n12) else 0), favok12) if ok(pd_) and favok12 and favok12 > 0 else None

    gm0, gm1 = ratio(gp0, rev0), ratio(gp1, rev1)
    nm0, nm1 = ratio(ni0, rev0), ratio(ni1, rev1)
    m.update(
        pe=info.get("trailingPE"), fpe=info.get("forwardPE"),
        ev_ebitda=fd_favok, favok=favok12, pb=None if ayri else info.get("priceToBook"),
        cur_ratio=info.get("currentRatio"),
        rev_g=growth(rev0, rev1), gm=gm0, nm=nm0,
        gm_d=(gm0 - gm1) if ok(gm0) and ok(gm1) else None,
        nm_d=(nm0 - nm1) if ok(nm0) and ok(nm1) else None,
        ni=ni0, ocf=ocf, fcf=fcf, ocf_ni=ratio(ocf, ni0),
        nd_ebitda=ratio(netdebt, ebitda), netdebt=netdebt,
        inv_g=inv_g, rec_g=rec_g,
        donem=(sorted(fin.columns, reverse=True)[0].strftime("%Y-%m-%d")
               if fin is not None and not fin.empty else None),
    )
    return m


# ---------- puanlama ----------
def puanla(m, t):
    b = []  # (ad, puan, maks)

    def ekle(ad, puan, maks):
        if puan is not None:
            b.append((ad, puan, maks))

    pe = m["pe"]
    ekle("F/K", None if not ok(pe) else (0 if pe <= 0 else 10 if pe < 15 else 7 if pe < 25 else 4 if pe < 35 else 1), 10)
    ev = m["ev_ebitda"]
    ekle("FD/FAVÖK", None if not ok(ev) else (0 if ev <= 0 else 10 if ev < 10 else 7 if ev < 16 else 4 if ev < 24 else 1), 10)
    g = m["rev_g"]
    ekle("Gelir büyümesi", None if g is None else (20 if g > .20 else 15 if g > .10 else 9 if g > 0 else 2), 20)
    nm = m["nm"]
    ekle("Net marj", None if nm is None else (10 if nm > .15 else 7 if nm > .08 else 4 if nm > .03 else 1 if nm > 0 else 0), 10)
    gd = m["gm_d"]
    ekle("Brüt marj trendi", None if gd is None else (10 if gd >= 0 else 5 if gd > -.02 else 0), 10)
    fcf = m["fcf"]
    ekle("Serbest nakit akışı", None if fcf is None else (10 if fcf > 0 else 0), 10)
    q = m["ocf_ni"]
    ekle("Kâr kalitesi (OFN/Net kâr)", None if q is None else (10 if q >= .8 else 5 if q >= .5 else 0), 10)
    nd = m["nd_ebitda"]
    if nd is None and ok(m["netdebt"]) and m["netdebt"] <= 0:
        nd = 0
    ekle("Borç yükü", None if nd is None else (10 if nd < 1 else 7 if nd < 2.5 else 3 if nd < 4 else 0), 10)
    tr = 0
    tr += 5 if t["sma200"] and t["fiyat"] > t["sma200"] else 0
    tr += 3 if t["sma50"] and t["sma200"] and t["sma50"] > t["sma200"] else 0
    tr += 2 if t["rsi"] and 40 <= t["rsi"] <= 70 else 0
    ekle("Teknik trend", tr, 10)

    toplam, maks = sum(x[1] for x in b), sum(x[2] for x in b)
    skor = round(toplam / maks * 100) if maks else None
    return skor, b, maks


# ---------- bayraklar ----------
SANAYI_OLCUSU = dict.fromkeys(("fcf", "ocf_ni", "nd_ebitda", "gm_d", "inv_g", "rec_g", "cur_ratio"))      # banka ve sigortada anlamı yok: verilen kredi "alacak" ve "nakit çıkışı" görünür


def bayraklar(m, t, finans=False):
    """finans: banka, sigorta, aracı kurum. 27.12.2026: GARAN'da büyüyen kredi "[KRİTİK] serbest nakit akışı negatif" diye yazıyordu."""
    m = {**m, **SANAYI_OLCUSU} if finans else m
    r = []
    if m["ni"] is not None and m["ni"] < 0:
        r.append(("KRİTİK", f"Son yıl net zarar: {f(m['ni'], 0)}"))
    if m["fcf"] is not None and m["fcf"] < 0 and (m["rev_g"] or 0) > 0:
        r.append(("KRİTİK", f"Gelir %{str(round((m['rev_g'] or 0) * 100, 1)).replace('.', ',')} büyürken serbest nakit akışı negatif ({buyuk(m['fcf'])})"))
    elif m["ocf_ni"] is not None and m["ni"] and m["ni"] > 0 and m["ocf_ni"] < .5:
        r.append(("ORTA", f"Kâr kalitesi zayıf: faaliyet nakit akışı net kârın yalnızca {m['ocf_ni']:.2f} katı"))
    nd = m["nd_ebitda"]
    if nd is not None and nd > 4:
        r.append(("KRİTİK", f"Net borç/FAVÖK {nd:.1f}x (yüksek kaldıraç)"))
    elif nd is not None and nd > 2.5:
        r.append(("ORTA", f"Net borç/FAVÖK {nd:.1f}x"))
    gd = m["gm_d"]
    if gd is not None and gd < -.05:
        r.append(("KRİTİK", f"Brüt marj yıllık {gd * 100:.1f} puan daraldı"))
    elif gd is not None and gd < -.02:
        r.append(("ORTA", f"Brüt marj yıllık {gd * 100:.1f} puan daraldı"))
    g = m["rev_g"] or 0
    if m["inv_g"] is not None and m["inv_g"] > g + .15:
        r.append(("ORTA", f"Stok artışı (%{m['inv_g'] * 100:.0f}) gelir artışının (%{g * 100:.0f}) çok üstünde"))
    if m["rec_g"] is not None and m["rec_g"] > g + .15:
        r.append(("ORTA", f"Alacak artışı (%{m['rec_g'] * 100:.0f}) gelir artışının (%{g * 100:.0f}) çok üstünde"))
    if m["cur_ratio"] is not None and m["cur_ratio"] < 1:
        r.append(("ORTA", f"Cari oran {m['cur_ratio']:.2f} (<1, kısa vadeli likidite baskısı)"))
    if t["sma200"] and t["fiyat"] < t["sma200"] and t["fiyat"] < t["high52"] * .7:
        r.append(("ORTA", "Fiyat 200 günlük ortalamanın altında ve 52 hafta zirvesinden %30'dan fazla geride"))
    if not r:
        r.append(("DÜŞÜK", "Otomatik kontrollerde belirgin bayrak çıkmadı (bu, risk yok demek değildir)"))
    return r


def motor_karari(sembol, hist, flags):
    """Karar tek kaynaktan gelir: motor.karar(). Hata olursa None."""
    try:
        import motor
        endeks = yf.Ticker("XU100.IS" if sembol.endswith(".IS") else "^GSPC").history(period="10y", auto_adjust=True)
        uzun = yf.Ticker(sembol).history(period="5y", auto_adjust=True)  # motor 1 yıldan uzun geçmiş ister
        if uzun is not None and len(uzun):
            hist = uzun[uzun["Close"].notna()]
        kritik = sum(1 for s, _ in flags if s == "KRİTİK")
        return motor.karar(hist, endeks, {"kritik": kritik}, sembol=sembol)
    except Exception:
        return None


def fiyat_plani_satirlari(sembol, mk=None):
    """Panelin Karar sekmesiyle aynı net karar ve fiyat planı (plan.py + anlatim.py). Üst etiket motor kararını
    aşamaz (anlatim.motorla_uzlastir)."""
    try:
        import anlatim
        import plan
        from gostergeler import gostergeler
        h = yf.Ticker(sembol).history(period="max", auto_adjust=True)
        h = h[h["Close"].notna()]
        p = plan.islem_plani(h, sembol)
        karne_cumle, karne_iyi = anlatim.karne_yorumu(plan.plan_karnesi(h), sembol)
        d = gostergeler(h)
        nk = anlatim.net_karar(p, karne_iyi, anlatim.trend_durumu(d)[0])
        et, py_ist, py_uy = None, None, []
        try:   # panelle aynı düzeltmeler: dış etkenler ve büyük oyuncu izi
            import etkenler
            import piyasa_yapici
            veri = {}
            for t_, _, _ in etkenler.adaylar(sembol):
                x = yf.Ticker(t_).history(period="5y", auto_adjust=True)
                veri[t_] = x[x["Close"].notna()]
            et = etkenler.etken_analizi(sembol, h, veri)
            py_ist = piyasa_yapici.olay_istatistigi(d)
            py_uy = piyasa_yapici.uyarilar(d, py_ist, sembol.replace(".IS", ""))
        except Exception:
            pass
        nk = anlatim.motorla_uzlastir(anlatim.karari_ayarla(nk, et, py_uy, py_ist), mk, karne_iyi)
    except Exception as e:
        return [f"* Fiyat planı üretilemedi: {e}"]
    L = [f"* NET KARAR: {nk['etiket']} · {nk['cumle']}"]
    if et:
        L.append(f"* Dış etkenler (bilgi): {et['ozet']}")
    for u in py_uy:
        L.append(f"* Büyük oyuncu izi (bilgi): {u['metin']}")
    if p and p.get("alim_ust") is not None:
        L.append(("* Koşullu plan (kanıtlı değil): " if nk.get("kosullu") else "* ") +
                 f"Alım bölgesi {f(p['alim_alt'])}–{f(p['alim_ust'])} · zarar kes {f(p['stop'])} · hedef 1 {f(p['hedef1'])} · "
                 f"hedef 2 {f(p['hedef2'])} · risk/ödül 1:{p['risk_odul']:.1f}")
    try:
        import siralama
        sr = siralama.sembol_satiri(sembol)
        if sr:
            L.append(f"* {sr}")
    except Exception:
        pass
    L.append(f"* {nk['elinde']}")
    L.append(f"* Geçmiş karnesi: {karne_cumle}")
    return L


def _vade_satiri(ad, k):
    s = f"* {ad}: {k['sinyal']}"
    if k["sinyal"] in ("AL", "SAT"):
        s += f" (güven %{k['guven']}) · giriş {f(k['giris'])}, stop {f(k['stop'])}, hedef {f(k['hedef'])}"
    return s + " · " + "; ".join(k["nedenler"])


# ---------- rapor ----------
def rapor(sembol, v):
    info, t = v["info"], teknik(v["hist"])
    m = temel(v)
    skor, bilesen, maks = puanla(m, t)
    flags = bayraklar(m, t)
    mk = motor_karari(sembol, v["hist"], flags)
    para = info.get("currency", "")
    ad = info.get("longName") or info.get("shortName") or sembol
    fiyat = t["fiyat"]

    boga, ayi = [], []
    if (m["rev_g"] or 0) > .10:
        boga.append(f"Gelir büyümesi %{m['rev_g'] * 100:.1f}")
    if ok(m["fcf"]) and m["fcf"] > 0:
        boga.append(f"Pozitif serbest nakit akışı ({f(m['fcf'], 0)})")
    if ok(m["nd_ebitda"]) and m["nd_ebitda"] < 1:
        boga.append(f"Düşük kaldıraç (Net borç/FAVÖK {m['nd_ebitda']:.1f}x)")
    if ok(m["gm_d"]) and m["gm_d"] > 0:
        boga.append(f"Brüt marj {m['gm_d'] * 100:.1f} puan genişledi")
    if t["sma200"] and fiyat > t["sma200"]:
        boga.append("Fiyat 200 günlük ortalamanın üstünde (yükselen trend)")
    if ok(m["pe"]) and 0 < m["pe"] < 15:
        boga.append(f"Görece düşük F/K ({m['pe']:.1f})")
    ayi += [f"{s}: {x}" for s, x in flags if s != "DÜŞÜK"]
    if ok(m["pe"]) and m["pe"] > 35:
        ayi.append(f"Yüksek F/K ({m['pe']:.1f}) hata payını azaltıyor")
    if t["rsi"] and t["rsi"] > 70:
        ayi.append(f"RSI {t['rsi']:.0f}: kısa vadeli aşırı alım bölgesi")
    if m["rev_g"] is not None and m["rev_g"] < 0:
        ayi.append(f"Gelir daralıyor (%{m['rev_g'] * 100:.1f})")

    L = []
    L.append(f"RAPOR TARİHİ: {datetime.now():%d.%m.%Y %H:%M}  |  Veri: yfinance (gecikmeli olabilir)")
    L.append("")
    L.append("#### 0. KANIT ÖZETİ (hangisi testte tuttu?)")
    try:
        import kanit
        from gostergeler import gostergeler as _g
        for s in kanit.kanit_seridi(sembol, _g(v["hist"]), mk):
            L.append(f"* {s['ad']}: {s['durum']} [{kanit.KANIT_AD[s['kanit']]}] {s['not']}")
    except Exception as e:
        L.append(f"* Kanıt özeti üretilemedi: {e}")
    L.append("")
    L.append("#### 1. YÖNETİCİ ÖZETİ & KARAR TABLOSU")
    L.append(f"* Varlık / Sembol: {ad} ({sembol})")
    L.append(f"* Güncel Fiyat: {f(fiyat)} {para}")
    kapsam = f"{sum(x[2] for x in bilesen)}/100 puanlık veri kapsamı" if bilesen else "veri yok"
    L.append(f"* Yatırım Kalite Skoru: {skor if skor is not None else YOK} / 100  ({kapsam})")
    L += fiyat_plani_satirlari(sembol, mk)
    if mk:
        L.append(_vade_satiri("Kısa vade (1–2 gün)", mk["kisa"]))
        L.append(_vade_satiri("Uzun vade (yaklaşık 1 ay)", mk["uzun"]))
        if not (mk["kisa"].get("guvenilir") and mk["uzun"].get("guvenilir")):
            L.append("* Not: Motor, testlerde maliyet sonrası kazanç kanıtlanamayan vadede AL/SAT önermez (ayrıntı: olcum/RAPOR_3.md).")
    else:
        L.append("* Motor kararı üretilemedi (en az ~1 yıllık veri gerekir).")
    L.append(f"* Özet: Kalite skoru {skor}, {sum(1 for s, _ in flags if s == 'KRİTİK')} kritik / "
             f"{sum(1 for s, _ in flags if s == 'ORTA')} orta bayrak. Yalnızca otomatik kurallara dayanır.")
    L.append("")
    L.append(f"#### 2. TEMEL METRİKLER & BİLANÇO CHECK-UP  (son yıllık dönem: {m['donem'] or YOK})")
    L.append(f"* F/K: {f(m['pe'])}  |  İleriye dönük F/K: {f(m['fpe'])}  |  FD/FAVÖK: {f(m['ev_ebitda'])}  |  PD/DD: {f(m['pb'])}")
    L.append(f"* Gelir büyümesi (yıllık): {pct(m['rev_g'])}")
    L.append(f"* Brüt marj: {pct(m['gm'])} (değişim: {f(m['gm_d'] * 100 if ok(m['gm_d']) else None, 1, ' puan')})")
    L.append(f"* Net marj: {pct(m['nm'])} (değişim: {f(m['nm_d'] * 100 if ok(m['nm_d']) else None, 1, ' puan')})")
    L.append(f"* Faaliyet nakit akışı: {f(m['ocf'], 0)}  |  Serbest nakit akışı: {f(m['fcf'], 0)}")
    L.append(f"* Net borç/FAVÖK: {f(m['nd_ebitda'], 1, 'x')}  |  Cari oran: {f(m['cur_ratio'])}")
    L.append(f"* Teknik: SMA50 {f(t['sma50'])}, SMA200 {f(t['sma200'])}, RSI {f(t['rsi'], 0)}, 52h aralık {f(t['low52'])} – {f(t['high52'])}")
    L.append("")
    L.append("#### 3. ADLİ MUHASEBE & RİSK BAYRAKLARI")
    for s, x in flags:
        L.append(f"* [{s}] – {x}")
    L.append("")
    L.append("#### 4. BOĞA (BULL) vs. AYI (BEAR)")
    L.append("* En Güçlü Boğa Tezi: " + ("; ".join(boga) if boga else "Otomatik veriden çıkarılamadı"))
    L.append("* En Güçlü Ayı Tezi: " + ("; ".join(ayi) if ayi else "Otomatik veriden çıkarılamadı"))
    L.append("")
    L.append("#### 5. SEVİYELER")
    sv = (mk or {}).get("seviyeler") or []
    L.append(f"* Destek: {', '.join(f'{f(p)} ({k})' for r, p, k in sv if r == 'destek') or YOK}")
    L.append(f"* Direnç: {', '.join(f'{f(p)} ({k})' for r, p, k in sv if r == 'direnç') or 'yakında güçlü direnç yok'}")
    L.append("* Giriş, stop ve hedef yalnızca motor AL/SAT verdiğinde yukarıda yazılır. "
             "Net zarar, nakit akışı bozulması veya borç artışı haberi her teknik planı bozar.")
    L.append("")
    L.append("#### 6. TRADER ANALİZİ (grafik okuma, tarif amaçlı)")
    try:
        import trader
        L += trader.rapor_satirlari(trader.analiz(v["hist"]))
    except Exception as e:
        L.append(f"* Trader analizi üretilemedi: {e}")
    L.append("")
    L.append("#### 7. KURUMSAL TEKNİK RAPOR (rejim, çok ekollü görünüm, senaryolar, eksik veri, backtest hipotezi)")
    try:
        import kanit
        import kurumsal_rapor
        from gostergeler import gostergeler as _g
        h5 = yf.Ticker(sembol).history(period="5y", auto_adjust=True)
        h5 = h5[h5["Close"].notna()]
        e5 = yf.Ticker("XU100.IS" if sembol.endswith(".IS") else "^GSPC").history(period="5y", auto_adjust=True)
        d5 = _g(h5)
        md = kurumsal_rapor.uret(sembol, d5, e5 if len(e5) else None, kanit_satirlari=kanit.kanit_seridi(sembol, d5, mk))
        L += [x.replace("#### ", "##### ") for x in md.splitlines()[2:]]   # başlık ve veri satırı üstte zaten var
    except Exception as e:
        L.append(f"* Kurumsal rapor üretilemedi: {e}")
    L.append("")
    L.append("UYARI: Bu çıktı kural tabanlı bir tarama aracıdır; haber, sektör ve yönetim kalitesini görmez. "
             "Yatırım tavsiyesi değildir. Karar vermeden önce şirket açıklamalarını (KAP/SEC) ve güncel haberleri kontrol et.")
    return "\n".join(L)


if __name__ == "__main__":
    sembol = (sys.argv[1] if len(sys.argv) > 1 else input("Sembol (örn. AAPL, THYAO.IS, BTC-USD): ")).strip().upper()
    cikti = rapor(sembol, veri_topla(sembol))
    print(cikti)
    dosya = f"rapor_{sembol.replace('.', '_')}.md"
    with open(dosya, "w", encoding="utf-8") as fh:
        fh.write(cikti)
    print(f"\n[Rapor kaydedildi: {dosya}]")
