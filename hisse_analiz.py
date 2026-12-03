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

YOK = "Güncel veri doğrulanamadı"


# ---------- yardımcılar ----------
def ok(x):
    return x is not None and not (isinstance(x, float) and np.isnan(x))


def f(x, d=2, suffix=""):
    return f"{x:,.{d}f}{suffix}" if ok(x) else YOK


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
    t = yf.Ticker(sembol)
    hist = guvenli(lambda: t.history(period="1y"))
    if hist is None or hist.empty:
        raise SystemExit(f"'{sembol}' için fiyat verisi bulunamadı. Sembolü kontrol et.")
    return {
        "info": guvenli(lambda: t.info) or {},
        "hist": hist,
        "fin": guvenli(lambda: t.financials),
        "bs": guvenli(lambda: t.balance_sheet),
        "cf": guvenli(lambda: t.cashflow),
    }


def teknik(hist):
    c, h, l = hist["Close"], hist["High"], hist["Low"]
    fiyat = float(c.iloc[-1])
    d = c.diff()
    rs = d.clip(lower=0).rolling(14).mean() / (-d.clip(upper=0)).rolling(14).mean()
    rsi = float((100 - 100 / (1 + rs)).iloc[-1])
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    return {
        "fiyat": fiyat,
        "sma50": float(c.rolling(50).mean().iloc[-1]) if len(c) >= 50 else None,
        "sma200": float(c.rolling(200).mean().iloc[-1]) if len(c) >= 200 else None,
        "rsi": rsi if ok(rsi) else None,
        "atr": float(tr.rolling(14).mean().iloc[-1]),
        "low20": float(l.tail(20).min()), "high20": float(h.tail(20).max()),
        "low60": float(l.tail(60).min()), "high60": float(h.tail(60).max()),
        "low52": float(l.min()), "high52": float(h.max()),
    }


def temel(v):
    fin, bs, cf, info = v["fin"], v["bs"], v["cf"], v["info"]
    m = {}
    rev0 = val(fin, ["Total Revenue", "Operating Revenue"], 0)
    rev1 = val(fin, ["Total Revenue", "Operating Revenue"], 1)
    gp0, gp1 = val(fin, ["Gross Profit"], 0), val(fin, ["Gross Profit"], 1)
    ni0, ni1 = val(fin, ["Net Income", "Net Income Common Stockholders"], 0), val(
        fin, ["Net Income", "Net Income Common Stockholders"], 1)
    ebitda = val(fin, ["EBITDA", "Normalized EBITDA"], 0)

    ocf = val(cf, ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"], 0)
    capex = val(cf, ["Capital Expenditure"], 0)
    fcf = val(cf, ["Free Cash Flow"], 0)
    if fcf is None and ok(ocf) and ok(capex):
        fcf = ocf + capex  # capex genelde negatif gelir

    debt = val(bs, ["Total Debt"], 0)
    cash = val(bs, ["Cash And Cash Equivalents",
                    "Cash Cash Equivalents And Short Term Investments"], 0)
    netdebt = val(bs, ["Net Debt"], 0)
    if netdebt is None and ok(debt) and ok(cash):
        netdebt = debt - cash

    inv_g = growth(val(bs, ["Inventory"], 0), val(bs, ["Inventory"], 1))
    rec_g = growth(val(bs, ["Accounts Receivable", "Receivables"], 0),
                   val(bs, ["Accounts Receivable", "Receivables"], 1))

    gm0, gm1 = ratio(gp0, rev0), ratio(gp1, rev1)
    nm0, nm1 = ratio(ni0, rev0), ratio(ni1, rev1)
    m.update(
        pe=info.get("trailingPE"), fpe=info.get("forwardPE"),
        ev_ebitda=info.get("enterpriseToEbitda"), pb=info.get("priceToBook"),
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
def bayraklar(m, t):
    r = []
    if m["ni"] is not None and m["ni"] < 0:
        r.append(("KRİTİK", f"Son yıl net zarar: {f(m['ni'], 0)}"))
    if m["fcf"] is not None and m["fcf"] < 0 and (m["rev_g"] or 0) > 0:
        r.append(("KRİTİK", f"Gelir %{(m['rev_g'] or 0) * 100:.1f} büyürken serbest nakit akışı negatif ({f(m['fcf'], 0)})"))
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


def sinyal(skor, flags, rsi):
    kritik = sum(1 for s, _ in flags if s == "KRİTİK")
    if skor is None:
        return "İZLE / TUT"
    if rsi and rsi > 78:
        return "KÂR AL"
    if skor >= 80 and kritik == 0:
        return "GÜÇLÜ AL"
    if skor >= 65 and kritik == 0:
        return "KADEMELİ AL"
    if skor >= 45:
        return "İZLE / TUT"
    return "UZAK DUR"


# ---------- rapor ----------
def rapor(sembol, v):
    info, t = v["info"], teknik(v["hist"])
    m = temel(v)
    skor, bilesen, maks = puanla(m, t)
    flags = bayraklar(m, t)
    sig = sinyal(skor, flags, t["rsi"])
    para = info.get("currency", "")
    ad = info.get("longName") or info.get("shortName") or sembol
    fiyat, atr = t["fiyat"], t["atr"]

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

    z1 = (t["low20"], t["low20"] + atr)
    z2 = (t["low60"], t["low60"] + atr)
    stop = t["low60"] - 1.5 * atr
    destek = sorted({round(x, 2) for x in [t["sma200"], t["sma50"], t["low20"], t["low60"], t["low52"]]
                     if x and x < fiyat}, reverse=True)
    direnc = sorted({round(x, 2) for x in [t["high20"], t["high60"], t["high52"]] if x > fiyat * 1.001})

    L = []
    L.append(f"RAPOR TARİHİ: {datetime.now():%d.%m.%Y %H:%M}  |  Veri: yfinance (gecikmeli olabilir)")
    L.append("")
    L.append("#### 1. YÖNETİCİ ÖZETİ & KARAR TABLOSU")
    L.append(f"* Varlık / Sembol: {ad} ({sembol})")
    L.append(f"* Güncel Fiyat: {f(fiyat)} {para}")
    kapsam = f"{sum(x[2] for x in bilesen)}/100 puanlık veri kapsamı" if bilesen else "veri yok"
    L.append(f"* Yatırım Kalite Skoru: {skor if skor is not None else YOK} / 100  ({kapsam})")
    L.append(f"* Net Sinyal (mekanik): {sig}")
    L.append(f"* Özet: Skor {skor}, {sum(1 for s, _ in flags if s == 'KRİTİK')} kritik / "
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
    L.append("#### 5. ALIM / SATIM VE RİSK YÖNETİMİ PLANI (mekanik seviyeler)")
    L.append(f"* 1. Kademe bölgesi: {f(z1[0])} – {f(z1[1])} (20 günlük dip + 1 ATR)")
    L.append(f"* 2. Kademe bölgesi: {f(z2[0])} – {f(z2[1])} (60 günlük dip + 1 ATR)")
    L.append(f"* Destek seviyeleri: {', '.join(map(str, destek)) or YOK}")
    L.append(f"* Direnç / hedef seviyeleri: {', '.join(map(str, direnc)) or 'Fiyat 52 hafta zirvesinde, üstte direnç yok'}")
    L.append(f"* Stop-Loss / Tez İptal: {f(stop)} altında kapanış (60 günlük dip - 1.5 ATR). "
             "Ayrıca net zarar, nakit akışı bozulması veya borç artışı haberi tezi bozar.")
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
