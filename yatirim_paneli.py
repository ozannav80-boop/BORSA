"""Yatırım Paneli: teknik analiz + temel analiz + geriye dönük test + risk hesabı + kalite skorları/DCF duyarlılık/sektör + PDF rapor + portföy
+ Aşama 4: keskin (ulaşılabilir) alım/satım bölgeleri, VİOP uygunluk/kontrat/hedge, tarayıcı + piyasa genişliği, reel/dolar getiri, veri kontrolü, kanıt düzeyi.

Kurulum:  pip install streamlit plotly yfinance pandas numpy reportlab
Çalıştır: python -m streamlit run yatirim_paneli.py
Tema: aynı klasördeki .streamlit/config.toml koyu temayı açar (grafik için internet gerekir: TradingView Lightweight Charts, CDN).
(hisse_analiz.py dosyası bu dosyayla AYNI klasörde olmalı)

Yatırım tavsiyesi değildir. Geçmiş performans gelecek garantisi değildir.
"""
import csv
import re
from datetime import datetime
from decimal import Decimal as Dc
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import yfinance as yf
from plotly.subplots import make_subplots

import hisse_analiz as ha


# ======================= GÖSTERGELER =======================
def rsi(c, n=14):
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn)


def macd(c):
    line = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    sig = line.ewm(span=9, adjust=False).mean()
    return line, sig, line - sig


def atr(d, n=14):
    c = d["Close"]
    tr = pd.concat([d["High"] - d["Low"], (d["High"] - c.shift()).abs(),
                    (d["Low"] - c.shift()).abs()], axis=1).max(axis=1)
    return tr.rolling(n).mean()


def _tr(d):
    c = d["Close"]
    return pd.concat([d["High"] - d["Low"], (d["High"] - c.shift()).abs(),
                      (d["Low"] - c.shift()).abs()], axis=1).max(axis=1)


def stoch(d, n=14):
    alt, ust = d["Low"].rolling(n).min(), d["High"].rolling(n).max()
    k = ((d["Close"] - alt) / (ust - alt).replace(0, np.nan) * 100).rolling(3).mean()
    return k, k.rolling(3).mean()


def adx(d, n=14):
    yukari, asagi = d["High"].diff(), -d["Low"].diff()
    pdm = pd.Series(np.where((yukari > asagi) & (yukari > 0), yukari, 0.0), index=d.index)
    mdm = pd.Series(np.where((asagi > yukari) & (asagi > 0), asagi, 0.0), index=d.index)
    a = _tr(d).ewm(alpha=1 / n, adjust=False).mean()
    pdi = 100 * pdm.ewm(alpha=1 / n, adjust=False).mean() / a
    mdi = 100 * mdm.ewm(alpha=1 / n, adjust=False).mean() / a
    dx = 100 * (pdi - mdi).abs() / (pdi + mdi).replace(0, np.nan)
    return dx.ewm(alpha=1 / n, adjust=False).mean(), pdi, mdi


def obv(d):
    return (np.sign(d["Close"].diff()).fillna(0) * d["Volume"]).cumsum()


def gostergeler(df):
    d = df.copy()
    c = d["Close"]
    for n in (20, 50, 100, 200):
        d[f"SMA{n}"] = c.rolling(n).mean()
    std = c.rolling(20).std()
    d["BBu"], d["BBl"] = d["SMA20"] + 2 * std, d["SMA20"] - 2 * std
    d["RSI"] = rsi(c)
    d["MACD"], d["MACDs"], d["MACDh"] = macd(c)
    d["ATR"] = atr(d)
    d["STK"], d["STD"] = stoch(d)
    d["ADX"], d["PDI"], d["MDI"] = adx(d)
    d["OBV"] = obv(d)
    v_ = d["Volume"]
    d["HACIM_ORT"] = v_.rolling(20).mean()
    ust = c > d["High"].shift(1).rolling(20).max()
    alt = c < d["Low"].shift(1).rolling(20).min()
    d["KUST"] = ust & ~ust.shift(1, fill_value=False)      # 20 günlük zirve üstü ilk kapanış
    d["KALT"] = alt & ~alt.shift(1, fill_value=False)      # 20 günlük dip altı ilk kapanış
    d["KTEYIT"] = (v_ > 1.5 * d["HACIM_ORT"].shift(1)) & (v_ > 0)   # hacim teyidi
    return d


def teknik_skor(d):
    """0-100 arası trend/momentum/risk puanı ve gerekçeleri."""
    s, puan, neden = d.iloc[-1], 0, []

    def kontrol(sart, p, iyi, kotu):
        nonlocal puan
        if sart:
            puan += p
            neden.append(("+", iyi))
        else:
            neden.append(("-", kotu))

    kontrol(pd.notna(s["SMA200"]) and s["Close"] > s["SMA200"], 25,
            "Fiyat 200 günlük ortalamanın üstünde", "Fiyat 200 günlük ortalamanın altında (veya veri yetersiz)")
    kontrol(pd.notna(s["SMA200"]) and s["SMA50"] > s["SMA200"], 15,
            "SMA50 > SMA200 (uzun vadeli trend yukarı)", "SMA50 < SMA200 (uzun vadeli trend zayıf)")
    kontrol(pd.notna(s["SMA50"]) and s["Close"] > s["SMA50"], 10,
            "Fiyat 50 günlük ortalamanın üstünde", "Fiyat 50 günlük ortalamanın altında")
    r = s["RSI"]
    if 40 <= r <= 65:
        puan += 15
        neden.append(("+", f"RSI {r:.0f}: sağlıklı bölgede"))
    elif 65 < r <= 75:
        puan += 8
        neden.append(("-", f"RSI {r:.0f}: yüksek, aşırı alıma yaklaşıyor"))
    elif r < 30:
        puan += 8
        neden.append(("-", f"RSI {r:.0f}: aşırı satım (tepki gelebilir ama düşüş sürebilir)"))
    else:
        puan += 4
        neden.append(("-", f"RSI {r:.0f}: ideal bölgenin dışında"))
    kontrol(s["MACDh"] > 0, 10, "MACD histogramı pozitif (momentum yukarı)", "MACD histogramı negatif")
    kontrol(len(d) > 6 and s["MACDh"] > d["MACDh"].iloc[-6], 5,
            "Momentum son 5 günde güçleniyor", "Momentum son 5 günde zayıflıyor")
    atrp = s["ATR"] / s["Close"] * 100
    p = 20 if atrp <= 2 else 14 if atrp <= 4 else 8 if atrp <= 7 else 3
    puan += p
    neden.append(("+" if p >= 14 else "-", f"Günlük ortalama oynaklık (ATR) fiyatın %{atrp:.1f}'i"))
    return puan, neden


def etiket(p):
    return "GÜÇLÜ" if p >= 75 else "OLUMLU" if p >= 55 else "NÖTR" if p >= 40 else "ZAYIF"


# ======================= TEKNİK YORUM =======================
def fp(x):
    return f"{x:,.2f}"


def swing_noktalari(d, n=5):
    """Sağında ve solunda n mum boyunca en yüksek/en düşük olan teyitli tepe ve dipler."""
    h, l = d["High"], d["Low"]
    ph = h[h == h.rolling(2 * n + 1, center=True).max()].dropna()
    pl = l[l == l.rolling(2 * n + 1, center=True).min()].dropna()
    return ph, pl


def seviye_kumele(fiyatlar, tol):
    """Birbirine yakın tepe/dipleri tek bir destek-direnç bölgesinde toplar. [ortalama, temas sayısı]"""
    kume = []
    for p in sorted(fiyatlar):
        if kume and abs(p - kume[-1][0]) <= tol:
            ort, n = kume[-1]
            kume[-1] = [(ort * n + p) / (n + 1), n + 1]
        else:
            kume.append([p, 1])
    return kume


def fibonacci(d, bakis=180):
    x = d.tail(bakis)
    hi, lo = float(x["High"].max()), float(x["Low"].min())
    rng = hi - lo
    if rng <= 0:
        return None
    yukari = x["Low"].idxmin() < x["High"].idxmax()  # önce dip, sonra tepe: yükseliş dalgası
    oranlar = (0.236, 0.382, 0.5, 0.618, 0.786)
    if yukari:
        seviye = {r: hi - r * rng for r in oranlar}
        hedef = {1.272: lo + 1.272 * rng, 1.618: lo + 1.618 * rng}
    else:
        seviye = {r: lo + r * rng for r in oranlar}
        hedef = {1.272: hi - 1.272 * rng, 1.618: hi - 1.618 * rng}
    return {"yukari": yukari, "hi": hi, "lo": lo, "seviye": seviye, "hedef": hedef}


def fib_retr(fib, fiyat):
    rng = fib["hi"] - fib["lo"]
    return (fib["hi"] - fiyat) / rng if fib["yukari"] else (fiyat - fib["lo"]) / rng


def mum_formasyonlari(d):
    a, b = d.iloc[-2], d.iloc[-1]
    gov = abs(b["Close"] - b["Open"])
    aralik = b["High"] - b["Low"]
    alt = min(b["Open"], b["Close"]) - b["Low"]
    ust = b["High"] - max(b["Open"], b["Close"])
    asagida = b["Close"] < d["SMA20"].iloc[-1]
    out = []
    if aralik > 0:
        if gov / aralik < 0.1:
            out.append((0, "Doji: alıcı-satıcı dengede, kararsızlık (yön için sonraki muma bak)"))
        elif alt >= 2 * gov and ust <= 0.25 * aralik and asagida:
            out.append((1, "Çekiç mum: düşüşte alt iğne uzun, alıcılar karşılık vermiş"))
        elif ust >= 2 * gov and alt <= 0.25 * aralik and not asagida:
            out.append((-1, "Kayan yıldız: yükselişte üst iğne uzun, satıcılar karşılık vermiş"))
    if a["Close"] < a["Open"] and b["Close"] > b["Open"] and b["Close"] >= a["Open"] and b["Open"] <= a["Close"]:
        out.append((1, "Yükseliş yutan mum: dünkü kırmızı mumu yeşil mum yutmuş"))
    if a["Close"] > a["Open"] and b["Close"] < b["Open"] and b["Open"] >= a["Close"] and b["Close"] <= a["Open"]:
        out.append((-1, "Düşüş yutan mum: dünkü yeşil mumu kırmızı mum yutmuş"))
    return out


def uyumsuzluk(d, n=5, bakis=90):
    x = d.tail(bakis + n)
    ph, pl = swing_noktalari(x, n)
    out = []
    if len(pl) >= 2:
        a, b = pl.index[-2], pl.index[-1]
        if pl[b] < pl[a] and x.loc[b, "RSI"] > x.loc[a, "RSI"]:
            out.append((1, "Pozitif uyumsuzluk: fiyat daha düşük dip yaparken RSI daha yüksek dip yaptı (satış baskısı zayıflıyor olabilir)"))
    if len(ph) >= 2:
        a, b = ph.index[-2], ph.index[-1]
        if ph[b] > ph[a] and x.loc[b, "RSI"] < x.loc[a, "RSI"]:
            out.append((-1, "Negatif uyumsuzluk: fiyat daha yüksek tepe yaparken RSI daha düşük tepe yaptı (yükseliş yoruluyor olabilir)"))
    return out


def kirilim_tara(d, kumeler):
    c = d["Close"].tail(6)
    vol = d["Volume"]
    ort = vol.tail(21).iloc[:-1].mean()
    var_hacim = vol.tail(60).sum() > 0 and ort > 0
    onay = var_hacim and vol.tail(3).max() > 1.5 * ort
    out = []
    yakin = sorted(kumeler, key=lambda k: abs(k[0] - c.iloc[-1]))[:6]
    for fiyat, _ in yakin:
        if c.iloc[0] < fiyat <= c.iloc[-1]:
            not_ = "hacim onaylı" if onay else ("hacim onayı zayıf, sahte kırılım riski" if var_hacim else "hacim verisi yok")
            out.append((1, f"{fp(fiyat)} seviyesi son günlerde yukarı kırıldı ({not_})"))
        elif c.iloc[0] > fiyat >= c.iloc[-1]:
            not_ = "hacim onaylı" if onay else ("hacim onayı zayıf" if var_hacim else "hacim verisi yok")
            out.append((-1, f"{fp(fiyat)} seviyesi son günlerde aşağı kırıldı ({not_})"))
    return out[:2]


def teknik_analiz(d):
    """Tüm göstergeleri bir analist gibi okuyup yorumlar. Tavsiye değil, mekanik okumadır."""
    if len(d) < 60:
        return None
    s = d.iloc[-1]
    fiyat = float(s["Close"])
    a = float(s["ATR"]) if pd.notna(s["ATR"]) and s["ATR"] > 0 else fiyat * 0.02
    oylar = []

    def oy(ad, yon, metin):
        oylar.append((ad, yon, metin))

    # --- trend ---
    s20, s50, s200 = s["SMA20"], s["SMA50"], s["SMA200"]
    if pd.notna(s200):
        if fiyat > s200 and s50 > s200:
            oy("Uzun vadeli trend", 1, f"Fiyat SMA200'ün ({fp(s200)}) üstünde ve SMA50 > SMA200")
        elif fiyat < s200 and s50 < s200:
            oy("Uzun vadeli trend", -1, f"Fiyat SMA200'ün ({fp(s200)}) altında ve SMA50 < SMA200")
        else:
            oy("Uzun vadeli trend", 0, "Ortalamalar karışık: uzun vadeli yön net değil")
    else:
        oy("Uzun vadeli trend", 0, "SMA200 için veri yetersiz")
    oy("Kısa vadeli trend", 1 if fiyat > s20 else -1,
       f"Fiyat SMA20'nin ({fp(s20)}) {'üstünde' if fiyat > s20 else 'altında'}")

    # --- trend gücü ---
    ax, pdi, mdi = s["ADX"], s["PDI"], s["MDI"]
    if pd.notna(ax):
        if ax >= 25:
            oy("ADX (trend gücü)", 1 if pdi > mdi else -1,
               f"ADX {ax:.0f}: trend güçlü, yön {'yukarı' if pdi > mdi else 'aşağı'} (+DI {pdi:.0f} / -DI {mdi:.0f})")
        elif ax < 20:
            oy("ADX (trend gücü)", 0, f"ADX {ax:.0f}: piyasa yatay; trend göstergeleri yanıltabilir, destek-direnç daha belirleyici")
        else:
            oy("ADX (trend gücü)", 0, f"ADX {ax:.0f}: trend oluşum aşamasında")

    # --- momentum ---
    r = s["RSI"]
    if r > 70:
        oy("RSI", -1, f"RSI {r:.0f}: aşırı alım; güçlü trendde uzun kalabilir ama yeni alım için risk artar")
    elif r >= 55:
        oy("RSI", 1, f"RSI {r:.0f}: yükseliş momentumu sağlıklı")
    elif r >= 45:
        oy("RSI", 0, f"RSI {r:.0f}: nötr bölge")
    elif r >= 30:
        oy("RSI", -1, f"RSI {r:.0f}: zayıf momentum")
    else:
        oy("RSI", 1, f"RSI {r:.0f}: aşırı satım; tepki gelebilir ama düşüş sürebilir")
    oy("MACD", 1 if s["MACD"] > s["MACDs"] else -1,
       f"MACD sinyal çizgisinin {'üstünde' if s['MACD'] > s['MACDs'] else 'altında'}, "
       f"sıfır çizgisinin {'üstünde' if s['MACD'] > 0 else 'altında'}")
    k, dd = s["STK"], s["STD"]
    if pd.notna(k):
        if k > 80:
            oy("Stokastik", -1, f"%K {k:.0f}: aşırı alım bölgesi")
        elif k < 20:
            oy("Stokastik", 1, f"%K {k:.0f}: aşırı satım bölgesi")
        else:
            oy("Stokastik", 1 if k > dd else -1, f"%K {k:.0f}, %D {dd:.0f}: %K, %D'nin {'üstünde' if k > dd else 'altında'}")

    # --- volatilite ---
    bw = s["BBu"] - s["BBl"]
    pb = (fiyat - s["BBl"]) / bw if bw > 0 else 0.5
    genislik = (d["BBu"] - d["BBl"]) / d["SMA20"]
    sikisma = pd.notna(genislik.iloc[-1]) and genislik.iloc[-1] <= genislik.tail(120).quantile(0.2)
    ek = " Bantlar son dönemin en dar seviyelerinde: sert bir hareket yaklaşıyor olabilir (yönü belli değil)." if sikisma else ""
    if pb > 1:
        oy("Bollinger", -1, f"Fiyat üst bandın dışında: aşırı uzamış, geri çekilme riski.{ek}")
    elif pb < 0:
        oy("Bollinger", 1, f"Fiyat alt bandın dışında: aşırı düşmüş, tepki ihtimali.{ek}")
    else:
        oy("Bollinger", 0, f"Fiyat bant içinde (konum %{pb * 100:.0f}).{ek}")

    # --- hacim ---
    if d["Volume"].tail(60).sum() > 0:
        od, fd = np.sign(d["OBV"].iloc[-1] - d["OBV"].iloc[-21]), np.sign(fiyat - d["Close"].iloc[-21])
        if od > 0:
            oy("Hacim (OBV)", 1, "OBV yükseliyor" + (": fiyat düşerken para girişi var, olası birikim" if fd < 0 else ": fiyat hareketine hacim eşlik ediyor"))
        elif od < 0:
            oy("Hacim (OBV)", -1, "OBV düşüyor" + (": fiyat yükselirken katılım zayıf, uyarı" if fd > 0 else ": satış hacmi baskın"))
        else:
            oy("Hacim (OBV)", 0, "OBV yatay")

    # --- destek / direnç ---
    ph, pl = swing_noktalari(d.tail(250))
    kumeler = seviye_kumele(list(ph.values) + list(pl.values), 0.8 * a)
    destek_genis, direnc_genis = en_guclu_seviyeler(kumeler, fiyat)
    # Aşama 4: keskin (ulaşılabilir) seviye motoru. Alım/satım planları artık yalnızca bu vadede fiyatın gelme
    # olasılığı yeterli olan, birden çok yöntemin kesiştiği dar bölgelerden kurulur. Eski geniş seçim 'destek_genis'te durur.
    motor = ha.guvenli(lambda: keskin_seviyeler(d, a, fiyat, kumeler))
    if motor:
        destek = [[z["merkez"], z["temas"], z] for z in motor["al"]]
        direnc = [[z["merkez"], z["temas"], z] for z in motor["sat"]]
    else:
        destek, direnc = destek_genis, direnc_genis
    kalite = {}
    for k_ in list(destek) + list(direnc):
        q_ = ha.guvenli(lambda k_=k_: seviye_kalitesi(d, k_[0], a))
        if q_:
            kalite[round(float(k_[0]), 6)] = q_
            k_[1] = max(int(k_[1]), int(q_["n"]))

    def _kq(k_):
        q_ = kalite.get(round(float(k_[0]), 6))
        return f" (K{q_['puan']})" if q_ else ""

    # --- Fibonacci ---
    fib = fibonacci(d)
    if fib:
        retr = fib_retr(fib, fiyat)
        yon_ad = "yükseliş" if fib["yukari"] else "düşüş"
        if fib["yukari"]:
            if retr < 0:
                oy("Fibonacci", 1, f"Fiyat son yükseliş dalgasının zirvesini ({fp(fib['hi'])}) aşmış: yeni zirve bölgesi")
            elif 0.382 <= retr <= 0.618:
                oy("Fibonacci", 1, f"Yükseliş dalgasının %{retr * 100:.0f}'i geri alınmış: klasik düzeltme bölgesi (%38-62), trend yönünde toparlanma beklenebilir")
            elif retr > 0.786:
                oy("Fibonacci", -1, f"Yükseliş dalgasının %{retr * 100:.0f}'i geri alınmış: derin düzeltme, yükseliş yapısı bozuluyor olabilir")
            else:
                oy("Fibonacci", 0, f"Yükseliş dalgasının %{retr * 100:.0f}'i geri alınmış: belirleyici bir bölgede değil")
        else:
            if retr < 0:
                oy("Fibonacci", -1, f"Fiyat son düşüş dalgasının dibini ({fp(fib['lo'])}) kırmış: yeni dip bölgesi")
            elif 0.382 <= retr <= 0.618:
                oy("Fibonacci", -1, f"Düşüş dalgasının %{retr * 100:.0f}'i telafi edilmiş: tepki yükselişinin direnç bölgesi (%38-62)")
            elif retr > 0.786:
                oy("Fibonacci", 1, f"Düşüş dalgasının %{retr * 100:.0f}'i telafi edilmiş: trend dönüyor olabilir")
            else:
                oy("Fibonacci", 0, f"Düşüş dalgasının %{retr * 100:.0f}'i telafi edilmiş: belirleyici bir bölgede değil")
        fib["retr"], fib["yon_ad"] = retr, yon_ad

    # --- formasyon, uyumsuzluk, kırılım ---
    mumlar = mum_formasyonlari(d)
    for y, m in mumlar:
        oy("Mum formasyonu", y, m)
    for y, m in uyumsuzluk(d):
        oy("RSI uyumsuzluğu", y, m)
    for u in [u for u in uyumsuzluk_listesi(d) if u["gosterge"] == "MACD"
              and len(d) - 1 - d.index.get_loc(u["t2"]) <= 20][-1:]:
        oy("MACD uyumsuzluğu", u["yon"],
           "Fiyat daha düşük dip yaparken MACD daha yüksek dip yaptı (satış ivmesi zayıflıyor olabilir)" if u["yon"] > 0
           else "Fiyat daha yüksek tepe yaparken MACD daha düşük tepe yaptı (yükseliş ivmesi zayıflıyor olabilir)")
    for y, m in kirilim_tara(d, kumeler):
        oy("Kırılım", y, m)

    # --- sonuç ---
    yuk = sum(1 for o in oylar if o[1] > 0)
    asg = sum(1 for o in oylar if o[1] < 0)
    nt = len(oylar) - yuk - asg
    if yuk > asg + 2:
        genel = "Teknik tablo ağırlıklı olarak olumlu"
    elif asg > yuk + 2:
        genel = "Teknik tablo ağırlıklı olarak olumsuz"
    else:
        genel = "Teknik tablo karışık: göstergeler birbirini doğrulamıyor"
    ozet = [f"{genel} ({yuk} olumlu, {asg} olumsuz, {nt} nötr sinyal)."]
    ks, kr = (destek[0][0] if destek else None), (direnc[0][0] if direnc else None)
    if ks and kr:
        ozet.append(f"Fiyat {fp(ks)} desteği ile {fp(kr)} direnci arasında: desteğe %{(fiyat - ks) / fiyat * 100:.1f}, "
                    f"dirence %{(kr - fiyat) / fiyat * 100:.1f} uzaklıkta.")
    elif ks:
        ozet.append(f"Üstte bu vadede ulaşılabilir bir direnç görünmüyor; en yakın gerçekçi destek {fp(ks)}.")
    elif kr:
        ozet.append(f"Altta bu vadede ulaşılabilir (gerçekçi) bir destek görünmüyor; en yakın direnç {fp(kr)}.")
    cel = [o[0] for o in oylar if o[1] != 0 and o[0] in ("Uzun vadeli trend", "ADX (trend gücü)", "RSI", "MACD")]
    ozet.append("Trend göstergeleri ile momentum göstergeleri aynı yönde." if
                len({o[1] for o in oylar if o[0] in ("Uzun vadeli trend", "RSI", "MACD") and o[1] != 0}) <= 1 and cel
                else "Trend ile momentum göstergeleri farklı yönlere işaret ediyor: bu genelde trendin yorulduğu ya da dönüşün başladığı dönemlerde görülür.")

    senaryolar = []
    if kr:
        hdf = direnc[1][0] if len(direnc) > 1 else (list(fib["hedef"].values())[0] if fib and fib["hedef"] and list(fib["hedef"].values())[0] > fiyat else None)
        senaryolar.append(("+", f"{fp(kr)} üzerinde, tercihen hacimle gelen bir günlük kapanış yukarı kırılım sayılır"
                           + (f"; bir sonraki durak {fp(hdf)}." if hdf else ".")))
    else:
        senaryolar.append(("+", "Üstte tarihsel direnç yok; yükseliş sürerse hedefi trend takibiyle (örn. SMA20 altı kapanışa kadar) yönetmek gerekir."))
    if ks:
        hdf = destek[1][0] if len(destek) > 1 else None
        senaryolar.append(("-", f"{fp(ks)} altında günlük kapanış desteğin kırıldığını gösterir"
                           + (f"; bir sonraki durak {fp(hdf)}." if hdf else "; altında yakın destek yok, düşüş hızlanabilir.")))
    gs = [(k[0], f"Destek {fp(k[0])}{_kq(k)}", "green") for k in destek[:3]] + [(k[0], f"Direnç {fp(k[0])}{_kq(k)}", "red") for k in direnc[:3]]
    if fib:
        gs += [(fib["seviye"][r], f"Fib {r}", "orange") for r in (0.382, 0.5, 0.618)]
    tum_d = sorted({round(float(k[0]), 6): k for k in list(destek) + list(destek_genis)}.values(), key=lambda k: -k[0])
    tum_r = sorted({round(float(k[0]), 6): k for k in list(direnc) + list(direnc_genis)}.values(), key=lambda k: k[0])
    sonuc = dict(fiyat=fiyat, atr=a, oylar=oylar, yuk=yuk, asg=asg, nt=nt, destek=destek[:3], direnc=direnc[:3],
                 destek_tum=tum_d, direnc_tum=tum_r, fib=fib, ozet=ozet, senaryolar=senaryolar, grafik=gs)
    sonuc["kalite"] = kalite
    sonuc["keskin"], sonuc["destek_genis"], sonuc["direnc_genis"] = motor, destek_genis, direnc_genis
    sonuc["kanit_denge"] = kanit_dengesi(oylar)
    sonuc["yapi"] = ha.guvenli(lambda: piyasa_yapisi(d, a))
    sonuc["likidite"] = ha.guvenli(lambda: likidite_analizi(d, a))
    sonuc["formasyonlar"] = ha.guvenli(lambda: formasyon_baglami(d, sonuc, a)) or []
    return sonuc


def plan_degerlendir(an, giris, stop, hedef):
    """Kullanıcının planladığı giriş/stop/hedefi teknik seviyelere göre değerlendirir."""
    a = an["atr"]
    if stop >= giris:
        return [("❌", "Stop, giriş fiyatının altında olmalı.")]
    out, risk = [], giris - stop
    if risk < a:
        out.append(("⚠️", f"Stop yalnızca {risk / a:.1f} ATR uzakta: normal günlük dalgalanmayla tetiklenebilir."))
    elif risk > 4 * a:
        out.append(("⚠️", f"Stop {risk / a:.1f} ATR uzakta: geniş; pozisyon boyutunu küçük tutmak gerekir."))
    else:
        out.append(("✅", f"Stop mesafesi {risk / a:.1f} ATR: makul."))
    alt = [k[0] for k in an["destek_tum"] if k[0] <= giris * 1.002]
    if alt:
        s1 = max(alt)
        uzak = (giris - s1) / a
        if uzak <= 1:
            out.append(("✅", f"Giriş {fp(s1)} desteğine yakın ({uzak:.1f} ATR): destekten alım klasik bir yaklaşımdır."))
        elif uzak > 3:
            out.append(("⚠️", f"Giriş en yakın destekten ({fp(s1)}) {uzak:.1f} ATR yukarıda: destek uzak, arada boşluk var."))
        if stop < s1 - 0.25 * a:
            out.append(("✅", f"Stop, {fp(s1)} desteğinin altında: destek kırılırsa çıkış mantıklı bir yerleşim."))
        else:
            out.append(("⚠️", f"Stop, {fp(s1)} desteğinin üstünde ya da çok yakınında: destek kırılmadan stop olabilirsin."))
    else:
        out.append(("⚠️", "Girişin altında teyitli destek bulunamadı: stop'u dayandıracak teknik bir seviye yok."))
    ust = [k[0] for k in an["direnc_tum"] if k[0] > giris * 1.002]
    if ust:
        r1 = min(ust)
        if (r1 - giris) / a < 1:
            out.append(("⚠️", f"Giriş {fp(r1)} direncine {(r1 - giris) / a:.1f} ATR yakın: yukarı alan dar, kırılım beklenmeli."))
        if hedef > r1:
            out.append(("⚠️", f"Hedef ({fp(hedef)}), {fp(r1)} direncinin ötesinde: önce o direncin aşılması gerekir."))
    if hedef > giris:
        rr = (hedef - giris) / risk
        out.append(("✅" if rr >= 2 else "⚠️" if rr >= 1 else "❌", f"Risk/ödül {rr:.2f}: " + (
            "iyi" if rr >= 2 else "idare eder, hedef ve stop gözden geçirilebilir" if rr >= 1 else "kazanç beklentisi kayıptan küçük")))
    fib = an["fib"]
    if fib:
        rg = fib_retr(fib, giris)
        if fib["yukari"] and 0.382 <= rg <= 0.618:
            out.append(("✅", f"Giriş, yükseliş dalgasının %{rg * 100:.0f} düzeltme bölgesinde (Fibonacci %38-62)."))
        elif fib["yukari"] and rg > 0.786:
            out.append(("⚠️", f"Giriş, yükseliş dalgasının %{rg * 100:.0f}'ini geri almış bölgede: derin düzeltme, yapı zayıf."))
    uzun = next((o for o in an["oylar"] if o[0] == "Uzun vadeli trend"), None)
    if uzun and uzun[1] < 0:
        out.append(("⚠️", "Uzun vadeli trend aşağı yönlü: bu alım trende karşı, daha sıkı risk yönetimi gerekir."))
    elif uzun and uzun[1] > 0:
        out.append(("✅", "Uzun vadeli trend yukarı yönlü: alım trendle uyumlu."))
    if an.get("likidite"):
        simge, metin, _ = stop_degerlendir(stop, giris, a, an, an["likidite"])
        out.append((simge, "Stop avı kontrolü: " + metin))
    return out


# ======================= HABER, BİLANÇO DETAYI, ANALİST YORUMU =======================
RISK_KELIME = ("lawsuit", "sued", "probe", "investigation", "recall", "fraud", "downgrade", "downgrades", "plunge",
               "plunges", "slump", "warning", "warns", "misses", "delisting", "layoffs", "antitrust", "bankruptcy",
               "halt", "soruşturma", "dava", "ceza", "iflas", "zarar")
OLUMLU_KELIME = ("upgrade", "upgrades", "beats", "record", "surge", "surges", "raises", "approval", "approved",
                 "buyback", "partnership", "rally", "soars", "rekor", "onay", "temettü", "kâr")


TR_RISK = ("çöktü", "sert düştü", "soruşturma", "dava", "ceza", "zarar", "iflas", "konkordato", "geriledi", "satış baskısı", "kayıp")
TR_OLUMLU = ("rekor", "yükseldi", "sıçradı", "kâr arttı", "temettü", "anlaşma", "ihale", "yükseliş")


def haber_isareti(baslik):
    k = tr_kucuk(baslik) if "tr_kucuk" in globals() else baslik.lower()
    if any(w in k for w in TR_RISK):
        return "🔴"
    if any(w in k for w in TR_OLUMLU):
        return "🟢"
    for w in RISK_KELIME:
        if re.search(rf"\b{re.escape(w)}\b", k):
            return "🔴"
    for w in OLUMLU_KELIME:
        if re.search(rf"\b{re.escape(w)}\b", k):
            return "🟢"
    return "⚪"


@st.cache_data(ttl=900, show_spinner="Haberler çekiliyor...")
def haberleri_yukle(sembol):
    """yfinance haberlerini (eski ve yeni biçimde) okur. Gelmezse boş liste döner."""
    try:
        ham = yf.Ticker(sembol).news or []
    except Exception:
        return []
    out = []
    for h in ham[:15]:
        try:
            c = h.get("content") if isinstance(h.get("content"), dict) else h
            baslik = c.get("title") or h.get("title")
            if not baslik:
                continue
            link = None
            for k in ("canonicalUrl", "clickThroughUrl"):
                if isinstance(c.get(k), dict) and c[k].get("url"):
                    link = c[k]["url"]
                    break
            link = link or h.get("link")
            kaynak = (c.get("provider") or {}).get("displayName") if isinstance(c.get("provider"), dict) else h.get("publisher")
            tarih = c.get("pubDate") or c.get("displayTime")
            if not tarih and h.get("providerPublishTime"):
                tarih = datetime.fromtimestamp(h["providerPublishTime"]).strftime("%Y-%m-%d")
            out.append({"baslik": baslik, "link": link, "kaynak": kaynak or "", "tarih": (tarih or "")[:10],
                        "isaret": haber_isareti(baslik)})
        except Exception:
            continue
    return out


def kisalt(x):
    if not ha.ok(x):
        return "—"
    ax = abs(x)
    if ax >= 1e12:
        return f"{x / 1e12:.2f} Tr"
    if ax >= 1e9:
        return f"{x / 1e9:.2f} Mr"
    if ax >= 1e6:
        return f"{x / 1e6:.0f} Mn"
    return f"{x:,.0f}"


def yil_tablosu(v, n=4):
    """Son n yıllık bilanço/gelir/nakit tablosu. (görünüm tablosu, ham sayılar: en yeni yıl önce)"""
    fin, bs, cf = v.get("fin"), v.get("bs"), v.get("cf")
    if fin is None or fin.empty:
        return None, {}
    kolonlar = sorted(fin.columns, reverse=True)[:n]
    ad = ["Gelir", "Brüt marj", "Net kâr", "Net marj", "FAVÖK", "Faaliyet nakit akışı",
          "Serbest nakit akışı", "Toplam borç", "Nakit", "Özkaynak"]
    ham = {k: [] for k in ad}
    for i in range(len(kolonlar)):
        rev = ha.val(fin, ["Total Revenue", "Operating Revenue"], i)
        gp = ha.val(fin, ["Gross Profit"], i)
        ni = ha.val(fin, ["Net Income", "Net Income Common Stockholders"], i)
        ocf = ha.val(cf, ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"], i)
        capex = ha.val(cf, ["Capital Expenditure"], i)
        fcf = ha.val(cf, ["Free Cash Flow"], i)
        if fcf is None and ha.ok(ocf) and ha.ok(capex):
            fcf = ocf + capex
        ham["Gelir"].append(rev)
        ham["Brüt marj"].append(ha.ratio(gp, rev))
        ham["Net kâr"].append(ni)
        ham["Net marj"].append(ha.ratio(ni, rev))
        ham["FAVÖK"].append(ha.val(fin, ["EBITDA", "Normalized EBITDA"], i))
        ham["Faaliyet nakit akışı"].append(ocf)
        ham["Serbest nakit akışı"].append(fcf)
        ham["Toplam borç"].append(ha.val(bs, ["Total Debt"], i))
        ham["Nakit"].append(ha.val(bs, ["Cash And Cash Equivalents",
                                        "Cash Cash Equivalents And Short Term Investments"], i))
        ham["Özkaynak"].append(ha.val(bs, ["Stockholders Equity", "Common Stock Equity",
                                           "Total Equity Gross Minority Interest"], i))
    satirlar = {}
    for k, vals in ham.items():
        f_ = ha.pct if "marj" in k else kisalt
        satirlar[k] = [f_(x) if ha.ok(x) else "—" for x in vals]
    return pd.DataFrame(satirlar, index=[f"{k:%Y}" for k in kolonlar]).T, ham


def temel_hikaye(ham, m, info, fiyat):
    """Bilançoyu sade Türkçeyle anlatır."""
    out = []
    g = [x for x in ham.get("Gelir", []) if ha.ok(x)]
    if len(g) >= 2 and g[0] > 0 and g[-1] > 0:
        yil = len(g) - 1
        cagr = (g[0] / g[-1]) ** (1 / yil) - 1
        son = g[0] / g[1] - 1 if g[1] else None
        t = f"**Büyüme:** Gelir son {yil} yılda yıllık ortalama %{cagr * 100:.1f} büyümüş"
        if son is not None:
            t += (f"; son yıl hızlanmış (%{son * 100:.1f})." if son > cagr + .03 else
                  f"; ama son yıl yavaşlamış (%{son * 100:.1f})." if son < cagr - .03 else
                  f"; son yıl da benzer tempoda (%{son * 100:.1f}).")
        out.append(t)
    n = [x for x in ham.get("Net kâr", []) if ha.ok(x)]
    if len(n) >= 2:
        if n[0] < 0:
            out.append(f"**Kâr:** Son yıl net zarar var ({kisalt(n[0])}). Zararın nedeni (tek seferlik mi, süreğen mi) araştırılmalı.")
        elif n[-1] > 0:
            out.append(f"**Kâr:** Net kâr {kisalt(n[-1])} seviyesinden {kisalt(n[0])} seviyesine "
                       f"{'çıkmış' if n[0] > n[-1] else 'inmiş'} ({(n[0] / n[-1] - 1) * 100:+.0f}%).")
    gm = [x for x in ham.get("Brüt marj", []) if ha.ok(x)]
    if len(gm) >= 2:
        d_ = (gm[0] - gm[-1]) * 100
        out.append(f"**Kârlılık:** Brüt marj {len(gm) - 1} yıl önce %{gm[-1] * 100:.1f} iken şimdi %{gm[0] * 100:.1f}: "
                   f"{'yükselmiş' if d_ > 0.5 else 'düşmüş' if d_ < -0.5 else 'yaklaşık aynı kalmış'}"
                   f" (her 100 liralık satıştan geriye kalan pay {'artıyor' if d_ > 0.5 else 'azalıyor' if d_ < -0.5 else 'sabit'}).")
    f_ = [x for x in ham.get("Serbest nakit akışı", []) if ha.ok(x)]
    if f_:
        poz = sum(1 for x in f_ if x > 0)
        t = f"**Nakit:** Serbest nakit akışı son {len(f_)} yılın {poz} tanesinde pozitif."
        if n and ha.ok(f_[0]) and n[0] and n[0] > 0:
            oran = f_[0] / n[0]
            t += (f" Son yıl nakit, kârın %{oran * 100:.0f}'i kadar: kâr gerçekten kasaya giriyor." if oran >= .8 else
                  f" Son yıl nakit, kârın yalnızca %{oran * 100:.0f}'i: kâr kâğıt üstünde kalıyor olabilir, dikkat.")
        out.append(t)
    b, na = (ham.get("Toplam borç") or [None])[0], (ham.get("Nakit") or [None])[0]
    if ha.ok(b) and ha.ok(na):
        net = b - na
        out.append(f"**Borç:** Toplam borç {kisalt(b)}, kasadaki nakit {kisalt(na)}: şirket "
                   + (f"net {kisalt(net)} borçlu." if net > 0 else f"net {kisalt(-net)} nakit fazlasında.")
                   + (f" Net borç/FAVÖK {m['nd_ebitda']:.1f}x ({'rahat' if m['nd_ebitda'] < 2 else 'orta' if m['nd_ebitda'] < 4 else 'yüksek'})." if m and ha.ok(m.get("nd_ebitda")) else ""))
    if m and ha.ok(m.get("pe")) and m["pe"] > 0:
        dg = "düşük" if m["pe"] < 15 else "orta" if m["pe"] < 25 else "yüksek"
        out.append(f"**Değerleme:** F/K {m['pe']:.1f} ({dg} bölge). Yani şirkete ödenen fiyat yıllık kârın {m['pe']:.0f} katı. "
                   "Bu oranın makul olup olmadığı sektöre ve büyüme hızına göre değişir; tek başına ucuz/pahalı demek için yeterli değil.")
    if info:
        if info.get("sector"):
            out.append(f"**Sektör:** {info.get('sector')}" + (f" / {info.get('industry')}" if info.get("industry") else ""))
        rg = info.get("revenueGrowth")
        if isinstance(rg, (int, float)):
            out.append(f"**Son çeyrek gelir büyümesi (geçen yılın aynı dönemine göre):** %{rg * 100:.1f}")
        roe = info.get("returnOnEquity")
        if isinstance(roe, (int, float)):
            out.append(f"**Özkaynak kârlılığı (ROE):** %{roe * 100:.1f} (şirket sahiplerinin parasıyla ne kadar kazanıyor)")
        hd, nv = info.get("targetMeanPrice"), info.get("numberOfAnalystOpinions")
        if isinstance(hd, (int, float)) and nv:
            out.append(f"**Analist beklentisi (Yahoo Finance verisi):** {int(nv)} analistin ortalama hedef fiyatı {fp(hd)}, "
                       f"yani güncel fiyata göre {(hd / fiyat - 1) * 100:+.0f}%. Bu hedefler tahmindir, garanti değildir.")
    return out


def _guc(n):
    return "güçlü" if n >= 4 else "orta" if n >= 2 else "zayıf"


def analist_yorumu(sembol, ad, para, d, an, m, flags, haberler):
    """Teknik veriyi, bilanço bayraklarını ve haberleri sade Türkçeyle 5 başlıkta anlatır."""
    s, c = d.iloc[-1], d["Close"]
    fiyat, a = an["fiyat"], an["atr"]
    n20, n60 = min(20, len(c) - 1), min(60, len(c) - 1)
    r20, r60 = c.iloc[-1] / c.iloc[-1 - n20] - 1, c.iloc[-1] / c.iloc[-1 - n60] - 1
    geri = fiyat / d["High"].tail(60).max() - 1
    yh, yd = d["High"].tail(252).max(), d["Low"].tail(252).min()
    s20, s50, s200, rsi_, adx_ = s["SMA20"], s["SMA50"], s["SMA200"], s["RSI"], s["ADX"]
    var200 = pd.notna(s200)
    yukari = (fiyat > s200 and s50 > s200) if var200 else fiyat > s50
    asagi = (fiyat < s200 and s50 < s200) if var200 else fiyat < s50
    yatay = pd.notna(adx_) and adx_ < 20
    ks = an["destek"][0][0] if an["destek"] else None
    kr = an["direnc"][0][0] if an["direnc"] else None
    fib = an["fib"]
    hacim_var = d["Volume"].tail(60).sum() > 0
    L = []

    # ---------- 1. Büyük resim ----------
    if yatay:
        durum = "belirgin bir yön yok, fiyat yatayda dinleniyor"
    elif yukari and geri < -0.05:
        durum = f"ana trend yukarı ama son zirveden %{abs(geri) * 100:.0f} geri çekilmiş, yani yükselişte nefes alıyor"
    elif yukari and r20 > 0:
        durum = "yükseliş trendi sürüyor ve son haftalarda ivme de güzel"
    elif yukari:
        durum = "ana trend yukarı ama son haftalarda ivme zayıflamış"
    elif asagi and r20 < 0:
        durum = "düşüş trendi sürüyor, satıcılar hâlâ üstün"
    elif asagi:
        durum = "ana trend aşağı ama son haftalarda toparlanma çabası var"
    else:
        durum = "yön net değil, ortalamalar birbirine karışmış"
    ek = ""
    if fiyat >= 0.97 * yh:
        ek = " Fiyat yıllık zirvenin hemen dibinde, yani tarihi seviyelere yakın bir yerde dolaşıyor."
    elif fiyat <= 1.08 * yd:
        ek = " Fiyat yıllık dibe yakın, yani son bir yılın en ucuz bölgelerinden birinde."
    if rsi_ > 70:
        ek += " Kısa vadede biraz şişmiş görünüyor."
    elif rsi_ < 30:
        ek += " Kısa vadede aşırı satılmış görünüyor."
    L.append("### 1. Büyük Resim (Ne Oluyor?)")
    L.append(f"**{ad}** şu an **{fp(fiyat)} {para}** civarında. Son 1 ayda {r20 * 100:+.1f}%, son 3 ayda {r60 * 100:+.1f}% "
             f"hareket etmiş. Genel tabloya bakınca {durum}.{ek}")

    # ---------- 2. Kritik rakamlar ----------
    L.append("\n### 2. Kritik Rakamlar (Alım ve Satım Bölgeleri)")
    L.append("**Destek (fiyat düşerse tutunması beklenen bölgeler):**")
    if an["destek"]:
        for k in an["destek"][:2]:
            if len(k) > 2:
                z_ = k[2]
                L.append(f"- **{fp(z_['alt'])} – {fp(z_['ust'])}**: {ks_kaynak_metni(z_, 3)} burada kesişiyor; şu anki fiyata %{abs(k[0] / fiyat - 1) * 100:.1f} uzak, "
                         f"önümüzdeki {(an.get('keskin') or {}).get('ufuk', 10)} iş gününde gelme olasılığı ~%{z_['olas'] * 100:.0f}.")
            else:
                L.append(f"- **{fp(k[0])}**: fiyat buradan {k[1]} kez dönüş yapmış ({kalite_notu(an, k[0], k[1])}), şu anki fiyata %{abs(k[0] / fiyat - 1) * 100:.1f} uzak.")
        tehlike = ks - 0.5 * a
        L.append(f"- **Tehlike çanı:** günlük kapanış **{fp(tehlike)}** altına inerse destek kırılmış sayılır ve havası bozulur.")
    else:
        L.append("- Önümüzdeki günlerde fiyatın inmesi gerçekçi olan güçlü bir destek yok; uzaktaki bir seviyeden alım planı kurmak gerçekçi olmaz.")
    L.append("**Direnç (fiyat yükselirse satışla karşılaşabileceği bölgeler):**")
    if an["direnc"]:
        for k in an["direnc"][:2]:
            if len(k) > 2:
                z_ = k[2]
                L.append(f"- **{fp(z_['alt'])} – {fp(z_['ust'])}**: {ks_kaynak_metni(z_, 3)} burada kesişiyor; şu anki fiyata %{abs(k[0] / fiyat - 1) * 100:.1f} uzak, "
                         f"önümüzdeki {(an.get('keskin') or {}).get('ufuk', 10)} iş gününde gelme olasılığı ~%{z_['olas'] * 100:.0f}.")
            else:
                L.append(f"- **{fp(k[0])}**: burada {k[1]} kez satış baskısı gelmiş ({kalite_notu(an, k[0], k[1])}), şu anki fiyata %{abs(k[0] / fiyat - 1) * 100:.1f} uzak.")
        L.append(f"- **Yol açıcı seviye:** günlük kapanış **{fp(kr)}** üstüne atarsa önü açılmış olur.")
    else:
        L.append("- Üstte bu vadede ulaşılabilir bir direnç görünmüyor; önünde yakın bir teknik engel yok.")
    if fib:
        sv = fib["seviye"]
        if fib["yukari"]:
            L.append(f"**Geri çekilme olursa nereye kadar?** Son büyük yükselişi ({fp(fib['lo'])} → {fp(fib['hi'])}) baz alırsak, "
                     f"bu yükselişin üçte biri geri verilirse ~{fp(sv[0.382])}, yarısı geri verilirse ~{fp(sv[0.5])}, "
                     f"üçte ikisi geri verilirse ~{fp(sv[0.618])} civarına inilir. Düzeltmeler çoğunlukla bu bölgelerde dinlenir.")
        else:
            L.append(f"**Toparlanma olursa nereye kadar?** Son büyük düşüşü ({fp(fib['hi'])} → {fp(fib['lo'])}) baz alırsak, "
                     f"düşüşün üçte biri telafi edilirse ~{fp(sv[0.382])}, yarısı ~{fp(sv[0.5])}, üçte ikisi ~{fp(sv[0.618])} "
                     f"civarında satış baskısı gelmesi doğal olur.")
    if ks and kr:
        asagi_alan, yukari_alan = fiyat - ks, kr - fiyat
        oran = yukari_alan / asagi_alan if asagi_alan > 0 else None
        yorum = ("" if oran is None else
                 "Yukarı alan aşağı alandan en az 2 kat geniş: risk-ödül dengesi iyi." if oran >= 2 else
                 "Yukarı ve aşağı alan birbirine yakın: dengeli ama özellikle avantajlı değil." if oran >= 1 else
                 "Dirence daha yakın, desteğe daha uzak: aşağı yönlü risk yukarı potansiyelden büyük görünüyor, bu seviyede acele etmemek mantıklı olabilir.")
        L.append(f"**Alıcılar için izlenecek bölge:** teknik olarak yeni alım için en mantıklı görünen yer **{fp(ks)} – {fp(ks + 0.5 * a)}** "
                 f"arası (fiyat buraya çekilirse). Şu an fiyat desteğe %{(fiyat / ks - 1) * 100:.1f}, dirence %{(kr / fiyat - 1) * 100:.1f} uzaklıkta. {yorum} "
                 "Tabii bu bölgenin tutacağının garantisi yok; altında kapanış gelirse plan iptal.")

    ctx = baglamli_ozet(an)
    if ctx:
        L.append("**Bağlamla okuma (seviye kalitesi, yapı, likidite):**")
        L += ctx

    # ---------- 3. Göstergeler ----------
    L.append("\n### 3. Göstergeler Ne Diyor? (Basit Çeviri)")
    ust = [str(n) for n, v_ in (("20", s20), ("50", s50), ("200", s200)) if pd.notna(v_) and fiyat > v_]
    if len(ust) == 3:
        L.append("- **Ortalamalar:** Fiyat 20, 50 ve 200 günlük üç ortalamanın da üstünde. (Ortalamayı, o dönemde alanların ortalama maliyeti gibi düşün.) Yani son haftalardan aylara kadar alan herkes kârda, alıcılar güçlü.")
    elif not ust:
        L.append("- **Ortalamalar:** Fiyat 20, 50 ve 200 günlük ortalamaların üçünün de altında. (Ortalamayı, o dönemde alanların ortalama maliyeti gibi düşün.) Yani alanların çoğu zararda, satıcılar baskın.")
    else:
        L.append(f"- **Ortalamalar:** Fiyat {', '.join(ust)} günlük ortalamaların üstünde, diğerlerinin altında. Kısa ve uzun vade birbirine ters sinyal veriyor, net bir tablo yok.")
    if rsi_ > 70:
        L.append(f"- **Alıcı iştahı (RSI {rsi_:.0f}):** Alıcılar çok iştahlı, fiyat kısa vadede biraz şişmiş. Ufak bir kâr satışı gelirse şaşırtıcı olmaz.")
    elif rsi_ >= 55:
        L.append(f"- **Alıcı iştahı (RSI {rsi_:.0f}):** Alıcılar hâlâ iştahlı ama fiyat henüz şişmiş sayılmaz.")
    elif rsi_ >= 45:
        L.append(f"- **Alıcı iştahı (RSI {rsi_:.0f}):** Ne alıcı ne satıcı baskın, piyasa kararsız.")
    elif rsi_ >= 30:
        L.append(f"- **Alıcı iştahı (RSI {rsi_:.0f}):** Satıcılar biraz daha baskın, alıcı iştahı zayıf.")
    else:
        L.append(f"- **Alıcı iştahı (RSI {rsi_:.0f}):** Fazla satılmış. Tepki yükselişi gelebilir ama bu düşüşün bittiği anlamına gelmez.")
    h_now, h_prev = s["MACDh"], d["MACDh"].iloc[-4]
    if h_now > 0 and h_now >= h_prev:
        L.append("- **İvme (MACD):** Yukarı yönlü ivme var ve güçleniyor.")
    elif h_now > 0:
        L.append("- **İvme (MACD):** İvme hâlâ yukarı ama zayıflıyor; yükseliş yoruluyor olabilir.")
    elif h_now < 0 and h_now > h_prev:
        L.append("- **İvme (MACD):** Satış baskısı var ama azalıyor; düşüş yavaşlıyor.")
    else:
        L.append("- **İvme (MACD):** Satış ivmesi sürüyor.")
    if hacim_var:
        od = np.sign(d["OBV"].iloc[-1] - d["OBV"].iloc[-21])
        fd = np.sign(fiyat - c.iloc[-21])
        if od > 0 and fd > 0:
            L.append("- **Hacim:** Fiyat yükselirken işlem hacmi de eşlik ediyor, yani büyük yatırımcı da alıyor. Sağlıklı bir yükseliş görüntüsü.")
        elif od < 0 and fd > 0:
            L.append("- **Hacim:** Fiyat yükseliyor ama hacim zayıf. Yükselişe büyük para eşlik etmiyor; bu dikkat edilmesi gereken bir uyarı.")
        elif od > 0 and fd < 0:
            L.append("- **Hacim:** Fiyat düşerken para girişi var; büyük yatırımcı malını satmıyor, hatta topluyor olabilir.")
        elif od < 0:
            L.append("- **Hacim:** Düşüş satış hacmiyle birlikte geliyor; satış baskısı gerçek.")
    pb = (fiyat - s["BBl"]) / (s["BBu"] - s["BBl"]) if s["BBu"] > s["BBl"] else 0.5
    gen = (d["BBu"] - d["BBl"]) / d["SMA20"]
    if pb > 1:
        L.append("- **Fiyat şişkinliği:** Fiyat normal dalgalanma bandının üstüne taşmış; kısa vadede aşırı uzamış, geri çekilme riski artıyor.")
    elif pb < 0:
        L.append("- **Fiyat şişkinliği:** Fiyat normal dalgalanma bandının altına sarkmış; kısa vadede aşırı düşmüş, tepki gelebilir.")
    elif pd.notna(gen.iloc[-1]) and gen.iloc[-1] <= gen.tail(120).quantile(0.2):
        L.append("- **Sıkışma:** Fiyat çok dar bir bantta sıkışmış. Böyle dönemler genelde sert bir hareketle biter, ama yönü önceden belli değil.")
    if pd.notna(adx_) and adx_ < 20:
        L.append("- **Trend gücü:** Piyasa yatay seyrediyor; ortalama gibi trend göstergeleri bu dönemde yanıltabilir, destek-direnç daha belirleyici.")
    for o in an["oylar"]:
        if o[0] == "RSI uyumsuzluğu":
            L.append("- **Gizli uyarı:** " + ("Fiyat yeni dip yaparken alıcı iştahı yeni dip yapmadı; satış baskısı tükeniyor olabilir." if o[1] > 0
                                             else "Fiyat yeni zirve yaparken alıcı iştahı yeni zirve yapmadı; yükseliş yoruluyor olabilir."))
        elif o[0] == "MACD uyumsuzluğu":
            L.append("- **Gizli uyarı (ivme):** " + ("Fiyat yeni dip yaparken ivme göstergesi (MACD) yeni dip yapmadı; satış gücü azalıyor olabilir." if o[1] > 0
                                                  else "Fiyat yeni zirve yaparken ivme göstergesi (MACD) yeni zirve yapmadı; yükselişin gücü azalıyor olabilir."))
        elif o[0] == "Mum formasyonu":
            L.append("- **Son mum:** " + o[2].split(":", 1)[-1].strip().capitalize())
        elif o[0] == "Kırılım":
            L.append("- **Kırılım:** " + o[2])

    # ---------- 4. Senaryolar ----------
    L.append("\n### 4. İki İhtimalli Senaryo (Ne Olur?)")
    if kr:
        ust_h = an["direnc"][1][0] if len(an["direnc"]) > 1 else None
        if ust_h is None and fib and fib["hedef"]:
            ust_h = next((v_ for v_ in fib["hedef"].values() if v_ > kr), None)
        L.append(f"- **İyi senaryo:** Fiyat **{fp(kr)}** üstünde günlük kapanış yapıp (hacim de artarsa daha güçlü olur) tutunursa "
                 + (f"yol açılır, ilk hedef **{fp(ust_h)}** civarı olur." if ust_h else "yükseliş devam edebilir, takip edilecek seviye bu bölgedir."))
    else:
        L.append(f"- **İyi senaryo:** Üstte tarihi engel yok; trend sürerse yükseliş devam edebilir. Bu durumda **{fp(s20)}** (20 günlük ortalama) altına kapanış gelene kadar eğilim yukarı sayılır.")
    if ks:
        alt_h = an["destek"][1][0] if len(an["destek"]) > 1 else (s200 if var200 and s200 < ks else ks - 2 * a)
        L.append(f"- **Kötü senaryo:** Fiyat **{fp(ks)}** altında günlük kapanış yaparsa geri çekilme **{fp(alt_h)}** seviyesine kadar uzayabilir.")
    else:
        L.append(f"- **Kötü senaryo:** Altta yakın destek yok; düşüş hızlanırsa {fp(fiyat - 2 * a)} civarına (yaklaşık 2 günlük ortalama hareket) kadar sarkma görülebilir.")

    # ---------- 5. Özet strateji ----------
    L.append("\n### 5. Özet Strateji ve Uyarı")
    el = "**Elinde olan biri:** "
    if ks:
        el += f"**{fp(ks - 0.5 * a)}** altı günlük kapanışı ana alarm seviyesi olarak izleyebilir. "
    if yatay:
        el += "Piyasa yatay seyrettiği için asıl belirleyici olan, fiyatın destek-direnç aralığından hangi yöne çıkacağı. "
    elif yukari:
        el += "Ana trend yukarı olduğu sürece panik yapmak için teknik bir neden yok; asıl dikkat edilecek şey trendin bozulması. "
    elif asagi:
        el += "Ana trend aşağı olduğundan toparlanma yükselişlerinde direnç bölgelerindeki tepkiyi izlemek önemli. "
    if kr:
        el += f"**{fp(kr)}** üstü kapanış gelirse tablo güçlenir."
    L.append(el)
    yn = "**Yeni alım düşünen biri:** "
    if kr and kr / fiyat - 1 < 0.02 and ks:
        yn += f"Fiyat dirence çok yakın; **{fp(kr)}** üstünde bir günlük kapanış ve artan hacim gibi bir onay beklemek ya da fiyatın **{fp(ks)}** civarına çekilmesini izlemek daha dengeli olabilir. "
    elif ks and (fiyat / ks - 1) < 0.03:
        yn += f"Fiyat desteğe yakın; **{fp(ks)}** civarında tutunma ve ertesi gün yeşil kapanış gibi bir onay iyi bir işaret olur. Alt seviye kırılırsa plan iptal. "
    elif asagi and not yatay:
        yn += f"Trend aşağı; **{fp(s50)}** (50 günlük ortalama) üstünde kalıcı kapanış gelmeden acele etmemek mantıklı. "
    else:
        yn += "Net bir onay noktası beklemek (yeni bir kırılım ya da destekte tutunma) risk açısından daha sağlıklı. "
    yn += "Pozisyonu tek seferde değil kademeli kurmak ve her zaman bir çıkış seviyesi belirlemek temel risk yönetimidir."
    L.append(yn)
    if m:
        kritik = [x for sv_, x in flags if sv_ == "KRİTİK"]
        orta = [x for sv_, x in flags if sv_ == "ORTA"]
        if kritik:
            L.append(f"**Bilanço tarafı:** {len(kritik)} kritik bayrak var (ör. {kritik[0]}). Teknik tablo ne kadar güzel olursa olsun bu, ciddiye alınması gereken bir risk.")
        elif orta:
            L.append(f"**Bilanço tarafı:** {len(orta)} orta düzey bayrak var (ör. {orta[0]}). Ayrıntı için Bilanço & Büyüme sekmesine bak.")
        else:
            L.append("**Bilanço tarafı:** Otomatik kontrollerde belirgin bir bayrak çıkmadı (bu risk yok demek değil). Ayrıntı için Bilanço & Büyüme sekmesine bak.")
    risk_h = sum(1 for h in haberler if h["isaret"] == "🔴")
    if risk_h:
        L.append(f"**Haberler:** Son {len(haberler)} haber başlığının {risk_h} tanesinde riskli kelimeler geçiyor. Haberler sekmesine göz at; teknik okuma haberleri görmez.")
    L.append("\n*Bu analiz grafik verilerinin teknik okumasından ibarettir.*")
    return "\n".join(L)


# ======================= PROFESYONEL EK MODÜLLER =======================
DEFTER = Path(__file__).with_name("sinyal_defteri.csv")
DEFTER_BASLIK = ["kayit_zamani", "sembol", "sinyal_tarihi", "sinyal", "fiyat", "not"]


def en_guclu_seviyeler(kumeler, fiyat, her_yon=2):
    """Her yönde en çok test edilen seviyeleri seçer (toplam en fazla 2 x her_yon = 4).
    En az 2 kez test edilmiş seviye yoksa o yönde yalnızca en yakın seviye 'zayıf' olarak kalır."""
    def sec(adaylar):
        guclu = [k for k in adaylar if k[1] >= 2]
        if guclu:
            en = sorted(guclu, key=lambda k: (-k[1], abs(k[0] - fiyat)))[:her_yon]
            return sorted(en, key=lambda k: abs(k[0] - fiyat))
        return sorted(adaylar, key=lambda k: abs(k[0] - fiyat))[:1]
    return sec([k for k in kumeler if k[0] < fiyat]), sec([k for k in kumeler if k[0] > fiyat])


def uyumsuzluk_listesi(d, n=5, bakis=250, min_aralik=7, maks_aralik=80):
    """Fiyat ile RSI/MACD arasındaki uyumsuzlukları (ardışık tepe/dip çiftleri) bulur.
    Pozitif: fiyat daha düşük dip, gösterge daha yüksek dip. Negatif: fiyat daha yüksek tepe, gösterge daha düşük tepe.
    Tepe/dipler n mum sonra teyit edilir, bu yüzden sinyal gecikmelidir."""
    x = d.tail(bakis + n)
    ph, pl = swing_noktalari(x, n)
    out = []
    for gosterge in ("RSI", "MACD"):
        for seri, tip in ((pl, "dip"), (ph, "tepe")):
            idx = list(seri.index)
            for a, b in zip(idx[:-1], idx[1:]):
                aralik = x.index.get_loc(b) - x.index.get_loc(a)
                if not (min_aralik <= aralik <= maks_aralik):
                    continue
                ia, ib = x.loc[a, gosterge], x.loc[b, gosterge]
                if pd.isna(ia) or pd.isna(ib):
                    continue
                if tip == "dip" and seri[b] < seri[a] and ib > ia:
                    yon = 1
                elif tip == "tepe" and seri[b] > seri[a] and ib < ia:
                    yon = -1
                else:
                    continue
                out.append({"gosterge": gosterge, "yon": yon, "t1": a, "t2": b, "p1": float(seri[a]),
                            "p2": float(seri[b]), "i1": float(ia), "i2": float(ib)})
    return sorted(out, key=lambda u: u["t2"])


def haftalik_trend(d):
    """Günlük ve haftalık trendi karşılaştırır. Haftalık veri günlükten türetilir (son hafta tamamlanmamış olabilir)."""
    try:
        w = d[["Open", "High", "Low", "Close", "Volume"]].resample("W").agg(
            {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}).dropna(subset=["Close"])
    except Exception:
        return None
    if len(w) < 35:
        return None
    c = w["Close"]
    s10, s30 = c.rolling(10).mean().iloc[-1], c.rolling(30).mean().iloc[-1]
    fh = c.iloc[-1]
    if fh > s10 and s10 > s30:
        haf = (1, f"Haftalık kapanış 10 haftalık ortalamanın ({fp(s10)}) üstünde ve 10 hf. ort. > 30 hf. ort. ({fp(s30)})")
    elif fh < s10 and s10 < s30:
        haf = (-1, f"Haftalık kapanış 10 haftalık ortalamanın ({fp(s10)}) altında ve 10 hf. ort. < 30 hf. ort. ({fp(s30)})")
    else:
        haf = (0, "Haftalık ortalamalar karışık: büyük resimde net bir yön yok")
    g = d.iloc[-1]
    if pd.notna(g["SMA200"]) and g["Close"] > g["SMA50"] > g["SMA200"]:
        gun = (1, f"Fiyat SMA50'nin ({fp(g['SMA50'])}) üstünde ve SMA50 > SMA200 ({fp(g['SMA200'])})")
    elif pd.notna(g["SMA200"]) and g["Close"] < g["SMA50"] < g["SMA200"]:
        gun = (-1, f"Fiyat SMA50'nin ({fp(g['SMA50'])}) altında ve SMA50 < SMA200 ({fp(g['SMA200'])})")
    else:
        gun = (0, "Günlük ortalamalar karışık: net bir yön yok")
    if gun[0] == haf[0] != 0:
        uyum = ("Günlük ve haftalık trend aynı yönde (" + ("yukarı" if gun[0] > 0 else "aşağı") +
                "): sinyaller bu durumda genelde daha tutarlı olur, ama garanti değildir.")
    elif gun[0] * haf[0] < 0:
        uyum = ("Zaman dilimleri çelişiyor: günlük " + ("yukarı" if gun[0] > 0 else "aşağı") + ", haftalık " +
                ("yukarı" if haf[0] > 0 else "aşağı") + ". Kısa vadeli sinyaller büyük trende ters; yanıltıcı olma ihtimali yüksek.")
    else:
        uyum = "Zaman dilimlerinden en az biri net değil: sinyaller daha az güvenilir kabul edilmeli."
    return {"gunluk": gun, "haftalik": haf, "uyum": uyum, "haf_rsi": float(rsi(c).iloc[-1]),
            "haf_macd_pozitif": bool(macd(c)[2].iloc[-1] > 0)}


def adx_yorum(x):
    return ("zayıf / yatay piyasa" if x < 20 else "trend oluşuyor" if x < 25 else
            "güçlü trend" if x < 40 else "çok güçlü trend (aşırı uzamış olabilir)")


def atr_plani(d, k_stop=2.0, k_hedef=3.0):
    """ATR tabanlı stop, hedef ve risk/getiri (uzun pozisyon varsayımıyla). Giriş: son kapanış."""
    s = d.iloc[-1]
    fiyat, a = float(s["Close"]), float(s["ATR"])
    return {"fiyat": fiyat, "atr": a, "atr_yuzde": a / fiyat * 100,
            "stop": fiyat - k_stop * a, "hedef": fiyat + k_hedef * a, "rr": k_hedef / k_stop,
            "risk_yuzde": k_stop * a / fiyat * 100, "kazanc_yuzde": k_hedef * a / fiyat * 100,
            "izleyen": float(d["High"].tail(22).max() - 3 * a),
            "adx": float(s["ADX"]), "pdi": float(s["PDI"]), "mdi": float(s["MDI"])}


@st.cache_data(ttl=900, show_spinner="Endeks verisi çekiliyor...")
def benchmark_yukle(sembol):
    try:
        return yf.Ticker(sembol).history(period="max", auto_adjust=True)
    except Exception:
        return None


def goreceli_performans(hist, bench):
    if bench is None or len(bench) == 0:
        return None

    def temiz(s_):
        s_ = s_.dropna().copy()
        idx = pd.DatetimeIndex(s_.index)
        if idx.tz is not None:
            idx = idx.tz_localize(None)
        s_.index = idx.normalize()
        return s_[~s_.index.duplicated(keep="last")]

    df = pd.concat([temiz(hist["Close"]).rename("hisse"), temiz(bench["Close"]).rename("endeks")],
                   axis=1, join="inner").dropna()
    if len(df) < 30:
        return None
    satir = []
    for ad, n in (("1 ay", 21), ("3 ay", 63), ("6 ay", 126), ("1 yıl", 252)):
        if len(df) > n:
            h = df["hisse"].iloc[-1] / df["hisse"].iloc[-1 - n] - 1
            e = df["endeks"].iloc[-1] / df["endeks"].iloc[-1 - n] - 1
            satir.append((ad, h, e, h - e))
    oran = df["hisse"] / df["endeks"]
    guc = bool(oran.iloc[-1] > oran.rolling(50).mean().iloc[-1]) if len(oran) >= 50 else None
    return {"df": df, "satir": satir, "guc": guc}


# ---------- geriye dönük test (eğitim/test ayrımlı) ----------
def stratejiler_v2(d):
    return {
        "Al-Tut (referans)": pd.Series(1, index=d.index),
        "SMA 50/200 kesişimi": (d["SMA50"] > d["SMA200"]).astype(int),
        "RSI 30/70": rsi_poz(d["RSI"], 30, 70),
        "MACD kesişimi": (d["MACD"] > d["MACDs"]).astype(int),
    }


def islem_getirileri(net, poz):
    """Her işlemin (giriş günü ... çıkış günü) toplam getirisi; giriş ve çıkış maliyeti dahil."""
    grp = (poz.diff().fillna(poz) > 0).cumsum()
    cikis = (poz == 0) & (poz.shift(1, fill_value=0) > 0)
    ids = grp.where((poz > 0) | cikis)
    return (1 + net).groupby(ids).prod() - 1


def metrikler2(net, poz, yil_gun=252):
    egri = (1 + net).cumprod()
    yil = len(net) / yil_gun
    son = egri.iloc[-1]
    tr = islem_getirileri(net, poz)
    kaz, kay = tr[tr > 0], tr[tr <= 0]
    return {
        "toplam": son - 1,
        "cagr": son ** (1 / yil) - 1 if yil > 0 and son > 0 else np.nan,
        "mdd": (egri / egri.cummax() - 1).min(),
        "sharpe": net.mean() / net.std() * np.sqrt(yil_gun) if net.std() > 0 else np.nan,
        "islem": len(tr),
        "kazanma": (tr > 0).mean() if len(tr) else np.nan,
        "ort_kazanc": kaz.mean() if len(kaz) else np.nan,
        "ort_kayip": kay.mean() if len(kay) else np.nan,
        "maruz": (poz > 0).mean(),
    }


def bolunmus_backtest(d, maliyet=0.001, yil_gun=252, oran=0.7):
    """Veriyi zaman sırasıyla %70 eğitim / %30 test diye ayırır. Sinyal ertesi gün uygulanır, her pozisyon
    değişiminde 'maliyet' düşülür. Kurallar sabittir (optimize edilmez)."""
    kes = int(len(d) * oran)
    sonuc, egriler = [], {}
    for ad, sin in stratejiler_v2(d).items():
        net, egri, poz = backtest(d["Close"], sin, maliyet)
        egriler[ad] = egri
        for donem, sl in (("Eğitim (%70)", slice(0, kes)), ("Test (%30)", slice(kes, None))):
            sonuc.append((ad, donem, metrikler2(net.iloc[sl], poz.iloc[sl], yil_gun)))
    return sonuc, egriler, d.index[kes]


# ---------- grafik altı kural tabanlı yorum ----------
def otomatik_yorum_grafik(d, an, plan, haf, k_stop, k_hedef):
    s, fiyat, a = d.iloc[-1], an["fiyat"], an["atr"]
    ks = an["destek"][0][0] if an["destek"] else None
    kr = an["direnc"][0][0] if an["direnc"] else None
    hv = d["Volume"].tail(60).sum() > 0
    if an["yuk"] > an["asg"] + 2:
        egilim = "yukarı"
    elif an["asg"] > an["yuk"] + 2:
        egilim = "aşağı"
    else:
        egilim = "belirsiz"
    L = ["#### Otomatik yorum (kural tabanlı)", "**Mevcut durum**",
         f"- Göstergelerin ağırlığı: {an['yuk']} olumlu / {an['asg']} olumsuz / {an['nt']} nötr, yani eğilim **{egilim}**.",
         f"- Trend gücü: ADX {plan['adx']:.0f} ({adx_yorum(plan['adx'])}); RSI {s['RSI']:.0f}."]
    if haf:
        L.append("- Zaman dilimi uyumu: " + haf["uyum"])
    if hv and pd.notna(s["HACIM_ORT"]) and s["HACIM_ORT"] > 0:
        L.append(f"- Son gün hacmi, 20 günlük ortalamanın {s['Volume'] / s['HACIM_ORT']:.1f} katı.")
    son5 = d.tail(5)
    if son5["KUST"].any():
        L.append("- Son 5 günde 20 günlük zirve üstünde kapanış (yukarı kırılım) oldu" + (" ve hacim teyidi var." if (son5["KUST"] & son5["KTEYIT"]).any() else "; hacim teyidi yok, sahte kırılım riski var."))
    if son5["KALT"].any():
        L.append("- Son 5 günde 20 günlük dip altında kapanış (aşağı kırılım) oldu" + (" ve hacim teyidi var." if (son5["KALT"] & son5["KTEYIT"]).any() else "; hacim teyidi yok."))
    L.append("\n**Senaryolar**")
    if kr:
        h1 = an["direnc"][1][0] if len(an["direnc"]) > 1 else plan["hedef"]
        L.append(f"- 🟢 **Yükseliş:** Günlük kapanış {fp(kr)} üstüne atarsa (hacim 20 günlük ortalamanın 1.5 katını aşarsa teyit güçlenir) ilk durak {fp(h1)}.")
    else:
        L.append(f"- 🟢 **Yükseliş:** Üstte yakın direnç yok; trend sürerse izleyen stop {fp(plan['izleyen'])} seviyesi takip edilebilir.")
    if ks:
        d1 = an["destek"][1][0] if len(an["destek"]) > 1 else plan["stop"]
        L.append(f"- 🔴 **Düşüş:** Günlük kapanış {fp(ks)} altına inerse ilk durak {fp(d1)}.")
    else:
        L.append(f"- 🔴 **Düşüş:** Altta yakın destek yok; ATR bazlı ilk referans {fp(plan['stop'])}.")
    if ks and kr:
        L.append(f"- ⚪ **Yatay:** Fiyat {fp(ks)} – {fp(kr)} bandında kalırsa yatay seyir sürer"
                 + (" (ADX de yatay piyasaya işaret ediyor)" if plan["adx"] < 20 else "")
                 + "; bu bant içinde trend sinyalleri sık yanıltır, kırılım yönü beklenir.")
    L.append("\n**Geçersiz kılma seviyesi**")
    yuk_gecersiz = fp(ks - 0.5 * a) if ks else fp(plan["stop"])
    asg_gecersiz = fp(kr + 0.5 * a) if kr else fp(fiyat + k_stop * a)
    if egilim == "yukarı":
        L.append(f"- Yükseliş görüşü, günlük kapanış **{yuk_gecersiz}** altına inerse geçersiz sayılır.")
    elif egilim == "aşağı":
        L.append(f"- Düşüş görüşü, günlük kapanış **{asg_gecersiz}** üstüne çıkarsa geçersiz sayılır.")
    else:
        L.append(f"- Net bir eğilim yok. Yukarı görüş {yuk_gecersiz} altında, aşağı görüş {asg_gecersiz} üstünde geçersiz olur.")
    L.append("\n**Stop ve hedef (ATR tabanlı, uzun pozisyon varsayımıyla)**")
    L.append(f"- Stop: **{fp(plan['stop'])}** (giriş − {k_stop:g}×ATR, fiyatın %{plan['risk_yuzde']:.1f}'i). "
             f"Hedef: **{fp(plan['hedef'])}** (+{k_hedef:g}×ATR, %{plan['kazanc_yuzde']:.1f}). Risk/getiri: **{plan['rr']:.2f}**.")
    L.append(f"- İzleyen stop (22 günlük zirve − 3×ATR): {fp(plan['izleyen'])}. Fiyat yükseldikçe bu seviye de yukarı taşınır.")
    L.append("\n**Yöntemin sınırları ve sinyalin yanıltabileceği durumlar**")
    L += ["- Göstergeler fiyattan türetilir ve gecikmelidir; hareketin bir kısmı olmadan sinyal vermezler.",
          "- Yatay piyasada (ADX < 20) trend ve kesişim sinyalleri sık yanlış çıkar.",
          "- Kırılım hacimle teyit edilse bile sahte olabilir; fiyat birkaç gün içinde eski bandına dönebilir.",
          "- Uyumsuzluklar tepe/dip teyidi için ~5 mum bekler ve güçlü trendde aylarca erken kalabilir.",
          "- ATR stop'u volatiliteyi ölçer, teknik bir anlam taşımaz; açılış boşluklarında (gap) stop fiyatından daha kötü çıkış mümkündür.",
          "- Haber, bilanço, makro olaylar ve likidite şokları bu yorumu bir günde geçersiz kılabilir.",
          "- Geriye dönük test geçmişi anlatır; gelecekte aynı sonuçların gelmesi için bir garanti yoktur.",
          "\n"]
    return "\n".join(L)


# ---------- sinyal defteri (yalnızca ekleme yapar) ----------
def sinyal_olaylari(d, uyum_liste=None, gun=5):
    """Son `gun` mumda oluşan sinyaller: (tarih, sinyal, fiyat)."""
    c, r = d["Close"], d["RSI"]
    cap = d["SMA50"] > d["SMA200"]
    onc = cap.shift(1, fill_value=False)
    gecerli = d["SMA200"].notna() & d["SMA200"].shift(1).notna()
    mc = d["MACD"] > d["MACDs"]
    monc = mc.shift(1, fill_value=False)
    ust_ref, alt_ref = d["High"].shift(1).rolling(20).max(), d["Low"].shift(1).rolling(20).min()
    s_ust = (d["High"] > ust_ref + 0.2 * d["ATR"]) & (c < ust_ref)
    s_alt = (d["Low"] < alt_ref - 0.2 * d["ATR"]) & (c > alt_ref)
    olaylar = [
        ("SMA50/200 yukarı kesişim (altın kesişim)", cap & ~onc & gecerli),
        ("SMA50/200 aşağı kesişim (ölüm kesişimi)", ~cap & onc & gecerli),
        ("MACD yukarı kesişim", mc & ~monc),
        ("MACD aşağı kesişim", ~mc & monc),
        ("RSI 30 altına indi (aşırı satım bölgesi)", (r < 30) & ~(r.shift(1) < 30)),
        ("RSI 70 üstüne çıktı (aşırı alım bölgesi)", (r > 70) & ~(r.shift(1) > 70)),
        ("Hacim teyitli yukarı kırılım (20 günlük zirve üstü kapanış)", d["KUST"] & d["KTEYIT"]),
        ("Hacim teyitli aşağı kırılım (20 günlük dip altı kapanış)", d["KALT"] & d["KTEYIT"]),
        ("Üst likidite süpürmesi (20g zirve aşıldı, kapanış geri döndü)", s_ust),
        ("Alt likidite süpürmesi (20g dip kırıldı, kapanış geri döndü)", s_alt),
    ]
    out = []
    for ad, maske in olaylar:
        m = maske.tail(gun)
        for t in m[m].index:
            out.append((pd.Timestamp(t).strftime("%Y-%m-%d"), ad, float(c.loc[t])))
    for u in (uyum_liste or []):
        if len(d) - 1 - d.index.get_loc(u["t2"]) <= 20:
            ad = f"{u['gosterge']} {'pozitif' if u['yon'] > 0 else 'negatif'} uyumsuzluk (teyit gecikmeli)"
            out.append((pd.Timestamp(u["t2"]).strftime("%Y-%m-%d"), ad, float(c.loc[u["t2"]])))
    return sorted(out)


def deftere_yaz(satirlar, sembol, dosya=None):
    """CSV'ye yalnızca EKLER; mevcut satırları silmez, değiştirmez, üzerine yazmaz.
    Aynı (sembol, tarih, sinyal) ikinci kez yazılmaz. Dönen değer: yazılan satır sayısı (-1: hata)."""
    dosya = dosya or DEFTER
    try:
        mevcut = set()
        if dosya.exists():
            with open(dosya, newline="", encoding="utf-8-sig") as f:
                for r_ in csv.DictReader(f):
                    mevcut.add((r_.get("sembol"), r_.get("sinyal_tarihi"), r_.get("sinyal")))
        yeni = [x for x in satirlar if (sembol, x[0], x[1]) not in mevcut]
        if not yeni:
            return 0
        ilk = not dosya.exists()
        with open(dosya, "a", newline="", encoding="utf-8-sig" if ilk else "utf-8") as f:
            w = csv.writer(f)
            if ilk:
                w.writerow(DEFTER_BASLIK)
            zaman = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            for tarih, ad, fiyat in yeni:
                w.writerow([zaman, sembol, tarih, ad, f"{fiyat:.4f}", "otomatik kayıt, bilgi amaçlı"])
        return len(yeni)
    except Exception:
        return -1


def defteri_oku(dosya=None):
    dosya = dosya or DEFTER
    try:
        return pd.read_csv(dosya, encoding="utf-8-sig") if dosya.exists() else None
    except Exception:
        return None


# ======================= SEVİYE KALİTESİ, LİKİDİTE, PİYASA YAPISI, FORMASYON BAĞLAMI =======================
def seviye_kalitesi(d, seviye, a, bakis=250):
    """Bir destek/direnç bölgesinin kalitesini YALNIZCA temas sayısına bakmadan ölçer:
    reddedilme sertliği (dönüşün ATR cinsinden büyüklüğü), fitil oranı, dönüşlerdeki hacim, güncellik,
    rol değişimi (hem destek hem direnç olmuş mu) ve fiyatın seviyenin iki yanında kaç kez gidip geldiği."""
    x = d.tail(bakis)
    ph, pl = swing_noktalari(x)
    tol = 0.8 * a
    uyeler = sorted([(t, "tepe", float(p)) for t, p in ph.items() if abs(p - seviye) <= tol] +
                    [(t, "dip", float(p)) for t, p in pl.items() if abs(p - seviye) <= tol], key=lambda u: u[0])
    n = len(uyeler)
    hv = x["Volume"].sum() > 0
    def sonrasi(i, tip, p):
        sonra = x.iloc[i + 1:i + 11]
        if len(sonra) < 3:
            return None
        return ((p - sonra["Low"].min()) if tip == "tepe" else (sonra["High"].max() - p)) / a

    taban = {"tepe": [], "dip": []}          # aynı dönemde TÜM tepe/diplerin ardından görülen tipik salınım
    for tip_, seri_ in (("tepe", ph), ("dip", pl)):
        for t_, p_ in seri_.items():
            v_ = sonrasi(x.index.get_loc(t_), tip_, float(p_))
            if v_ is not None:
                taban[tip_].append(v_)
    tb = {k_: (float(np.median(v_)) if v_ else None) for k_, v_ in taban.items()}
    revs, goreli, fitiller, hacimler = [], [], [], []
    for t, tip, p in uyeler:
        i = x.index.get_loc(t)
        r_ = sonrasi(i, tip, p)
        if r_ is not None:
            revs.append(r_)
            if tb[tip]:
                goreli.append(r_ / tb[tip])
        b = x.iloc[i]
        aralik = b["High"] - b["Low"]
        if aralik > 0:
            fitiller.append(((b["High"] - max(b["Open"], b["Close"])) if tip == "tepe"
                             else (min(b["Open"], b["Close"]) - b["Low"])) / aralik)
        if hv and pd.notna(b["HACIM_ORT"]) and b["HACIM_ORT"] > 0:
            hacimler.append(b["Volume"] / b["HACIM_ORT"])
    rev = float(np.mean(revs)) if revs else None
    rel = float(np.mean(goreli)) if goreli else None
    fit = float(np.mean(fitiller)) if fitiller else None
    hac = float(np.mean(hacimler)) if hacimler else None
    yas = len(x) - 1 - x.index.get_loc(uyeler[-1][0]) if uyeler else None
    polarite = any(u[1] == "tepe" for u in uyeler) and any(u[1] == "dip" for u in uyeler)
    c = x["Close"].values
    durum = np.where(c > seviye + 0.25 * a, 1, np.where(c < seviye - 0.25 * a, -1, 0))
    dz = durum[durum != 0]
    gecis = int((np.diff(dz) != 0).sum()) if len(dz) > 1 else 0

    p = min(n, 4) / 4 * 20
    p += min(max(rel - 0.7, 0) / 1.0, 1) * 25 if rel is not None else 0
    p += min(fit / 0.5, 1) * 10 if fit is not None else 0
    p += max(min((hac - 0.8) / 0.7, 1), 0) * 10 if hac is not None else 0
    p += 0 if yas is None else 15 if yas <= 30 else 10 if yas <= 90 else 5 if yas <= 180 else 0
    p += 10 if polarite else 0
    p -= min(max(gecis - 2, 0) * 3, 12)
    maks = 80 + (10 if hv else 0)
    puan = int(round(max(0, min(100, p / maks * 100))))
    if rel is not None and rel < 1.0:
        puan = min(puan, 44)      # tipik salınımdan zayıf dönüş: çok test edilmiş olsa bile 'kalabalık ama yumuşak'
    etiket = "güçlü" if puan >= 70 else "orta" if puan >= 45 else "zayıf"

    y = []
    if n < 2:
        y.append(f"yalnızca {n} kez test edilmiş, tek başına yeterli kanıt değil")
    if rev is not None and rel is not None:
        y.append(f"dönüşler ortalama {rev:.1f} ATR sürmüş (aynı dönemdeki tipik tepe/dip salınımının {rel:.1f} katı: "
                 f"{'sert reddedilme' if rel >= 1.5 else 'sıradan' if rel >= 1.0 else 'yumuşak, bu seviyeye özgü bir tepki yok'})")
    elif rev is not None:
        y.append(f"dönüşler ortalama {rev:.1f} ATR sürmüş")
    if fit is not None and fit >= 0.5:
        y.append("uzun fitillerle sert geri itilmiş")
    if hac is not None:
        y.append("dönüşler yüksek hacimle olmuş" if hac >= 1.3 else "dönüşlerde hacim düşük" if hac < 0.8 else "dönüş hacmi normal")
    if yas is not None and yas > 120:
        y.append(f"son test {yas} mum önce, eskimiş olabilir")
    if polarite:
        y.append("hem destek hem direnç olarak çalışmış")
    if gecis >= 5:
        y.append("fiyat seviyenin iki yanında çok gidip gelmiş, çizgiden çok bir bölge gibi davranıyor")
    return {"seviye": float(seviye), "n": n, "rev_atr": rev, "goreli": rel, "fitil": fit, "hacim": hac, "yas": yas,
            "polarite": polarite, "gecis": gecis, "puan": puan, "etiket": etiket, "yorumlar": y}


def kalite_notu(an, seviye, n):
    q = (an.get("kalite") or {}).get(round(float(seviye), 6))
    if not q:
        return f"{n} kez test edilmiş"
    return f"{n} test, kalite {q['puan']}/100 ({q['etiket']})" + (": " + "; ".join(q["yorumlar"][:2]) if q["yorumlar"] else "")


def likidite_analizi(d, a, bakis=120):
    """Eşit tepe/dip havuzları (stop emirlerinin biriktiği yerler) ve likidite süpürmeleri
    (20 günlük zirve/dibi aşıp kapanışı geri çekme)."""
    x = d.tail(bakis + 5)
    ph, pl = swing_noktalari(x)
    esit_tepe = [k for k in seviye_kumele(list(ph.values), 0.5 * a) if k[1] >= 2]
    esit_dip = [k for k in seviye_kumele(list(pl.values), 0.5 * a) if k[1] >= 2]
    c, h, l = d["Close"], d["High"], d["Low"]
    ust_ref, alt_ref = h.shift(1).rolling(20).max(), l.shift(1).rolling(20).min()
    atr_s = d["ATR"]
    s_ust = (h > ust_ref + 0.2 * atr_s) & (c < ust_ref)      # en az 0.2 ATR taşma: gürültü fitilleri sayılmaz
    s_alt = (l < alt_ref - 0.2 * atr_s) & (c > alt_ref)
    hv = d["Volume"].tail(250).sum() > 0
    olaylar = []
    for maske, tip in ((s_ust, "üst"), (s_alt, "alt")):
        m = maske.tail(250)
        for t in m[m].index:
            i = d.index.get_loc(t)
            ai = d["ATR"].iloc[i] if pd.notna(d["ATR"].iloc[i]) and d["ATR"].iloc[i] > 0 else a
            ref = ust_ref.iloc[i] if tip == "üst" else alt_ref.iloc[i]
            derin = ((h.iloc[i] - ref) if tip == "üst" else (ref - l.iloc[i])) / ai
            sonra = d.iloc[i + 1:i + 6]
            sonuc = None
            if len(sonra) >= 3:
                sonuc = ((c.iloc[i] - sonra["Low"].min()) if tip == "üst" else (sonra["High"].max() - c.iloc[i])) / ai
            hac = None
            if hv and pd.notna(d["HACIM_ORT"].iloc[i]) and d["HACIM_ORT"].iloc[i] > 0:
                hac = d["Volume"].iloc[i] / d["HACIM_ORT"].iloc[i]
            olaylar.append({"t": t, "tip": tip, "ref": float(ref), "derinlik": float(derin), "sonuc": sonuc,
                            "hacim": hac, "bar_once": len(d) - 1 - i})
    olaylar.sort(key=lambda o: o["t"])
    med = float(np.median([o["derinlik"] for o in olaylar])) if olaylar else None
    tampon = float(min(max(1.2 * med, 0.5), 2.0)) if med is not None else 0.5
    degerlenen = [o for o in olaylar if o["sonuc"] is not None]
    geri = (sum(1 for o in degerlenen if o["sonuc"] >= 1.0) / len(degerlenen)) if degerlenen else None
    return {"esit_tepe": esit_tepe, "esit_dip": esit_dip, "olaylar": olaylar, "med_derinlik": med,
            "tampon": tampon, "geri_donus_orani": geri}


def stop_degerlendir(stop, fiyat, a, an, lik):
    """Uzun pozisyon stop'unun likidite süpürmesine (stop avına) açık olup olmadığını değerlendirir.
    Dönüş: (simge, metin, önerilen stop ya da None)."""
    if not lik:
        return ("⚪", "Likidite analizi yapılamadı.", None)
    tam = lik["tampon"] * a
    adaylar = [("destek", k[0]) for k in an["destek"]] + [("eşit dip havuzu", k[0]) for k in lik["esit_dip"]]
    adaylar = [(ad, s) for ad, s in adaylar if s < fiyat and s >= stop - 2 * a]
    riskli = [(ad, s) for ad, s in adaylar if stop > s - tam]
    if riskli:
        ad, s = min(riskli, key=lambda r: r[1])
        onerilen = s - tam
        konum = "üstünde" if stop >= s else "hemen altında"
        med = f" Geçmiş süpürmelerin medyan derinliği {lik['med_derinlik']:.1f} ATR." if lik["med_derinlik"] is not None else ""
        return ("⚠️", f"Stop ({fp(stop)}), {ad} {fp(s)} bölgesinin {konum}: stop emirleri genelde burada birikir, fiyat bölgeyi "
                      f"süpürüp geri dönse bile stop tetiklenebilir.{med} Stop'u {fp(onerilen)} altına almak (~{lik['tampon']:.1f} ATR tampon) "
                      "daha dayanıklıdır; ancak bu durumda risk de büyür, pozisyon boyutu küçültülmelidir.", onerilen)
    if adaylar:
        return ("✅", f"Stop, yakındaki likidite bölgelerinin ~{lik['tampon']:.1f} ATR ötesinde: süpürmelerden daha az etkilenir.", None)
    return ("✅", "Stop'un yakınında belirgin bir likidite bölgesi yok.", None)


def _yapi_dene(d, a, bakis, n=4):
    x = d.tail(bakis)
    if len(x) < 40:
        return None
    ph, pl = swing_noktalari(x, n)
    if len(ph) < 2 or len(pl) < 2:
        return None
    L = len(x)
    t_all = np.arange(L)
    pu = np.array([x.index.get_loc(i) for i in ph.index]); pv = ph.values.astype(float)
    ql = np.array([x.index.get_loc(i) for i in pl.index]); qv = pl.values.astype(float)
    if pu.max() - pu.min() < 15 or ql.max() - ql.min() < 15:
        return None
    su, iu = np.polyfit(pu, pv, 1)
    sl, il = np.polyfit(ql, qv, 1)
    sc, _ = np.polyfit(t_all, x["Close"].values, 1)
    r2 = float(np.corrcoef(t_all, x["Close"].values)[0, 1] ** 2)
    ust_c, alt_c = su * t_all + iu, sl * t_all + il
    ici = float(((x["High"].values <= ust_c + 0.5 * a) & (x["Low"].values >= alt_c - 0.5 * a)).mean())
    w0, w1 = ust_c[0] - alt_c[0], ust_c[-1] - alt_c[-1]
    drift = sc * L / a
    gen_atr = w1 / a
    paralel = abs(su - sl) * L / max((w0 + w1) / 2, 1e-9)
    tip, yon = "Belirsiz", None
    tu0 = int((np.abs(pv - (su * pu + iu)) <= 0.6 * a).sum()); tl0 = int((np.abs(qv - (sl * ql + il)) <= 0.6 * a).sum())
    if ici >= 0.8 and w0 > 0 and w1 > 0 and 1.5 <= gen_atr <= 14 and min(tu0, tl0) >= 2 and tu0 + tl0 >= 6:
        egim = max(abs(su), abs(sl)) * L / a
        if abs(drift) < 1.5 and egim < 2.5:
            tip, yon = "Yatay bant", "yatay"
        elif abs(drift) >= 2.0 and r2 >= 0.4 and paralel <= 0.4 and su * sl > 0 and np.sign(su) == np.sign(drift):
            tip, yon = ("Yükselen trend kanalı", "yukarı") if drift > 0 else ("Düşen trend kanalı", "aşağı")
        elif w1 < 0.6 * w0:
            tip, yon = "Daralan yapı (kama/üçgen)", "daralan"
        elif w1 > 1.5 * w0:
            tip, yon = "Genişleyen yapı", "genişleyen"
    kapanis = float(x["Close"].iloc[-1])
    t0, t1 = x.index[0], x.index[-1]
    if tip == "Yatay bant":
        ust_son, alt_son = float(np.median(pv)), float(np.median(qv))
        tu = int((np.abs(pv - ust_son) <= 0.6 * a).sum()); tl = int((np.abs(qv - alt_son) <= 0.6 * a).sum())
        cizgiler = [{"x": [t0, t1], "y": [ust_son, ust_son], "ad": "Bant üst", "dash": "dash", "renk": "royalblue"},
                    {"x": [t0, t1], "y": [alt_son, alt_son], "ad": "Bant alt", "dash": "dash", "renk": "royalblue"}]
    else:
        ust_son, alt_son = float(ust_c[-1]), float(alt_c[-1])
        tu = int((np.abs(pv - (su * pu + iu)) <= 0.6 * a).sum()); tl = int((np.abs(qv - (sl * ql + il)) <= 0.6 * a).sum())
        cizgiler = [{"x": [t0, t1], "y": [float(ust_c[0]), ust_son], "ad": "Kanal üst", "dash": "dash", "renk": "royalblue"},
                    {"x": [t0, t1], "y": [float(alt_c[0]), alt_son], "ad": "Kanal alt", "dash": "dash", "renk": "royalblue"}] if tip != "Belirsiz" else []
    genislik = ust_son - alt_son
    konum = (kapanis - alt_son) / genislik * 100 if genislik > 0 else None
    kirilim = None
    if tip != "Belirsiz":
        kirilim = "yukarı" if kapanis > ust_son + 0.5 * a else "aşağı" if kapanis < alt_son - 0.5 * a else None
    guven = "yüksek" if min(tu, tl) >= 3 and ici >= 0.9 else "orta" if min(tu, tl) >= 2 and ici >= 0.8 else "düşük"
    if tip == "Belirsiz":
        ozet = (f"Son {L} günde net bir yatay bant ya da trend kanalı oluşmadı (fiyatın çizgiler içinde kalma oranı %{ici * 100:.0f}, "
                f"yapı genişliği {gen_atr:.1f} ATR, R² {r2:.2f}). Bu dönemde çizilen seviyeler ve trend çizgileri daha az güvenilir kabul edilmeli.")
    else:
        if tip == "Yatay bant":
            ozet = (f"Yatay bant: fiyat {L} gündür {fp(alt_son)} – {fp(ust_son)} arasında gidip geliyor (genişlik {gen_atr:.1f} ATR). "
                    f"Üst sınır {tu}, alt sınır {tl} kez test edildi (güvenilirlik: {guven}).")
        elif yon in ("yukarı", "aşağı"):
            ozet = (f"{tip}: fiyat {L} gündür eğimli bir kanalın içinde (günlük eğim ~{sc / a:.2f} ATR, R² {r2:.2f}); "
                    f"üst çizgi {tu}, alt çizgi {tl} kez test edildi (güvenilirlik: {guven}).")
        else:
            ozet = (f"{tip}: tepe ve dip çizgileri {'birbirine yaklaşıyor' if yon == 'daralan' else 'birbirinden uzaklaşıyor'} "
                    f"(genişlik {w0 / a:.1f} → {gen_atr:.1f} ATR); üst çizgi {tu}, alt çizgi {tl} kez test edildi (güvenilirlik: {guven}). "
                    + ("Sıkışma sonrası sert bir kırılım gelebilir, yönü önceden belli değil." if yon == "daralan" else
                       "Oynaklık artıyor; seviyeler ve çizgiler daha az güvenilir."))
        if konum is not None and 0 <= konum <= 100 and yon in ("yatay", "yukarı", "aşağı"):
            ozet += f" Fiyat yapının %{konum:.0f} noktasında: "
            if yon == "yatay":
                ozet += ("üst sınıra yakın, satış baskısı beklenebilir; kırılım hacimle teyit edilmeli." if konum >= 75 else
                         "alt sınıra yakın; tutunma ya da aşağı kırılım izlenmeli." if konum <= 25 else
                         "bandın ortasında, yön avantajı zayıf; sınırlara yaklaşmayı beklemek daha anlamlı.")
            elif yon == "yukarı":
                ozet += ("alt çizgiye yakın: trend yönünde klasik geri çekilme bölgesi, ama alt çizgi kırılırsa kanal bozulur." if konum <= 35 else
                         "üst çizgiye yakın: yükselişte yorulma ya da kâr satışı riski var." if konum >= 80 else "kanalın orta bölgesinde.")
            elif yon == "aşağı":
                ozet += ("üst çizgiye yakın: düşüş trendinde tepki satışı bölgesi." if konum >= 65 else
                         "alt çizgiye yakın: düşüşün devamı ya da sert bir tepki olabilir." if konum <= 20 else "kanalın orta bölgesinde.")
        if konum is not None and (konum > 100 or konum < 0):
            ozet += f" Fiyat yapının {'üst sınırının üzerinde' if konum > 100 else 'alt sınırının altında'} (%{konum:.0f})."
        if kirilim:
            ozet += f" Dikkat: kapanış yapının {kirilim} yönünde dışına çıktı (0.5 ATR'den fazla); bu, yapının bozulduğuna işaret edebilir ama sahte kırılım da olabilir."
    return {"tip": tip, "yon": yon, "bakis": L, "ust": ust_son, "alt": alt_son, "genislik_atr": gen_atr,
            "r2": r2, "drift_atr": float(drift), "kanal_ici": ici, "temas_ust": tu, "temas_alt": tl,
            "konum": konum, "kirilim": kirilim, "guven": guven, "ozet": ozet, "cizgiler": cizgiler,
            "skor": ici + 0.1 * min(tu, tl, 4)}


def piyasa_yapisi(d, a):
    adaylar = [r for r in (_yapi_dene(d, a, b) for b in (60, 90, 120)) if r]
    uygun = [r for r in adaylar if r["tip"] != "Belirsiz"]
    if uygun:
        return max(uygun, key=lambda r: r["skor"])
    if adaylar:
        return adaylar[min(1, len(adaylar) - 1)]
    return {"tip": "Belirsiz", "yon": None, "ozet": "Yapı tespiti için yeterli tepe/dip yok.", "cizgiler": [], "konum": None}


def cift_tepe_dip(d, a, bakis=120):
    x = d.tail(bakis + 5)
    ph, pl = swing_noktalari(x)
    c = float(d["Close"].iloc[-1])
    out = []
    for seri, tip in ((ph, "tepe"), (pl, "dip")):
        idx = list(seri.index)
        if len(idx) < 2:
            continue
        t1, t2 = idx[-2], idx[-1]
        p1, p2 = float(seri[t1]), float(seri[t2])
        i1, i2 = x.index.get_loc(t1), x.index.get_loc(t2)
        if abs(p1 - p2) > 0.6 * a or not (10 <= i2 - i1 <= 60) or len(x) - 1 - i2 > 40:
            continue
        arada = x.iloc[i1:i2 + 1]
        if tip == "tepe":
            boyun, derin, ust = float(arada["Low"].min()), None, max(p1, p2)
            derin = (min(p1, p2) - boyun) / a
            hedef = boyun - (ust - boyun)
            durum = ("teyit edildi: boyun çizgisi aşağı kırıldı" if c < boyun - 0.25 * a else
                     "geçersiz: fiyat tepelerin üstüne çıktı" if c > ust + 0.5 * a else
                     f"oluşuyor: teyit için kapanış {fp(boyun)} altında olmalı")
        else:
            boyun, ust = float(arada["High"].max()), min(p1, p2)
            derin = (boyun - max(p1, p2)) / a
            hedef = boyun + (boyun - ust)
            durum = ("teyit edildi: boyun çizgisi yukarı kırıldı" if c > boyun + 0.25 * a else
                     "geçersiz: fiyat diplerin altına indi" if c < ust - 0.5 * a else
                     f"oluşuyor: teyit için kapanış {fp(boyun)} üstünde olmalı")
        if derin < 1.5:
            continue
        sev = (p1 + p2) / 2
        q = seviye_kalitesi(d, sev, a)
        nedenler = [f"iki {'tepe' if tip == 'tepe' else 'dip'} arası {i2 - i1} mum, aradaki sapma {derin:.1f} ATR",
                    f"bölge kalitesi {q['puan']}/100 ({q['etiket']})"]
        out.append({"ad": "Çift tepe" if tip == "tepe" else "Çift dip", "yon": -1 if tip == "tepe" else 1,
                    "puan": q["puan"], "etiket": "bağlamı güçlü" if q["puan"] >= 60 else "bağlamı orta" if q["puan"] >= 35 else "bağlamsız",
                    "nedenler": nedenler, "teyit": f"Durum: {durum}. Boyun çizgisi {fp(boyun)}, ölçülü hedef ~{fp(hedef)}."})
    return out


def formasyon_baglami(d, an, a):
    """Son mumdaki formasyonları ve çift tepe/dip adaylarını bağlamla (seviye kalitesi, yapı içindeki konum,
    hacim, trend) puanlar. Bağlamsız formasyon tek başına güvenilir sayılmaz."""
    out = []
    s = d.iloc[-1]
    kal = an.get("kalite") or {}
    yapi = an.get("yapi") or {}
    hac = (s["Volume"] / s["HACIM_ORT"]) if d["Volume"].tail(60).sum() > 0 and pd.notna(s["HACIM_ORT"]) and s["HACIM_ORT"] > 0 else None
    for yon, metin in mum_formasyonlari(d):
        ad = metin.split(":")[0]
        yonler = [yon] if yon != 0 else [1, -1]
        en = None
        for y_ in yonler:
            liste = an["destek"] if y_ > 0 else an["direnc"]
            for k in liste:
                uzak = abs((s["Low"] if y_ > 0 else s["High"]) - k[0])
                if uzak <= 0.6 * a:
                    q = kal.get(round(float(k[0]), 6))
                    if q and (en is None or q["puan"] > en[1]["puan"]):
                        en = (k, q, y_)
        puan, ned = 0, []
        if en:
            k, q, y_ = en
            puan += 50 if q["puan"] >= 70 else 35 if q["puan"] >= 45 else 15
            ned.append(f"{'destek' if y_ > 0 else 'direnç'} {fp(k[0])} bölgesinde (bölge kalitesi {q['puan']}/100, {q['etiket']})")
        else:
            ned.append("belirgin bir destek/direnç bölgesinde değil")
        kon = yapi.get("konum")
        ref_yon = en[2] if en else yon
        if kon is not None and ref_yon != 0 and ((ref_yon > 0 and kon <= 30) or (ref_yon < 0 and kon >= 70)):
            puan += 20
            ned.append(f"{yapi.get('tip', 'yapı').lower()} içinde {'alt' if ref_yon > 0 else 'üst'} sınıra yakın")
        if hac is not None and hac >= 1.3:
            puan += 20
            ned.append(f"hacim ortalamanın {hac:.1f} katı")
        elif hac is not None:
            ned.append(f"hacim düşük ({hac:.1f}x), teyit zayıf")
        if (ref_yon > 0 and s["Close"] < s["SMA20"]) or (ref_yon < 0 and s["Close"] > s["SMA20"]):
            puan += 10
            ned.append("önceki hareketin tersine dönüş bağlamı var")
        teyit = ("Teyit: bir sonraki mumun bu mumun yükseğinin (" + fp(s["High"]) + ") üzerinde kapanması." if ref_yon > 0 else
                 "Teyit: bir sonraki mumun bu mumun düşüğünün (" + fp(s["Low"]) + ") altında kapanması." if ref_yon < 0 else
                 "Doji tek başına yön vermez; sonraki mumun yönü beklenir.")
        out.append({"ad": ad, "yon": yon, "puan": puan,
                    "etiket": "bağlamı güçlü" if puan >= 60 else "bağlamı orta" if puan >= 35 else "bağlamsız: tek başına güvenilir değil",
                    "nedenler": ned, "teyit": teyit})
    out += cift_tepe_dip(d, a)
    return out


def baglamli_ozet(an):
    """Yapı, seviye kalitesi, likidite ve formasyonları birlikte yorumlayan satırlar."""
    L = []
    y = an.get("yapi")
    if y:
        L.append("- **Piyasa yapısı:** " + y["ozet"])
    kal = an.get("kalite") or {}
    for ad, liste in (("Destek", an["destek"]), ("Direnç", an["direnc"])):
        if not liste:
            continue
        k = liste[0]
        q = kal.get(round(float(k[0]), 6))
        if not q:
            continue
        neden = "; ".join(q["yorumlar"][:3])
        if k[1] >= 3 and q["puan"] < 45:
            L.append(f"- **{ad} {fp(k[0])}:** {k[1]} kez test edilmiş olsa da kalite {q['puan']}/100 ({q['etiket']}): {neden}. "
                     "Temas sayısı tek başına yeterli kanıt değil; bu bölgeyi güçlü saymadan önce hacimli bir tepki görmek daha sağlıklı.")
        elif q["puan"] >= 70:
            L.append(f"- **{ad} {fp(k[0])}:** kalite {q['puan']}/100 (güçlü): {neden}.")
        elif k[1] < 2:
            L.append(f"- **{ad} {fp(k[0])}:** yalnızca {k[1]} test, kalite {q['puan']}/100 ({q['etiket']}). Zayıf bir bölge, kırılması şaşırtıcı olmaz.")
        else:
            L.append(f"- **{ad} {fp(k[0])}:** kalite {q['puan']}/100 ({q['etiket']}): {neden}.")
    lik = an.get("likidite")
    if lik:
        yakin = [o for o in lik["olaylar"] if o["bar_once"] <= 60]
        if yakin:
            son = yakin[-1]
            nu, na = sum(1 for o in yakin if o["tip"] == "üst"), sum(1 for o in yakin if o["tip"] == "alt")
            L.append(f"- **Likidite süpürmesi:** son 60 mumda {nu} kez 20 günlük zirve, {na} kez 20 günlük dip seviyesi aşılıp kapanış geri çekildi "
                     f"(en yenisi {son['t']:%d.%m.%Y}, {'üst' if son['tip'] == 'üst' else 'alt'} süpürme). Bu, stop emirlerinin süpürüldüğü "
                     "bölgelere işaret eder; stop'u belirgin bir seviyenin hemen ötesine koymak riskli olabilir.")
        if lik["esit_dip"] or lik["esit_tepe"]:
            parcalar = []
            if lik["esit_dip"]:
                parcalar.append("eşit dipler " + ", ".join(fp(k[0]) for k in lik["esit_dip"][:2]) + " (altında stoplar birikmiş olabilir)")
            if lik["esit_tepe"]:
                parcalar.append("eşit tepeler " + ", ".join(fp(k[0]) for k in lik["esit_tepe"][:2]) + " (üstünde stoplar birikmiş olabilir)")
            L.append("- **Stop birikimi:** " + "; ".join(parcalar) + ". Fiyat bu havuzlara çekilip süpürüldükten sonra yön değiştirebilir.")
    for f in an.get("formasyonlar") or []:
        L.append(f"- **{f['ad']}:** {f['etiket']} ({f['puan']}/100) — " + "; ".join(f["nedenler"]) + ". " + f["teyit"])
    return L


# ======================= GERİYE DÖNÜK TEST =======================
def rsi_poz(r, al=30, sat=55):
    poz, durum = [], 0
    for x in r:
        if pd.isna(x):
            poz.append(0)
            continue
        if durum == 0 and x < al:
            durum = 1
        elif durum == 1 and x > sat:
            durum = 0
        poz.append(durum)
    return pd.Series(poz, index=r.index)


def stratejiler(d):
    c = d["Close"]
    return {
        "Al-Tut (referans)": pd.Series(1, index=d.index),
        "Trend: SMA50 > SMA200": (d["SMA50"] > d["SMA200"]).astype(int),
        "Trend: Fiyat > SMA200": (c > d["SMA200"]).astype(int),
        "Geri dönüş: RSI<30 al, >55 sat": rsi_poz(d["RSI"]),
    }


def backtest(c, sinyal, maliyet=0.001):
    """Sinyal bugün oluşur, pozisyon yarın alınır (ileriye bakma hatası yok)."""
    getiri = c.pct_change().fillna(0)
    poz = sinyal.shift(1).fillna(0)
    islem = poz.diff().abs().fillna(poz.abs())
    net = poz * getiri - islem * maliyet
    return net, (1 + net).cumprod(), poz


def metrikler(net, egri, poz, yil_gun=252):
    yil = len(net) / yil_gun
    son = egri.iloc[-1]
    ids = (poz.diff().fillna(poz) > 0).cumsum().where(poz > 0)
    islemler = (1 + net).groupby(ids).prod() - 1
    return {
        "toplam": son - 1,
        "cagr": son ** (1 / yil) - 1 if yil > 0 and son > 0 else np.nan,
        "mdd": (egri / egri.cummax() - 1).min(),
        "sharpe": net.mean() / net.std() * np.sqrt(yil_gun) if net.std() > 0 else np.nan,
        "islem": len(islemler),
        "kazanma": (islemler > 0).mean() if len(islemler) else np.nan,
    }


# ======================= GRAFİK =======================
def grafik(d, gun, seviyeler=None, uyumsuz=None, kanal=None):
    x = d.tail(gun)
    hv = x["Volume"].sum() > 0
    satir = ["fiyat"] + (["hacim"] if hv else []) + ["rsi", "macd"]
    oran = {"fiyat": .46 if hv else .55, "hacim": .14, "rsi": .18 if hv else .20, "macd": .22 if hv else .25}
    rw = {ad: i + 1 for i, ad in enumerate(satir)}
    fig = make_subplots(rows=len(satir), cols=1, shared_xaxes=True, row_heights=[oran[s_] for s_ in satir],
                        vertical_spacing=0.03)
    fig.add_trace(go.Candlestick(x=x.index, open=x["Open"], high=x["High"], low=x["Low"],
                                 close=x["Close"], name="Fiyat", increasing_line_color="#10B981", decreasing_line_color="#EF4444",
                                 increasing_fillcolor="#10B981", decreasing_fillcolor="#EF4444"), row=rw["fiyat"], col=1)
    for n in (20, 50, 200):
        fig.add_trace(go.Scatter(x=x.index, y=x[f"SMA{n}"], name=f"SMA{n}", line=dict(width=1.3)), row=rw["fiyat"], col=1)
    for k, ad in (("BBu", "Bollinger üst"), ("BBl", "Bollinger alt")):
        fig.add_trace(go.Scatter(x=x.index, y=x[k], name=ad, line=dict(width=1, dash="dot", color="gray")), row=rw["fiyat"], col=1)

    # hacim paneli + kırılım işaretleri
    tey = x["KTEYIT"] if hv else pd.Series(False, index=x.index)
    isaretler = (
        (x["KUST"] & tey, "triangle-up", "green", "Hacim teyitli yukarı kırılım", x["Low"] * 0.985),
        (x["KALT"] & tey, "triangle-down", "red", "Hacim teyitli aşağı kırılım", x["High"] * 1.015),
        (x["KUST"] & ~tey, "triangle-up-open", "gray", "Hacim teyitsiz yukarı kırılım", x["Low"] * 0.985),
        (x["KALT"] & ~tey, "triangle-down-open", "gray", "Hacim teyitsiz aşağı kırılım", x["High"] * 1.015),
    )
    for maske, simge, renk, ad, yy in isaretler:
        if maske.any():
            fig.add_trace(go.Scatter(x=x.index[maske.values], y=yy[maske].values, mode="markers", name=ad,
                                     marker=dict(symbol=simge, size=11, color=renk, line=dict(width=1.5, color=renk))),
                          row=rw["fiyat"], col=1)
    if hv:
        ren = list(np.where(x["Close"] >= x["Open"], "rgba(38,166,154,0.65)", "rgba(239,83,80,0.65)"))
        fig.add_trace(go.Bar(x=x.index, y=x["Volume"], marker_color=ren, name="Hacim"), row=rw["hacim"], col=1)
        fig.add_trace(go.Scatter(x=x.index, y=x["HACIM_ORT"], name="Hacim ort. (20g)",
                                 line=dict(width=1.5, color="orange")), row=rw["hacim"], col=1)

    fig.add_trace(go.Scatter(x=x.index, y=x["RSI"], name="RSI", line=dict(width=1.3)), row=rw["rsi"], col=1)
    fig.add_hline(y=70, line_dash="dot", row=rw["rsi"], col=1)
    fig.add_hline(y=30, line_dash="dot", row=rw["rsi"], col=1)
    fig.add_trace(go.Bar(x=x.index, y=x["MACDh"], name="MACD hist."), row=rw["macd"], col=1)
    fig.add_trace(go.Scatter(x=x.index, y=x["MACD"], name="MACD", line=dict(width=1.2)), row=rw["macd"], col=1)
    fig.add_trace(go.Scatter(x=x.index, y=x["MACDs"], name="Sinyal", line=dict(width=1.2)), row=rw["macd"], col=1)

    # uyumsuzluk çizgileri (fiyat panelinde ve ilgili gösterge panelinde)
    gorunen = [u for u in (uyumsuz or []) if u["t1"] >= x.index[0]][-6:]
    gosterildi = set()
    for u in gorunen:
        renk = "green" if u["yon"] > 0 else "red"
        ad = f"{u['gosterge']} {'pozitif' if u['yon'] > 0 else 'negatif'} uyumsuzluk"
        goster = ad not in gosterildi
        gosterildi.add(ad)
        fig.add_trace(go.Scatter(x=[u["t1"], u["t2"]], y=[u["p1"], u["p2"]], mode="lines+markers",
                                 line=dict(color=renk, width=2, dash="dash"), marker=dict(size=7), name=ad,
                                 legendgroup=ad, showlegend=goster), row=rw["fiyat"], col=1)
        sat = rw["rsi"] if u["gosterge"] == "RSI" else rw["macd"]
        fig.add_trace(go.Scatter(x=[u["t1"], u["t2"]], y=[u["i1"], u["i2"]], mode="lines+markers",
                                 line=dict(color=renk, width=2, dash="dash"), marker=dict(size=7), name=ad,
                                 legendgroup=ad, showlegend=False), row=sat, col=1)

    for fiyat_, ad_, renk_ in (seviyeler or []):
        fig.add_hline(y=fiyat_, line_dash="dot", line_color=renk_, line_width=1, annotation_text=ad_,
                      annotation_position="right", row=rw["fiyat"], col=1)
    for c_ in (kanal or []):
        fig.add_trace(go.Scatter(x=c_["x"], y=c_["y"], mode="lines", name=c_["ad"],
                                 line=dict(width=2, dash=c_["dash"], color=c_.get("renk", "royalblue"))),
                      row=rw["fiyat"], col=1)
    fig.update_layout(height=880 if hv else 780, xaxis_rangeslider_visible=False, legend=dict(orientation="h"),
                      margin=dict(l=10, r=10, t=30, b=10))
    return fig


# ======================= VERİ =======================
@st.cache_data(ttl=900, show_spinner="Veri çekiliyor...")
def yukle(sembol):
    try:
        hist = yf.Ticker(sembol).history(period="max", auto_adjust=True)  # bölünme/temettüye göre düzeltilmiş
    except Exception:
        hist = None
    try:
        v = ha.veri_topla(sembol)
    except SystemExit:
        v = None
    except Exception:
        v = None
    return hist, v


def temel_ozet(v, hist):
    """Temel skor (teknik hariç, 100 üzerinden), kapsam %, metrikler, bayraklar, bileşenler."""
    if not v:
        return None, 0, None, [], []
    t52 = ha.teknik(hist.tail(252))
    m = ha.temel(v)
    _, bil, _ = ha.puanla(m, t52)
    bil = [b for b in bil if b[0] != "Teknik trend"]
    tp, tm = sum(b[1] for b in bil), sum(b[2] for b in bil)
    skor = round(tp / tm * 100) if tm else None
    return skor, round(tm / 90 * 100), m, ha.bayraklar(m, t52), bil


# ======================= NET ANLATI: TEK HİKAYE, KOŞULLU SENARYO, GEÇERSİZ KILMA =======================
# Fiyat/stop/hedef/risk-ödül hesapları Decimal ile yapılır; ekranda float görünümüne çevrilir.
ZAMAN_STOP_GUN = 15
ANA_GRUP = ("Uzun vadeli trend", "ADX (trend gücü)", "Fibonacci")   # yavaş, büyük resim göstergeleri


def dc(x):
    """float / numpy / pandas değerini güvenli biçimde Decimal'e çevirir."""
    return Dc(str(float(x)))


def ana_trend_oku(d, haf):
    """ANA YÖN: yalnızca yavaş göstergeler (SMA200, SMA50/200, haftalık trend).
    RSI, MACD, mum, hacim gibi hızlı göstergeler buraya ASLA karışmaz."""
    s = d.iloc[-1]
    parcalar = []
    if pd.notna(s["SMA200"]):
        ust = s["Close"] > s["SMA200"]
        parcalar.append((1 if ust else -1, f"Fiyat 200 günlük ortalamanın ({fp(s['SMA200'])}) {'üstünde' if ust else 'altında'}"))
        gc = s["SMA50"] > s["SMA200"]
        parcalar.append((1 if gc else -1, f"50 günlük ortalama 200 günlüğün {'üstünde' if gc else 'altında'}"))
    if haf:
        yon, metin = haf["haftalik"]
        parcalar.append((yon, metin))
    eg = sma200_egimi(d)
    if eg and pd.notna(s["SMA200"]):
        parcalar.append((eg["yon"], f"200 günlük ortalama {'yukarı eğimli' if eg['yon'] > 0 else 'aşağı eğimli' if eg['yon'] < 0 else 'yatay'} (son 1 ayda %{eg['pct']:+.1f})"))
    if len(parcalar) < 2:
        return {"yon": 0, "ad": "BELİRSİZ", "puan": 0, "parcalar": parcalar, "zayif": False, "yeterli": False}
    puan = sum(p for p, _ in parcalar)
    yon = 1 if puan >= 2 else -1 if puan <= -2 else 0
    adx_ = s["ADX"]
    return {"yon": yon, "ad": {1: "YUKARI", -1: "AŞAĞI", 0: "YATAY / KARIŞIK"}[yon], "puan": puan, "parcalar": parcalar,
            "zayif": bool(pd.notna(adx_) and adx_ < 20), "yeterli": True}


def kisa_vade_oku(d):
    """KISA VADELİ TEPKİ: hızlı göstergeler (20g ortalama, MACD ivmesi, son 5 gün, RSI aşırılığı).
    Bu katman yalnızca zamanlama notudur, ana yönü değiştirmez."""
    s, c = d.iloc[-1], d["Close"]
    parcalar, puan = [], 0
    ust20 = s["Close"] > s["SMA20"]
    parcalar.append((1 if ust20 else -1, f"Fiyat 20 günlük ortalamanın ({fp(s['SMA20'])}) {'üstünde' if ust20 else 'altında'}"))
    mh = s["MACDh"] > 0
    parcalar.append((1 if mh else -1, f"MACD ivmesi {'yukarı' if mh else 'aşağı'}"))
    g5 = float(c.iloc[-1] / c.iloc[-6] - 1) if len(c) > 6 else 0.0
    parcalar.append((1 if g5 > 0 else -1, f"Son 5 günde fiyat %{g5 * 100:+.1f} değişti"))
    puan = sum(p for p, _ in parcalar)
    r = s["RSI"]
    if r > 70:
        durum, tepki = "ISINMIŞ", -1
        parcalar.append((-1, f"RSI {r:.0f}: kısa vadede aşırı alım, geri çekilme riski"))
        puan -= 1
    elif r < 30:
        durum, tepki = "AŞIRI SATILMIŞ", 1
        parcalar.append((1, f"RSI {r:.0f}: kısa vadede aşırı satım, tepki yükselişi gelebilir"))
        puan += 1
    elif puan >= 2:
        durum, tepki = "İVME YUKARI", 1
    elif puan <= -2:
        durum, tepki = "İVME AŞAĞI", -1
    else:
        durum, tepki = "KARARSIZ", 0
    return {"ad": durum, "yon": tepki, "puan": puan, "parcalar": parcalar}


def tek_hikaye(ana, kisa):
    """İki katmanı birleştirip TEK cümlelik başlık ve kısa açıklama üretir. (başlık, açıklama, çelişki_var_mı)"""
    ay, kd = ana["yon"], kisa["ad"]
    if not ana["yeterli"]:
        return ("Ana yön belirlenemedi (veri kısa).",
                "Uzun vadeli göstergeler için yeterli geçmiş yok; kısa vadeli sinyaller tek başına güvenilir sayılmamalı.", False)
    zay = " (Ancak ADX düşük: trend zayıf, yön avantajı sınırlı.)" if ana["zayif"] and ay != 0 else ""
    if ay == 1:
        if kd in ("ISINMIŞ",):
            return ("Ana yön YUKARI; kısa vadede fiyat ısınmış.",
                    "Yükseliş sürebilir ama kısa süreli geri çekilme normal sayılır. Geri çekilme, ana yönü bozmaz." + zay, True)
        if kd in ("İVME AŞAĞI",):
            return ("Ana yön YUKARI; kısa vadede satış baskısı var.",
                    "Bu şimdilik yükseliş içinde bir nefes alma gibi duruyor. Ana yön bozulmadığı sürece büyük resim yukarı kalır." + zay, True)
        if kd == "AŞIRI SATILMIŞ":
            return ("Ana yön YUKARI; fiyat kısa vadede sert satılmış.",
                    "Yükseliş trendinde sert düşüş çoğu zaman tepki alımı getirir; ama destek kırılırsa bu yorum geçersiz olur." + zay, True)
        if kd == "İVME YUKARI":
            return ("Ana yön YUKARI; kısa vade de aynı yönde.",
                    "İki katman birbirini doğruluyor: hem büyük resim hem son günlerin ivmesi yukarı." + zay, False)
        return ("Ana yön YUKARI; kısa vade kararsız.", "Büyük resim olumlu, kısa vadede net bir yön yok." + zay, False)
    if ay == -1:
        if kd in ("İVME YUKARI", "AŞIRI SATILMIŞ"):
            return ("Ana yön AŞAĞI; kısa vadedeki yükseliş şimdilik TEPKİ sayılır.",
                    "Düşüş trendinde yukarı hareket çoğu zaman geçici tepkidir, trend dönüşü değil. Dönüş için ana yön göstergelerinin düzelmesi gerekir." + zay, True)
        if kd == "ISINMIŞ":
            return ("Ana yön AŞAĞI; fiyat tepki yükselişinde ısınmış.",
                    "Düşüş trendindeki sert tepki yükselişleri genelde dirençte satışa takılır." + zay, True)
        if kd == "İVME AŞAĞI":
            return ("Ana yön AŞAĞI; kısa vade de aynı yönde.",
                    "İki katman birbirini doğruluyor: satıcılar hem büyük resimde hem kısa vadede baskın." + zay, False)
        return ("Ana yön AŞAĞI; kısa vade kararsız.", "Büyük resim olumsuz, kısa vadede net bir yön yok." + zay, False)
    return ("Ana yön NET DEĞİL (yatay / karışık).",
            "Büyük resimde yön avantajı yok. Bu durumda kısa vadeli sinyaller daha az güvenilir; destek ve direnç seviyeleri daha belirleyici olur.", False)


def seviye_haritasi(d, an, plan):
    """Karar seviyelerini Decimal olarak toplar: destek, direnç, hedefler, tehlike (stop) seviyesi."""
    s = d.iloc[-1]
    fiyat, a = dc(an["fiyat"]), dc(an["atr"])
    ks = dc(an["destek"][0][0]) if an["destek"] else None
    kr = dc(an["direnc"][0][0]) if an["direnc"] else None
    ust_h = None
    if kr is not None:
        if len(an["direnc"]) > 1:
            ust_h = dc(an["direnc"][1][0])
        elif an["fib"] and an["fib"].get("hedef"):
            ust_h = next((dc(v_) for v_ in an["fib"]["hedef"].values() if dc(v_) > kr), None)
        if ust_h is None:
            ust_h = kr + 2 * a
    alt_h = None
    if ks is not None:
        if len(an["destek"]) > 1:
            alt_h = dc(an["destek"][1][0])
        elif pd.notna(s["SMA200"]) and dc(s["SMA200"]) < ks:
            alt_h = dc(s["SMA200"])
        else:
            alt_h = ks - 2 * a
    # Aşama 4: dar bölge sınırları (keskin motor varsa), yoksa eski yaklaşım
    zd = an["destek"][0][2] if an["destek"] and len(an["destek"][0]) > 2 else None
    zr = an["direnc"][0][2] if an["direnc"] and len(an["direnc"][0]) > 2 else None
    al_alt = dc(zd["alt"]) if zd else ks
    al_ust = dc(zd["ust"]) if zd else (ks + Dc("0.5") * a if ks is not None else None)
    sat_alt = dc(zr["alt"]) if zr else kr
    sat_ust = dc(zr["ust"]) if zr else kr
    if ks is not None and zd:
        tehlike = min(al_alt - Dc("0.5") * a, ks - a)        # alım bölgesinden en az 1 ATR aşağıda: gürültüyle tetiklenmesin
    else:
        tehlike = ks - Dc("0.5") * a if ks is not None else fiyat - 2 * a
    kal = an.get("kalite") or {}
    kq = lambda k_: (kal.get(round(float(k_), 6)) or {}).get("puan") if k_ is not None else None
    return {"fiyat": fiyat, "a": a, "ks": ks, "kr": kr, "ust_h": ust_h, "alt_h": alt_h, "tehlike": tehlike,
            "s20": dc(s["SMA20"]), "ks_q": kq(ks), "kr_q": kq(kr), "al_alt": al_alt, "al_ust": al_ust,
            "sat_alt": sat_alt, "sat_ust": sat_ust, "zd": zd, "zr": zr}


def senaryolari_kur(d, an, ana, kisa, lv):
    """Üç koşullu senaryoyu kurar ve kural tabanlı üstünlük puanıyla sıralar. Yüzde olasılık VERMEZ."""
    f, ks, kr = lv["fiyat"], lv["ks"], lv["kr"]
    a = lv["a"]
    yuk = float(ana["puan"]) + 0.5 * kisa["puan"]
    asg = -yuk
    if lv["kr_q"] is not None:
        yuk += -0.5 if lv["kr_q"] >= 70 else 0.5 if lv["kr_q"] < 45 else 0
    if lv["ks_q"] is not None:
        asg += -0.5 if lv["ks_q"] >= 70 else 0.5 if lv["ks_q"] < 45 else 0
    son5 = d.tail(5)
    if (son5["KUST"] & son5["KTEYIT"]).any():
        yuk += 0.5
    if (son5["KALT"] & son5["KTEYIT"]).any():
        asg += 0.5
    yatay = 0.0
    yatay += 1.5 if ana["yon"] == 0 else 0
    yatay += 1.0 if ana["zayif"] else 0
    y = an.get("yapi") or {}
    yatay += 1.0 if y.get("tip") == "Yatay bant" else 0
    if ks is not None and kr is not None and kr > ks:
        konum = (f - ks) / (kr - ks)
        yatay += 0.5 if Dc("0.25") <= konum <= Dc("0.75") else 0

    notq = lambda q_: f" (bu bölgenin kalitesi {q_}/100)" if q_ is not None else ""
    if kr is not None:
        yuk_k = f"Fiyat {fp(ks) if ks is not None else fp(lv['s20'])} üstünde kalır ve günlük kapanış {fp(kr)} üstüne atarsa{notq(lv['kr_q'])}"
        yuk_s = (f"yol açılır, ilk hedef {fp(lv['ust_h'])} civarı olur. Hacim, 20 günlük ortalamanın 1,5 katını aşarsa kırılım daha güvenilir sayılır.")
    else:
        yuk_k = f"Fiyat {fp(lv['s20'])} (20 günlük ortalama) üstünde tutunursa"
        yuk_s = "üstte tarihi engel yok, yükseliş sürebilir. 20 günlük ortalama altında kapanış gelene kadar yön yukarı sayılır."
    if ks is not None and kr is not None:
        yat_k = f"Fiyat {fp(ks)} ile {fp(kr)} arasında kalırsa"
    else:
        yat_k = "Fiyat belirgin bir seviyeyi aşamadan gidip gelirse"
    yat_s = "yön oluşmaz; bu aralıkta trend sinyalleri sık yanıltır, kırılım yönünü beklemek daha mantıklı olur."
    if ks is not None:
        asg_k = f"Günlük kapanış {fp(ks)} altına inerse{notq(lv['ks_q'])}"
        asg_s = f"destek kırılmış sayılır, düşüş {fp(lv['alt_h'])} bölgesine kadar uzayabilir."
    else:
        asg_k = f"Fiyat {fp(lv['tehlike'])} altına inerse"
        asg_s = "altında teyitli destek olmadığı için düşüş hızlanabilir."
    liste = [{"ad": "Yükseliş", "ikon": "🟢", "kosul": yuk_k, "sonuc": yuk_s, "skor": yuk},
             {"ad": "Yatay", "ikon": "⚪", "kosul": yat_k, "sonuc": yat_s, "skor": yatay},
             {"ad": "Düşüş", "ikon": "🔴", "kosul": asg_k, "sonuc": asg_s, "skor": asg}]
    liste.sort(key=lambda x: -x["skor"])
    etiketler = ["En öne çıkan", "İkinci ihtimal", "Daha zayıf ihtimal"]
    for i, sc in enumerate(liste):
        sc["etiket"] = etiketler[i]
    net = (liste[0]["skor"] - liste[1]["skor"]) >= 0.75
    return liste, net


def fiyat_merdiveni(lv):
    """Fiyatı bölgelere ayırır: her bölgede ne olduğu düz Türkçe. (lo, hi, bölge, anlam)"""
    f, ks, kr, uh, st_ = lv["fiyat"], lv["ks"], lv["kr"], lv["ust_h"], lv["stop"]
    satir = []
    if kr is not None:
        satir.append((uh, None, f"{fp(uh)} ve üstü", "Hedef bölgesi. Yükseliş senaryosu tamamlandı; kâr almak ya da stop'u yukarı çekmek düşünülen yer."))
        satir.append((kr, uh, f"{fp(kr)} – {fp(uh)}", "Kırılım sonrası yol. Yükseliş senaryosu çalışıyor."))
    if ks is not None and kr is not None:
        satir.append((ks, kr, f"{fp(ks)} – {fp(kr)}", "Bekleme aralığı. Yön net değil, kırılım beklenir."))
    elif ks is not None:
        satir.append((ks, None, f"{fp(ks)} ve üstü", "Destek üstünde. Yükseliş sürüyor, üstte yakın engel görünmüyor."))
    elif kr is None:
        satir.append((st_, None, f"{fp(st_)} ve üstü", "Teknik seviye görünmüyor; ATR tabanlı stop üstünde."))
    else:
        satir.append((st_, kr, f"{fp(st_)} – {fp(kr)}", "Direnç altı. Altta teyitli destek yok; yön için direncin kırılması beklenir."))
    if ks is not None:
        satir.append((st_, ks, f"{fp(st_)} – {fp(ks)}", "Tehlike bölgesi. Destek kırıldı; fikir zayıflıyor, çıkış bölgesi."))
    satir.append((None, st_, f"{fp(st_)} altı", "Fikir geçersiz. Planlanan çıkış bölgesi."))
    return [(lo, hi, b, an_, (lo is None or f >= lo) and (hi is None or f < hi)) for lo, hi, b, an_ in satir]


def gecersiz_kilma(d, an, ana, lv, plan, flags, haberler, para=""):
    """Fikrin ne zaman çöpe gittiğini ve zararın nerede kesileceğini hesaplar."""
    f, a, ks, kr = lv["fiyat"], lv["a"], lv["ks"], lv["kr"]
    s = d.iloc[-1]
    stop = lv["tehlike"]
    lik_not, lik_simge = None, None
    if an.get("likidite") and ks is not None:
        simge, metin, oner = stop_degerlendir(float(stop), float(f), float(a), an, an["likidite"])
        lik_simge, lik_not = simge, metin
        if oner is not None and dc(oner) < stop:
            stop = dc(oner)
    lv["stop"] = stop
    risk = f - stop
    r = {"stop": stop, "lik_not": lik_not, "lik_simge": lik_simge}
    ters = ana["yon"] < 0
    if not ters:
        r["fikir"] = "Yükseliş fikri"
        r["cop"] = f"Günlük kapanış {fp(lv['tehlike'])} altında gelirse bu fikir çöpe gider (destek kırılmış demektir)."
        if pd.notna(s["SMA200"]) and f > dc(s["SMA200"]):
            r["buyuk"] = (f"Daha büyük alarm: günlük kapanış 200 günlük ortalamanın ({fp(s['SMA200'])}) altına inerse "
                          "ana trend de bozulmuş sayılır; bu noktada yeni alım fikri tamamen sorgulanmalı.")
    else:
        r["fikir"] = "Yükseliş (toparlanma) fikri: ana yöne ters"
        r["cop"] = (f"Bu alım ana yöne ters olduğu için daha sıkı davranmak gerekir: günlük kapanış {fp(lv['tehlike'])} altında gelirse fikir çöpe gider."
                    + (f" Düşüş görüşü ise günlük kapanış {fp(kr + Dc('0.5') * a)} üstünde geçersiz olur." if kr is not None else ""))
    r["stop_cumle"] = (f"Zarar kes (stop): {fp(stop)}. Şu fiyata göre %{fp((risk / f) * 100)} uzakta, yani {fp(risk / a)} günlük ortalama hareket (ATR) kadar."
                       + (f" Alarm seviyesi {fp(lv['tehlike'])}; stop, stop avına karşı tampon için biraz altına konmuştur." if stop < lv["tehlike"] else ""))
    if risk / a > 4:
        r["stop_uyari"] = "Stop geniş: pozisyon boyutunu küçük tutmak gerekir (Pozisyon Hesabı sekmesi adedi hesaplar)."
    elif risk / a < 1:
        r["stop_uyari"] = "Stop dar: normal günlük dalgalanmayla tetiklenebilir."
    hedef = lv["ust_h"] if lv["ust_h"] is not None else (dc(plan["hedef"]) if plan else f + 3 * a)
    r["hedef"] = hedef
    rr = (hedef - f) / risk if risk > 0 else Dc("0")
    r["rr"] = rr
    r["rr_cumle"] = (f"Risk/ödül {fp(rr)}: " + ("iyi, kazanç beklentisi riskin 2 katı ya da fazlası." if rr >= 2 else
                     "kabul edilebilir." if rr >= Dc("1.5") else "zayıf: bu fiyattan giriş yerine daha iyi bir fiyat (desteğe yakın) beklemek daha dengeli olabilir."
                     if rr >= 1 else "kötü: kazanç beklentisi kayıptan küçük."))
    esik = f + (hedef - f) / 3
    r["zaman"] = (f"Zaman stopu: giriş sonrası {ZAMAN_STOP_GUN} işlem günü geçtiği halde fiyat {fp(esik)} üstüne çıkamadıysa fikir bayatlamış sayılır; "
                  "sermayeyi bağlı tutmak için yeni bir neden aramak gerekir.")
    ek = []
    kritik = [x for sv_, x in (flags or []) if sv_ == "KRİTİK"]
    if kritik:
        ek.append(f"Bilançoda {len(kritik)} kritik bayrak var (ör. {kritik[0]}). Teknik tablo güzel olsa da bu ayrı bir risktir.")
    risk_h = sum(1 for h in (haberler or []) if h["isaret"] == "🔴")
    if risk_h:
        ek.append(f"Son haberlerin {risk_h} tanesinde riskli kelimeler geçiyor; teknik okuma haberleri görmez.")
    ek.append("Açılış boşluğu (gap) olursa stop fiyatından daha kötü çıkış mümkündür.")
    r["ek"] = ek
    # elinde olan / yeni giriş
    el = f"Elinde olan: alarm seviyesi {fp(lv['tehlike'])} altı günlük kapanış. Üstünde kaldığı sürece plan geçerli."
    if kr is not None and (kr - f) / f < Dc("0.02"):
        yeni = f"Yeni giriş düşünen: fiyat dirence çok yakın; {fp(kr)} üstünde günlük kapanış ve artan hacim gibi bir onay beklemek daha dengeli."
    elif ks is not None and (f - ks) / f < Dc("0.03"):
        yeni = f"Yeni giriş düşünen: fiyat desteğe yakın; {fp(ks)} civarında tutunma ve ertesi gün yeşil kapanış iyi bir onay olur. Altına kapanışta plan iptal."
    elif ters:
        yeni = "Yeni giriş düşünen: ana yön aşağı olduğu için, ana yön göstergeleri düzelmeden acele etmemek mantıklı."
    else:
        yeni = "Yeni giriş düşünen: net bir onay noktası (yeni kırılım ya da destekte tutunma) beklemek risk açısından daha sağlıklıdır."
    if ters:
        yeni += " Ana yön aşağı olduğu için pozisyon boyutunu küçük tutmak gerekir."
    if rr < Dc("1.5"):
        yeni += " Mevcut fiyattan risk/ödül zayıf olduğu için bekleme daha da anlamlı."
    r["elinde"], r["yeni"] = el, yeni
    return r


def net_anlati_goster(d, an, plan, haf, flags, haberler, para, gor=None):
    """'Net Anlatı' sekmesinin içeriği: tek hikaye + koşullu senaryolar + geçersiz kılma çerçevesi."""
    ana = ana_trend_oku(d, haf)
    kisa = kisa_vade_oku(d)
    baslik, aciklama, celisiyor = tek_hikaye(ana, kisa)
    lv = seviye_haritasi(d, an, plan)
    gk = gecersiz_kilma(d, an, ana, lv, plan, flags, haberler, para)     # lv["stop"]'u da doldurur
    senaryolar, net = senaryolari_kur(d, an, ana, kisa, lv)

    # ---------- 1. TEK ANLATI ----------
    st.subheader("1) Ana yön ve kısa vade ayrı ayrı")
    st.write(aciklama)
    if celisiyor:
        st.caption("Büyük resim ile kısa vadeli sinyal ters yönde görünüyor. Bu bir çelişki hatası değildir: iki katman farklı zaman ölçeğini anlatır, "
                   "bu yüzden aşağıda ayrı ayrı gösterilir. Karar verirken önce ana yöne, sonra zamanlamaya bakılır.")
    isr = {1: "🟢", 0: "⚪", -1: "🔴"}
    c1, c2 = st.columns(2)
    with c1:
        st.markdown(f"**ANA YÖN (yavaş, büyük resim): {ana['ad']}**")
        for p_, m_ in ana["parcalar"]:
            st.write(f"{isr[p_]} {m_}")
        if ana["zayif"] and ana["yon"] != 0:
            st.write("⚪ ADX düşük: trend var ama zayıf")
        st.caption("Sadece yavaş göstergeler: 200/50 günlük ortalama ve haftalık trend.")
    with c2:
        st.markdown(f"**KISA VADELİ TEPKİ (hızlı, gürültülü): {kisa['ad']}**")
        for p_, m_ in kisa["parcalar"]:
            st.write(f"{isr[p_]} {m_}")
        st.caption("Sadece hızlı göstergeler. Bu katman zamanlama notudur, ana yönü değiştirmez.")
    with st.expander("Diğer tüm göstergeler hangi katmanda? (isteğe bağlı)"):
        ana_oy = [o for o in an["oylar"] if o[0] in ANA_GRUP]
        kisa_oy = [o for o in an["oylar"] if o[0] not in ANA_GRUP]
        ya, yb = st.columns(2)
        with ya:
            st.markdown("**Ana yön grubu**")
            for o in ana_oy:
                st.write(f"{isr[o[1]]} {o[0]}: {o[2]}")
        with yb:
            st.markdown("**Kısa vade grubu**")
            for o in kisa_oy:
                st.write(f"{isr[o[1]]} {o[0]}: {o[2]}")

    # ---------- 2. KOŞULLU SENARYOLAR ----------
    st.subheader("2) Fiyat şu olursa, ihtimaller şöyle")
    for sc in senaryolar:
        st.markdown(f"{sc['ikon']} **{sc['etiket']}: {sc['ad']}**  \n{sc['kosul']}, {sc['sonuc']}")
    if not net:
        st.caption("Senaryolar arasında net bir üstünlük yok: tablo karışık, bu yüzden hangisinin gerçekleşeceğini göstergeler tek başına ayırt edemiyor.")
    st.caption("Sıralama yüzde olasılık değildir. Ana yön, kısa vadeli ivme, seviye kalitesi ve hacim kurallarına göre hesaplanan göreli üstünlüktür.")

    st.markdown("**Fiyat merdiveni (yukarıdan aşağıya, şu anki yerin işaretli)**")
    tablo = []
    for lo, hi, bolge, anlam, simdi in fiyat_merdiveni(lv):
        tablo.append(("◀ ŞU AN" if simdi else "", bolge, anlam))
    st.dataframe(pd.DataFrame(tablo, columns=["", "Fiyat bölgesi", "Ne anlama gelir?"]), hide_index=True, use_container_width=True)
    st.write(f"Güncel fiyat: **{fp(lv['fiyat'])} {para}**")

    # ---------- 3. GEÇERSİZ KILMA VE RİSK ----------
    st.subheader("3) Fikir ne zaman çöpe gider, zarar nerede kesilir?")
    st.markdown(f"**{gk['fikir']}**")
    st.error(gk["cop"])
    if gk.get("buyuk"):
        st.warning(gk["buyuk"])
    st.write(gk["stop_cumle"])
    if gk.get("stop_uyari"):
        st.write("⚠️ " + gk["stop_uyari"])
    st.write(gk["rr_cumle"])
    if gk.get("lik_not"):
        st.write(f"{gk['lik_simge']} Stop avı kontrolü: {gk['lik_not']}")
    st.write(gk["zaman"])
    for e_ in gk["ek"]:
        st.write("• " + e_)
    st.markdown("**Kısaca**")
    st.write(gk["elinde"])
    st.write(gk["yeni"])



def sade_anlatim_goster(d, an, plan, haf, flags, haberler, para):
    """'Sade Anlatım' sekmesi: mala anlatır gibi. Trend, sinyal, alım bölgesi, kâr alma bölgesi, zarar kes, kaç lira kazanç/kayıp."""
    ana = ana_trend_oku(d, haf)
    kisa = kisa_vade_oku(d)
    lv = seviye_haritasi(d, an, plan)
    gk = gecersiz_kilma(d, an, ana, lv, plan, flags, haberler, para)       # lv["stop"]'u doldurur
    senaryolar, net = senaryolari_kur(d, an, ana, kisa, lv)
    s = d.iloc[-1]
    f, a, ks, kr, uh, stop = lv["fiyat"], lv["a"], lv["ks"], lv["kr"], lv["ust_h"], lv["stop"]
    p = f" {para}" if para else ""
    baslik, aciklama, celisiyor = tek_hikaye(ana, kisa)

    # ---------- PLAN KARTI: AL / SAT / ÇIK ----------
    al_alt, al_ust = lv["al_alt"], lv["al_ust"]
    zd, zr = lv.get("zd"), lv.get("zr")
    mt = an.get("keskin") or {}
    ufk = mt.get("ufuk", KS_AYAR["ufuk"])
    olas_d = f" · {ufk} günde gelme olasılığı ~%{zd['olas'] * 100:.0f}" if zd else ""
    olas_r = f" · {ufk} günde gelme olasılığı ~%{zr['olas'] * 100:.0f}" if zr else ""
    ns = ha.guvenli(lambda: net_seviyeler(d, an, KS_AYAR.get("bist", True)))
    s1n = ns["S"][0]["p"] if ns and ns["S"] else None
    r1n = ns["R"][0]["p"] if ns and ns["R"] else None
    ks_g = dc(s1n) if s1n is not None else ks          # ekranda gösterilen net çizgiler (borsa fiyat adımına yuvarlı)
    kr_g = dc(r1n) if r1n is not None else kr
    uh_g = dc(ns["R"][1]["p"]) if ns and len(ns["R"]) > 1 else uh
    if ks is not None and ana["yon"] >= 0 and f <= al_ust and f > stop:
        durum = ("AL BÖLGESİNDE", "Fiyat alım bölgesinde. Tutunma onayı (ertesi gün yeşil kapanış) gelirse plan çalışıyor.", "poz")
    elif kr is not None and ana["yon"] >= 0 and (kr - f) / f < Dc("0.02"):
        durum = ("KIRILIM ONAYI BEKLE", f"Fiyat dirence çok yakın. {fp(kr_g)} üstünde günlük kapanış gelirse AL sinyali oluşur.", "ai")
    elif ana["yon"] < 0:
        durum = ("BEKLE", "Ana yön aşağı. Güçlü bir dönüş onayı gelene kadar yeni alım için erken.", "neg")
    else:
        durum = ("BEKLE", "Fiyat alım bölgesinin üstünde. Alım bölgesine inmesi ya da kırılım onayı beklenir.", "ai")
    yon_c = {1: "Fiyat uzun süredir yukarı doğru akıyor.", -1: "Fiyat uzun süredir aşağı doğru akıyor.",
             0: "Fiyatın net bir yönü yok; bir aşağı, bir yukarı gidip geliyor."}[ana["yon"]]
    kisa_c = {"ISINMIŞ": "Son günlerde hızlı yükselmiş, biraz şişmiş; kısa süreli soluklanma gelebilir.",
              "AŞIRI SATILMIŞ": "Son günlerde sert satılmış; kısa süreli bir toparlanma gelebilir.",
              "İVME YUKARI": "Son günlerin havası yukarı.", "İVME AŞAĞI": "Son günlerin havası aşağı.",
              "KARARSIZ": "Son günlerde net bir yön yok."}[kisa["ad"]]
    if not ana["yeterli"]:
        yon_c = "Uzun vadeli yön için yeterli geçmiş veri yok."
    _ev = weinstein_evresi(d)

    _kp = ha.guvenli(lambda: kademeli_plan(d, an, ns))
    _u = ha.guvenli(lambda: usta_analiz(d, an, haf, ns, _kp)) if ns else None
    _sym = BAGLAM.get("sembol", "")
    _eb = ha.guvenli(lambda: endeks_baglami(BAGLAM.get("hist"), BAGLAM.get("endeks"))) if BAGLAM.get("hist") is not None else None
    _olay = ha.guvenli(lambda: olay_riski(BAGLAM.get("info"), haberler, _sym)) or []
    _iz = ha.guvenli(lambda: buyuk_oyuncu_izi(d)) or []
    _bg = ha.guvenli(lambda: benzer_gecmis(d))
    _sk = ha.guvenli(lambda: sonuc_karari(d, an, haf, ns, _kp, _u, _eb, _olay, _iz, _bg, _sym))
    BAGLAM.update(son_sonuc=_sk, son_ns=ns)
    ui_sonuc(_sk, _eb, _olay, _iz, _bg)
    ui_basit_karar(ha.guvenli(lambda: basit_karar(d, an, haf, ns, _kp, _u)))
    ui_karar_karti(durum[0], durum[1], durum[2])
    ozet_metin = f"{baslik} {yon_c} {kisa_c}" + (f" Büyük resimde evre: {_ev['ad']}." if _ev else "")
    ui_akis_metin(ozet_metin, f"ozet_{hash(ozet_metin)}")
    if ns:
        kon = ha.guvenli(lambda: analist_konusma(d, an, ns, ana, kisa, (an.get("sembol") or KS_AYAR.get("sembol", "")), para))
        if kon:
            st.markdown("<div class='ui-kart'><div class='ui-etiket'>Analist yorumu · çizgi çizgi</div>"
                        + "".join(f"<p class='akis' style='margin:0 0 10px'>{x}</p>" for x in kon) + "</div>", unsafe_allow_html=True)

    plan_satir = []
    if ks is not None:
        plan_satir.append(("AL · S1", "poz", fp(s1n) if s1n is not None else f"{fp(al_alt)} – {fp(al_ust)}",
                           (f"Bölge {fp(al_alt)} – {fp(al_ust)}; " if s1n is not None else "") + "bu seviyeye inip tutunursa" + olas_d + (" · ana yön aşağı: trende ters, küçük adet" if ana["yon"] < 0 else "")))
    if kr is not None:
        plan_satir.append(("AL · kırılım", "poz", f"{fp(r1n if r1n is not None else lv['sat_ust'])} üstü kapanış", "Günlük kapanış bu çizginin üstüne atarsa ve hacim artarsa"))
        plan_satir.append(("SAT · R1", "neg", fp(r1n) if r1n is not None else f"{fp(lv['sat_alt'])} – {fp(lv['sat_ust'])}",
                           (f"Bölge {fp(lv['sat_alt'])} – {fp(lv['sat_ust'])}; " if r1n is not None else "") + "kısmen kâr al ya da stop'u yukarı çek" + olas_r))
        if uh is not None:
            plan_satir.append(("SAT · R2", "neg", fp(ns["R"][1]["p"]) if ns and len(ns["R"]) > 1 else fp(uh), "R1 kırılırsa sıradaki hedef"))
    else:
        plan_satir.append(("SAT · izleyen stop", "neg", fp(plan["izleyen"]), "Üstte direnç yok: fiyat yükseldikçe yukarı taşı"))
    plan_satir.append(("ÇIK · zarar kes", "neg", f"{fp(ns['yv'](stop) if ns else stop)} altı", "Günlük kapanış bu seviyenin altına inerse plan iptal"))
    ui_plan_listesi(plan_satir)
    ui_kademeli_plan(_kp, ufk, para)
    if KS_AYAR.get("usta") and _u:
        ui_usta(_u)

    L = []
    if ks is not None:
        L.append(f"Fiyat <b class='mono'>{fp(ks_g)}</b> civarına iner ve tutunursa → destek çalışıyor"
                 + ("; alım düşünülebilecek yer burası." if ana["yon"] >= 0 else "; ama ana yön aşağı, tutunma kalıcı olmayabilir."))
    if kr is not None:
        L.append(f"Fiyat <b class='mono'>{fp(kr_g)}</b> üstünde kapanırsa → direnç aşıldı, ilk durak <span class='mono'>{fp(uh_g)}</span>.")
    if ks is not None and kr is not None:
        L.append(f"Fiyat <span class='mono'>{fp(ks_g)} – {fp(kr_g)}</span> arasında kalırsa → yön belli değil, beklemek mantıklı.")
    L.append(f"Fiyat <b class='mono'>{fp(stop)}</b> altında kapanırsa → plan iptal, çıkış.")
    ui_madde_listesi("Eğer … o zaman", L)

    with st.expander("Ayrıntı: alım bölgesi, kâr alma, zarar kes"):
        if ks is not None:
            neden_ = (f"Burada {ks_kaynak_metni(zd, 3)} aynı fiyatta kesişiyor." if zd else "Burası, fiyatın daha önce birkaç kez dönüş yaptığı destek bölgesi.")
            if ana["yon"] >= 0:
                st.write(f"**Alım bölgesi {fp(al_alt)} – {fp(al_ust)}.** {neden_}"
                         + (f" Önümüzdeki {ufk} iş gününde bu bölgeye gelme olasılığı geçmiş hareketlere göre ~%{zd['olas'] * 100:.0f}." if zd else ""))
                if f <= al_ust and f > stop:
                    st.write("Fiyat şu an bu bölgede ya da çok yakınında. Yine de bölgede tutunma (ertesi gün yeşil kapanış) görmek daha güvenli bir onaydır.")
                else:
                    st.write(f"Fiyat bu bölgenin %{fp((f - al_ust) / f * 100)} üstünde. Oraya gelmesini beklemek zarar kesme mesafesini kısaltır; gelmezse işlem yok, fiyat kovalanmaz.")
            else:
                st.write(f"Ana yön aşağı olduğu için acele alım için sağlam bir neden yok. Tepki alımı için en yakın gerçekçi destek {fp(al_alt)} – {fp(al_ust)}; trende ters, adet küçük tutulmalı.")
                if pd.notna(s["SMA50"]) and f < dc(s["SMA50"]):
                    st.write(f"Daha güçlü onay: günlük kapanışın 50 günlük ortalamanın ({fp(s['SMA50'])}) üstüne çıkması.")
            if zd and zd.get("kaynaklar"):
                st.caption(f"AL bölgesinde kesişenler: {ks_kaynak_metni(zd, 4)}.")
        else:
            st.write(f"Önümüzdeki {ufk} iş gününde fiyatın inmesi gerçekçi olan güçlü bir destek yok (fiyat ortalamalardan uzaklaşmış olabilir). "
                     "Uzaktaki bir seviyeden 'al' demek gerçekçi olmaz; beklemek ya da kırılım onayıyla girmek daha dengeli.")
        for z in (mt.get("uzak_al") or [])[:1]:
            st.caption(f"Daha aşağıda {fp(z['merkez'])} civarında güçlü bir destek var (%{z['mesafe_pct']:+.1f}), ama {ufk} günde oraya inme "
                       f"olasılığı ~%{z['olas'] * 100:.0f}; bu yüzden plana alınmadı.")
        if kr is not None:
            st.write(f"**Kâr alma:** 1. durak {fp(kr_g)} (fiyat burada daha önce satışa takılmış)" + (f", 2. durak {fp(uh_g)}." if uh_g is not None else "."))
        else:
            st.write(f"**Kâr alma:** üstte yakın direnç yok; izleyen stop {fp(plan['izleyen'])} (yükseldikçe yukarı taşınır).")
        st.write(f"**Zarar kes:** {fp(stop)} altında günlük kapanış (güncel fiyatın %{fp((f - stop) / f * 100)} altı). " + gk["cop"])
        st.caption("Seviyeler, birden çok yöntemin kesiştiği ve bu vadede fiyatın gelme ihtimali yeterli olan dar bölgelerdir "
                   "(Teknik → Alım/Satım Bölgeleri). Benzetme: ana yön nehrin akışı, kısa vadeli hareket dalgadır.")

    with st.expander("Sayılarla: 100 adet örneği ve sinyal uyumu"):
        adet = Dc(100)
        hedef = uh if uh is not None else kr if kr is not None else gk["hedef"]
        kazanc, kayip = (hedef - f) * adet, (f - stop) * adet
        c1, c2, c3 = st.columns(3)
        c1.metric("Hedefe giderse", f"+{fp(kazanc)}{p}", f"hedef {fp(hedef)}", delta_color="off")
        c2.metric("Stop'a giderse", f"-{fp(kayip)}{p}", f"stop {fp(stop)}", delta_color="off")
        c3.metric("Kazanç / kayıp", fp(gk["rr"]))
        st.write(gk["rr_cumle"] + " Alım bölgesinden girersen kayıp küçülür, oran iyileşir. Adet için: İşlem & VİOP → Pozisyon Hesabı.")
        top = max(an["yuk"] + an["asg"] + an["nt"], 1)
        bask = max(an["yuk"], an["asg"])
        yonu = "olumlu" if an["yuk"] >= an["asg"] else "olumsuz"
        guven = "yüksek" if bask / top >= 0.6 else "orta" if bask / top >= 0.45 else "düşük"
        st.write(f"Göstergeler: {an['yuk']} olumlu, {an['asg']} olumsuz, {an['nt']} nötr. Ağırlık {yonu}; uyum **{guven}**. "
                 f"Kanıt ağırlıklı denge {an.get('kanit_denge', 0):+.0f}/100. Göstergelerin çoğu fiyattan türediği için bağımsız onay sayılmaz.")
        if celisiyor:
            st.write("Dikkat: büyük resim ile kısa vade ters yönde. Önce ana yöne, sonra zamanlamaya bak.")
        for e_ in gk["ek"][:-1]:
            st.write("• " + e_)


# ======================= ANALİST KONTROLÜ: TREND KALİTESİ, EVRE, ÇABA/SONUÇ, DEĞERLEME =======================
def sma200_egimi(d, gun=20):
    """200 günlük ortalamanın eğimi. Fiyatın ortalamanın üstünde olması yetmez; ortalamanın kendisi de yukarı gitmeli."""
    s = d["SMA200"].dropna()
    if len(s) <= gun:
        return None
    simdi, once = float(s.iloc[-1]), float(s.iloc[-1 - gun])
    pct = (simdi / once - 1) * 100 if once else 0.0
    uzun = None
    if len(s) > 100 and float(s.iloc[-101]) != 0:
        uzun = (simdi / float(s.iloc[-101]) - 1) * 100
    return {"pct": pct, "yon": 1 if pct > 0.3 else -1 if pct < -0.3 else 0, "uzun_pct": uzun}


def minervini_listesi(d, gor=None):
    """Minervini trend şablonu: hisse yükseliş evresindeyse sağlanması beklenen 8 koşul. (ok: True / False / None=ölçülemedi)"""
    s = d.iloc[-1]
    c = float(s["Close"])
    s150 = d["Close"].rolling(150).mean().iloc[-1]
    s200, s50 = s["SMA200"], s["SMA50"]
    yil = d.tail(252)
    hi, lo = float(yil["High"].max()), float(yil["Low"].min())
    eg = sma200_egimi(d)
    var = pd.notna(s150) and pd.notna(s200)
    m = []

    def ekle(sart, iyi, kotu):
        m.append((None if sart is None else bool(sart), iyi if sart else kotu))

    ekle((c > s150 and c > s200) if var else None, "Fiyat 150 ve 200 günlük ortalamaların üstünde", "Fiyat 150 ya da 200 günlük ortalamanın altında (ya da veri yetersiz)")
    ekle((s150 > s200) if var else None, "150 günlük ortalama 200 günlüğün üstünde", "150 günlük ortalama 200 günlüğün altında")
    ekle((eg["yon"] > 0) if eg else None, f"200 günlük ortalama yukarı eğimli (son 1 ay %{eg['pct']:+.1f})" if eg else "", f"200 günlük ortalama yukarı eğimli değil (son 1 ay %{eg['pct']:+.1f})" if eg else "200 günlük ortalamanın eğimi için veri yetersiz")
    ekle((s50 > s150 and s50 > s200) if var and pd.notna(s50) else None, "50 günlük ortalama, 150 ve 200 günlüğün üstünde", "50 günlük ortalama, 150 ve 200 günlüğün üstünde değil")
    ekle((c > s50) if pd.notna(s50) else None, "Fiyat 50 günlük ortalamanın üstünde", "Fiyat 50 günlük ortalamanın altında")
    ekle(c >= lo * 1.25, f"Fiyat 52 haftalık dibin %{(c / lo - 1) * 100:.0f} üstünde (en az %25 aranır)", f"Fiyat 52 haftalık dibin yalnızca %{(c / lo - 1) * 100:.0f} üstünde (en az %25 aranır)")
    ekle(c >= hi * 0.75, f"Fiyat 52 haftalık zirvenin %{(1 - c / hi) * 100:.0f} altında (%25 içinde aranır)", f"Fiyat 52 haftalık zirvenin %{(1 - c / hi) * 100:.0f} altında (zirveye uzak)")
    g = gor.get("guc") if gor else None
    ekle(g, "Göreceli güç: hisse/endeks oranı 50 günlük ortalamasının üstünde", "Göreceli güç zayıf: hisse endeksin gerisinde" if g is not None else "Göreceli güç için endeks verisi yok")
    olc = [x for x, _ in m if x is not None]
    return {"maddeler": m, "gecen": sum(olc), "toplam": len(olc), "hi": hi, "lo": lo,
            "konum": (c - lo) / (hi - lo) * 100 if hi > lo else None, "kisa_veri": len(yil) < 250}


def weinstein_evresi(d):
    """Weinstein'ın 4 evresi: haftalık kapanış ile 30 haftalık ortalamanın konumu ve eğimi."""
    try:
        w = d["Close"].resample("W").last().dropna()
    except Exception:
        return None
    if len(w) < 40:
        return None
    ma = w.rolling(30).mean().dropna()
    if len(ma) < 6:
        return None
    f, m_ = float(w.iloc[-1]), float(ma.iloc[-1])
    egim = (m_ / float(ma.iloc[-5]) - 1) * 100
    onceki = (m_ / float(ma.iloc[-27]) - 1) * 100 if len(ma) > 26 else None
    yuk, dus = egim > 1.0, egim < -1.0
    ust = f > m_
    if yuk and ust:
        no, ad, ac = 2, "Evre 2: yükseliş", "30 haftalık ortalama yükseliyor ve fiyat üstünde. Trend takipçilerinin alım için aradığı evre bu."
    elif yuk and not ust:
        no, ad, ac = 2, "Evre 2 içinde derin geri çekilme", "Ortalama hâlâ yukarı ama fiyat altına inmiş. Ya sağlıklı bir düzeltme ya da evre 3'e geçiş; ortalamanın üstüne dönüş izlenmeli."
    elif dus and not ust:
        no, ad, ac = 4, "Evre 4: düşüş", "30 haftalık ortalama düşüyor ve fiyat altında. Yeni alım için uygun evre sayılmaz."
    elif dus and ust:
        no, ad, ac = 4, "Evre 4 içinde tepki yükselişi", "Ortalama hâlâ düşüyor ama fiyat üstüne çıkmış. Genelde geçici tepki; ortalama yatay-yukarı dönene kadar güven verici değil."
    else:
        if onceki is not None and onceki > 5:
            no, ad, ac = 3, "Evre 3: tepe / dağıtım" if not ust else "Evre 3: tepe bölgesi", "Büyük yükselişten sonra ortalama düzleşti. Yükseliş yoruluyor olabilir; risk artıyor, kâr koruma düşünülür."
        elif onceki is not None and onceki < -5:
            no, ad, ac = 1, "Evre 1: taban / biriktirme" if not ust else "Evre 1 sonu: 2'ye geçiş adayı", \
                ("Uzun düşüşten sonra ortalama düzleşti. Henüz yükseliş trendi yok; hacimli bir kırılım aranır." if not ust else
                 "Ortalama düzleşti ve fiyat üstüne çıktı. Hacimli kırılım gelirse evre 2'ye geçiş olabilir.")
        else:
            no, ad, ac = 0, "Evre 1 ya da 3 (yatay, ayırt edilemiyor)", "Ortalama düz ve önceki trend belirgin değil; bu yüzden taban mı tepe mi olduğu söylenemez."
    return {"no": no, "ad": ad, "ac": ac, "ma": m_, "fiyat": f, "egim": egim, "onceki": onceki}


def caba_sonuc(d, gun=5):
    """Wyckoff'un çaba/sonuç kuralı: hacim (çaba) ile fiyat hareketi (sonuç) uyumlu mu?"""
    if d["Volume"].tail(60).sum() <= 0:
        return None
    x20 = d.tail(20)
    y20, d20 = x20["High"].max(), x20["Low"].min()
    olaylar = []
    for t, b in d.tail(gun).iterrows():
        ort, a = b["HACIM_ORT"], b["ATR"]
        if pd.isna(ort) or ort <= 0 or pd.isna(a) or a <= 0:
            continue
        hr, sp = b["Volume"] / ort, (b["High"] - b["Low"]) / a
        konum = (b["Close"] - d20) / (y20 - d20) if y20 > d20 else 0.5
        yon = 1 if b["Close"] >= b["Open"] else -1
        if hr >= 1.5 and sp < 0.8:
            if konum >= 0.7:
                m_ = "Yüksek çaba, düşük sonuç (zirve bölgesi): yoğun hacme rağmen fiyat ilerlemiyor. Alıcıların malı satıcılar emiyor olabilir (dağıtım şüphesi)."
            elif konum <= 0.3:
                m_ = "Yüksek çaba, düşük sonuç (dip bölgesi): yoğun hacme rağmen fiyat düşmüyor. Satışlar emiliyor olabilir (birikim şüphesi)."
            else:
                m_ = "Yüksek çaba, düşük sonuç: yoğun hacme rağmen fiyat ilerlemiyor; duraklama ya da dönüş işareti olabilir."
            olaylar.append((t, m_, 0))
        elif hr < 0.7 and sp >= 1.3:
            olaylar.append((t, "Düşük çaba, geniş hareket: hacimsiz bir sıçrama. Hareketin kalıcılığı şüpheli.", yon))
        elif hr >= 1.5 and sp >= 1.3:
            olaylar.append((t, f"Yüksek çaba, yüksek sonuç: {'yukarı' if yon > 0 else 'aşağı'} hareket hacimle onaylı, güçlü.", yon))
    ch = x20["Close"].diff()
    up, dn = x20.loc[ch > 0, "Volume"].mean(), x20.loc[ch < 0, "Volume"].mean()
    oran = float(up / dn) if pd.notna(up) and pd.notna(dn) and dn > 0 else None
    if oran is None:
        ud = None
    elif oran >= 1.2:
        ud = f"Son 20 günde yükselen günlerin ortalama hacmi, düşen günlerin {oran:.1f} katı: alıcılar daha istekli (birikim işareti)."
    elif oran <= 0.8:
        ud = f"Son 20 günde yükselen günlerin ortalama hacmi, düşen günlerin yalnızca {oran:.1f} katı: satış hacmi baskın (dağıtım işareti)."
    else:
        ud = f"Yükselen ve düşen günlerin hacmi dengeli ({oran:.1f}x): belirgin birikim ya da dağıtım yok."
    return {"olay": olaylar[-1] if olaylar else None, "oran": oran, "ud": ud}


def tms29_notu(sembol, para):
    """BIST şirketlerinin bilançosu için enflasyon muhasebesi (TMS 29) uyarısı."""
    if not (sembol.endswith(".IS") or para == "TRY"):
        return None
    return ("**BIST uyarısı (TMS 29):** Borsa İstanbul şirketleri 2023 yıl sonu finansallarından itibaren enflasyon muhasebesine (TMS 29) göre rapor veriyor. "
            "Aracı kurum raporları FAVÖK ve net kârı genelde hem TMS 29 dahil hem hariç ayrı veriyor ve aradaki fark çok büyük olabiliyor. "
            "Yahoo Finance verisinin hangi versiyonu taşıdığı belli olmayabilir ve eski yıllarla yeni yıllar aynı bazda olmayabilir. "
            "Bu yüzden yıllar arası büyüme, marj ve F/K karşılaştırmalarını resmi kaynaktan (KAP finansal raporu, şirket sunumundaki 'TMS 29 hariç' rakamlar) doğrula.")


def analist_kontrol_goster(d, an, gor, sembol, para):
    """'Analist Kontrolü' sekmesi: evre, trend kalitesi, 52 hafta konumu, çaba/sonuç."""
    ev = weinstein_evresi(d)
    mv = minervini_listesi(d, gor)
    eg = sma200_egimi(d)
    cs = caba_sonuc(d)

    st.subheader("Analistlerin kullandığı kontrol listesi")
    st.caption("Weinstein (evre analizi), Minervini (trend şablonu) ve Wyckoff (çaba/sonuç) yaklaşımlarının kural tabanlı karşılığı.")

    # ---- 1. Evre ----
    st.markdown("### 1) Hisse hangi evrede? (Weinstein)")
    if ev:
        kutu = st.success if ev["no"] == 2 and "geri çekilme" not in ev["ad"] else st.error if ev["no"] == 4 else st.warning if ev["no"] in (3, 0) or "geri çekilme" in ev["ad"] else st.info
        kutu(f"**{ev['ad']}**  \n{ev['ac']}")
        st.caption(f"Haftalık kapanış {fp(ev['fiyat'])}, 30 haftalık ortalama {fp(ev['ma'])} (son 4 haftada %{ev['egim']:+.1f}"
                   + (f", son 6 ayda %{ev['onceki']:+.1f}" if ev["onceki"] is not None else "") + ").")
    else:
        st.info("Evre analizi için en az ~40 haftalık veri gerekir.")

    # ---- 2. SMA200 eğimi ----
    st.markdown("### 2) 200 günlük ortalama yükseliyor mu?")
    if eg:
        ad_ = {1: "yukarı eğimli", 0: "yatay", -1: "aşağı eğimli"}[eg["yon"]]
        st.write(f"200 günlük ortalama son 1 ayda **%{eg['pct']:+.1f}**, yani **{ad_}**."
                 + (f" Son ~5 ayda %{eg['uzun_pct']:+.1f}." if eg["uzun_pct"] is not None else ""))
        st.caption("Fiyatın ortalamanın üstünde olması tek başına yetmez: ortalamanın kendisi aşağı gidiyorsa trend henüz oturmamıştır. Uzun süredir yükselen ortalama daha güvenilir sayılır.")
    else:
        st.info("200 günlük ortalamanın eğimi için yeterli veri yok.")

    # ---- 3. Minervini ----
    st.markdown("### 3) Minervini trend şablonu")
    for ok_, metin in mv["maddeler"]:
        st.write(("✅ " if ok_ else "⚪ " if ok_ is None else "❌ ") + metin)
    sonuc = ("Şablon **tam sağlanıyor**: klasik trend takipçisinin aradığı profil." if mv["gecen"] == mv["toplam"] and mv["toplam"] >= 7 else
             "Şablon **büyük ölçüde sağlanıyor**, eksik maddeler izlenmeli." if mv["gecen"] >= mv["toplam"] - 2 else
             "Şablon **sağlanmıyor**: bu hisse yükseliş evresinde değil.")
    st.write(f"**Sonuç: {mv['gecen']}/{mv['toplam']} koşul sağlandı.** {sonuc}")
    if mv["kisa_veri"]:
        st.caption("Uyarı: 52 haftalık maddeler için 1 yıldan kısa veri var, bu satırlar yanıltıcı olabilir.")
    st.caption("Göreceli güç maddesi, panelin hisse/endeks oranından türetilir; IBD'nin RS sıralaması gibi tüm piyasa içindeki yüzdelik sıra değildir.")

    # ---- 4. 52 hafta konumu ----
    st.markdown("### 4) 52 haftalık aralıkta nerede?")
    c1, c2, c3 = st.columns(3)
    c1.metric("52 hafta zirve", fp(mv["hi"]))
    c2.metric("52 hafta dip", fp(mv["lo"]))
    c3.metric("Aralıktaki konum", f"%{mv['konum']:.0f}" if mv["konum"] is not None else "—")
    if mv["konum"] is not None:
        st.write("Fiyat yıllık aralığın " + ("**üst bölgesinde**: güç var ama kovalamak risklidir, onay ve stop şart." if mv["konum"] >= 75 else
                 "**alt bölgesinde**: ucuz görünebilir ama trend dönmeden bunu tek başına neden saymak yanıltıcıdır." if mv["konum"] <= 25 else
                 "**orta bölgesinde**."))

    # ---- 5. Çaba / sonuç ----
    st.markdown("### 5) Hacim fiyatı doğruluyor mu? (Wyckoff çaba/sonuç)")
    if cs is None:
        st.info("Hacim verisi yok (ör. bazı endeks ya da kripto verileri).")
    else:
        if cs["olay"]:
            t, metin, _ = cs["olay"]
            st.write(f"**{t:%d.%m.%Y}:** {metin}")
        else:
            st.write("Son 5 günde belirgin bir çaba/sonuç ayrışması yok.")
        if cs["ud"]:
            st.write(cs["ud"])
        lik = (an or {}).get("likidite")
        if lik:
            yakin = [o for o in lik["olaylar"] if o["bar_once"] <= 10]
            if yakin:
                o = yakin[-1]
                st.write(f"Son 10 mumda **{'üst süpürme (upthrust benzeri)' if o['tip'] == 'üst' else 'alt süpürme (spring benzeri)'}** görüldü ({o['t']:%d.%m.%Y}): "
                         "seviye aşılıp kapanış geri çekildi. Wyckoff okumasında bu, stop emirlerinin süpürüldüğü bir dönüş işareti olabilir; tek başına garanti değildir.")
        st.caption("Çaba = hacim, sonuç = mumun genişliği (ATR'ye göre). İkisi uyumluysa hareket güvenilir; ayrışırsa karşı taraf emiyor olabilir.")

    st.warning("Bu listeler farklı ekollerin kurallarının mekanik karşılığıdır. Geçmişte bu koşulları sağlayan hisselerin gelecekte de kazandıracağına dair garanti yoktur; "
               "akademik çalışmalar da basit kural tabanlı yöntemlerin gücünün zamanla azaldığını gösteriyor. Haber ve bilanço gibi olayları görmez.")


def basit_dcf(fcf0, net_borc, hisse, r, g, gt, yil=5):
    """5 yıl açık FCF + Gordon terminal değer. Tüm hesap Decimal. r > gt şart. Dönüş: dict ya da None."""
    if r <= gt or hisse <= 0:
        return None
    pv, f = Dc(0), fcf0
    for t in range(1, yil + 1):
        f = f * (1 + g)
        pv += f / ((1 + r) ** t)
    pv_tv = f * (1 + gt) / (r - gt) / ((1 + r) ** yil)
    ev = pv + pv_tv
    ozk = ev - net_borc
    return {"ev": ev, "ozk": ozk, "hisse_basi": ozk / hisse, "tv_payi": (pv_tv / ev * 100) if ev > 0 else None}


def degerleme_goster(v, m, info, fiyat, para, sembol):
    """Basit DCF + çarpan yöntemi: iki bağımsız değerleme ve uyumları."""
    st.subheader("Değerleme: iki yöntem (basit DCF + çarpan)")
    _, ham = yil_tablosu(v)
    if not ham:
        st.info("Değerleme için yıllık nakit akışı verisi bulunamadı.")
        return
    tl = para == "TRY" or sembol.endswith(".IS")
    f = dc(fiyat)
    fcf = [x for x in ham.get("Serbest nakit akışı", []) if ha.ok(x)]
    gel = [x for x in ham.get("Gelir", []) if ha.ok(x)]
    hisse = info.get("sharesOutstanding") if info else None
    degerler = []        # (yöntem, hisse başı değer)

    if tl:
        st.warning("TL cinsinden değerlemede iskonto ve büyüme oranları enflasyonla birlikte nominal olmalıdır; aşağıdaki varsayılanlar kabadır. "
                   "Kendi faiz/enflasyon görüşüne göre değiştir. Ayrıca TMS 29 etkisi nakit akışını bozabilir.")
    st.markdown("**Yöntem 1: Basit DCF (5 yıl açık tahmin + terminal değer)**")
    if not fcf or not (isinstance(hisse, (int, float)) and hisse > 0):
        st.info("DCF için serbest nakit akışı ve hisse sayısı verisi gerekir; bu sembolde eksik.")
    else:
        base = fcf[0] if fcf[0] > 0 else (sum(fcf[:3]) / len(fcf[:3]) if sum(fcf[:3]) > 0 else None)
        if base is None:
            st.info("Son yıllarda serbest nakit akışı negatif: DCF güvenilir sonuç vermez. Bu şirket için çarpan yöntemine bakmak daha anlamlı.")
        else:
            cagr = ((gel[0] / gel[-1]) ** (1 / (len(gel) - 1)) - 1) if len(gel) >= 2 and gel[0] > 0 and gel[-1] > 0 else 0.05
            tavan = 0.45 if tl else 0.12
            g0 = max(0.0, min(cagr, tavan)) * 100
            r_ = st.slider("İskonto oranı (%)", 5.0, 60.0, 32.0 if tl else 10.0, 0.5, key=f"dcf_r_{sembol}")
            g_ = st.slider("İlk 5 yıl FCF büyümesi (%)", -10.0, 60.0, float(round(g0 * 2) / 2), 0.5, key=f"dcf_g_{sembol}")
            gt_ = st.slider("Sonsuz büyüme (%)", 0.0, 40.0, 20.0 if tl else 2.5, 0.5, key=f"dcf_gt_{sembol}")
            b, nk = (ham.get("Toplam borç") or [None])[0], (ham.get("Nakit") or [None])[0]
            nb = dc(b) - dc(nk) if ha.ok(b) and ha.ok(nk) else Dc(0)
            if not (ha.ok(b) and ha.ok(nk)):
                st.caption("Borç ya da nakit verisi eksik: net borç 0 varsayıldı.")
            senaryo = [("Kötü", Dc(str(g_ - 5)) / 100, Dc(str(r_ + 2)) / 100), ("Baz", Dc(str(g_)) / 100, Dc(str(r_)) / 100),
                       ("İyi", Dc(str(g_ + 5)) / 100, Dc(str(r_ - 1)) / 100)]
            gt = Dc(str(gt_)) / 100
            satir, baz_deger = [], None
            for ad, gg, rr in senaryo:
                s_ = basit_dcf(dc(base), nb, dc(hisse), rr, gg, gt)
                if s_ is None:
                    satir.append((ad, f"%{fp(rr * 100)}", f"%{fp(gg * 100)}", "iskonto ≤ sonsuz büyüme: hesaplanamaz", "—", "—"))
                    continue
                fark = (s_["hisse_basi"] / f - 1) * 100
                satir.append((ad, f"%{fp(rr * 100)}", f"%{fp(gg * 100)}", fp(s_["hisse_basi"]), f"%{fp(fark)}",
                              f"%{fp(s_['tv_payi'])}" if s_["tv_payi"] is not None else "—"))
                if ad == "Baz":
                    baz_deger, baz_tv = s_["hisse_basi"], s_["tv_payi"]
            st.dataframe(pd.DataFrame(satir, columns=["Senaryo", "İskonto", "FCF büyümesi", f"Hisse başı değer ({para})", "Fiyata göre", "Değerin terminal payı"]),
                         hide_index=True, use_container_width=True)
            st.caption(f"Başlangıç nakit akışı: {kisalt(base)} (son yıl; negatifse son 3 yıl ortalaması). Büyüme varsayılanı, gelir büyümesinden türetilir ve sınırlanır.")
            if baz_deger is not None:
                degerler.append(("DCF (baz)", baz_deger))
                if baz_tv is not None and baz_tv > 75:
                    st.warning("Değerin %75'inden fazlası terminal değerden geliyor: model uzak geleceğe ve varsayımlara aşırı duyarlı. Sonucu kesin sayma.")

    st.markdown("**Yöntem 2: Çarpan (hedef F/K × son 12 ay EPS)**")
    eps = info.get("trailingEps") if info else None
    if not (isinstance(eps, (int, float)) and eps > 0):
        st.info("Son 12 ay EPS verisi yok ya da negatif: çarpan yöntemi uygulanamaz.")
    else:
        hk = st.slider("Hedef F/K (sektöre ve büyümeye göre değiştir)", 3.0, 40.0, 8.0 if tl else 15.0, 0.5, key=f"dcf_pe_{sembol}")
        deger = dc(eps) * Dc(str(hk))
        st.write(f"EPS {fp(eps)} × hedef F/K {hk:g} = **{fp(deger)} {para}** (fiyata göre %{fp((deger / f - 1) * 100)}).")
        st.caption("Hedef F/K'yı sektör ortalamasına ve şirketin büyümesine göre seçmek gerekir; panel sektör verisi çekmiyor. Varsayılan kabadır.")
        degerler.append(("Çarpan", deger))

    if len(degerler) == 2:
        fark = [(d_ / f - 1) * 100 for _, d_ in degerler]
        if all(x > 15 for x in fark):
            st.success("İki yöntem de güncel fiyatın belirgin üstünde değer işaret ediyor (ucuz görünüyor). Ama varsayımlar senin; kaba bir tutarlılık kontrolüdür.")
        elif all(x < -15 for x in fark):
            st.error("İki yöntem de güncel fiyatın belirgin altında değer işaret ediyor (pahalı görünüyor).")
        else:
            st.info("İki yöntem birbirini doğrulamıyor ya da fiyata yakın: net bir ucuz/pahalı sinyali yok.")
    st.caption("DCF ve çarpan, kullanılan varsayımlara çok duyarlıdır; sonuç bir 'hedef fiyat' değil, varsayımlarının sonucudur.")


# ======================= ARAYÜZ =======================
# =====================================================================
# AŞAMA 1: Walk-forward backtest, risk metrikleri, rejim ve olasılık bandı
# (a1_ önekli: mevcut fonksiyon adlarıyla çakışmasın diye)
# Formül: pozisyon_{t+1} = sinyal_t ; net_t = poz_t*getiri_t - |Δpoz|*maliyet
# Walk-forward: eğitim penceresinde en iyi parametre (Sharpe), hemen sonraki test penceresinde uygulanır.
# Monte Carlo: filtered historical simulation (EWMA volatilite, sıfır sürüklenme).
# =====================================================================
from itertools import product as _a1_product


def a1_D(x, nd=4):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return None
    return Dc(str(round(float(x), nd)))


def _a1_rsi(close, n=14):
    d = close.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def a1_sig_sma(close, hizli=50, yavas=200):
    return (close.rolling(hizli).mean() > close.rolling(yavas).mean()).astype(int)


def a1_sig_rsi(close, n=14, alt=30, ust=70):
    r = _a1_rsi(close, n)
    ham = pd.Series(np.nan, index=close.index)
    ham[r < alt] = 1
    ham[r > ust] = 0
    return ham.ffill().fillna(0).astype(int)


def a1_sig_macd(close, hizli=12, yavas=26, sinyal=9):
    m = close.ewm(span=hizli, adjust=False).mean() - close.ewm(span=yavas, adjust=False).mean()
    return (m > m.ewm(span=sinyal, adjust=False).mean()).astype(int)


A1_STRATEJILER = {
    "SMA": (a1_sig_sma, {"hizli": [20, 50], "yavas": [100, 200]}),
    "RSI": (a1_sig_rsi, {"n": [10, 14], "alt": [25, 30], "ust": [65, 70]}),
    "MACD": (a1_sig_macd, {"hizli": [8, 12], "yavas": [21, 26], "sinyal": [9]}),
}


def a1_backtest(close, sinyal, maliyet=0.001):
    r = close.pct_change().fillna(0)
    poz = sinyal.shift(1).fillna(0)
    return poz * r - poz.diff().abs().fillna(0) * maliyet, poz


def a1_risk(r, yil=252):
    r = r.dropna()
    if len(r) < 30 or r.std() == 0:
        return {}
    eq = (1 + r).cumprod()
    cagr = eq.iloc[-1] ** (yil / len(r)) - 1
    vol = r.std() * np.sqrt(yil)
    neg = r[r < 0].std() * np.sqrt(yil)
    mdd = (eq / eq.cummax() - 1).min()
    return {
        "Yıllık getiri (CAGR)": a1_D(cagr),
        "Yıllık volatilite": a1_D(vol),
        "Sharpe": a1_D(r.mean() * yil / vol, 2),
        "Sortino": a1_D(r.mean() * yil / neg, 2) if neg and not np.isnan(neg) else None,
        "Maks. düşüş (MDD)": a1_D(mdd),
        "Calmar": a1_D(cagr / abs(mdd), 2) if mdd < 0 else None,
    }


def a1_islem_ist(r, poz):
    giris = poz.diff().fillna(poz.iloc[0]) > 0
    grup = giris.cumsum().where(poz > 0)
    t = r.where(poz > 0).groupby(grup).apply(lambda x: (1 + x).prod() - 1)
    if len(t) == 0:
        return {"İşlem sayısı": 0}
    kaz, kay = t[t > 0], t[t <= 0]
    pf = kaz.sum() / abs(kay.sum()) if kay.sum() != 0 else np.inf
    return {
        "İşlem sayısı": int(len(t)),
        "Kazanma oranı": a1_D((t > 0).mean(), 3),
        "Profit factor": a1_D(pf, 2) if np.isfinite(pf) else None,
        "Beklenti (işlem başı)": a1_D(t.mean()),
    }


def a1_walk_forward(close, ad, egitim=504, test=126, maliyet=0.001):
    fn, grid = A1_STRATEJILER[ad]
    kombos = [dict(zip(grid, v)) for v in _a1_product(*grid.values())]
    kombos = [c for c in kombos if c.get("hizli", 0) < c.get("yavas", 1)]
    sonuc = []
    for c in kombos:
        net, poz = a1_backtest(close, fn(close, **c), maliyet)
        sonuc.append((c, net, poz))
    if len(close) < egitim + test:
        raise ValueError(f"En az {egitim + test} günlük veri gerekli (var: {len(close)}).")
    oos_r, oos_p, secimler = [], [], []
    for bas in range(0, len(close) - egitim - test + 1, test):
        tr = slice(bas, bas + egitim)
        te = slice(bas + egitim, bas + egitim + test)
        en_iyi, skor = 0, -np.inf            # hiçbir kombinasyon işlem açmadıysa ilkini kullan (çökmesin)
        for i, (c, net, _) in enumerate(sonuc):
            x = net.iloc[tr]
            s = x.mean() / x.std() if x.std() > 0 else -np.inf
            if s > skor:
                en_iyi, skor = i, s
        c, net, poz = sonuc[en_iyi]
        oos_r.append(net.iloc[te])
        oos_p.append(poz.iloc[te])
        secimler.append(c)
    return pd.concat(oos_r), pd.concat(oos_p), secimler


def a1_rapor(close, maliyet=0.001, yil=252, egitim=504, test=126):
    satir, ayr, idx = {}, {}, None
    for ad in A1_STRATEJILER:
        r, poz, sec = a1_walk_forward(close, ad, egitim, test, maliyet)
        idx = r.index
        satir[ad] = {**a1_risk(r, yil), **a1_islem_ist(r, poz)}
        ayr[ad] = sec
    satir["Al-Tut"] = a1_risk(close.pct_change().reindex(idx).fillna(0), yil)
    return pd.DataFrame(satir).T, ayr


def a1_adx(df, n=14):
    h, l, c = df["High"], df["Low"], df["Close"]
    up, dn = h.diff(), -l.diff()
    pdm = pd.Series(np.where((up > dn) & (up > 0), up, 0.0), index=df.index)
    mdm = pd.Series(np.where((dn > up) & (dn > 0), dn, 0.0), index=df.index)
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    a = 1 / n
    atr_ = tr.ewm(alpha=a, adjust=False).mean()
    pdi = 100 * pdm.ewm(alpha=a, adjust=False).mean() / atr_
    mdi = 100 * mdm.ewm(alpha=a, adjust=False).mean() / atr_
    dx = 100 * (pdi - mdi).abs() / (pdi + mdi).replace(0, np.nan)
    return dx.ewm(alpha=a, adjust=False).mean()


def a1_rejim(df):
    c = df["Close"]
    a = a1_adx(df).iloc[-1]
    vol = np.log(c).diff().rolling(20).std()
    yuz = float((vol.iloc[-252:] < vol.iloc[-1]).mean())
    if yuz >= 0.90:
        ad, yorum = "YÜKSEK VOLATİLİTE", "Oynaklık son 1 yılın en yüksek %10'unda. Sinyaller güvenilmez, pozisyonu küçült."
    elif a >= 25:
        ad, yorum = "TREND", "Belirgin yön var. Trend takip sinyalleri (SMA, MACD) daha anlamlı."
    elif a < 20:
        ad, yorum = "YATAY", "Yön yok. Trend sinyalleri yanılır; destek/direnç ve RSI daha anlamlı."
    else:
        ad, yorum = "GEÇİŞ", "Yön oluşuyor ya da bitiyor. Teyit beklemek mantıklı."
    return {"rejim": ad, "adx": a1_D(a, 1), "vol_yuzdelik": a1_D(yuz, 2), "yorum": yorum}


def a1_monte_carlo(close, gun=30, n=10000, hedef=None, stop=None, lam=0.94, seed=42):
    r = np.log(close).diff().dropna().iloc[-756:]
    var = r.pow(2).ewm(alpha=1 - lam, adjust=False).mean()
    z = r / np.sqrt(var.shift(1)).bfill()
    z = (z - z.mean()).values
    sig = float(np.sqrt(var.iloc[-1]))
    rng = np.random.default_rng(seed)
    yol = float(close.iloc[-1]) * np.exp(np.cumsum(rng.choice(z, size=(n, gun)) * sig, axis=1))
    son, son0 = yol[:, -1], float(close.iloc[-1])
    out = {
        "fiyat_bandi": {p: a1_D(np.percentile(son, p), 2) for p in (10, 50, 90)},
        "yukselis": float((son > son0).mean()),
        "gunluk_vol": a1_D(sig, 4),
    }
    h = float(hedef) if hedef else np.inf
    s = float(stop) if stop else 0.0
    ih = np.where((yol >= h).any(axis=1), (yol >= h).argmax(axis=1), gun)
    i_s = np.where((yol <= s).any(axis=1), (yol <= s).argmax(axis=1), gun)
    hh = float(((ih < gun) & (ih < i_s)).mean())
    ss = float(((i_s < gun) & (i_s <= ih)).mean())
    out.update({"once_hedef": hh, "once_stop": ss, "hicbiri": max(0.0, 1 - hh - ss)})
    return out


@st.cache_data(ttl=3600, show_spinner="Walk-forward test çalışıyor...")
def _a1_rapor_cache(sembol, close, maliyet, yil):
    return a1_rapor(close, maliyet, yil)


def a1_goster(hist, sembol, maliyet, yil):
    d = hist.dropna(subset=["Close"]).copy()
    if len(d) < 650:
        st.info("Walk-forward test için en az ~650 günlük veri gerekir; bu sembolde geçmiş kısa.")
        return
    st.subheader("Piyasa rejimi")
    rj = a1_rejim(d)
    c1, c2, c3 = st.columns(3)
    c1.metric("Rejim", rj["rejim"])
    c2.metric("ADX", str(rj["adx"]))
    c3.metric("Volatilite yüzdeliği", str(rj["vol_yuzdelik"]))
    st.info(rj["yorum"])

    st.subheader("Walk-forward test (yalnızca test dönemleri)")
    try:
        tablo, _ = _a1_rapor_cache(sembol, d["Close"], maliyet, yil)
        st.dataframe(tablo.astype(str), use_container_width=True)
        st.caption("Strateji Al-Tut'u geçemiyorsa sinyale güvenme. Her 126 günlük test, önceki 504 günde seçilen parametreyle yapılır; "
                   "işlem ertesi gün, maliyet yan çubuktaki değerdir. Geçmiş performans gelecek garantisi değildir.")
    except Exception as e:
        st.error(f"Walk-forward test çalışmadı: {e}")

    st.subheader("Olasılık bandı (Monte Carlo)")
    son = float(d["Close"].iloc[-1])
    k1, k2, k3 = st.columns(3)
    gun = k1.number_input("Kaç gün sonrası", 5, 120, 30, key=f"a1_gun_{sembol}")
    hedef = k2.number_input("Hedef fiyat", value=round(son * 1.10, 2), key=f"a1_h_{sembol}")
    stop = k3.number_input("Stop fiyat", value=round(son * 0.93, 2), key=f"a1_s_{sembol}")
    mc = a1_monte_carlo(d["Close"], gun=int(gun), hedef=hedef, stop=stop)
    b = mc["fiyat_bandi"]
    m1, m2, m3 = st.columns(3)
    m1.metric("Kötü senaryo (%10)", str(b[10]))
    m2.metric("Orta (%50)", str(b[50]))
    m3.metric("İyi senaryo (%90)", str(b[90]))
    st.write(f"- {int(gun)} gün sonra bugünkünden yüksekte olma olasılığı: **%{mc['yukselis'] * 100:.1f}**\n"
             f"- Önce hedefe değme olasılığı: **%{mc['once_hedef'] * 100:.1f}**\n"
             f"- Önce stopa değme olasılığı: **%{mc['once_stop'] * 100:.1f}**\n"
             f"- İkisine de değmeme: **%{mc['hicbiri'] * 100:.1f}**")
    st.caption("Sıfır sürüklenme varsayımı; haber ve gap şokları modellenmez. Tahmin değil, olasılıksal senaryodur.")



# =====================================================================
# AŞAMA 2: Temel kalite skorları, DCF duyarlılık analizi, sektör karşılaştırması
# (a2_ önekli: mevcut fonksiyon adlarıyla çakışmasın diye). Tüm oran ve değerleme hesabı Decimal ile yapılır.
#
# Piotroski F  : 9 test (kârlılık 4, borç/likidite/hisse 3, verimlilik 2), her biri 0/1
# Altman Z''   : 6.56·İS/TV + 3.26·BK/TV + 6.72·FVÖK/TV + 1.05·Özkaynak/Toplam yükümlülük  (bölgeler: >2.6 | 1.1–2.6 | <1.1)
# Beneish M    : -4.84 + .920·DSRI + .528·GMI + .404·AQI + .892·SGI + .115·DEPI - .172·SGAI + 4.679·TATA - .327·LVGI
# Sloan        : (Net kâr - Faaliyet nakit akışı) / ortalama aktif
# ROIC         : FVÖK·(1-vergi) / yatırılan sermaye ;  değer yaratımı = ROIC - WACC
# WACC         : E/(D+E)·(rf + β·ERP) + D/(D+E)·(rf + fark)·(1 - vergi)
# DCF duyarlılık: değer(WACC, sonsuz büyüme) ve değer(WACC, FCF büyümesi) ızgaraları;
#                 ters DCF: güncel fiyatı veren FCF büyümesini ikili aramayla bulur.
# Sektör       : Yahoo sektör listesi ya da elle girilen rakipler; medyan, sıra, Q1/Q3 çarpanlarıyla ima edilen değer.
# =====================================================================
import operator as _a2_op
from concurrent.futures import ThreadPoolExecutor as _a2_TPE
from decimal import InvalidOperation as _a2_InvOp

_A2_HATA = (ZeroDivisionError, _a2_InvOp, TypeError)


def a2_d(x):
    """float/numpy/Decimal -> Decimal; None, NaN, inf -> None."""
    if x is None:
        return None
    try:
        xf = float(x)
    except (TypeError, ValueError):
        return None
    if np.isnan(xf) or np.isinf(xf):
        return None
    return Dc(repr(xf))


def a2_bol(a, b):
    if a is None or b is None or b == 0:
        return None
    return a / b


def a2_ilk(*xs):
    for x in xs:
        if x is not None:
            return x
    return None


def a2_f(x, nd=2):
    return "—" if x is None else f"{x:.{nd}f}"


def a2_p(x, nd=1):
    return "—" if x is None else f"%{x * 100:.{nd}f}"


def a2_medyan(xs):
    s = sorted(xs)
    n = len(s)
    if n == 0:
        return None
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


def a2_yuzdelik(xs, p):
    """Doğrusal enterpolasyonlu yüzdelik (p: 0-1), Decimal."""
    s = sorted(xs)
    n = len(s)
    if n == 0:
        return None
    if n == 1:
        return s[0]
    pos = Dc(str(p)) * (n - 1)
    lo = int(pos)
    hi = min(lo + 1, n - 1)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


# ---------------------- Veri: yıllık kalemler (tarihe göre hizalı) ----------------------
def a2_kol_bul(df, tarih, tol=10):
    if df is None or getattr(df, "empty", True):
        return None
    if tarih in df.columns:
        return tarih
    try:
        t0 = pd.Timestamp(tarih)
        en = min(df.columns, key=lambda c: abs((pd.Timestamp(c) - t0).days))
        return en if abs((pd.Timestamp(en) - t0).days) <= tol else None
    except Exception:
        return None


def a2_v(df, adlar, tarih):
    kol = a2_kol_bul(df, tarih)
    if kol is None:
        return None
    for ad in adlar:
        if ad in df.index:
            x = df.loc[ad, kol]
            if isinstance(x, pd.Series):
                x = x.iloc[0]
            d = a2_d(x)
            if d is not None:
                return d
    return None


def a2_yil(v, tarih, tl=False):
    fin, bs, cf = v.get("fin"), v.get("bs"), v.get("cf")
    g = lambda df, *adlar: a2_v(df, adlar, tarih)
    y = {
        "tarih": tarih,
        "rev": g(fin, "Total Revenue", "Operating Revenue"),
        "cogs": g(fin, "Cost Of Revenue"),
        "gp": g(fin, "Gross Profit"),
        "ni": g(fin, "Net Income", "Net Income Common Stockholders"),
        "ebit": g(fin, "EBIT", "Operating Income"),
        "opinc": g(fin, "Operating Income", "EBIT"),
        "sga": g(fin, "Selling General And Administration"),
        "pretax": g(fin, "Pretax Income"),
        "vergi": g(fin, "Tax Provision"),
        "vo": g(fin, "Tax Rate For Calcs"),
        "dep": a2_ilk(g(cf, "Depreciation And Amortization", "Depreciation Amortization Depletion"),
                      g(fin, "Reconciled Depreciation", "Depreciation And Amortization In Income Statement")),
        "ocf": g(cf, "Operating Cash Flow", "Cash Flow From Continuing Operating Activities"),
        "capex": g(cf, "Capital Expenditure"),
        "fcf": g(cf, "Free Cash Flow"),
        "ta": g(bs, "Total Assets"),
        "ca": g(bs, "Current Assets"),
        "cl": g(bs, "Current Liabilities"),
        "tl": g(bs, "Total Liabilities Net Minority Interest"),
        "re": g(bs, "Retained Earnings"),
        "wc": g(bs, "Working Capital"),
        "ltd": g(bs, "Long Term Debt", "Long Term Debt And Capital Lease Obligation"),
        "ppe": g(bs, "Net PPE"),
        "rec": g(bs, "Accounts Receivable", "Receivables", "Gross Accounts Receivable"),
        "sec": g(bs, "Other Short Term Investments", "Available For Sale Securities"),
        "sh": g(bs, "Ordinary Shares Number", "Share Issued"),
        "eq": g(bs, "Stockholders Equity", "Common Stock Equity", "Total Equity Gross Minority Interest"),
        "debt": g(bs, "Total Debt"),
        "cash": g(bs, "Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments"),
        "ic": g(bs, "Invested Capital"),
    }
    # Türetilenler (eksik kalemi eldeki kalemlerden kur)
    if y["fcf"] is None and y["ocf"] is not None and y["capex"] is not None:
        y["fcf"] = y["ocf"] + y["capex"]                      # capex negatif işaretli gelir
    if y["gp"] is None and y["rev"] is not None and y["cogs"] is not None:
        y["gp"] = y["rev"] - y["cogs"]
    if y["cogs"] is None and y["rev"] is not None and y["gp"] is not None:
        y["cogs"] = y["rev"] - y["gp"]
    if y["wc"] is None and y["ca"] is not None and y["cl"] is not None:
        y["wc"] = y["ca"] - y["cl"]
    if y["tl"] is None and y["ta"] is not None and y["eq"] is not None:
        y["tl"] = y["ta"] - y["eq"]
    if y["ic"] is None and y["debt"] is not None and y["eq"] is not None:
        y["ic"] = y["debt"] + y["eq"] - (y["cash"] if y["cash"] is not None else Dc(0))
    vo = y["vo"]
    if vo is None and y["vergi"] is not None and y["pretax"] is not None and y["pretax"] > 0:
        vo = y["vergi"] / y["pretax"]
    y["vo_varsayim"] = False
    if vo is None or vo < 0 or vo > Dc("0.4"):
        vo = Dc("0.25") if tl else Dc("0.21")
        y["vo_varsayim"] = True
    y["vo"] = vo
    return y


def a2_yillar(v, tl, n=4):
    fin = v.get("fin")
    if fin is None or getattr(fin, "empty", True):
        return []
    out = []
    for t in sorted(fin.columns, reverse=True)[:n + 1]:
        y = a2_yil(v, t, tl)
        if y["rev"] is None and y["ta"] is None and y["ni"] is None:
            continue                                            # tamamen boş eski sütun
        out.append(y)
    return out[:n]


# ---------------------- Kalite skorları ----------------------
def a2_piotroski(y0, y1):
    if y1 is None:
        return None
    ta0, ta1 = y0["ta"], y1["ta"]
    roa0, roa1 = a2_bol(y0["ni"], ta0), a2_bol(y1["ni"], ta1)
    lev0 = a2_bol(a2_ilk(y0["ltd"], y0["debt"]), ta0)
    lev1 = a2_bol(a2_ilk(y1["ltd"], y1["debt"]), ta1)
    cr0, cr1 = a2_bol(y0["ca"], y0["cl"]), a2_bol(y1["ca"], y1["cl"])
    gm0, gm1 = a2_bol(y0["gp"], y0["rev"]), a2_bol(y1["gp"], y1["rev"])
    at0, at1 = a2_bol(y0["rev"], ta0), a2_bol(y1["rev"], ta1)
    kiyas = lambda a, b, op: None if a is None or b is None else op(a, b)
    sulanma = None
    if y0["sh"] is not None and y1["sh"] is not None:
        sulanma = y0["sh"] <= y1["sh"] * Dc("1.005")
    T = [
        ("1. Net kâr pozitif", None if y0["ni"] is None else y0["ni"] > 0, "Şirket son yıl kâr etmiş."),
        ("2. Faaliyet nakit akışı pozitif", None if y0["ocf"] is None else y0["ocf"] > 0, "İşin kendisinden kasaya para girmiş."),
        ("3. Aktif kârlılığı (ROA) arttı", kiyas(roa0, roa1, _a2_op.gt), "Eldeki varlıkla daha çok kâr üretiyor."),
        ("4. Nakit akışı net kârdan büyük", kiyas(y0["ocf"], y0["ni"], _a2_op.gt), "Kâr kâğıt üstünde kalmamış, nakit olarak da var."),
        ("5. Uzun vadeli borç oranı düştü", kiyas(lev0, lev1, _a2_op.lt), "Borç yükü varlıklara göre azalmış."),
        ("6. Cari oran arttı", kiyas(cr0, cr1, _a2_op.gt), "Kısa vadeli borçları ödeme gücü iyileşmiş."),
        ("7. Yeni hisse basılmadı", sulanma, "Mevcut ortakların payı sulanmamış."),
        ("8. Brüt marj arttı", kiyas(gm0, gm1, _a2_op.gt), "Her 100 liralık satıştan kalan pay büyümüş."),
        ("9. Aktif devir hızı arttı", kiyas(at0, at1, _a2_op.gt), "Aynı varlıkla daha çok satış yapıyor."),
    ]
    test = [t for t in T if t[1] is not None]
    return {"tablo": T, "puan": sum(1 for t in test if t[1]), "test": len(test)}


def a2_altman(y):
    ta = y["ta"]
    x1, x2, x3, x4 = a2_bol(y["wc"], ta), a2_bol(y["re"], ta), a2_bol(y["ebit"], ta), a2_bol(y["eq"], y["tl"])
    if x1 is None or x2 is None or x3 is None or x4 is None:
        return None
    z = Dc("6.56") * x1 + Dc("3.26") * x2 + Dc("6.72") * x3 + Dc("1.05") * x4
    bolge = "güvenli" if z > Dc("2.6") else "gri" if z > Dc("1.1") else "sıkıntı"
    return {"z": z, "bolge": bolge, "x": [("İşletme sermayesi / Aktif", x1), ("Birikmiş kâr / Aktif", x2),
                                           ("FVÖK / Aktif", x3), ("Özkaynak / Toplam yükümlülük", x4)]}


_A2_BENEISH_NORMAL = {"DSRI": "1.03", "GMI": "1.01", "AQI": "1.04", "SGI": "1.13", "DEPI": "1.00", "SGAI": "1.05", "LVGI": "1.04", "TATA": "0.02"}
_A2_BENEISH_ACIK = {
    "DSRI": "Alacaklar satıştan hızlı mı büyüdü? (şişirilmiş satış işareti)",
    "GMI": "Brüt marj kötüleşti mi? (1'in üstü = marj düşmüş)",
    "AQI": "Maddi olmayan/diğer varlıkların payı arttı mı? (gider aktifleştirme işareti)",
    "SGI": "Satış büyümesi (hızlı büyüyen şirketlerde baskı artar)",
    "DEPI": "Amortisman oranı yavaşladı mı? (1'in üstü = kâr şişirme olabilir)",
    "SGAI": "Satışa göre genel gider oranı değişimi",
    "LVGI": "Borç yükü arttı mı?",
    "TATA": "Toplam tahakkuk / aktif (kârın ne kadarı nakit değil)",
}


def a2_beneish(y0, y1):
    if y1 is None:
        return None
    ad = {"rev": "Gelir", "cogs": "Satışların maliyeti", "ca": "Dönen varlıklar", "ppe": "Maddi duran varlık", "ta": "Toplam aktif",
          "cl": "Kısa vadeli borç", "dep": "Amortisman", "sga": "Satış-genel yönetim gideri", "rec": "Ticari alacaklar",
          "ni": "Net kâr", "ocf": "Faaliyet nakit akışı"}
    eksik = [a for k, a in ad.items() if y0[k] is None or (k not in ("ni", "ocf") and y1[k] is None)]
    if eksik:
        return {"eksik": eksik}
    z = Dc(0)
    sec0, sec1 = a2_ilk(y0["sec"], z), a2_ilk(y1["sec"], z)
    ltd0, ltd1 = a2_ilk(y0["ltd"], z), a2_ilk(y1["ltd"], z)         # kalem yoksa 0 sayılır (borcu olmayan şirketlerde sık)
    try:
        dep0, dep1 = abs(y0["dep"]), abs(y1["dep"])
        gm0 = (y0["rev"] - y0["cogs"]) / y0["rev"]
        gm1 = (y1["rev"] - y1["cogs"]) / y1["rev"]
        idx = {
            "DSRI": (y0["rec"] / y0["rev"]) / (y1["rec"] / y1["rev"]),
            "GMI": gm1 / gm0,
            "AQI": (1 - (y0["ca"] + y0["ppe"] + sec0) / y0["ta"]) / (1 - (y1["ca"] + y1["ppe"] + sec1) / y1["ta"]),
            "SGI": y0["rev"] / y1["rev"],
            "DEPI": (dep1 / (dep1 + y1["ppe"])) / (dep0 / (dep0 + y0["ppe"])),
            "SGAI": (y0["sga"] / y0["rev"]) / (y1["sga"] / y1["rev"]),
            "LVGI": ((y0["cl"] + ltd0) / y0["ta"]) / ((y1["cl"] + ltd1) / y1["ta"]),
            "TATA": (y0["ni"] - y0["ocf"]) / y0["ta"],
        }
    except _A2_HATA:
        return {"eksik": ["bir oranda sıfıra bölme oluştu"]}
    m = (Dc("-4.84") + Dc("0.920") * idx["DSRI"] + Dc("0.528") * idx["GMI"] + Dc("0.404") * idx["AQI"] + Dc("0.892") * idx["SGI"]
         + Dc("0.115") * idx["DEPI"] - Dc("0.172") * idx["SGAI"] + Dc("4.679") * idx["TATA"] - Dc("0.327") * idx["LVGI"])
    durum = "yüksek risk" if m > Dc("-1.78") else "sınırda" if m > Dc("-2.22") else "düşük risk"
    return {"m": m, "durum": durum, "idx": idx}


def a2_tahakkuk(y0, y1):
    """Sloan tahakkuk oranı: (Net kâr - Faaliyet nakit akışı) / ortalama aktif."""
    if y0["ni"] is None or y0["ocf"] is None or y0["ta"] is None:
        return None
    ta = (y0["ta"] + y1["ta"]) / 2 if y1 is not None and y1["ta"] is not None else y0["ta"]
    return a2_bol(y0["ni"] - y0["ocf"], ta)


def a2_roic(y):
    if y["ebit"] is None:
        return None
    return a2_bol(y["ebit"] * (1 - y["vo"]), y["ic"])


def a2_dupont(y):
    nm, at = a2_bol(y["ni"], y["rev"]), a2_bol(y["rev"], y["ta"])
    em = a2_bol(y["ta"], y["eq"])
    if nm is None or at is None or em is None:
        return None
    return {"nm": nm, "at": at, "em": em, "roe": nm * at * em}


def a2_nakit_donusum(yillar):
    """Serbest nakit akışı / net kâr (yalnızca net kârı pozitif yıllar). Ortalama ve yıllık liste."""
    liste = []
    for y in yillar:
        if y["fcf"] is not None and y["ni"] is not None and y["ni"] > 0:
            liste.append(y["fcf"] / y["ni"])
    return (sum(liste) / len(liste) if liste else None), liste


def a2_kalite_puani(pio, alt, ben, tata, spread, nakit, banka):
    """Mekanik 0-100 birleşim: eldeki bileşenlerin ortalaması. Bankalarda hesaplanmaz."""
    if banka:
        return None
    p = []
    if pio and pio["test"] >= 6:
        p.append(("Piotroski", Dc(pio["puan"]) / pio["test"] * 100))
    if alt:
        p.append(("Altman", Dc(100) if alt["bolge"] == "güvenli" else Dc(50) if alt["bolge"] == "gri" else Dc(0)))
    if ben and "m" in ben:
        p.append(("Beneish", Dc(100) if ben["durum"] == "düşük risk" else Dc(50) if ben["durum"] == "sınırda" else Dc(0)))
    if tata is not None:
        p.append(("Tahakkuk", Dc(100) if tata <= Dc("0.05") else Dc(50) if tata <= Dc("0.10") else Dc(0)))
    if spread is not None:
        p.append(("ROIC-WACC", Dc(100) if spread > Dc("0.05") else Dc(60) if spread > 0 else Dc(0)))
    if nakit is not None:
        p.append(("Nakit dönüşümü", Dc(100) if nakit >= Dc("0.8") else Dc(50) if nakit >= Dc("0.5") else Dc(0)))
    if not p:
        return None
    return {"puan": sum(x for _, x in p) / len(p), "n": len(p), "parcalar": p}


# ---------------------- WACC ----------------------
def a2_wacc_hesapla(rf, erp, beta, fark, vergi, E, D):
    """Hepsi Decimal ve kesir (0.10 = %10). E/D yoksa yalnızca özkaynak maliyeti."""
    ke = rf + beta * erp
    kd = rf + fark
    if E is None or E <= 0:
        return ke, ke, kd, None
    D = D if D is not None and D > 0 else Dc(0)
    w = E / (E + D)
    return w * ke + (1 - w) * kd * (1 - vergi), ke, kd, w


def a2_wacc_ui(info, y0, tl, sembol):
    with st.expander("Sermaye maliyeti (WACC) varsayımı: Aşama 2'deki tüm hesaplar bunu kullanır", expanded=True):
        c1, c2, c3, c4 = st.columns(4)
        rf = c1.number_input("Risksiz faiz (%)", 0.0, 80.0, 30.0 if tl else 4.0, 0.5, key=f"a2_rf_{sembol}",
                             help="Para biriminin 10 yıllık devlet tahvili faizini gir. Varsayılan kabadır; güncel değeri kendin yaz.")
        erp = c2.number_input("Hisse risk primi (%)", 0.0, 20.0, 6.0 if tl else 5.0, 0.5, key=f"a2_erp_{sembol}")
        b = info.get("beta")
        bf = float(b) if isinstance(b, (int, float)) and 0 < b < 3 else 1.0
        beta = c3.number_input("Beta", 0.0, 3.0, round(bf, 2), 0.05, key=f"a2_beta_{sembol}",
                               help="Yahoo verisinden gelir; yoksa 1.0 alınır.")
        fark = c4.number_input("Borç maliyeti farkı (%)", 0.0, 20.0, 3.0, 0.5, key=f"a2_kd_{sembol}",
                               help="Şirketin borçlanma faizi, risksiz faizin kaç puan üstünde.")
        E, D = a2_d(info.get("marketCap")), y0["debt"]
        hes, ke, kd, w = a2_wacc_hesapla(a2_d(rf) / 100, a2_d(erp) / 100, a2_d(beta), a2_d(fark) / 100, y0["vo"], E, D)
        not_ = (f"Özkaynak maliyeti %{ke * 100:.1f} · borç maliyeti (vergi öncesi) %{kd * 100:.1f} · özkaynak ağırlığı "
                + (f"%{w * 100:.0f}" if w is not None else "bilinmiyor (yalnızca özkaynak maliyeti kullanıldı)")
                + f" · vergi oranı %{y0['vo'] * 100:.0f}" + (" (varsayım)" if y0["vo_varsayim"] else ""))
        if isinstance(b, (int, float)) is False or not (0 < (b or 0) < 3):
            not_ += " · beta verisi yok/uçta: 1.0 alındı"
        manuel = st.checkbox("WACC'ı kendim gireceğim", value=False, key=f"a2_wm_{sembol}")
        if manuel:
            w_ = st.slider("WACC (%)", 3.0, 80.0, float(min(max(round(float(hes) * 100, 1), 3.0), 80.0)), 0.5, key=f"a2_ws_{sembol}")
            hes = a2_d(w_) / 100
        st.write(f"**Kullanılan WACC: %{hes * 100:.1f}**")
        st.caption(not_ + ". Bu sayı bir tahmindir; sonuçlar buna çok duyarlıdır (DCF sekmesindeki ızgara bunu gösterir).")
    return hes


# ---------------------- DCF duyarlılık ----------------------
def a2_dcf_girdi(v, info, tl):
    _, ham = yil_tablosu(v)
    if not ham:
        return None, "Yıllık nakit akışı verisi bulunamadı."
    fcf = [x for x in ham.get("Serbest nakit akışı", []) if ha.ok(x)]
    gel = [x for x in ham.get("Gelir", []) if ha.ok(x)]
    hisse = a2_d((info or {}).get("sharesOutstanding"))
    if not fcf or hisse is None or hisse <= 0:
        return None, "DCF için serbest nakit akışı ve hisse sayısı verisi gerekir; bu sembolde eksik."
    f3 = fcf[:3]
    base = fcf[0] if fcf[0] > 0 else (sum(f3) / len(f3) if sum(f3) > 0 else None)
    if base is None:
        return None, "Son yıllarda serbest nakit akışı negatif: DCF güvenilir sonuç vermez. Çarpan yöntemine (Sektör sekmesi) bak."
    cagr = ((gel[0] / gel[-1]) ** (1 / (len(gel) - 1)) - 1) if len(gel) >= 2 and gel[0] > 0 and gel[-1] > 0 else 0.05
    b, nk = (ham.get("Toplam borç") or [None])[0], (ham.get("Nakit") or [None])[0]
    tamam = ha.ok(b) and ha.ok(nk)
    nb = a2_d(b) - a2_d(nk) if tamam else Dc(0)
    return {"base": a2_d(base), "hisse": hisse, "nb": nb, "cagr": cagr, "nb_eksik": not tamam,
            "g0": max(0.0, min(cagr, 0.45 if tl else 0.12)) * 100}, None


def a2_dcf_deger(gir, r, g, gt):
    s = basit_dcf(gir["base"], gir["nb"], gir["hisse"], r, g, gt)
    return None if s is None else s["hisse_basi"]


def a2_ters_dcf(gir, fiyat, r, gt):
    """Güncel fiyatı veren 5 yıllık FCF büyümesi (ikili arama). Dönüş: ('tamam', g) | ('alt', None) | ('ust', None) | (None, None)."""
    f = lambda g: a2_dcf_deger(gir, r, g, gt)
    lo, hi = Dc("-0.30"), Dc("1.00")
    vlo, vhi = f(lo), f(hi)
    if vlo is None or vhi is None:
        return None, None
    if fiyat < vlo:
        return "alt", None          # fiyat, yılda %-30 küçülen nakit akışının değerinden bile düşük
    if fiyat > vhi:
        return "ust", None          # fiyat, yılda %100 büyümeyi bile aşıyor
    for _ in range(60):
        mid = (lo + hi) / 2
        vm = f(mid)
        if vm is None:
            return None, None
        if vm < fiyat:
            lo = mid
        else:
            hi = mid
    return "tamam", (lo + hi) / 2


def a2_izgara_grafik(z, metin, xe, ye, xb, yb, baslik):
    fig = go.Figure(go.Heatmap(z=z, x=xe, y=ye, text=metin, texttemplate="%{text}", colorscale="RdYlGn", zmid=0, zmin=-60, zmax=60,
                               showscale=False, hoverinfo="skip"))
    fig.update_layout(height=340, title=baslik, xaxis_title=xb, yaxis_title=yb, margin=dict(l=10, r=10, t=50, b=10))
    return fig


def a2_izgara_hucre(deger, f):
    if deger is None:
        return None, "—"
    p = (deger / f - 1) * 100
    return float(p), f"{deger:.2f}<br>{p:+.0f}%"


def a2_dcf_goster(v, info, fiyat, para, sembol, wacc, tl, banka, sonuc):
    if banka:
        st.warning("Bankalarda ve sigortalarda serbest nakit akışı DCF'i anlamlı değildir (borç aslında hammaddedir). Bu şirket için "
                   "özkaynak kârlılığı ve PD/DD tabanlı yöntemler daha uygundur; aşağıdaki sonuçlara güvenme.")
    gir, hata = a2_dcf_girdi(v, info, tl)
    if gir is None:
        st.info(hata)
        return
    f = a2_d(fiyat)
    c1, c2 = st.columns(2)
    g_ = c1.slider("İlk 5 yıl FCF büyümesi (%)", -10.0, 60.0, float(round(gir["g0"] * 2) / 2), 0.5, key=f"a2_g_{sembol}",
                   help="Varsayılan, geçmiş gelir büyümesinden türetilir ve sınırlanır.")
    gt_ = c2.slider("Sonsuz büyüme (%)", 0.0, 40.0, 20.0 if tl else 2.5, 0.5, key=f"a2_gt_{sembol}")
    g, gt = a2_d(g_) / 100, a2_d(gt_) / 100
    if gir["nb_eksik"]:
        st.caption("Borç ya da nakit verisi eksik: net borç 0 varsayıldı.")
    st.caption(f"Başlangıç nakit akışı: {kisalt(float(gir['base']))} · hisse sayısı: {kisalt(float(gir['hisse']))} · "
               f"geçmiş gelir büyümesi (yıllık): %{gir['cagr'] * 100:.1f}")

    baz = a2_dcf_deger(gir, wacc, g, gt)
    if baz is None:
        st.warning("WACC, sonsuz büyümenin altında ya da eşit: hesap yapılamaz. WACC'ı yükselt ya da sonsuz büyümeyi düşür.")
        return
    fark = (baz / f - 1) * 100
    k1, k2, k3 = st.columns(3)
    k1.metric("Baz DCF değeri", f"{baz:.2f} {para}", f"fiyata göre %{fark:+.0f}", delta_color="off")
    k2.metric("Güncel fiyat", f"{f:.2f} {para}")
    s_ = basit_dcf(gir["base"], gir["nb"], gir["hisse"], wacc, g, gt)
    if s_ and s_["tv_payi"] is not None:
        k3.metric("Değerin terminal payı", f"%{s_['tv_payi']:.0f}")
        if s_["tv_payi"] > 75:
            st.warning("Değerin %75'inden fazlası terminal değerden geliyor: sonuç uzak geleceğe ve varsayımlara aşırı duyarlı.")

    adim_r = Dc("0.03") if tl else Dc("0.01")
    adim_gt = Dc("0.02") if tl else Dc("0.005")
    adim_g = Dc("0.05") if tl else Dc("0.025")
    ofs = [-2, -1, 0, 1, 2]

    # Izgara 1: WACC × sonsuz büyüme
    rl, gtl = [wacc + o * adim_r for o in ofs], [gt + o * adim_gt for o in ofs]
    mat = [[a2_dcf_deger(gir, r, g, x) for x in gtl] for r in rl]
    z, tx = [], []
    for satir in mat:
        zz, tt = zip(*[a2_izgara_hucre(d, f) for d in satir])
        z.append(list(zz)), tx.append(list(tt))
    st.plotly_chart(a2_izgara_grafik(z, tx, [f"%{x * 100:.1f}" for x in gtl], [f"%{r * 100:.1f}" for r in rl],
                                     "Sonsuz büyüme", "WACC", f"Hisse başı DCF değeri ({para}) ve fiyata göre fark: WACC × sonsuz büyüme"),
                    use_container_width=True, key=f"a2_izg1_{sembol}")
    ic = [mat[i][j] for i in (1, 2, 3) for j in (1, 2, 3) if mat[i][j] is not None]
    if ic:
        sonuc["dcf"] = (min(ic), baz, max(ic))
    # Izgara 2: WACC × FCF büyümesi
    gl = [g + o * adim_g for o in ofs]
    mat2 = [[a2_dcf_deger(gir, r, x, gt) for x in gl] for r in rl]
    z2, tx2 = [], []
    for satir in mat2:
        zz, tt = zip(*[a2_izgara_hucre(d, f) for d in satir])
        z2.append(list(zz)), tx2.append(list(tt))
    st.plotly_chart(a2_izgara_grafik(z2, tx2, [f"%{x * 100:.1f}" for x in gl], [f"%{r * 100:.1f}" for r in rl],
                                     "İlk 5 yıl FCF büyümesi", "WACC", f"Hisse başı DCF değeri ({para}) ve fiyata göre fark: WACC × FCF büyümesi"),
                    use_container_width=True, key=f"a2_izg2_{sembol}")
    st.caption("Yeşil: DCF değeri fiyatın üstünde (ucuz görünür), kırmızı: altında. Ortadaki hücre senin varsayımındır. "
               "Renk haritası geniş bir alanda aynı renkse sonuç varsayımlara az duyarlıdır; renk hızla değişiyorsa sonuca güvenme.")

    st.markdown("**Ters DCF: piyasa şu an ne varsayıyor?**")
    tip, gb = a2_ters_dcf(gir, f, wacc, gt)
    if tip == "tamam":
        st.write(f"Güncel fiyat, WACC %{wacc * 100:.1f} ve sonsuz büyüme %{gt * 100:.1f} ile, önümüzdeki 5 yılda nakit akışının yılda ortalama "
                 f"**%{gb * 100:.1f}** büyümesini fiyatlıyor. Geçmiş gelir büyümesi yıllık %{gir['cagr'] * 100:.1f}.")
        if float(gb) * 100 > gir["cagr"] * 100 + 5:
            st.write("Piyasa, geçmişten belirgin şekilde **daha hızlı** büyüme bekliyor: beklenti yüksek, hayal kırıklığı payı büyük.")
        elif float(gb) * 100 < gir["cagr"] * 100 - 5:
            st.write("Piyasa, geçmişten belirgin şekilde **daha yavaş** büyüme fiyatlıyor: geçmiş tempo sürerse beklenti düşük kalır. "
                     "(Ama geçmiş tempo sürmeyebilir.)")
        else:
            st.write("Fiyatlanan büyüme geçmiş tempoya yakın: belirgin bir iskonto ya da prim yok.")
    elif tip == "alt":
        st.write("Güncel fiyat, nakit akışı yılda %30 küçülse bile bulunacak değerin altında: bu varsayımlarla (WACC/sonsuz büyüme) piyasa çok kötümser görünüyor "
                 "ya da girdiler (özellikle başlangıç nakit akışı) gerçeği yansıtmıyor.")
    elif tip == "ust":
        st.write("Güncel fiyat, nakit akışı yılda %100 büyüse bile bulunacak değerin üstünde: bu varsayımlarla DCF fiyatı açıklayamıyor "
                 "(WACC düşük/yüksek seçilmiş olabilir ya da değerleme DCF dışı unsurlara dayanıyor).")
    else:
        st.write("Ters DCF bu varsayımlarla hesaplanamadı.")
    st.caption("DCF bir hedef fiyat değil, varsayımların sonucudur.")


# ---------------------- Kalite arayüzü ----------------------
def a2_kalite_goster(yillar, info, wacc, banka, tl):
    y0, y1 = yillar[0], yillar[1] if len(yillar) > 1 else None
    if banka:
        st.warning("Bu şirket finans sektöründe (banka/sigorta/aracı kurum). Altman, Beneish, ROIC ve tahakkuk ölçüleri bu şirketlerde "
                   "anlamsız sonuç verir; birleşik kalite puanı hesaplanmadı. Aşağıdaki tablolar yalnızca bilgi içindir.")
    if y1 is None:
        st.info("Kalite testleri için en az 2 yıllık bilanço verisi gerekir.")
        return
    pio, alt, ben = a2_piotroski(y0, y1), a2_altman(y0), a2_beneish(y0, y1)
    tata = a2_tahakkuk(y0, y1)
    roiclar = [a2_roic(y) for y in yillar]
    spread = (roiclar[0] - wacc) if roiclar and roiclar[0] is not None else None
    nakit, nakit_liste = a2_nakit_donusum(yillar)
    kp = a2_kalite_puani(pio, alt, ben, tata, spread, nakit, banka)

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Kalite puanı", f"{kp['puan']:.0f}/100" if kp else "Yok", f"{kp['n']} bileşen" if kp else "yetersiz veri", delta_color="off")
    k2.metric("Piotroski F", f"{pio['puan']}/{pio['test']}" if pio else "Yok",
              ("güçlü" if pio['puan'] >= 8 else "orta" if pio['puan'] >= 5 else "zayıf") if pio and pio["test"] >= 6 else "veri eksik", delta_color="off")
    k3.metric("Altman Z''", a2_f(alt["z"]) if alt else "Yok", alt["bolge"] if alt else "veri eksik", delta_color="off")
    k4.metric("Beneish M", a2_f(ben["m"]) if ben and "m" in ben else "Yok", ben["durum"] if ben and "m" in ben else "veri eksik", delta_color="off")

    isik = lambda ok: "—" if ok is None else "🟢" if ok else "🔴"
    satir = []
    if pio:
        satir.append(("Piotroski F-skoru", f"{pio['puan']}/{pio['test']}", "🟢" if pio["puan"] >= 8 else "🟡" if pio["puan"] >= 5 else "🔴",
                      "Bilançonun yıldan yıla güçlenip güçlenmediğini 9 basit testle ölçer. 8-9 güçlü, 0-4 zayıf."))
    if alt:
        satir.append(("Altman Z'' (iflas riski)", a2_f(alt["z"]), {"güvenli": "🟢", "gri": "🟡", "sıkıntı": "🔴"}[alt["bolge"]],
                      "2.6 üstü güvenli, 1.1-2.6 gri bölge, 1.1 altı finansal sıkıntı bölgesi."))
    if ben and "m" in ben:
        satir.append(("Beneish M (kâr manipülasyonu riski)", a2_f(ben["m"]), {"düşük risk": "🟢", "sınırda": "🟡", "yüksek risk": "🔴"}[ben["durum"]],
                      "-1.78 üstü yüksek risk, -2.22 ile -1.78 arası sınırda. Kanıt değil, istatistiksel uyarıdır."))
    elif ben:
        satir.append(("Beneish M", "—", "—", "Eksik veri: " + ", ".join(ben["eksik"])))
    if tata is not None:
        satir.append(("Tahakkuk oranı (Sloan)", a2_p(tata), "🟢" if tata <= Dc("0.05") else "🟡" if tata <= Dc("0.10") else "🔴",
                      "Kârın ne kadarı nakit değil. %5 altı iyi, %10 üstü kâr kalitesi zayıf. Negatifse kâr nakitle destekleniyor."))
    if roiclar and roiclar[0] is not None:
        satir.append(("ROIC (yatırılan sermaye getirisi)", a2_p(roiclar[0]), "🟢" if spread > Dc("0.05") else "🟡" if spread > 0 else "🔴",
                      f"WACC %{wacc * 100:.1f} ile farkı {spread * 100:+.1f} puan. Pozitif fark, şirketin sermaye maliyetinden fazla kazandığı anlamına gelir."))
    if nakit is not None:
        satir.append(("Nakit dönüşümü (FCF/net kâr, ort.)", f"{nakit * 100:.0f}%", "🟢" if nakit >= Dc("0.8") else "🟡" if nakit >= Dc("0.5") else "🔴",
                      "Kârın kaçta kaçı serbest nakde dönüşüyor. %80 üstü iyi, %50 altı zayıf."))
    if satir:
        st.dataframe(pd.DataFrame(satir, columns=["Ölçü", "Değer", "Durum", "Ne demek?"]), hide_index=True, use_container_width=True)
    if kp:
        st.caption("Kalite puanı = eldeki bileşenlerin (Piotroski, Altman, Beneish, tahakkuk, ROIC-WACC farkı, nakit dönüşümü) basit ortalaması. "
                   "Her bileşen yeşil=100, sarı=50-60, kırmızı=0 olarak puanlanır; mekanik bir özettir, tek başına karar gerekçesi değildir.")

    with st.expander("Piotroski testleri (hangisi geçti, hangisi kaldı)"):
        if pio:
            st.dataframe(pd.DataFrame([(t[0], isik(t[1]), t[2]) for t in pio["tablo"]], columns=["Test", "Sonuç", "Geçerse ne demek?"]),
                         hide_index=True, use_container_width=True)
            st.caption("— : o testin verisi Yahoo'da yok. Test sayısı 6'nın altındaysa skor güvenilir sayılmaz.")
    with st.expander("Altman Z'' bileşenleri"):
        if alt:
            st.dataframe(pd.DataFrame([(a, a2_f(x, 3)) for a, x in alt["x"]], columns=["Oran", "Değer"]), hide_index=True, use_container_width=True)
            st.caption("Z'' formülü üretici olmayan ve gelişen piyasa şirketleri için uyarlanmış sürümdür. Finans şirketlerinde kullanılmaz.")
        else:
            st.write("Veri eksik: işletme sermayesi, birikmiş kâr, FVÖK, özkaynak ya da toplam yükümlülük bulunamadı.")
    with st.expander("Beneish M göstergeleri"):
        if ben and "idx" in ben:
            st.dataframe(pd.DataFrame([(k, a2_f(x, 3), _A2_BENEISH_NORMAL[k], _A2_BENEISH_ACIK[k]) for k, x in ben["idx"].items()],
                                      columns=["Gösterge", "Değer", "Normal şirket (yakl.)", "Anlamı"]), hide_index=True, use_container_width=True)
            st.caption("Normal şirket sütunu, Beneish'in (1999) manipülasyon yapmayan örneklem ortalamalarının yaklaşık değeridir. "
                       "Yahoo'da uzun vadeli borç ya da menkul kıymet kalemi yoksa 0 sayılır.")
        elif ben:
            st.write("Hesaplanamadı. Eksik kalemler: " + ", ".join(ben["eksik"]))
    with st.expander("ROIC, DuPont ve marj ayrıntısı (yıllık)"):
        kol = [f"{y['tarih']:%Y}" if hasattr(y["tarih"], "year") else str(y["tarih"]) for y in yillar]
        rows = {"ROIC": [a2_p(a2_roic(y)) for y in yillar],
                "Brüt marj": [a2_p(a2_bol(y["gp"], y["rev"])) for y in yillar],
                "Faaliyet marjı": [a2_p(a2_bol(y["opinc"], y["rev"])) for y in yillar],
                "Net marj": [a2_p(a2_bol(y["ni"], y["rev"])) for y in yillar],
                "Aktif devir hızı (x)": [a2_f((d_ or {}).get("at")) for d_ in map(a2_dupont, yillar)],
                "Kaldıraç: Aktif/Özkaynak (x)": [a2_f((d_ or {}).get("em")) for d_ in map(a2_dupont, yillar)],
                "ROE (DuPont)": [a2_p((d_ or {}).get("roe")) for d_ in map(a2_dupont, yillar)],
                "FCF / net kâr": [a2_p(a2_bol(y["fcf"], y["ni"])) if y["ni"] is not None and y["ni"] > 0 else "—" for y in yillar]}
        st.dataframe(pd.DataFrame(rows, index=kol).T, use_container_width=True)
        d0, d1 = a2_dupont(y0), a2_dupont(y1)
        if d0 and d1:
            parca = []
            if d0["nm"] - d1["nm"] > Dc("0.005"):
                parca.append("net marj yükselmiş (iyi kaynak)")
            elif d0["nm"] - d1["nm"] < Dc("-0.005"):
                parca.append("net marj düşmüş")
            if d0["at"] - d1["at"] > Dc("0.03"):
                parca.append("varlık verimliliği artmış (iyi kaynak)")
            elif d0["at"] - d1["at"] < Dc("-0.03"):
                parca.append("varlık verimliliği azalmış")
            if d0["em"] - d1["em"] > Dc("0.1"):
                parca.append("kaldıraç artmış (ROE'yi borçla şişirmiş olabilir, riskli kaynak)")
            elif d0["em"] - d1["em"] < Dc("-0.1"):
                parca.append("kaldıraç azalmış")
            st.write(f"ROE son yıl %{d0['roe'] * 100:.1f}, bir önceki yıl %{d1['roe'] * 100:.1f}. Değişimin kaynağı: " + ("; ".join(parca) if parca else "belirgin tek bir sebep yok") + ".")
        ic_ = [r_ for r_ in roiclar if r_ is not None]
        if len(ic_) >= 3:
            st.write("ROIC eğilimi: " + ("yükseliyor." if ic_[0] > ic_[-1] + Dc("0.02") else "düşüyor." if ic_[0] < ic_[-1] - Dc("0.02") else "yatay."))
        if y0["vo_varsayim"]:
            st.caption("Vergi oranı Yahoo'da bulunamadı/uçtaydı: " + ("%25" if tl else "%21") + " varsayıldı, ROIC buna duyarlıdır.")
    if tl:
        st.info("TL cinsinden bilançolarda enflasyon muhasebesi (TMS 29) oranları bozabilir: Piotroski ve Beneish'in yıldan yıla karşılaştırmaları ve "
                "ROIC, parasal kalemlerin yeniden değerlenmesinden etkilenir. Sonuçlara ek temkinle bak.")
    st.warning("Bu skorlar akademik çalışmalardan gelen kural setleridir; geçmiş bilançoya bakar, gelecekteki sonucu garanti etmez ve haber/yönetim kalitesini görmez. "
               "")


# ---------------------- Sektör karşılaştırması ----------------------
A2_PEER_ANAHTAR = ("shortName", "trailingPE", "forwardPE", "enterpriseToEbitda", "priceToBook", "priceToSalesTrailing12Months",
                   "returnOnEquity", "operatingMargins", "profitMargins", "revenueGrowth", "debtToEquity", "freeCashflow",
                   "marketCap", "ebitda", "totalDebt", "totalCash", "sharesOutstanding", "bookValue", "trailingEps", "sector", "industry")

# (etiket, anahtar, düşük iyi mi, oran(%) mi, alt sınır, üst sınır): sınır dışı değerler (negatif/uç) karşılaştırmadan çıkarılır
A2_METRIKLER = [
    ("F/K (son 12 ay)", "trailingPE", True, False, 0, 200),
    ("İleriye dönük F/K", "forwardPE", True, False, 0, 200),
    ("FD/FAVÖK", "enterpriseToEbitda", True, False, 0, 100),
    ("PD/DD", "priceToBook", True, False, 0, 100),
    ("F/S (fiyat/satış)", "priceToSalesTrailing12Months", True, False, 0, 100),
    ("ROE", "returnOnEquity", False, True, -5, 5),
    ("Faaliyet marjı", "operatingMargins", False, True, -5, 5),
    ("Net marj", "profitMargins", False, True, -5, 5),
    ("Gelir büyümesi (son çeyrek, yıllık)", "revenueGrowth", False, True, -1, 10),
    ("Borç/Özkaynak (%)", "debtToEquity", True, False, 0, 10000),
    ("FCF getirisi (FCF/piyasa değeri)", "_fcfy", False, True, -5, 5),
]


def _a2_info_cek(s):
    try:
        i = yf.Ticker(s).info or {}
    except Exception:
        return s, None
    if not i:
        return s, None
    return s, {k: i.get(k) for k in A2_PEER_ANAHTAR}


@st.cache_data(ttl=3600, show_spinner="Sektör karşılaştırma verisi çekiliyor...")
def a2_peer_cek(semboller):
    """Toplu çekim: 4 paralel istek, bir sembol hata verirse atlanır. TTL 1 saat (yfinance sınırlarına karşı)."""
    out = {}
    with _a2_TPE(max_workers=4) as ex:
        for s, d in ex.map(_a2_info_cek, semboller):
            if d:
                out[s] = d
    return out


@st.cache_data(ttl=3600, show_spinner=False)
def a2_peer_oner(industry_key, sembol):
    try:
        tc = yf.Industry(industry_key).top_companies
        semb = [str(x) for x in tc.index][:15]
    except Exception:
        return []
    return [s for s in semb if s != sembol]


def a2_peer_deger(d, anahtar, alt, ust):
    if anahtar == "_fcfy":
        fcf, mc = a2_d(d.get("freeCashflow")), a2_d(d.get("marketCap"))
        x = fcf / mc if fcf is not None and mc is not None and mc > 0 else None
    else:
        x = a2_d(d.get(anahtar))
    if x is None or not (alt < x < ust):
        return None
    return x


def a2_peer_tablosu(hedef, peers):
    satir, dag = [], {}
    for etiket, k, dusuk_iyi, oran, alt, ust in A2_METRIKLER:
        h = a2_peer_deger(hedef, k, alt, ust)
        pv = [x for x in (a2_peer_deger(p, k, alt, ust) for p in peers.values()) if x is not None]
        dag[k] = pv
        med = a2_medyan(pv) if len(pv) >= 3 else None
        if h is None or med is None:
            satir.append((etiket, a2_p(h) if oran and h is not None else a2_f(h), a2_p(med) if oran and med is not None else a2_f(med), "—", f"yetersiz veri ({len(pv)} rakip)"))
            continue
        sira = 1 + sum(1 for x in pv if (x < h if dusuk_iyi else x > h))
        if oran:
            fark = f"{(h - med) * 100:+.1f} puan"
            hs, ms = a2_p(h), a2_p(med)
        else:
            fark = f"{(h / med - 1) * 100:+.0f}% " + ("(prim)" if h > med else "(iskonto)")
            hs, ms = a2_f(h), a2_f(med)
        satir.append((etiket, hs, ms, fark, f"{sira}/{len(pv) + 1} ({'düşük=iyi' if dusuk_iyi else 'yüksek=iyi'})"))
    return satir, dag


def a2_peer_degerler(info, dag):
    """Rakip çarpanlarının Q1/medyan/Q3 değerleriyle ima edilen hisse başı değer. [(ad, q1, med, q3)]"""
    out = []
    eps, ebitda, sh, bv = a2_d(info.get("trailingEps")), a2_d(info.get("ebitda")), a2_d(info.get("sharesOutstanding")), a2_d(info.get("bookValue"))
    nb = (a2_d(info.get("totalDebt")) or Dc(0)) - (a2_d(info.get("totalCash")) or Dc(0))
    q = lambda xs: (a2_yuzdelik(xs, 0.25), a2_yuzdelik(xs, 0.5), a2_yuzdelik(xs, 0.75))
    xs = dag.get("trailingPE") or []
    if len(xs) >= 3 and eps is not None and eps > 0:
        out.append(("Rakip F/K × EPS",) + tuple(m_ * eps for m_ in q(xs)))
    xs = dag.get("enterpriseToEbitda") or []
    if len(xs) >= 3 and ebitda is not None and ebitda > 0 and sh is not None and sh > 0:
        out.append(("Rakip FD/FAVÖK × FAVÖK",) + tuple((m_ * ebitda - nb) / sh for m_ in q(xs)))
    xs = dag.get("priceToBook") or []
    if len(xs) >= 3 and bv is not None and bv > 0:
        out.append(("Rakip PD/DD × defter değeri",) + tuple(m_ * bv for m_ in q(xs)))
    return out


def a2_sektor_goster(info, fiyat, para, sembol, sonuc):
    sek, ind = info.get("sector"), info.get("industry")
    st.write(f"Sektör: **{sek or '—'}** · Alt sektör: **{ind or '—'}**")
    anahtar = info.get("industryKey") or ""
    oneri = a2_peer_oner(anahtar, sembol) if anahtar else []
    giris = st.text_input("Karşılaştırılacak şirketler (virgülle ayır, en çok 12)", ", ".join(oneri[:8]), key=f"a2_peer_{sembol}",
                          help="Yahoo'nun alt sektör listesinden otomatik önerilir; istediğin gibi değiştir. BIST için sonuna .IS ekle.")
    liste = []
    for s in re.split(r"[,\s;]+", giris.upper()):
        if s and s != sembol and s not in liste:
            liste.append(s)
    liste = liste[:12]
    if len(liste) < 3:
        st.info("Anlamlı bir medyan için en az 3 rakip gerekir. Otomatik öneri gelmediyse (BIST'te sık olur) rakipleri kutuya elle yaz, örn: GARAN.IS, YKBNK.IS, ISCTR.IS")
        return
    veri = a2_peer_cek(tuple(liste))
    eksik = [s for s in liste if s not in veri]
    if len(veri) < 3:
        st.warning("Yeterli rakip verisi alınamadı (en az 3 gerekir). Sembolleri kontrol et ya da biraz sonra tekrar dene.")
        return
    if eksik:
        st.caption("Verisi alınamayan rakipler (hesaba katılmadı): " + ", ".join(eksik))
    satir, dag = a2_peer_tablosu(info, veri)
    st.dataframe(pd.DataFrame(satir, columns=["Metrik", sembol, "Rakip medyanı", "Fark", "Sıra"]), hide_index=True, use_container_width=True)
    st.caption(f"{len(veri)} rakip: " + ", ".join(veri) + ". Negatif ya da uç değerler (örn. zarardaki şirketin F/K'sı) medyandan çıkarılır; bir metrikte 3'ten az geçerli rakip kalırsa medyan gösterilmez.")

    f = a2_d(fiyat)
    ima = a2_peer_degerler(info, dag)
    sonuc["peer"] = ima
    if ima:
        st.markdown("**Rakip çarpanlarıyla ima edilen hisse başı değer**")
        st.dataframe(pd.DataFrame([(ad, a2_f(a), a2_f(b), a2_f(c), f"{(b / f - 1) * 100:+.0f}%") for ad, a, b, c in ima],
                                  columns=["Yöntem", f"Düşük (Q1, {para})", "Medyan", "Yüksek (Q3)", "Medyanın fiyata göre farkı"]),
                     hide_index=True, use_container_width=True)
        farklar = [(b / f - 1) * 100 for _, _, b, _ in ima]
        if all(x > 15 for x in farklar):
            st.success("Rakip çarpanları, fiyatın belirgin üstünde değer işaret ediyor: hisse sektörüne göre iskontolu görünüyor (iskonto sebepsiz olmayabilir).")
        elif all(x < -15 for x in farklar):
            st.error("Rakip çarpanları, fiyatın belirgin altında değer işaret ediyor: hisse sektörüne göre primli görünüyor.")
        else:
            st.info("Yöntemler birbirini doğrulamıyor ya da fiyata yakın: sektöre göre net bir iskonto/prim yok.")
    st.warning("Yahoo'nun alt sektör sınıflaması kabadır; rakiplerin büyümesi, marjı ve borcu farklıysa çarpan farkı 'ucuzluk' değil, farklı nitelik demektir. "
               "Bu yüzden tabloda kârlılık ve büyüme de gösterilir; çarpanı onlarla birlikte oku.")


# ---------------------- Değer aralığı (futbol sahası) ----------------------
def a2_saha_goster(hist, info, fiyat, para, sonuc):
    satir = []
    c = hist["Close"].dropna().tail(252)
    if len(c) >= 60:
        satir.append(("52 haftalık fiyat aralığı", a2_d(c.min()), None, a2_d(c.max())))
    if sonuc.get("dcf"):
        lo, orta, hi = sonuc["dcf"]
        satir.append(("DCF (WACC ve büyüme duyarlılığı)", lo, orta, hi))
    for ad, a, b, c_ in sonuc.get("peer") or []:
        satir.append((ad, a, b, c_))
    lo_t, mean_t, hi_t = a2_d(info.get("targetLowPrice")), a2_d(info.get("targetMeanPrice")), a2_d(info.get("targetHighPrice"))
    if lo_t is not None and hi_t is not None and hi_t > lo_t:
        satir.append(("Analist hedefleri (Yahoo)", lo_t, mean_t, hi_t))
    satir = [s for s in satir if s[1] is not None and s[3] is not None and s[3] > s[1]]
    if len(satir) < 2:
        st.info("Karşılaştırılacak yeterli değerleme aralığı yok: DCF ve Sektör sekmelerinin çalışması gerekir.")
        return
    fig = go.Figure()
    adlar = [s[0] for s in satir]
    for ad, lo, orta, hi in satir:
        fig.add_trace(go.Bar(x=[float(hi - lo)], y=[ad], base=[float(lo)], orientation="h", showlegend=False,
                             hovertemplate=f"{ad}<br>{float(lo):.2f} – {float(hi):.2f}<extra></extra>", opacity=0.75))
        if orta is not None:
            fig.add_trace(go.Scatter(x=[float(orta)], y=[ad], mode="markers", marker=dict(symbol="diamond", size=11, color="black"),
                                     showlegend=False, hovertemplate=f"Orta: {float(orta):.2f}<extra></extra>"))
    fig.add_vline(x=float(fiyat), line_dash="dash", line_color="red", annotation_text=f"Güncel fiyat {float(fiyat):.2f}")
    fig.update_layout(height=120 + 70 * len(satir), xaxis_title=f"Hisse başı değer ({para})", yaxis=dict(autorange="reversed", categoryorder="array", categoryarray=adlar),
                      margin=dict(l=10, r=10, t=30, b=10))
    st.plotly_chart(fig, use_container_width=True, key="a2_saha")
    st.caption("Çubuk: yöntemin değer aralığı, siyah elmas: orta değer, kırmızı çizgi: güncel fiyat. Yöntemler çizginin aynı tarafında toplanıyorsa "
               "sinyal daha tutarlıdır; dağınıksa değerleme belirsizdir. DCF aralığı WACC ve büyümenin iç 3×3 duyarlılık bölgesidir; "
               "çarpan aralıkları rakiplerin Q1-Q3 aralığıdır. Aralığın genişliği ne kadar belirsiz olduğunu gösterir.")


def a2_goster(hist, v, info, sembol, para, fiyat):
    st.subheader("Aşama 2: Kalite skorları, DCF duyarlılığı ve sektör karşılaştırması")
    if not v:
        st.info("Bu sembol için bilanço verisi yok (kripto paralarda bilanço olmaz); bu bölüm çalışamaz.")
        return
    info = info or {}
    tl = para == "TRY" or sembol.endswith(".IS")
    banka = info.get("sector") == "Financial Services"
    yillar = a2_yillar(v, tl)
    if not yillar:
        st.info("Yıllık bilanço verisi bulunamadı.")
        return
    wacc = a2_wacc_ui(info, yillar[0], tl, sembol)
    sonuc = {}
    s1, s2, s3, s4 = st.tabs(["Kalite skorları", "DCF duyarlılık", "Sektör karşılaştırma", "Değer aralığı"])
    with s1:
        try:
            a2_kalite_goster(yillar, info, wacc, banka, tl)
        except Exception as e:
            st.error(f"Kalite skorları üretilemedi: {e}")
    with s2:
        try:
            a2_dcf_goster(v, info, fiyat, para, sembol, wacc, tl, banka, sonuc)
        except Exception as e:
            st.error(f"DCF duyarlılık üretilemedi: {e}")
    with s3:
        try:
            a2_sektor_goster(info, fiyat, para, sembol, sonuc)
        except Exception as e:
            st.error(f"Sektör karşılaştırma üretilemedi: {e}")
    with s4:
        try:
            a2_saha_goster(hist, info, fiyat, para, sonuc)
        except Exception as e:
            st.error(f"Değer aralığı üretilemedi: {e}")



# =====================================================================
# AŞAMA 3: PDF rapor + portföy modülü
# (a3_ önekli: mevcut fonksiyon adlarıyla çakışmasın diye)
#
# PDF   : reportlab ile üretilir (pip install reportlab). Türkçe karakter için sistemdeki bir TTF yazı tipi
#         (Arial / Segoe UI / DejaVu ...) kullanılır; bulunamazsa Türkçe harfler ASCII'ye çevrilir. Grafikler
#         reportlab ile çizilir (ek paket gerekmez). Rapor yalnızca "PDF Rapor" sekmesinde düğmeye basınca üretilir.
# Portföy: pozisyonlar portfoy.csv'de tutulur (kaydederken önceki sürüm portfoy_yedek.csv olur).
#         Para/K-Z/ağırlık/rebalance hesapları Decimal ile yapılır. İstatistikler (kovaryans, VaR, beta) numpy float.
#         Risk: sabit güncel ağırlıklarla, baz para cinsinden (kur riski dahil) son ~2 yıl; hafta içi günler, ffill.
#         Portföy riski : σ_p = sqrt(w'Σw) ; risk katkısı RC_i = w_i·(Σw)_i / σ_p² ; çeşitlendirme = Σ w_i σ_i / σ_p
#         Beta          : cov(r_i, r_endeks) / var(r_endeks) ; stres: kayıp_i = değer_i · beta_i · şok (doğrusal tahmin)
# =====================================================================
import io
import os
import shutil
from types import SimpleNamespace as _A3_NS
from decimal import ROUND_DOWN as _A3_ROUND_DOWN
from xml.sax.saxutils import escape as _a3_esc

PORTFOY = Path(__file__).with_name("portfoy.csv")
PORTFOY_YEDEK = Path(__file__).with_name("portfoy_yedek.csv")
A3_KOLON = ["sembol", "adet", "maliyet", "hedef_pay", "para", "not"]
A3_KRIPTO_EK = ("-USD", "-EUR", "-TRY", "-USDT")
A3_PENCE = {"GBp": ("GBP", Dc("0.01")), "GBX": ("GBP", Dc("0.01")), "ZAc": ("ZAR", Dc("0.01")), "ILA": ("ILS", Dc("0.01"))}
A3_BENCH = {"TRY": "XU100.IS", "USD": "^GSPC", "EUR": "^STOXX50E"}


# ---------------------- Küçük yardımcılar ----------------------
def a3_dec(x, varsayilan=None):
    """Sayı / metin -> Decimal. Virgüllü ondalığı da kabul eder. Geçersiz, NaN, sonsuz -> varsayilan."""
    if x is None:
        return varsayilan
    if isinstance(x, Dc):
        return x if x.is_finite() else varsayilan
    try:
        if isinstance(x, (float, np.floating)):
            return varsayilan if not np.isfinite(x) else Dc(str(float(x)))
        s = str(x).strip().replace(" ", "")
        if not s or s.lower() in ("nan", "none", "nat"):
            return varsayilan
        if "," in s and "." in s:
            s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
        else:
            s = s.replace(",", ".")
        r = Dc(s)
        return r if r.is_finite() else varsayilan
    except Exception:
        return varsayilan


def a3_str(x):
    """Decimal -> kısa düz metin (üstel gösterim yok)."""
    return format(x.normalize(), "f") if x is not None else ""


def a3_f(x, nd=2):
    if x is None:
        return "—"
    try:
        return f"{x:,.{nd}f}"
    except Exception:
        return str(x)


def a3_y(x, nd=1, isaret=False):
    """Yüzde sayısını (ör. 12.5) '%12.5' olarak yazar."""
    if x is None:
        return "—"
    try:
        return (f"{'+' if x >= 0 else '-'}%{abs(x):,.{nd}f}") if isaret else f"%{x:,.{nd}f}"
    except Exception:
        return str(x)


def a3_kripto_mu(sembol):
    return sembol.upper().endswith(A3_KRIPTO_EK)


# ---------------------- Portföy: dosya ----------------------
def a3_portfoy_oku():
    """portfoy.csv -> DataFrame (sayısal sütunlar float). Dosya yoksa boş tablo; okunamazsa None (üzerine yazılmasın diye)."""
    try:
        if not PORTFOY.exists():
            return pd.DataFrame({k: pd.Series(dtype="object" if k in ("sembol", "para", "not") else "float64") for k in A3_KOLON})
        df = pd.read_csv(PORTFOY, dtype=str, encoding="utf-8-sig").fillna("")
        for k in A3_KOLON:
            if k not in df.columns:
                df[k] = ""
        df = df[A3_KOLON].copy()
        for k in ("adet", "maliyet", "hedef_pay"):
            df[k] = [float(a3_dec(x)) if a3_dec(x) is not None else np.nan for x in df[k]]
        return df
    except Exception:
        return None


def a3_portfoy_yaz(df):
    """Tabloyu kaydeder. Önce eski dosyayı portfoy_yedek.csv olarak saklar, sonra geçici dosyayla güvenli değiştirir."""
    try:
        satir = []
        for _, r in df.iterrows():
            s = str(r.get("sembol") or "").strip().upper()
            if not s or s == "NAN":
                continue
            satir.append({"sembol": s,
                          "adet": a3_str(a3_dec(r.get("adet"))) if a3_dec(r.get("adet")) is not None else "",
                          "maliyet": a3_str(a3_dec(r.get("maliyet"))) if a3_dec(r.get("maliyet")) is not None else "",
                          "hedef_pay": a3_str(a3_dec(r.get("hedef_pay"))) if a3_dec(r.get("hedef_pay")) is not None else "",
                          "para": str(r.get("para") or "").strip() if str(r.get("para")) != "nan" else "",
                          "not": str(r.get("not") or "").strip() if str(r.get("not")) != "nan" else ""})
        cikti = pd.DataFrame(satir, columns=A3_KOLON)
        if PORTFOY.exists():
            shutil.copy2(PORTFOY, PORTFOY_YEDEK)
        gecici = PORTFOY.with_suffix(".tmp")
        cikti.to_csv(gecici, index=False, encoding="utf-8-sig")
        os.replace(gecici, PORTFOY)
        return True
    except Exception:
        return False


def a3_pozisyonlar(df):
    """Tablodan geçerli pozisyonları (Decimal) çıkarır. Aynı sembol birden çok satırdaysa ağırlıklı ortalama maliyetle birleştirir.
    Dönüş: ([{sembol, adet, maliyet(None olabilir), hedef(None olabilir), para, not}], uyarılar)"""
    uyar, sirali, grup = [], [], {}
    if df is None:
        return [], uyar
    for _, r in df.iterrows():
        s = str(r.get("sembol") or "").strip().upper()
        if not s or s == "NAN":
            continue
        adet = a3_dec(r.get("adet"))
        if adet is None or adet <= 0:
            uyar.append(f"{s}: adet boş ya da sıfır, satır atlandı.")
            continue
        mal = a3_dec(r.get("maliyet"))
        if mal is not None and mal < 0:
            mal = None
        para = str(r.get("para") or "").strip()
        para = "" if para.lower() == "nan" else para
        g = grup.get(s)
        if g is None:
            grup[s] = {"sembol": s, "adet": adet, "tutar": (adet * mal) if mal is not None else None, "hedef": a3_dec(r.get("hedef_pay")),
                       "para": para, "not": str(r.get("not") or "")}
            sirali.append(s)
        else:
            g["tutar"] = (g["tutar"] + adet * mal) if (g["tutar"] is not None and mal is not None) else None
            g["adet"] += adet
            g["hedef"] = a3_dec(r.get("hedef_pay"), g["hedef"])
            g["para"] = g["para"] or para
            uyar.append(f"{s}: birden çok satır vardı, ağırlıklı ortalama maliyetle birleştirildi.")
    out = []
    for s in sirali:
        g = grup[s]
        mal = (g["tutar"] / g["adet"]) if g["tutar"] is not None else None
        if mal is None:
            uyar.append(f"{s}: maliyet bilinmiyor, kâr/zarar hesaplanamaz (değer ve ağırlık yine hesaplanır).")
        out.append({"sembol": s, "adet": g["adet"], "maliyet": mal, "hedef": g["hedef"], "para": g["para"], "not": g["not"]})
    return out, sorted(set(uyar), key=uyar.index)


# ---------------------- Portföy: veri ----------------------
@st.cache_data(ttl=900, show_spinner="Portföy fiyatları çekiliyor...")
def a3_fiyat_gecmisi(semboller, periyot="2y"):
    """Toplu indirme (yf.download). Dönüş: kapanış DataFrame'i (kolon = sembol), tarih tz'siz ve gün başına normalize."""
    try:
        ham = yf.download(list(semboller), period=periyot, auto_adjust=True, progress=False, group_by="column", threads=True)
    except Exception:
        return pd.DataFrame()
    if ham is None or ham.empty:
        return pd.DataFrame()
    if isinstance(ham.columns, pd.MultiIndex):
        if "Close" not in ham.columns.get_level_values(0):
            return pd.DataFrame()
        kap = ham["Close"]
    elif "Close" in ham.columns:
        kap = ham[["Close"]].rename(columns={"Close": semboller[0]})
    else:
        return pd.DataFrame()
    if isinstance(kap, pd.Series):
        kap = kap.to_frame(semboller[0])
    kap = kap.copy()
    idx = pd.to_datetime(kap.index)
    if getattr(idx, "tz", None) is not None:
        idx = idx.tz_localize(None)
    kap.index = idx.normalize()
    kap = kap[~kap.index.duplicated(keep="last")]
    return kap.dropna(how="all")


@st.cache_data(ttl=86400, show_spinner=False)
def a3_para_birimi(sembol):
    """Sembolün kote olduğu para birimi (yfinance). Bulunamazsa None."""
    s = sembol.upper()
    if s.endswith(".IS"):
        return "TRY"
    for ek in A3_KRIPTO_EK:
        if s.endswith(ek):
            return "USD" if ek == "-USDT" else ek[1:]
    try:
        c = yf.Ticker(s).fast_info["currency"]
        if c:
            return str(c)
    except Exception:
        pass
    try:
        c = (yf.Ticker(s).info or {}).get("currency")
        if c:
            return str(c)
    except Exception:
        pass
    return None


def a3_para_norm(cur):
    """'GBp' gibi kuruş cinsinden kotasyonu ana para birimine çevirir. Dönüş: (kod, çarpan Decimal)."""
    if cur in A3_PENCE:
        return A3_PENCE[cur]
    return cur, Dc(1)


@st.cache_data(ttl=900, show_spinner=False)
def a3_kur_gecmisi(kaynak, hedef):
    """1 birim 'kaynak' parasının 'hedef' para cinsinden değeri (günlük seri). Doğrudan çift, ters çift ya da USD üzerinden çapraz.
    Bulunamazsa None."""
    if kaynak == hedef:
        return None
    for cift, ters in ((f"{kaynak}{hedef}=X", False), (f"{hedef}{kaynak}=X", True)):
        df = a3_fiyat_gecmisi((cift,), "2y")
        if df is not None and cift in df.columns:
            s = df[cift].dropna()
            s = s[s > 0]
            if len(s) > 20:
                return (1 / s) if ters else s
    if "USD" not in (kaynak, hedef):
        a, b = a3_kur_gecmisi(kaynak, "USD"), a3_kur_gecmisi("USD", hedef)
        if a is not None and b is not None:
            idx = a.index.union(b.index)
            return (a.reindex(idx).ffill() * b.reindex(idx).ffill()).dropna()
    return None


def a3_son_kur(cur, baz):
    """Son kur (Decimal). Aynı para birimiyse 1. Bulunamazsa None."""
    if cur == baz:
        return Dc(1)
    s = a3_kur_gecmisi(cur, baz)
    if s is None or s.dropna().empty:
        return None
    return dc(s.dropna().iloc[-1])


def a3_degerle(pozlar, fiyat_df, baz, para_map):
    """Pozisyonları güncel fiyatla değerler (Decimal). Dönüş: (satırlar, toplamlar, eksik sembol/neden listesi)."""
    satir, eksik = [], []
    for p in pozlar:
        s = p["sembol"]
        if s not in fiyat_df.columns or fiyat_df[s].dropna().empty:
            eksik.append((s, "fiyat verisi gelmedi"))
            continue
        cur_ham = p["para"] or para_map.get(s)
        if not cur_ham:
            eksik.append((s, "para birimi belirlenemedi ('para' sütununa yaz)"))
            continue
        cur, carpan = a3_para_norm(cur_ham)
        kur = a3_son_kur(cur, baz)
        if kur is None:
            eksik.append((s, f"{cur}/{baz} kuru bulunamadı"))
            continue
        ser = fiyat_df[s].dropna()
        fiyat = dc(ser.iloc[-1]) * carpan
        onceki = dc(ser.iloc[-2]) * carpan if len(ser) > 1 else None
        mal = p["maliyet"] * carpan if p["maliyet"] is not None else None
        deger_y = p["adet"] * fiyat
        mal_y = p["adet"] * mal if mal is not None else None
        kz_y = (deger_y - mal_y) if mal_y is not None else None
        satir.append({
            "sembol": s, "para": cur, "adet": p["adet"], "maliyet": mal, "fiyat": fiyat, "tarih": ser.index[-1],
            "deger_y": deger_y, "kz_y": kz_y,
            "kz_yuzde": (kz_y / mal_y * 100) if (kz_y is not None and mal_y and mal_y > 0) else None,
            "kur": kur, "deger": deger_y * kur, "maliyet_toplam": (mal_y * kur) if mal_y is not None else None,
            "gun_yuzde": ((fiyat / onceki - 1) * 100) if onceki and onceki > 0 else None,
            "gun_kz": (p["adet"] * (fiyat - onceki) * kur) if onceki else None,
            "hedef": p["hedef"], "kripto": a3_kripto_mu(s)})
    toplam = sum((x["deger"] for x in satir), Dc(0))
    for x in satir:
        x["agirlik"] = (x["deger"] / toplam * 100) if toplam > 0 else Dc(0)
        x["kz"] = (x["deger"] - x["maliyet_toplam"]) if x["maliyet_toplam"] is not None else None
    tam = [x for x in satir if x["maliyet_toplam"] is not None]
    mal_t = sum((x["maliyet_toplam"] for x in tam), Dc(0))
    deger_tam = sum((x["deger"] for x in tam), Dc(0))
    kz_t = deger_tam - mal_t
    gun_t = sum((x["gun_kz"] for x in satir if x["gun_kz"] is not None), Dc(0))
    t = {"deger": toplam, "maliyet": mal_t, "kz": kz_t, "kz_yuzde": (kz_t / mal_t * 100) if mal_t > 0 else None,
         "kz_kapsam": len(tam), "n": len(satir), "gun_kz": gun_t,
         "gun_yuzde": (gun_t / (toplam - gun_t) * 100) if toplam - gun_t > 0 else None}
    return satir, t, eksik


# ---------------------- Portföy: risk ----------------------
def a3_seri_hazirla(seri):
    s = seri.copy()
    s = s[s.index.dayofweek < 5].ffill(limit=5)
    return s


def a3_risk(satirlar, fiyat_df, baz, bench=None, min_gun=120):
    """Baz para cinsinden, güncel ağırlıklarla sabit portföyün risk özeti. Veri yetersizse None."""
    seriler, atlanan = {}, []
    for x in satirlar:
        s = x["sembol"]
        ser = fiyat_df[s].dropna().astype(float)
        carpan = 1.0                                   # pence kotasyonu (GBp gibi): seri ana para birimine çevrilir
        if x.get("para_ham") in A3_PENCE:
            carpan = float(A3_PENCE[x["para_ham"]][1])
        ser = ser * carpan
        if x["para"] != baz:
            fx = a3_kur_gecmisi(x["para"], baz)
            if fx is None:
                atlanan.append(s)
                continue
            fx = fx[~fx.index.duplicated()]
            ser = ser * fx.reindex(ser.index.union(fx.index)).ffill().reindex(ser.index)
        ser = ser.dropna()
        if len(ser) < min_gun:
            atlanan.append(s)
            continue
        seriler[s] = ser
    if not seriler:
        return None
    P = pd.DataFrame(seriler)
    P = a3_seri_hazirla(P)
    X = P.dropna()
    if len(X) < min_gun:
        return None
    kol = list(X.columns)
    R = X.pct_change().dropna()
    deger = {x["sembol"]: x["deger"] for x in satirlar}
    top = sum((deger[c] for c in kol), Dc(0))
    if top <= 0:
        return None
    w = np.array([float(deger[c] / top) for c in kol])
    rp = R.values @ w
    q = np.quantile(rp, 0.05)
    cov = R.cov().values * 252
    sp = float(np.sqrt(w @ cov @ w))
    sig = np.sqrt(np.diag(cov))
    rc = (w * (cov @ w) / (sp ** 2)) if sp > 0 else np.zeros_like(w)
    eq = np.cumprod(1 + rp)
    mdd = float((eq / np.maximum.accumulate(eq) - 1).min())
    corr = R.corr()
    yuksek = [(kol[i], kol[j], float(corr.iloc[i, j])) for i in range(len(kol)) for j in range(i + 1, len(kol)) if corr.iloc[i, j] >= 0.8]
    yuksek.sort(key=lambda t: -t[2])
    beta, beta_p, bench_kapsam = {}, None, None
    if bench is not None:
        b = a3_seri_hazirla(bench.dropna().astype(float))
        rb = b.pct_change().reindex(R.index)
        ort = pd.concat([R, rb.rename("__b")], axis=1).dropna()
        if len(ort) >= 60 and ort["__b"].var() > 0:
            bench_kapsam = len(ort)
            for c in kol:
                beta[c] = float(ort[c].cov(ort["__b"]) / ort["__b"].var())
            beta_p = float(sum(w[i] * beta[c] for i, c in enumerate(kol)))
    eq_p = pd.Series((1 + rp).cumprod(), index=R.index)
    endeks = eq_p / float(eq_p.iloc[-1]) * float(top)          # son değer = güncel portföy değeri
    return {"kol": kol, "w": dict(zip(kol, w)), "atlanan": atlanan, "kapsam": float(top / sum((x["deger"] for x in satirlar), Dc(0))),
            "vol": float(rp.std() * np.sqrt(252)), "var95": float(-q), "cvar95": float(-rp[rp <= q].mean()), "mdd": mdd, "sp": sp,
            "sig": dict(zip(kol, sig)), "rc": dict(zip(kol, rc)), "cesit": float((w * sig).sum() / sp) if sp > 0 else None,
            "corr": corr, "yuksek": yuksek, "beta": beta, "beta_p": beta_p, "bench_gun": bench_kapsam,
            "gun": len(R), "bas": R.index[0], "bit": R.index[-1], "endeks": endeks}


def a3_stres(satirlar, risk):
    """Basit stres senaryoları (Decimal). Hepsi doğrusal tahmindir; gerçek kayıp farklı olabilir."""
    toplam = sum((x["deger"] for x in satirlar), Dc(0))
    out = []
    if toplam <= 0:
        return out
    if risk and risk.get("beta"):
        for soc in (Dc("-0.10"), Dc("-0.20")):
            kayip, n = Dc(0), 0
            for x in satirlar:
                b = risk["beta"].get(x["sembol"])
                if b is None:
                    continue
                kayip += x["deger"] * dc(max(-0.5, min(3.0, b))) * soc
                n += 1
            out.append((f"Endeks %{abs(soc) * 100:.0f} düşerse (beta ile tahmin, {n}/{len(satirlar)} pozisyon)", kayip, kayip / toplam * 100))
    en = max(satirlar, key=lambda x: x["deger"])
    k = en["deger"] * Dc("-0.30")
    out.append((f"En büyük pozisyon ({en['sembol']}) tek başına %30 düşerse", k, k / toplam * 100))
    return out


def a3_kur_stresi(satirlar, baz):
    toplam = sum((x["deger"] for x in satirlar), Dc(0))
    yab = sum((x["deger"] for x in satirlar if x["para"] != baz), Dc(0))
    if toplam <= 0 or yab <= 0:
        return None
    k = -yab * Dc("0.10")
    return (f"{baz} diğer paralara karşı %10 değerlenirse (yabancı para varlıkların payı %{yab / toplam * 100:.0f})", k, k / toplam * 100)


def a3_rebalance(satirlar):
    """Hedef payı girilen pozisyonlar için gereken alım/satım (Decimal). Toplam değer sabit kabul edilir; komisyon ve vergi dahil değildir."""
    toplam = sum((x["deger"] for x in satirlar), Dc(0))
    out = []
    if toplam <= 0:
        return out, None
    hedefli = [x for x in satirlar if x["hedef"] is not None]
    if not hedefli:
        return out, None
    for x in hedefli:
        hedef_deger = toplam * x["hedef"] / 100
        fark = hedef_deger - x["deger"]
        birim = x["fiyat"] * x["kur"]
        adet = (fark / birim) if birim > 0 else Dc(0)
        adet = adet.quantize(Dc("0.000001")) if x["kripto"] else adet.quantize(Dc(1), rounding=_A3_ROUND_DOWN)
        sapma = x["agirlik"] - x["hedef"]
        eylem = "—" if abs(sapma) < 1 else ("AL" if fark > 0 else "SAT")
        out.append({"sembol": x["sembol"], "guncel": x["agirlik"], "hedef": x["hedef"], "fark_deger": fark, "adet": adet, "eylem": eylem})
    return out, sum((x["hedef"] for x in hedefli), Dc(0))


# ---------------------- Portföy: ekran ----------------------
def a3_portfoy_goster():
    """'Portföy' sekmesi. Hesaplanan özeti PDF raporu için st.session_state['a3_pf_sonuc'] içine koyar."""
    st.session_state.pop("a3_pf_sonuc", None)
    st.markdown(f"Pozisyonlarını aşağıdaki tabloya gir; **`{PORTFOY.name}`** dosyasına kaydedilir. Kaydederken önceki sürüm "
                f"`{PORTFOY_YEDEK.name}` olarak saklanır. Maliyet, o sembolün kote olduğu para cinsinden **birim fiyat** olmalı.")
    st.caption(f"Dosya konumu: {PORTFOY}")
    if "a3_pf_taban" not in st.session_state:
        d0 = a3_portfoy_oku()
        st.session_state["a3_pf_taban"] = d0
        st.session_state["a3_pf_okuma_hata"] = d0 is None
        if d0 is None:
            st.session_state["a3_pf_taban"] = pd.DataFrame({k: pd.Series(dtype="object" if k in ("sembol", "para", "not") else "float64") for k in A3_KOLON})
    if st.session_state.get("a3_pf_okuma_hata"):
        st.error("portfoy.csv okunamadı. Dosya bozuk ya da başka bir programda açık olabilir; kontrol edene kadar kaydetme kapalı.")

    c1, c2 = st.columns(2)
    baz = c1.selectbox("Baz para birimi (toplamlar bu cinsten gösterilir)", ["TRY", "USD", "EUR"], key="a3_baz")
    bench_s = c2.text_input("Beta için karşılaştırma endeksi", A3_BENCH[baz], key=f"a3_bench_{baz}").strip().upper()

    ed = st.data_editor(
        st.session_state["a3_pf_taban"], num_rows="dynamic", use_container_width=True, key="a3_editor",
        column_config={
            "sembol": st.column_config.TextColumn("Sembol", help="AAPL, THYAO.IS, BTC-USD ..."),
            "adet": st.column_config.NumberColumn("Adet", min_value=0.0, format="%.8g"),
            "maliyet": st.column_config.NumberColumn("Ortalama maliyet (birim, sembolün parasıyla)", min_value=0.0, format="%.8g"),
            "hedef_pay": st.column_config.NumberColumn("Hedef pay % (isteğe bağlı)", min_value=0.0, max_value=100.0, format="%.4g"),
            "para": st.column_config.TextColumn("Para (boş = otomatik)", help="Otomatik bulunamazsa USD, TRY, EUR gibi yaz."),
            "not": st.column_config.TextColumn("Not")})
    k1, k2 = st.columns([1, 3])
    if k1.button("Kaydet", disabled=bool(st.session_state.get("a3_pf_okuma_hata"))):
        if a3_portfoy_yaz(ed):
            yeni_df = a3_portfoy_oku()
            st.session_state["a3_pf_taban"] = yeni_df if yeni_df is not None else ed
            k2.success("Kaydedildi (önceki sürüm yedeklendi).")
        else:
            k2.error("Kaydedilemedi: dosya başka bir programda açık ya da klasör yazmaya kapalı olabilir.")

    pozlar, uyar = a3_pozisyonlar(ed)
    for u in uyar:
        st.warning(u)
    if not pozlar:
        st.info("Henüz geçerli pozisyon yok. Tabloya sembol ve adet gir (maliyet kâr/zarar için gerekir).")
        return

    semboller = tuple(p["sembol"] for p in pozlar)
    fiyat_df = a3_fiyat_gecmisi(semboller, "2y")
    if fiyat_df is None or fiyat_df.empty:
        st.error("Fiyat verisi alınamadı. İnternet bağlantısını ve sembolleri kontrol et (BIST için .IS).")
        return
    para_map = {s: a3_para_birimi(s) for s in semboller}
    satirlar, tp, eksik = a3_degerle(pozlar, fiyat_df, baz, para_map)
    for s, neden in eksik:
        st.warning(f"{s}: hesaba katılmadı ({neden}).")
    if not satirlar:
        return

    # pence kotasyonu bilgisi risk hesabı için satıra eklenir
    for x in satirlar:
        p = next(q for q in pozlar if q["sembol"] == x["sembol"])
        x["para_ham"] = p["para"] or para_map.get(x["sembol"])

    st.subheader(f"Özet ({baz})")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Toplam değer", f"{a3_f(tp['deger'])} {baz}")
    m2.metric("Toplam maliyet", f"{a3_f(tp['maliyet'])} {baz}" if tp["kz_kapsam"] else "—",
              f"{tp['kz_kapsam']}/{tp['n']} pozisyonun maliyeti var" if tp["kz_kapsam"] != tp["n"] else None, delta_color="off")
    m3.metric("Kâr / zarar", f"{a3_f(tp['kz'])} {baz}" if tp["kz_kapsam"] else "—", a3_y(tp["kz_yuzde"], 1, True) if tp["kz_yuzde"] is not None else None)
    m4.metric("Son günlük değişim", f"{a3_f(tp['gun_kz'])} {baz}", a3_y(tp["gun_yuzde"], 2, True) if tp["gun_yuzde"] is not None else None)
    st.caption("Kâr/zarar: toplam değer ile maliyetin bugünkü kurla çevrilmiş hali karşılaştırılır; alış tarihindeki kur bilinmediği için kur etkisi "
               "ayrıştırılmaz. Pozisyon bazında kâr/zarar sütunu yerel para cinsindendir ve kurdan etkilenmez. Günlük değişimde kur hareketi hariçtir.")

    tablo = pd.DataFrame([{
        "Sembol": x["sembol"], "Para": x["para"], "Adet": a3_str(x["adet"]), "Maliyet": a3_f(x["maliyet"], 4) if x["maliyet"] is not None else "—",
        "Fiyat": a3_f(x["fiyat"], 4), "Fiyat tarihi": f"{x['tarih']:%d.%m.%Y}", f"Değer ({baz})": a3_f(x["deger"]),
        "Ağırlık": a3_y(float(x["agirlik"]), 1), "K/Z (yerel)": a3_f(x["kz_y"]) if x["kz_y"] is not None else "—",
        "K/Z %": a3_y(float(x["kz_yuzde"]), 1, True) if x["kz_yuzde"] is not None else "—",
        "Gün %": a3_y(float(x["gun_yuzde"]), 2, True) if x["gun_yuzde"] is not None else "—"} for x in sorted(satirlar, key=lambda z: -z["deger"])])
    st.dataframe(tablo, hide_index=True, use_container_width=True)
    gec = [x["sembol"] for x in satirlar if (pd.Timestamp.now().normalize() - x["tarih"]).days > 5]
    if gec:
        st.info("Son fiyatı 5 günden eski olanlar: " + ", ".join(gec) + " (işlem durmuş, tatil ya da veri gecikmesi olabilir).")

    # ---- Konsantrasyon ----
    st.subheader("Yoğunlaşma ve para birimi")
    w = sorted((float(x["agirlik"]) / 100 for x in satirlar), reverse=True)
    hhi = sum(a * a for a in w)
    c1, c2, c3 = st.columns(3)
    c1.metric("En büyük pozisyon", a3_y(w[0] * 100, 1))
    c2.metric("İlk 3 pozisyon", a3_y(sum(w[:3]) * 100, 1))
    c3.metric("Etkin pozisyon sayısı", f"{1 / hhi:.1f}", f"{len(w)} pozisyonun", delta_color="off")
    uyarilar = []
    for x in satirlar:
        if x["agirlik"] > 25:
            uyarilar.append(f"{x['sembol']} portföyün %{x['agirlik']:.0f}'ini oluşturuyor: tek varlıkta yoğunlaşma yüksek.")
    kur_pay = {}
    for x in satirlar:
        kur_pay[x["para"]] = kur_pay.get(x["para"], Dc(0)) + x["agirlik"]
    st.write("Para birimi dağılımı (varlığın kote olduğu para): " + ", ".join(f"{k} %{v:.0f}" for k, v in sorted(kur_pay.items(), key=lambda t: -t[1])))
    kripto_pay = sum((x["agirlik"] for x in satirlar if x["kripto"]), Dc(0))
    if kripto_pay > 20:
        uyarilar.append(f"Kriptonun payı %{kripto_pay:.0f}: oynaklık ve düşüş riski hisselerden çok yüksektir.")
    for u in uyarilar:
        st.warning(u)

    # ---- Risk ----
    st.subheader("Portföy riski (güncel ağırlıklar sabit kabul edilir)")
    bench = None
    if bench_s:
        bdf = a3_fiyat_gecmisi((bench_s,), "2y")
        if bdf is not None and bench_s in bdf.columns:
            bench = bdf[bench_s]
    risk = None
    try:
        risk = a3_risk(satirlar, fiyat_df, baz, bench)
    except Exception as e:
        st.error(f"Risk hesabı üretilemedi: {e}")
    stres, mc, rb, rb_toplam = [], None, [], None
    if risk is None:
        st.info("Risk hesabı için ortak tarihte en az ~120 işlem günü veri gerekir (ya da kur verisi bulunamadı).")
    else:
        if risk["atlanan"]:
            st.warning("Risk hesabına girmeyenler (veri kısa ya da kur yok): " + ", ".join(risk["atlanan"]))
        if risk["kapsam"] < 0.95:
            st.warning(f"Risk hesabı portföy değerinin %{risk['kapsam'] * 100:.0f}'ini kapsıyor; ağırlıklar bu kısma göre yeniden ölçeklendi.")
        r1, r2, r3, r4 = st.columns(4)
        r1.metric("Yıllık oynaklık", a3_y(risk["vol"] * 100, 1))
        r2.metric("Günlük VaR %95", a3_y(risk["var95"] * 100, 2), f"≈ {a3_f(dc(risk['var95']) * tp['deger'])} {baz}", delta_color="off")
        r3.metric("Kötü günlerin ort. kaybı (CVaR)", a3_y(risk["cvar95"] * 100, 2))
        r4.metric("En büyük düşüş (dönem içi)", a3_y(risk["mdd"] * 100, 1))
        st.caption(f"Pencere: {risk['bas']:%d.%m.%Y} – {risk['bit']:%d.%m.%Y} ({risk['gun']} işlem günü). Hafta içi günler alınır; kripto hafta sonları "
                   "dahil değildir. Kur hareketi risk hesabına dahildir. VaR: günlerin %95'inde kayıp bu oranı aşmadı, kalan %5'te aşabilir.")
        if risk["cesit"] is not None:
            st.write(f"Çeşitlendirme oranı: **{risk['cesit']:.2f}** (1'e yakınsa pozisyonlar aynı yönde hareket ediyor, yükseldikçe çeşitlenme artıyor).")
        if risk["beta_p"] is not None:
            st.write(f"Portföy betası ({bench_s} karşısında): **{risk['beta_p']:.2f}** — endeks %10 düşerse yaklaşık %{abs(risk['beta_p']) * 10:.1f} "
                     f"{'değer kaybı' if risk['beta_p'] > 0 else 'değer artışı'} beklenir (doğrusal tahmin).")
            if bench_s.endswith(".IS") and baz != "TRY":
                st.caption("Uyarı: endeks TL cinsinden, portföy başka paradan; beta kur farkıyla bozulabilir.")
        elif bench_s:
            st.caption(f"{bench_s} verisi alınamadı ya da yetersiz: beta hesaplanmadı.")
        rt = pd.DataFrame([{"Sembol": c, "Ağırlık": a3_y(risk["w"][c] * 100, 1), "Risk katkısı": a3_y(risk["rc"][c] * 100, 1),
                            "Yıllık oynaklık": a3_y(risk["sig"][c] * 100, 1),
                            "Beta": f"{risk['beta'][c]:.2f}" if c in risk["beta"] else "—"} for c in sorted(risk["kol"], key=lambda z: -risk["rc"][z])])
        st.dataframe(rt, hide_index=True, use_container_width=True)
        st.caption("Risk katkısı, her pozisyonun portföy oynaklığına yaptığı pay (toplam %100). Ağırlığından çok yüksekse o pozisyon portföyü olduğundan fazla sallıyor demektir.")
        for c in risk["kol"]:
            if risk["rc"][c] > 0.40 and len(risk["kol"]) > 1:
                st.warning(f"{c} portföy riskinin %{risk['rc'][c] * 100:.0f}'ini taşıyor (ağırlığı %{risk['w'][c] * 100:.0f}).")

        if len(risk["kol"]) > 1:
            cr = risk["corr"]
            fig = go.Figure(go.Heatmap(z=cr.values, x=list(cr.columns), y=list(cr.index), zmin=-1, zmax=1, colorscale="RdBu", reversescale=True,
                                       text=np.round(cr.values, 2), texttemplate="%{text}", hoverinfo="skip", showscale=False))
            fig.update_layout(height=max(280, 60 * len(cr)), margin=dict(l=10, r=10, t=30, b=10), title="Günlük getiri korelasyonu")
            st.plotly_chart(fig, use_container_width=True, key="a3_korelasyon")
            for a_, b_, c_ in risk["yuksek"][:5]:
                st.warning(f"{a_} ↔ {b_} korelasyonu {c_:.2f}: bu ikisi çoğu zaman birlikte hareket ediyor, çeşitlenme sağlamıyor.")
            st.caption("Korelasyon geçmiş verinin özetidir; kriz günlerinde korelasyonlar çoğu zaman yükselir.")

        st.subheader("Stres senaryoları (tahmini)")
        stres = a3_stres(satirlar, risk)
        ks = a3_kur_stresi(satirlar, baz)
        if ks:
            stres.append(ks)
        if stres:
            st.dataframe(pd.DataFrame([(a, f"{a3_f(b)} {baz}", a3_y(float(c), 1, True)) for a, b, c in stres],
                                      columns=["Senaryo", "Tahmini değer değişimi", "Portföye etkisi"]), hide_index=True, use_container_width=True)
        st.caption("Doğrusal kaba tahmindir (beta tek başına sert düşüşlerde yetersiz kalır, korelasyonlar kriz anında değişir). Gerçek kayıp bundan farklı olabilir.")

        st.subheader("Olasılık bandı (30 gün)")
        try:
            mc = a1_monte_carlo(risk["endeks"], gun=30)
            b = mc["fiyat_bandi"]
            q1, q2, q3 = st.columns(3)
            q1.metric("Kötü senaryo (%10)", f"{a3_f(b[10], 0)} {baz}")
            q2.metric("Orta (%50)", f"{a3_f(b[50], 0)} {baz}")
            q3.metric("İyi senaryo (%90)", f"{a3_f(b[90], 0)} {baz}")
            st.caption("Portföyün geçmiş günlük getirilerinden (sabit ağırlık, sıfır sürüklenme) simüle edilir; tahmin değil, olasılıksal senaryodur.")
        except Exception as e:
            st.info(f"Olasılık bandı hesaplanamadı: {e}")

    # ---- Rebalance ----
    rb, rb_toplam = a3_rebalance(satirlar)
    if rb:
        st.subheader("Hedef paya dönüş (rebalance)")
        if rb_toplam is not None and rb_toplam != 100:
            st.info(f"Girilen hedef paylar toplamı %{rb_toplam:.0f}. " + (f"Kalan %{100 - rb_toplam:.0f} nakit/diğer kabul edilir." if rb_toplam < 100
                                                                      else "Toplam %100'ü aşıyor: hedefleri gözden geçir."))
        st.dataframe(pd.DataFrame([(r_["sembol"], a3_y(float(r_["guncel"]), 1), a3_y(float(r_["hedef"]), 1), r_["eylem"],
                                    f"{a3_f(r_['fark_deger'])} {baz}", a3_str(r_["adet"]) if r_["eylem"] != "—" else "—") for r_ in rb],
                                  columns=["Sembol", "Güncel pay", "Hedef pay", "Eylem", "Fark", "Yaklaşık adet"]), hide_index=True, use_container_width=True)
        st.caption("±1 puan içindeki sapmalar 'bant içi' sayılır. Komisyon, vergi, spread ve işlem adedi kısıtları dahil değildir; satış vergi doğurabilir.")

    st.warning("Portföy hesapları Yahoo Finance verisine dayanır (gecikmeli ya da eksik olabilir) ve geçmişe bakar. Kişisel durumuna, vergine ve hedeflerine "
               "bakmaz.")
    st.session_state["a3_pf_sonuc"] = {"baz": baz, "satirlar": satirlar, "toplam": tp, "risk": risk, "stres": stres, "mc": mc, "rebalance": rb,
                                       "rb_toplam": rb_toplam, "uyarilar": uyarilar, "kur_pay": kur_pay, "bench": bench_s, "eksik": eksik}


# ---------------------- PDF: altyapı ----------------------
_A3_FONT = {}
_A3_ESLEME = {"→": "->", "←": "<-", "≥": ">=", "≤": "<=", "–": "-", "—": "-", "‑": "-", "’": "'", "‘": "'", "“": '"', "”": '"', "…": "...",
              "•": "-", "·": "-", "◀": "<", "▶": ">", "🟢": "(+)", "🔴": "(-)", "⚪": "(=)", "🟡": "(~)", "⚠": "Uyarı:", "≈": "~",
              "×": "x", "−": "-", "↔": "<->", "✓": "+", "✗": "x"}
_A3_TR = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")


def a3_rl():
    """reportlab'i yükler (kurulu değilse ImportError)."""
    from reportlab.graphics.shapes import Drawing, Line, PolyLine, Rect, String
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    return _A3_NS(Drawing=Drawing, Line=Line, PolyLine=PolyLine, Rect=Rect, String=String, colors=colors, A4=A4, ParagraphStyle=ParagraphStyle,
                  mm=mm, pdfmetrics=pdfmetrics, TTFont=TTFont, KeepTogether=KeepTogether, PageBreak=PageBreak, Paragraph=Paragraph,
                  SimpleDocTemplate=SimpleDocTemplate, Spacer=Spacer, Table=Table, TableStyle=TableStyle)


def a3_font(rl):
    """Türkçe karakterleri destekleyen bir TTF bulur. Dönüş: (normal, kalın, desteklenen kod noktaları | None)."""
    if _A3_FONT:
        return _A3_FONT["f"]
    win = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    adaylar = [(win / "arial.ttf", win / "arialbd.ttf"), (win / "segoeui.ttf", win / "segoeuib.ttf"),
               (win / "calibri.ttf", win / "calibrib.ttf"), (win / "tahoma.ttf", win / "tahomabd.ttf"),
               (Path("/Library/Fonts/Arial.ttf"), Path("/Library/Fonts/Arial Bold.ttf")),
               (Path("/System/Library/Fonts/Supplemental/Arial.ttf"), Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf")),
               (Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"), Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")),
               (Path("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"), Path("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"))]
    try:
        import matplotlib
        mp = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
        adaylar.append((mp / "DejaVuSans.ttf", mp / "DejaVuSans-Bold.ttf"))
    except Exception:
        pass
    sonuc = ("Helvetica", "Helvetica-Bold", None)
    for r_, b_ in adaylar:
        try:
            if not r_.exists():
                continue
            reg = rl.TTFont("A3Reg", str(r_))
            destek = set(reg.face.charToGlyph.keys())
            if not all(ord(c) in destek for c in "ğüşöçıİĞÜŞÖÇ"):
                continue
            rl.pdfmetrics.registerFont(reg)
            rl.pdfmetrics.registerFont(rl.TTFont("A3Bold", str(b_ if b_.exists() else r_)))
            rl.pdfmetrics.registerFontFamily("A3Reg", normal="A3Reg", bold="A3Bold", italic="A3Reg", boldItalic="A3Bold")
            sonuc = ("A3Reg", "A3Bold", destek)
            break
        except Exception:
            continue
    _A3_FONT["f"] = sonuc
    return sonuc


def a3_t(x, destek):
    """Metni yazı tipinin gösterebildiği karakterlere indirger (emoji ve markdown işaretlerini temizler)."""
    s = "" if x is None else str(x)
    s = s.replace("**", "").replace("`", "")
    out = []
    for ch in s:
        if ch in "\ufe0f\u200d":
            continue
        if ch in "\n\t":
            out.append(ch)
            continue
        if destek is not None:
            if ord(ch) in destek:
                out.append(ch)
                continue
        else:
            c2 = ch.translate(_A3_TR)
            if ord(c2) < 256:
                out.append(c2)
                continue
        out.append(_A3_ESLEME.get(ch, ""))
    return "".join(out)


def a3_stiller(rl, f, fb):
    C, PS = rl.colors, rl.ParagraphStyle
    return {
        "baslik": PS("a3b", fontName=fb, fontSize=18, leading=22, textColor=C.HexColor("#12304f"), spaceAfter=2),
        "alt": PS("a3a", fontName=f, fontSize=9, leading=12, textColor=C.HexColor("#555555"), spaceAfter=6),
        "h1": PS("a3h1", fontName=fb, fontSize=12.5, leading=15, textColor=C.HexColor("#12304f"), spaceBefore=10, spaceAfter=4),
        "h2": PS("a3h2", fontName=fb, fontSize=10, leading=13, textColor=C.HexColor("#234a73"), spaceBefore=6, spaceAfter=2),
        "g": PS("a3g", fontName=f, fontSize=9, leading=12.2, spaceAfter=3),
        "k": PS("a3k", fontName=f, fontSize=7.4, leading=9.6, textColor=C.HexColor("#666666"), spaceAfter=3),
        "h": PS("a3h", fontName=f, fontSize=7.6, leading=9.6),
        "hb": PS("a3hb", fontName=fb, fontSize=7.6, leading=9.6, textColor=C.white),
        "hs": PS("a3hs", fontName=f, fontSize=7.6, leading=9.6, alignment=2),
        "hbs": PS("a3hbs", fontName=fb, fontSize=7.6, leading=9.6, textColor=C.white, alignment=2),
        "uyari": PS("a3u", fontName=f, fontSize=8.2, leading=11, textColor=C.HexColor("#7a3b00"), backColor=C.HexColor("#fff4e0"),
                    borderPadding=4, spaceBefore=4, spaceAfter=6),
        "kutu": PS("a3kt", fontName=fb, fontSize=10, leading=13.5, textColor=C.HexColor("#12304f"), backColor=C.HexColor("#e8f0f8"),
                   borderPadding=6, spaceBefore=4, spaceAfter=8)}


def a3_fiyat_cizim(rl, d, gun, destek, direnc, f, fb, T, genislik):
    """Fiyat + SMA50 + SMA200 + destek/direnç çizgileri (reportlab çizimi)."""
    x = d.tail(gun)
    if len(x) < 20:
        return None
    C = rl.colors
    W, H = genislik, 200
    sol, sag, ust, alt = 46, 62, 22, 20
    pw, ph = W - sol - sag, H - ust - alt
    c = x["Close"].astype(float).values
    n = len(c)
    seviyeler = [(float(k[0]), "D", C.HexColor("#1b8a3a")) for k in destek[:3]] + [(float(k[0]), "R", C.HexColor("#c0392b")) for k in direnc[:3]]
    lo, hi = float(np.nanmin(c)), float(np.nanmax(c))
    lo0, hi0 = lo, hi
    for p_, _, _ in seviyeler:
        if lo0 * 0.9 <= p_ <= hi0 * 1.1:
            lo, hi = min(lo, p_), max(hi, p_)
    if hi <= lo:
        return None
    pad = (hi - lo) * 0.04
    lo, hi = lo - pad, hi + pad
    X = lambda i: sol + i / max(n - 1, 1) * pw
    Y = lambda v: alt + (v - lo) / (hi - lo) * ph
    dr = rl.Drawing(W, H)
    dr.add(rl.Rect(sol, alt, pw, ph, strokeColor=C.HexColor("#bbbbbb"), fillColor=None, strokeWidth=0.5))
    for k in range(5):
        v = lo + (hi - lo) * k / 4
        dr.add(rl.Line(sol, Y(v), sol + pw, Y(v), strokeColor=C.HexColor("#e5e5e5"), strokeWidth=0.4))
        dr.add(rl.String(sol - 3, Y(v) - 2.5, f"{v:,.2f}", fontName=f, fontSize=6.5, textAnchor="end", fillColor=C.HexColor("#444444")))
    idx = x.index
    for k in range(5):
        i = int(round(k * (n - 1) / 4))
        dr.add(rl.String(X(i), alt - 11, f"{idx[i]:%m.%Y}", fontName=f, fontSize=6.5, textAnchor="middle", fillColor=C.HexColor("#444444")))

    def cizgi(degerler, renk, kalin):
        seg = []
        for i, v in enumerate(degerler):
            if np.isfinite(v) and lo <= v <= hi:
                seg.append((X(i), Y(v)))
            else:
                if len(seg) > 1:
                    dr.add(rl.PolyLine([q for pt in seg for q in pt], strokeColor=renk, strokeWidth=kalin, fillColor=None))
                seg = []
        if len(seg) > 1:
            dr.add(rl.PolyLine([q for pt in seg for q in pt], strokeColor=renk, strokeWidth=kalin, fillColor=None))

    cizgi(x["SMA200"].astype(float).values, C.HexColor("#c0392b"), 0.9)
    cizgi(x["SMA50"].astype(float).values, C.HexColor("#e08a00"), 0.9)
    cizgi(c, C.HexColor("#12304f"), 1.1)
    for p_, et, renk in seviyeler:
        if lo <= p_ <= hi:
            dr.add(rl.Line(sol, Y(p_), sol + pw, Y(p_), strokeColor=renk, strokeWidth=0.7, strokeDashArray=[3, 2]))
            dr.add(rl.String(sol + pw + 3, Y(p_) - 2.5, f"{et} {p_:,.2f}", fontName=f, fontSize=6.5, fillColor=renk))
    lx = sol
    for ad, renk in (("Kapanış", "#12304f"), ("SMA50", "#e08a00"), ("SMA200", "#c0392b"), ("D: destek", "#1b8a3a"), ("R: direnç", "#c0392b")):
        dr.add(rl.Line(lx, H - 9, lx + 12, H - 9, strokeColor=C.HexColor(renk), strokeWidth=1.4))
        dr.add(rl.String(lx + 15, H - 12, T(ad), fontName=f, fontSize=6.8, fillColor=C.HexColor("#333333")))
        lx += 70
    return dr


def a3_agirlik_cizim(rl, ogeler, f, T, genislik):
    """Ağırlık ve risk katkısı çubukları. ogeler: [(sembol, ağırlık%, risk%)]."""
    if not ogeler:
        return None
    C = rl.colors
    sat = 14
    H = len(ogeler) * sat + 28
    dr = rl.Drawing(genislik, H)
    en = max(max(a, b) for _, a, b in ogeler) or 1.0
    sol, olcek = 70, (genislik - 70 - 40) / (en * 1.05)
    dr.add(rl.Rect(sol, H - 12, 8, 6, fillColor=C.HexColor("#2f6db5"), strokeColor=None))
    dr.add(rl.String(sol + 11, H - 11.5, T("Ağırlık %"), fontName=f, fontSize=6.8))
    dr.add(rl.Rect(sol + 70, H - 12, 8, 6, fillColor=C.HexColor("#e08a00"), strokeColor=None))
    dr.add(rl.String(sol + 81, H - 11.5, T("Risk katkısı %"), fontName=f, fontSize=6.8))
    for i, (s, a, b) in enumerate(ogeler):
        y = H - 24 - i * sat
        dr.add(rl.String(sol - 4, y + 1, T(s), fontName=f, fontSize=7, textAnchor="end"))
        dr.add(rl.Rect(sol, y + 5, max(a, 0) * olcek, 4.5, fillColor=C.HexColor("#2f6db5"), strokeColor=None))
        dr.add(rl.String(sol + max(a, 0) * olcek + 3, y + 5, f"{a:.1f}", fontName=f, fontSize=6.3))
        dr.add(rl.Rect(sol, y, max(b, 0) * olcek, 4.5, fillColor=C.HexColor("#e08a00"), strokeColor=None))
        dr.add(rl.String(sol + max(b, 0) * olcek + 3, y - 0.5, f"{b:.1f}", fontName=f, fontSize=6.3))
    return dr


# ---------------------- PDF: içerik ----------------------
def a3_wacc_varsayim(info, y0, tl, sembol):
    """Panelde seçili WACC varsayımını (Aşama 2 kutuları) okur; henüz açılmadıysa aynı varsayılanları kullanır."""
    ss = st.session_state
    if ss.get(f"a2_wm_{sembol}", False):
        return a2_d(ss.get(f"a2_ws_{sembol}", 30.0)) / 100
    b = info.get("beta")
    bf = float(b) if isinstance(b, (int, float)) and 0 < b < 3 else 1.0
    rf = ss.get(f"a2_rf_{sembol}", 30.0 if tl else 4.0)
    erp = ss.get(f"a2_erp_{sembol}", 6.0 if tl else 5.0)
    beta = ss.get(f"a2_beta_{sembol}", round(bf, 2))
    fark = ss.get(f"a2_kd_{sembol}", 3.0)
    hes, _, _, _ = a2_wacc_hesapla(a2_d(rf) / 100, a2_d(erp) / 100, a2_d(beta), a2_d(fark) / 100, y0["vo"], a2_d(info.get("marketCap")), y0["debt"])
    return hes


def a3_kalite_hesapla(v, info, tl, sembol):
    """Aşama 2 kalite ölçülerini ekransız hesaplar (PDF kapağı ve kalite bölümü ortak kullanır). Veri yoksa None."""
    yillar = a2_yillar(v, tl)
    if not yillar:
        return None
    banka = info.get("sector") == "Financial Services"
    wacc = a3_wacc_varsayim(info, yillar[0], tl, sembol)
    y0, y1 = yillar[0], yillar[1] if len(yillar) > 1 else None
    r = {"banka": banka, "yillar": yillar, "wacc": wacc, "y1": y1, "kp": None}
    if y1 is None:
        return r
    pio, alt, ben, tata = a2_piotroski(y0, y1), a2_altman(y0), a2_beneish(y0, y1), a2_tahakkuk(y0, y1)
    roiclar = [a2_roic(y) for y in yillar]
    spread = (roiclar[0] - wacc) if roiclar and roiclar[0] is not None else None
    nakit, _ = a2_nakit_donusum(yillar)
    r.update(pio=pio, alt=alt, ben=ben, tata=tata, roiclar=roiclar, spread=spread, nakit=nakit,
             kp=a2_kalite_puani(pio, alt, ben, tata, spread, nakit, banka))
    return r


def a3_wf_hucre(kolon, x):
    """Walk-forward tablosu hücresi: oran sütunları yüzde, diğerleri 2 ondalık."""
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "—"
    try:
        z = float(x)
    except Exception:
        return str(x)
    k = str(kolon)
    if any(t in k for t in ("CAGR", "volatilite", "MDD", "Kazanma", "Beklenti")):
        return f"%{z * 100:.1f}"
    if "sayısı" in k:
        return f"{z:.0f}"
    return f"{z:.2f}"


def a3_pdf_olustur(c, sec):
    """PDF baytlarını üretir. c: panelin o anki verileri (sözlük), sec: hangi bölümlerin dahil olacağı."""
    rl = a3_rl()
    f, fb, destek = a3_font(rl)
    T = lambda x: a3_t(x, destek)
    S = a3_stiller(rl, f, fb)
    C, mm = rl.colors, rl.mm
    W = rl.A4[0] - 30 * mm
    P = lambda x, k="g": rl.Paragraph(_a3_esc(T(x)), S[k])
    hikaye = []

    def ekle(*xs):
        hikaye.extend(xs)

    def tablo(satirlar, genislikler, sag=(), baslik=True):
        veri = []
        for i, r_ in enumerate(satirlar):
            veri.append([rl.Paragraph(_a3_esc(T(h)), S[("hbs" if j in sag else "hb") if (baslik and i == 0) else ("hs" if j in sag else "h")])
                         for j, h in enumerate(r_)])
        tb = rl.Table(veri, colWidths=[g * W for g in genislikler], repeatRows=1 if baslik else 0)
        st_ = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("GRID", (0, 0), (-1, -1), 0.3, C.HexColor("#cccccc")),
               ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3),
               ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]
        if baslik:
            st_.append(("BACKGROUND", (0, 0), (-1, 0), C.HexColor("#12304f")))
        for i in range(1 if baslik else 0, len(veri)):
            if i % 2 == 0:
                st_.append(("BACKGROUND", (0, i), (-1, i), C.HexColor("#f4f7fb")))
        tb.setStyle(rl.TableStyle(st_))
        return tb

    def bolum(ad, fn):
        """Bölümü güvenli çalıştırır: hata olursa raporun geri kalanı bozulmaz."""
        try:
            fn()
        except Exception as e:
            ekle(P(f"Bu bölüm üretilemedi ({ad}): {e}", "uyari"))

    sembol, ad, para, d = c["sembol"], c["ad"], c["para"], c["dtum"]
    an, plan, haf, flags, haberler, gor = c["an"], c["plan"], c["haf"], c["flags"], c["haberler"], c["gor"]
    info, hist, v = c["info"], c["hist"], c["v"]
    tl = para == "TRY" or sembol.endswith(".IS")
    simdi = datetime.now()
    ham = {}

    # ---------- Kapak ----------
    kalite_metin = "—"
    if v and info:
        try:
            ham["kal"] = a3_kalite_hesapla(v, info, tl, sembol)
            if ham["kal"] and ham["kal"]["kp"]:
                kalite_metin = f"{ham['kal']['kp']['puan']:.0f}/100 ({ham['kal']['kp']['n']} bileşen)"
        except Exception:
            ham["kal"] = None

    def kapak():
        ekle(P(f"{ad} ({sembol}) — Yatırım Analiz Raporu", "baslik"),
             P(f"Rapor tarihi: {simdi:%d.%m.%Y %H:%M} · Son fiyat tarihi: {hist.index[-1]:%d.%m.%Y} · Para birimi: {para or '—'} · Kaynak: Yahoo Finance", "alt"))
        satir = [["Fiyat", "Teknik skor", "Temel skor", "Birleşik skor", "Kalite puanı"],
                 [f"{c['son']:,.2f} {para} ({(c['son'] / c['onceki'] - 1) * 100:+.2f}%)", f"{c['ts']}/100 ({etiket(c['ts'])})",
                  f"{c['fskor']}/100 (kapsam %{c['kapsam']})" if c["fskor"] is not None else "Yok",
                  f"{c['birlesik']}/100 ({etiket(c['birlesik'])})" if c["birlesik"] is not None else "Yok", kalite_metin]]
        ekle(tablo(satir, [0.27, 0.17, 0.22, 0.19, 0.15]), rl.Spacer(1, 4))
        if an is not None and plan is not None:
            ana = ana_trend_oku(d, haf)
            kisa = kisa_vade_oku(d)
            bsl, acik, celis = tek_hikaye(ana, kisa)
            ham.update(ana=ana, kisa=kisa, baslik=bsl, acik=acik, celis=celis)
            ekle(P(bsl, "kutu"), P(acik))
            if celis:
                ekle(P("Büyük resim ile kısa vadeli sinyal ters yönde: bu bir hata değildir, iki katman farklı zaman ölçeğini anlatır. Karar verirken önce "
                       "ana yöne, sonra zamanlamaya bakılır.", "k"))

    bolum("Kapak", kapak)

    # ---------- Net anlatı ----------
    def anlati():
        ana, kisa = ham["ana"], ham["kisa"]
        lv = seviye_haritasi(d, an, plan)
        gk = gecersiz_kilma(d, an, ana, lv, plan, flags, haberler, para)
        senaryolar, net = senaryolari_kur(d, an, ana, kisa, lv)
        ham.update(lv=lv, gk=gk)
        ekle(P("1) Net anlatı: büyük resim ve kısa vade ayrı okunur", "h1"))
        isr = {1: "(+)", 0: "(=)", -1: "(-)"}
        sat = [["ANA YÖN (yavaş): " + ana["ad"], "KISA VADELİ TEPKİ (hızlı): " + kisa["ad"]]]
        sol = [f"{isr[p_]} {m_}" for p_, m_ in ana["parcalar"]] + (["(=) ADX düşük: trend var ama zayıf"] if ana["zayif"] and ana["yon"] != 0 else [])
        sag = [f"{isr[p_]} {m_}" for p_, m_ in kisa["parcalar"]]
        for i in range(max(len(sol), len(sag))):
            sat.append([sol[i] if i < len(sol) else "", sag[i] if i < len(sag) else ""])
        ekle(tablo(sat, [0.5, 0.5]))
        ekle(P("Sadece yavaş göstergeler (200/50 günlük ortalama, haftalık trend) ana yönü; sadece hızlı göstergeler (20g ortalama, MACD ivmesi, RSI) "
               "zamanlamayı anlatır.", "k"))

        ekle(P("2) Fiyat şu olursa, ihtimaller şöyle", "h1"))
        for sc in senaryolar:
            ekle(P(f"{sc['ikon']} {sc['etiket']}: {sc['ad']} — {sc['kosul']}, {sc['sonuc']}"))
        if not net:
            ekle(P("Senaryolar arasında net bir üstünlük yok: tablo karışık.", "k"))
        ekle(P("Sıralama yüzde olasılık değildir; ana yön, kısa vadeli ivme, seviye kalitesi ve hacim kurallarına göre hesaplanan göreli üstünlüktür.", "k"))
        mer = [["", "Fiyat bölgesi", "Ne anlama gelir?"]]
        for lo, hi, bolge, anlam, simdi_ in fiyat_merdiveni(lv):
            mer.append(["<< ŞU AN" if simdi_ else "", bolge, anlam])
        ekle(tablo(mer, [0.1, 0.25, 0.65]))
        ekle(P(f"Güncel fiyat: {fp(lv['fiyat'])} {para}", "k"))

        ekle(P("3) Fikir ne zaman çöpe gider, zarar nerede kesilir?", "h1"), P(gk["fikir"], "h2"), P(gk["cop"]))
        if gk.get("buyuk"):
            ekle(P(gk["buyuk"]))
        ekle(tablo([["Stop", "İlk hedef", "Risk/ödül"],
                    [f"{fp(gk['stop'])} (-%{fp(((lv['fiyat'] - gk['stop']) / lv['fiyat']) * 100)})",
                     f"{fp(gk['hedef'])} (+%{fp(((gk['hedef'] - lv['fiyat']) / lv['fiyat']) * 100)})", fp(gk["rr"])]], [0.4, 0.4, 0.2]), rl.Spacer(1, 3))
        ekle(P(gk["stop_cumle"]))
        if gk.get("stop_uyari"):
            ekle(P("Uyarı: " + gk["stop_uyari"]))
        ekle(P(gk["rr_cumle"]))
        if gk.get("lik_not"):
            ekle(P(f"Stop avı kontrolü: {gk['lik_not']}"))
        ekle(P(gk["zaman"]))
        for e_ in gk["ek"]:
            ekle(P("- " + e_))
        ekle(P("Kısaca", "h2"), P(gk["elinde"]), P(gk["yeni"]))
        ekle(P("Bu bölüm kural tabanlı mekanik okumadır. Haber, bilanço, makro olaylar ve açılış boşlukları planı bir günde geçersiz kılabilir. "
               "Hiçbir seviyenin tutacağı garanti değildir.", "uyari"))

    if sec.get("anlati") and an is not None and plan is not None and "ana" in ham:
        bolum("Net anlatı", anlati)
    elif sec.get("anlati"):
        ekle(P("Net anlatı için en az ~60 günlük veri gerekir.", "k"))

    # ---------- Grafik ----------
    def grafik_():
        dr = a3_fiyat_cizim(rl, d, min(c["gun"], 250), an["destek"], an["direnc"], f, fb, T, W)
        if dr is not None:
            ekle(P("Fiyat grafiği", "h1"), dr, P("Fiyatlar bölünme ve temettüye göre düzeltilmiştir. D/R: en güçlü destek/direnç bölgeleri (rapor tarihindeki hesap).", "k"))

    if sec.get("teknik") and an is not None:
        bolum("Grafik", grafik_)

    # ---------- Teknik detay ----------
    def teknik_():
        ekle(P("Teknik detay", "h1"))
        for satir in an["ozet"]:
            ekle(P("- " + satir))
        kal = an.get("kalite") or {}
        sat = [["Rol", "Seviye", "Test sayısı", "Uzaklık", "Kalite"]]
        for rol, liste in (("Direnç", reversed(an["direnc"])), ("Destek", an["destek"])):
            for k in liste:
                q = kal.get(round(float(k[0]), 6))
                sat.append([rol, fp(k[0]), str(k[1]), f"%{(k[0] / an['fiyat'] - 1) * 100:.1f}", f"{q['puan']}/100 ({q['etiket']})" if q else "—"])
        if len(sat) > 1:
            ekle(P("Destek ve direnç bölgeleri", "h2"), tablo(sat, [0.15, 0.2, 0.2, 0.2, 0.25], sag=(1, 2, 3)))
        isaret = {1: "Yukarı", 0: "Nötr", -1: "Aşağı"}
        ekle(P("Gösterge okumaları", "h2"), tablo([["Gösterge", "Yön", "Yorum"]] + [[o[0], isaret[o[1]], o[2]] for o in an["oylar"]], [0.22, 0.1, 0.68]))
        if an["fib"]:
            f_ = an["fib"]
            ekle(P(f"Fibonacci (son {f_['yon_ad']} dalgası: {fp(f_['lo'])} - {fp(f_['hi'])})", "h2"),
                 tablo([["Düzeltme oranı", "Fiyat", "Uzaklık"]] + [[f"%{r * 100:.1f}", fp(v_), f"%{(v_ / an['fiyat'] - 1) * 100:.1f}"] for r, v_ in f_["seviye"].items()],
                       [0.3, 0.35, 0.35], sag=(1, 2)))
        y = an.get("yapi") or {}
        if y.get("ozet"):
            ekle(P("Piyasa yapısı", "h2"), P(y["ozet"]))
        fm = an.get("formasyonlar") or []
        for f_ in fm:
            ekle(P(f"{f_['ad']} ({'yükseliş' if f_['yon'] > 0 else 'düşüş' if f_['yon'] < 0 else 'nötr'}): {f_['etiket']} ({f_['puan']}/100) - "
                   + "; ".join(f_["nedenler"]) + ". " + f_["teyit"], "k"))
        if haf:
            isr = {1: "Yukarı", 0: "Karışık", -1: "Aşağı"}
            ekle(P("Zaman dilimi uyumu", "h2"),
                 tablo([["Zaman dilimi", "Trend", "Gerekçe"], ["Günlük", isr[haf["gunluk"][0]], haf["gunluk"][1]], ["Haftalık", isr[haf["haftalik"][0]], haf["haftalik"][1]]],
                       [0.15, 0.15, 0.7]), P(haf["uyum"], "k"))
        if gor:
            ekle(P(f"Göreceli performans: {sembol} - {c['bench']}", "h2"),
                 tablo([["Dönem", sembol, c["bench"], "Fark"]] + [[a_, ha.pct(h_), ha.pct(e_), f"{f2 * 100:+.1f} puan"] for a_, h_, e_, f2 in gor["satir"]],
                       [0.25, 0.25, 0.25, 0.25], sag=(1, 2, 3)))
            if c["bench"].endswith(".IS") and para and para != "TRY":
                ekle(P(f"Uyarı: {sembol} {para} cinsinden, {c['bench']} TL cinsinden; kur farkı karşılaştırmayı bozar.", "uyari"))
        ul = c.get("uyum") or []
        if ul:
            ekle(P("Fiyat - RSI/MACD uyumsuzlukları (son 6)", "h2"),
                 tablo([["Gösterge", "Tür", "Başlangıç", "Bitiş", "Fiyat", "Gösterge değeri"]] +
                       [[u["gosterge"], "Pozitif (dip)" if u["yon"] > 0 else "Negatif (tepe)", f"{u['t1']:%d.%m.%Y}", f"{u['t2']:%d.%m.%Y}",
                         f"{fp(u['p1'])} -> {fp(u['p2'])}", f"{u['i1']:.1f} -> {u['i2']:.1f}"] for u in ul[-6:]], [0.14, 0.18, 0.14, 0.14, 0.22, 0.18]))
        ekle(P("Teknik analiz yorum gerektirir: göstergelerin çoğu fiyattan türetildiği için birbirini tekrar eder; 8 'olumlu' sinyal 8 bağımsız onay değildir.", "k"))

    if sec.get("teknik") and an is not None:
        bolum("Teknik detay", teknik_)

    # ---------- Analist kontrolü ----------
    def kontrol_():
        ekle(P("Analist kontrolü", "h1"))
        ev = weinstein_evresi(d)
        if ev:
            ekle(P(f"Weinstein evresi: {ev['ad']}", "h2"), P(ev["ac"]))
        mv = minervini_listesi(d, gor)
        ekle(P(f"Minervini trend şablonu: {mv['gecen']}/{mv['toplam']} koşul sağlanıyor", "h2"),
             tablo([["Koşul", "Durum"]] + [[m_, "Evet" if ok is True else "Hayır" if ok is False else "Ölçülemedi"] for ok, m_ in mv["maddeler"]], [0.82, 0.18]))
        if mv.get("kisa_veri"):
            ekle(P("Veri 1 yıldan kısa: 52 haftalık ölçümler güvenilir değil.", "k"))
        eg = sma200_egimi(d)
        if eg:
            ekle(P(f"200 günlük ortalamanın eğimi: son 1 ayda %{eg['pct']:+.1f}" + (f", son 100 günde %{eg['uzun_pct']:+.1f}" if eg["uzun_pct"] is not None else "") + "."))
        cs = caba_sonuc(d)
        if cs:
            if cs["olay"]:
                ekle(P(f"Çaba/sonuç ({cs['olay'][0]:%d.%m.%Y}): {cs['olay'][1]}"))
            if cs["ud"]:
                ekle(P(cs["ud"]))
        tm = tms29_notu(sembol, para)
        if tm:
            ekle(P(tm, "uyari"))

    if sec.get("kontrol") and an is not None:
        bolum("Analist kontrolü", kontrol_)

    # ---------- Temel analiz ----------
    def temel_():
        ekle(P("Temel analiz", "h1"))
        if not v:
            ekle(P("Bu sembol için bilanço verisi yok (kripto paralarda bilanço olmaz)."))
            return
        m = c["m"]
        tb, hamt = yil_tablosu(v)
        if tb is not None:
            ekle(P("Yıllık bilanço ve büyüme tablosu (en yeni yıl solda)", "h2"),
                 tablo([[""] + list(tb.columns)] + [[i_] + [str(x) for x in r_] for i_, r_ in zip(tb.index, tb.values.tolist())],
                       [0.28] + [0.72 / len(tb.columns)] * len(tb.columns), sag=tuple(range(1, len(tb.columns) + 1))))
            for sat in temel_hikaye(hamt, m, info, c["son"]):
                ekle(P("- " + sat))
        if m:
            sat = [("F/K", ha.f(m["pe"])), ("İleriye dönük F/K", ha.f(m["fpe"])), ("FD/FAVÖK", ha.f(m["ev_ebitda"])), ("PD/DD", ha.f(m["pb"])),
                   ("Gelir büyümesi", ha.pct(m["rev_g"])), ("Brüt marj", ha.pct(m["gm"])), ("Net marj", ha.pct(m["nm"])),
                   ("Faaliyet nakit akışı", ha.f(m["ocf"], 0)), ("Serbest nakit akışı", ha.f(m["fcf"], 0)),
                   ("Net borç/FAVÖK", ha.f(m["nd_ebitda"], 1, "x")), ("Cari oran", ha.f(m["cur_ratio"]))]
            yarim = (len(sat) + 1) // 2
            sol, sag = sat[:yarim], sat[yarim:]
            ekle(P("Temel metrikler", "h2"),
                 tablo([["Metrik", "Değer", "Metrik", "Değer"]] + [[sol[i][0], sol[i][1], sag[i][0] if i < len(sag) else "", sag[i][1] if i < len(sag) else ""]
                                                                  for i in range(len(sol))], [0.28, 0.22, 0.28, 0.22], sag=(1, 3)))
        for sv, x in flags or []:
            ekle(P(f"[{sv}] {x}", "uyari" if sv in ("KRİTİK", "ORTA") else "k"))
        tm = tms29_notu(sembol, para)
        if tm:
            ekle(P(tm, "uyari"))

    if sec.get("temel"):
        bolum("Temel analiz", temel_)

    def kalite_():
        kal = ham.get("kal")
        if not kal:
            return
        banka, wacc, y1, kp = kal["banka"], kal["wacc"], kal["y1"], kal["kp"]
        ekle(P("Kalite skorları", "h2"))
        if banka:
            ekle(P("Finans sektörü: Altman, Beneish, ROIC ve tahakkuk ölçüleri bu şirketlerde anlamsız sonuç verir; birleşik puan hesaplanmadı.", "uyari"))
        if y1 is None:
            ekle(P("Kalite testleri için en az 2 yıllık bilanço verisi gerekir.", "k"))
        else:
            pio, alt, ben, tata, roiclar, spread, nakit = (kal[k] for k in ("pio", "alt", "ben", "tata", "roiclar", "spread", "nakit"))
            sat = [["Ölçü", "Değer", "Durum"]]
            if pio:
                sat.append(["Piotroski F-skoru", f"{pio['puan']}/{pio['test']}", "güçlü" if pio["puan"] >= 8 else "orta" if pio["puan"] >= 5 else "zayıf"])
            if alt:
                sat.append(["Altman Z'' (iflas riski)", a2_f(alt["z"]), alt["bolge"]])
            if ben and "m" in ben:
                sat.append(["Beneish M (kâr manipülasyonu riski)", a2_f(ben["m"]), ben["durum"]])
            if tata is not None:
                sat.append(["Tahakkuk oranı (Sloan)", a2_p(tata), "iyi" if tata <= Dc("0.05") else "orta" if tata <= Dc("0.10") else "zayıf"])
            if roiclar and roiclar[0] is not None:
                sat.append(["ROIC", a2_p(roiclar[0]), f"WACC %{wacc * 100:.1f} ile fark {spread * 100:+.1f} puan"])
            if nakit is not None:
                sat.append(["Nakit dönüşümü (FCF/net kâr)", f"{nakit * 100:.0f}%", "iyi" if nakit >= Dc("0.8") else "orta" if nakit >= Dc("0.5") else "zayıf"])
            if kp:
                sat.append(["Birleşik kalite puanı", f"{kp['puan']:.0f}/100", f"{kp['n']} bileşenin basit ortalaması"])
            ekle(tablo(sat, [0.45, 0.2, 0.35]))
            ekle(P("Piotroski 8-9 güçlü, 0-4 zayıf. Altman: 2.6 üstü güvenli, 1.1 altı sıkıntı. Beneish: -1.78 üstü yüksek risk (kanıt değil, istatistiksel uyarı). "
                   "Puanlar mekanik özettir, tek başına karar gerekçesi değildir.", "k"))
        gir, hata = a2_dcf_girdi(v, info, tl)
        ekle(P("DCF değerleme", "h2"))
        if gir is None:
            ekle(P(hata, "k"))
            return
        ss = st.session_state
        g_ = a2_d(ss.get(f"a2_g_{sembol}", float(round(gir["g0"] * 2) / 2))) / 100
        gt_ = a2_d(ss.get(f"a2_gt_{sembol}", 20.0 if tl else 2.5)) / 100
        f_ = a2_d(c["son"])
        baz = a2_dcf_deger(gir, wacc, g_, gt_)
        if baz is None:
            ekle(P("WACC sonsuz büyümenin altında ya da eşit: DCF hesaplanamadı.", "k"))
            return
        s_ = basit_dcf(gir["base"], gir["nb"], gir["hisse"], wacc, g_, gt_)
        ekle(tablo([["Baz DCF değeri", "Güncel fiyat", "Fark", "Varsayımlar"],
                    [f"{baz:.2f} {para}", f"{f_:.2f} {para}", f"%{(baz / f_ - 1) * 100:+.0f}",
                     f"WACC %{wacc * 100:.1f}, 5 yıl FCF büyümesi %{g_ * 100:.1f}, sonsuz büyüme %{gt_ * 100:.1f}"
                     + (f", terminal pay %{s_['tv_payi']:.0f}" if s_ and s_["tv_payi"] is not None else "")]], [0.17, 0.17, 0.11, 0.55]))
        if s_ and s_["tv_payi"] is not None and s_["tv_payi"] > 75:
            ekle(P("Değerin %75'inden fazlası terminal değerden geliyor: sonuç uzak geleceğe ve varsayımlara aşırı duyarlı.", "uyari"))
        durum, gg = a2_ters_dcf(gir, f_, wacc, gt_)
        if durum == "tamam":
            ekle(P(f"Ters DCF: güncel fiyat, önümüzdeki 5 yıl boyunca yıllık yaklaşık %{gg * 100:.1f} serbest nakit akışı büyümesini fiyatlıyor "
                   f"(geçmiş gelir büyümesi %{gir['cagr'] * 100:.1f})."))
        adim_r, adim_gt = (Dc("0.03"), Dc("0.02")) if tl else (Dc("0.01"), Dc("0.005"))
        ofs = [-2, -1, 0, 1, 2]
        gtl = [gt_ + o * adim_gt for o in ofs]
        izg = [["WACC \\ sonsuz büyüme"] + [f"%{x * 100:.1f}" for x in gtl]]
        for o in ofs:
            r_ = wacc + o * adim_r
            sat = [f"%{r_ * 100:.1f}"]
            for x in gtl:
                dv = a2_dcf_deger(gir, r_, g_, x)
                sat.append("—" if dv is None else f"{dv:.2f} ({(dv / f_ - 1) * 100:+.0f}%)")
            izg.append(sat)
        ekle(P("Duyarlılık: WACC ve sonsuz büyümeye göre hisse başı değer", "h2"), tablo(izg, [0.2] + [0.16] * 5, sag=(1, 2, 3, 4, 5)))
        ekle(P("DCF, varsayımlara çok duyarlıdır; ızgaradaki aralık tek bir sayıdan daha dürüsttür. Sektör çarpan karşılaştırması bu rapora dahil değildir "
               "(panelde 'Kalite & Sektör' sekmesinde).", "k"))

    if sec.get("temel") and v and info:
        bolum("Kalite ve DCF", kalite_)

    # ---------- Risk, rejim, olasılık ----------
    def risk_():
        ekle(P("Risk, rejim ve olasılık", "h1"))
        gy = c["gun_yil"]
        r = hist["Close"].pct_change().dropna().tail(gy)
        egri = (1 + r).cumprod()
        ekle(tablo([["Ölçü (son 1 yıl)", "Değer"], ["Yıllık oynaklık", ha.pct(r.std() * np.sqrt(gy))],
                    ["En büyük düşüş", ha.pct((egri / egri.cummax() - 1).min())], ["Günlük VaR %95 (kötü gün)", ha.pct(-r.quantile(0.05))],
                    ["En kötü gün", ha.pct(r.min())], ["En iyi gün", ha.pct(r.max())], ["1 yıllık getiri", ha.pct(egri.iloc[-1] - 1)]], [0.6, 0.4], sag=(1,)))
        dd = hist.dropna(subset=["Close"]).copy()
        if len(dd) >= 100:
            rj = a1_rejim(dd)
            ekle(P(f"Piyasa rejimi: {rj['rejim']} (ADX {rj['adx']}, oynaklık yüzdeliği {rj['vol_yuzdelik']})", "h2"), P(rj["yorum"]))
        if len(dd) >= 650:
            try:
                tablo_wf, _ = _a1_rapor_cache(sembol, dd["Close"], c["maliyet"], gy)
                kol = list(tablo_wf.columns)
                ekle(P("Walk-forward test (yalnızca test dönemleri)", "h2"),
                     tablo([["Strateji"] + kol] + [[str(i_)] + [a3_wf_hucre(k_, x) for k_, x in zip(kol, r_)]
                                                   for i_, r_ in zip(tablo_wf.index, tablo_wf.values.tolist())],
                           [0.12] + [0.88 / len(kol)] * len(kol), sag=tuple(range(1, len(kol) + 1))),
                     P("Strateji Al-Tut'u geçemiyorsa sinyale güvenme. Her 126 günlük test, önceki 504 günde seçilen parametreyle yapılır; işlem ertesi gün, "
                       "maliyet panelde seçilen değerdir.", "k"))
            except Exception as e:
                ekle(P(f"Walk-forward test çalışmadı: {e}", "k"))
        else:
            ekle(P("Walk-forward test için en az ~650 günlük veri gerekir; bu sembolde geçmiş kısa.", "k"))
        if len(dd) >= 100:
            gk = ham.get("gk")
            hedef = float(gk["hedef"]) if gk else c["son"] * 1.10
            stop = float(gk["stop"]) if gk else c["son"] * 0.93
            mc = a1_monte_carlo(dd["Close"], gun=30, hedef=hedef, stop=stop)
            b = mc["fiyat_bandi"]
            ekle(P("Olasılık bandı (Monte Carlo, 30 gün)", "h2"),
                 tablo([["Kötü senaryo (%10)", "Orta (%50)", "İyi senaryo (%90)", "Yüksekte olma", "Önce hedef", "Önce stop", "İkisi de değil"],
                        [str(b[10]), str(b[50]), str(b[90]), f"%{mc['yukselis'] * 100:.0f}", f"%{mc['once_hedef'] * 100:.0f}", f"%{mc['once_stop'] * 100:.0f}",
                         f"%{mc['hicbiri'] * 100:.0f}"]], [0.15, 0.13, 0.15, 0.14, 0.14, 0.14, 0.15]),
                 P(f"Hedef {hedef:,.2f} ve stop {stop:,.2f} (Net Anlatı bölümündeki seviyeler). Sıfır sürüklenme varsayımı; haber ve gap şokları modellenmez. "
                   "Tahmin değil, olasılıksal senaryodur.", "k"))

    if sec.get("risk"):
        bolum("Risk ve olasılık", risk_)

    # ---------- Haberler ----------
    def haber_():
        if not haberler:
            return
        rn = sum(1 for h in haberler if h["isaret"] == "🔴")
        on = sum(1 for h in haberler if h["isaret"] == "🟢")
        ekle(P("Haber başlıkları", "h1"), P(f"Son {len(haberler)} haber: {rn} başlıkta riskli, {on} başlıkta olumlu kelime geçiyor."),
             tablo([["", "Başlık", "Kaynak", "Tarih"]] + [[{"🔴": "(-)", "🟢": "(+)", "⚪": "(=)"}.get(h["isaret"], ""), h["baslik"], h["kaynak"], h["tarih"]] for h in haberler[:10]],
                   [0.06, 0.64, 0.18, 0.12]),
             P("İşaretler yalnızca başlıktaki kelimelere bakar; haberin içeriğini okuyup yorumlamaz.", "k"))

    if sec.get("haber"):
        bolum("Haberler", haber_)

    # ---------- Portföy ----------
    def portfoy_():
        pf = st.session_state.get("a3_pf_sonuc")
        if not pf:
            ekle(P("Portföy bölümü için 'Portföy' sekmesinde en az bir geçerli pozisyon olmalı.", "k"))
            return
        baz, sat, tp, risk = pf["baz"], pf["satirlar"], pf["toplam"], pf["risk"]
        ekle(P(f"Portföy özeti ({baz})", "h1"),
             tablo([["Toplam değer", "Toplam maliyet", "Kâr / zarar", "Son günlük değişim"],
                    [a3_f(tp["deger"]), a3_f(tp["maliyet"]) if tp["kz_kapsam"] else "—",
                     (a3_f(tp["kz"]) + (f" ({a3_y(tp['kz_yuzde'], 1, True)})" if tp["kz_yuzde"] is not None else "")) if tp["kz_kapsam"] else "—",
                     a3_f(tp["gun_kz"]) + (f" ({a3_y(tp['gun_yuzde'], 2, True)})" if tp["gun_yuzde"] is not None else "")]], [0.25, 0.25, 0.3, 0.2]),
             rl.Spacer(1, 3))
        ekle(tablo([["Sembol", "Para", "Adet", "Maliyet", "Fiyat", f"Değer ({baz})", "Ağırlık", "K/Z (yerel)", "K/Z %"]] +
                   [[x["sembol"], x["para"], a3_str(x["adet"]), a3_f(x["maliyet"], 4) if x["maliyet"] is not None else "—", a3_f(x["fiyat"], 4),
                     a3_f(x["deger"]), a3_y(float(x["agirlik"]), 1), a3_f(x["kz_y"]) if x["kz_y"] is not None else "—",
                     a3_y(float(x["kz_yuzde"]), 1, True) if x["kz_yuzde"] is not None else "—"] for x in sorted(sat, key=lambda z: -z["deger"])],
                   [0.14, 0.07, 0.1, 0.1, 0.1, 0.14, 0.09, 0.14, 0.12], sag=(2, 3, 4, 5, 6, 7, 8)))
        ekle(P("Kâr/zarar toplamı, maliyetin bugünkü kurla çevrilmesiyle hesaplanır; alış kuru bilinmediği için kur etkisi ayrıştırılmaz. Pozisyon bazında "
               "K/Z yerel para cinsindendir.", "k"))
        ekle(P("Para birimi dağılımı: " + ", ".join(f"{k} %{v_:.0f}" for k, v_ in sorted(pf["kur_pay"].items(), key=lambda t: -t[1]))))
        for u in pf["uyarilar"]:
            ekle(P(u, "uyari"))
        if risk:
            ekle(P("Portföy riski", "h2"),
                 tablo([["Yıllık oynaklık", "Günlük VaR %95", "CVaR %95", "En büyük düşüş", "Çeşitlendirme", f"Beta ({pf['bench']})"],
                        [a3_y(risk["vol"] * 100, 1), a3_y(risk["var95"] * 100, 2), a3_y(risk["cvar95"] * 100, 2), a3_y(risk["mdd"] * 100, 1),
                         f"{risk['cesit']:.2f}" if risk["cesit"] is not None else "—", f"{risk['beta_p']:.2f}" if risk["beta_p"] is not None else "—"]],
                       [0.17, 0.17, 0.15, 0.17, 0.17, 0.17]),
                 P(f"Pencere: {risk['bas']:%d.%m.%Y} - {risk['bit']:%d.%m.%Y} ({risk['gun']} işlem günü), güncel ağırlıklar sabit, baz para cinsinden "
                   "(kur riski dahil), hafta içi günler.", "k"))
            dr = a3_agirlik_cizim(rl, [(s_, risk["w"][s_] * 100, risk["rc"][s_] * 100) for s_ in sorted(risk["kol"], key=lambda z: -risk["rc"][z])[:12]], f, T, W)
            if dr is not None:
                ekle(dr, P("Risk katkısı ağırlığından çok yüksekse o pozisyon portföyü olduğundan fazla sallıyor demektir.", "k"))
            for a_, b_, c_ in risk["yuksek"][:5]:
                ekle(P(f"{a_} - {b_} korelasyonu {c_:.2f}: çeşitlenme sağlamıyor.", "uyari"))
        if pf["stres"]:
            ekle(P("Stres senaryoları (tahmini)", "h2"),
                 tablo([["Senaryo", "Tahmini değişim", "Portföye etkisi"]] + [[a_, f"{a3_f(b_)} {baz}", a3_y(float(c_), 1, True)] for a_, b_, c_ in pf["stres"]], [0.6, 0.22, 0.18], sag=(1, 2)),
                 P("Doğrusal kaba tahmindir; sert düşüşlerde ve kriz anında gerçek kayıp farklı olabilir.", "k"))
        if pf["mc"]:
            b = pf["mc"]["fiyat_bandi"]
            ekle(P(f"30 günlük portföy değeri bandı: kötü %10 {a3_f(b[10], 0)}, orta {a3_f(b[50], 0)}, iyi %90 {a3_f(b[90], 0)} {baz} "
                   "(sıfır sürüklenme, sabit ağırlık; tahmin değildir).", "k"))
        if pf["rebalance"]:
            ekle(P("Hedef paya dönüş (rebalance)", "h2"),
                 tablo([["Sembol", "Güncel", "Hedef", "Eylem", "Fark", "Yaklaşık adet"]] +
                       [[r_["sembol"], a3_y(float(r_["guncel"]), 1), a3_y(float(r_["hedef"]), 1), r_["eylem"], f"{a3_f(r_['fark_deger'])} {baz}",
                         a3_str(r_["adet"]) if r_["eylem"] != "—" else "—"] for r_ in pf["rebalance"]], [0.2, 0.14, 0.14, 0.12, 0.22, 0.18], sag=(1, 2, 4, 5)),
                 P("±1 puan içindeki sapmalar bant içi sayılır. Komisyon, vergi ve spread dahil değildir.", "k"))

    if sec.get("portfoy"):
        bolum("Portföy", portfoy_)

    # ---------- Kapanış ----------
    ekle(P("Sınırlamalar ve uyarı", "h1"),
         P("Bu rapor geçmiş fiyat ve bilanço verisinden kural tabanlı hesaplamalar yapar; haber akışını, yönetim kalitesini, sektör ve makro gelişmeleri görmez. "
           "Veriler Yahoo Finance'ten gelir, gecikmeli ya da eksik olabilir. Seviyeler, skorlar ve senaryolar tahmin değil mekanik okumadır; hiçbir yöntem kazanç "
           "garantisi vermez ve geçmiş performans gelecekteki sonuçların garantisi değildir. BIST bilançoları için TMS 29 farkına dikkat et. Önemli kararlar "
           "öncesinde resmi kaynaklara (KAP, SEC) ve lisanslı bir uzmana danış.", "uyari"),
         P("Yatırım tavsiyesi değildir (YTD).", "kutu"))

    def sayfa(cv, doc):
        cv.saveState()
        cv.setFont(f, 7)
        cv.setFillColor(C.HexColor("#777777"))
        cv.drawString(15 * mm, 9 * mm, T(f"{sembol} · Yatırım Paneli raporu · {simdi:%d.%m.%Y} · Yatırım tavsiyesi değildir (YTD)"))
        cv.drawRightString(rl.A4[0] - 15 * mm, 9 * mm, T(f"Sayfa {doc.page}"))
        cv.restoreState()

    buf = io.BytesIO()
    doc = rl.SimpleDocTemplate(buf, pagesize=rl.A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=14 * mm, bottomMargin=16 * mm,
                               title=T(f"{ad} ({sembol}) Yatırım Analiz Raporu"), author="Yatırım Paneli")
    doc.build(hikaye, onFirstPage=sayfa, onLaterPages=sayfa)
    return buf.getvalue(), (destek is None)


def a3_pdf_goster(c):
    """'PDF Rapor' sekmesi."""
    st.markdown("Panelde gördüğün analizleri tek bir PDF dosyasında toplar. Rapor yalnızca **düğmeye basınca** hazırlanır (walk-forward ve Monte Carlo birkaç "
                "saniye sürebilir).")
    try:
        a3_rl()
    except ImportError:
        st.error("PDF için reportlab gerekli. Komut satırında şunu çalıştır, sonra paneli yeniden başlat:  `pip install reportlab`")
        return
    s1, s2, s3 = st.columns(3)
    sec = {"anlati": s1.checkbox("Net anlatı ve senaryolar", True, key="a3_s_anlati"),
           "teknik": s1.checkbox("Grafik ve teknik detay", True, key="a3_s_teknik"),
           "kontrol": s2.checkbox("Analist kontrolü", True, key="a3_s_kontrol"),
           "temel": s2.checkbox("Temel analiz, kalite, DCF", True, key="a3_s_temel"),
           "risk": s3.checkbox("Risk, walk-forward, Monte Carlo", True, key="a3_s_risk"),
           "haber": s3.checkbox("Haber başlıkları", True, key="a3_s_haber")}
    pf_var = bool(st.session_state.get("a3_pf_sonuc"))
    sec["portfoy"] = st.checkbox("Portföy bölümünü ekle" + ("" if pf_var else " (Portföy sekmesinde geçerli pozisyon yok)"), pf_var, disabled=not pf_var, key="a3_s_pf")
    if st.button("PDF raporu hazırla", type="primary"):
        with st.spinner("Rapor hazırlanıyor..."):
            try:
                veri, ascii_mod = a3_pdf_olustur(c, sec)
                st.session_state["a3_pdf"] = (c["sembol"], veri, datetime.now(), ascii_mod)
            except Exception as e:
                st.session_state.pop("a3_pdf", None)
                st.error(f"PDF üretilemedi: {e}")
    kayit = st.session_state.get("a3_pdf")
    if kayit and kayit[0] == c["sembol"]:
        st.success(f"Rapor hazır ({kayit[2]:%d.%m.%Y %H:%M}, {len(kayit[1]) / 1024:.0f} KB). Sembolü ya da verileri değiştirirsen yeniden hazırla.")
        if kayit[3]:
            st.info("Türkçe karakterli bir yazı tipi bulunamadı: PDF'de Türkçe harfler ASCII karşılıklarıyla (ş→s gibi) yazıldı. Windows'ta Arial varsa otomatik kullanılır.")
        st.download_button("PDF'i indir", data=kayit[1], file_name=f"{c['sembol'].replace('^', '')}_rapor_{kayit[2]:%Y%m%d}.pdf", mime="application/pdf")
    st.caption("Rapor, rapor anındaki panel verisini yansıtır; seviyeler ve skorlar kural tabanlı mekanik okumadır.")



# =====================================================================
# AŞAMA 4: KESKİN (ULAŞILABİLİR) SEVİYE MOTORU · VİOP · TARAYICI & GENİŞLİK · REEL/USD GETİRİ · VERİ KONTROLÜ · KANIT DÜZEYİ
# =====================================================================
# MODEL (önce formül, sonra kod)
#   Sorun: eski seçim "en çok test edilen" seviyeyi 250 günden seçiyordu; fiyata uzaklığa ve oraya inme ihtimaline bakmıyordu.
#          Sonuç: aylarca önceki bir dip (ör. fiyatın %15-20 altı) "alım bölgesi" çıkıyordu.
#   1) Aday seviyeler (kaynak, ağırlık):
#        tepe/dip kümeleri 250g (0,6 + 0,4·temas, en çok 2,2) · yakın tepe/dip 120g (0,25 + 0,6·e^(−yaş/40))
#        SMA20 (0,6) · SMA50 (1,0) · SMA200 (1,4) · bağlı VWAP: son 120 günün dibinden/zirvesinden (1,0)
#        hacim profili düğümleri (0,8) · yakında kırılan 20g zirve/dip, geri test (1,2) · geçen hafta yüksek/düşük (0,5)
#        Fibonacci %38,2/50/61,8 (0,4 · kanıtı zayıf) · yuvarlak sayı (0,3)
#   2) Kümeleme: 0,35 ATR içindeki adaylar tek bölge. Güç puanı = Σ ağırlık + 0,3 × (farklı kaynak türü − 1)
#   3) Ulaşılabilirlik (H iş günü, varsayılan 10):
#        ampirik  p = #{t : min(Low[t+1..t+H]) ≤ Close_t × (L/S)} / N     (son ~500 gün; yükarı için max(High) ≥ …)
#        model    p = 2·Φ(−|ln(L/S)| / (σ·√H))                             (veri azsa; sürüklenmesiz yürüyüş, yansıma ilkesi)
#   4) Seçim: |L − S| ≤ 3 ATR ve p ≥ %25 ve puan ≥ 1,0 olan bölgeler içinde en yüksek (puan × p)
#   5) Bölge genişliği: merkez ± min(0,25 ATR, fiyatın %0,75'i)   → dar, uygulanabilir bölge
#   6) Uzun plan: giriş = bölge (fiyat bölgedeyse güncel fiyat), stop = min(bölge altı − 0,5 ATR, merkez − 1 ATR),
#      hedef = ilk ulaşılabilir direnç (yoksa giriş + 2R). Kısa plan bunun aynasıdır.
#   Fiyat / stop / hedef / R-Ö / kontrat / teminat / kâr-zarar hesapları Decimal ile yapılır.
import math
from datetime import date, timedelta, timezone

KS_AYAR = {"ufuk": 10, "min_olas": 0.25, "maks_atr": 3.0}


def ks_phi(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def ks_sigma(d):
    """Günlük log-getiri oynaklığı (EWMA, λ=0,94). Veri azsa ATR/fiyat yaklaşımı."""
    r = np.log(d["Close"].astype(float)).diff().dropna().tail(250)
    if len(r) >= 30:
        v = float(r.pow(2).ewm(alpha=0.06, adjust=False).mean().iloc[-1]) ** 0.5
        if v > 0 and np.isfinite(v):
            return v
    s = d.iloc[-1]
    return float(s["ATR"] / s["Close"]) / 1.25 if pd.notna(s["ATR"]) and s["Close"] > 0 else 0.02


def ks_dagilim(d, ufuk, bakis=500):
    """Her gün için sonraki 'ufuk' gün içindeki en derin düşüş ve en yüksek çıkış (kapanışa göre oran), sıralı diziler."""
    c = d["Close"].astype(float).values
    if len(c) < ufuk + 120:
        return None
    lo = pd.Series(d["Low"].astype(float).values).rolling(ufuk).min().shift(-ufuk).values
    hi = pd.Series(d["High"].astype(float).values).rolling(ufuk).max().shift(-ufuk).values
    asagi, yukari = lo / c - 1, hi / c - 1
    ok_ = np.isfinite(asagi) & np.isfinite(yukari)
    asagi, yukari = asagi[ok_][-bakis:], yukari[ok_][-bakis:]
    if len(asagi) < 120:
        return None
    return {"asagi": np.sort(asagi), "yukari": np.sort(yukari), "n": len(asagi)}


def ks_olasilik(seviye, fiyat, sigma, ufuk, dag):
    """(kullanılan olasılık, model olasılığı, ampirik olasılık|None): H gün içinde fiyatın seviyeye DOKUNMA olasılığı."""
    if seviye <= 0 or fiyat <= 0:
        return 0.0, 0.0, None
    model = min(1.0, 2.0 * ks_phi(-abs(math.log(seviye / fiyat)) / max(sigma * math.sqrt(ufuk), 1e-9)))
    emp = None
    if dag:
        g = seviye / fiyat - 1
        if g <= 0:
            emp = float(np.searchsorted(dag["asagi"], g, side="right")) / dag["n"]
        else:
            emp = 1.0 - float(np.searchsorted(dag["yukari"], g, side="left")) / dag["n"]
    return (emp if emp is not None else model), model, emp


def ks_yuvarlak_adim(fiyat):
    e = math.floor(math.log10(fiyat))
    oran = fiyat / 10 ** e
    return 10 ** e * (0.5 if oran >= 5 else 0.25 if oran >= 2 else 0.1)


def ks_adaylar(d, a, fiyat, kumeler):
    """Tüm aday seviyeleri toplar: (fiyat, açıklama, ağırlık, tür)."""
    out = []

    def ekle(p, ad, w, tur):
        try:
            p = float(p)
        except Exception:
            return
        if np.isfinite(p) and p > 0:
            out.append((p, ad, float(w), tur))

    for p, n in kumeler:
        ekle(p, f"{n} kez dönüş yapılmış tepe/dip bölgesi", min(0.6 + 0.4 * n, 2.2), "tepe/dip")
    x = d.tail(120)
    ph3, pl3 = swing_noktalari(x, 3)
    son = len(x) - 1
    for seri, ad in ((ph3, "yakın tarihli tepe"), (pl3, "yakın tarihli dip")):
        for t, p in seri.items():
            yas = son - x.index.get_loc(t)
            ekle(p, f"{ad} ({yas} mum önce)", 0.25 + 0.6 * math.exp(-yas / 40), "yakın tepe/dip")
    s = d.iloc[-1]
    for n, w in ((20, 0.6), (50, 1.0), (100, 1.2), (200, 1.4)):
        if pd.notna(s.get(f"SMA{n}")):
            ekle(s[f"SMA{n}"], f"{n} günlük ortalama", w, "ortalama")
    if x["Volume"].sum() > 0:
        tp = (x["High"] + x["Low"] + x["Close"]) / 3
        for idx, ad in ((x["Low"].idxmin(), "son 120 günün dibinden bağlı VWAP"), (x["High"].idxmax(), "son 120 günün zirvesinden bağlı VWAP")):
            y = x.loc[idx:]
            if len(y) >= 5 and y["Volume"].sum() > 0:
                ekle(float((tp.loc[idx:] * y["Volume"]).sum() / y["Volume"].sum()), ad, 1.0, "VWAP")
        lo_, hi_ = float(x["Low"].min()), float(x["High"].max())
        if hi_ > lo_:
            hist_, kenar = np.histogram(tp.values, bins=40, range=(lo_, hi_), weights=x["Volume"].values)
            ort = hist_.mean()
            tepeler = [i for i in range(len(hist_)) if hist_[i] >= 1.3 * ort
                       and hist_[i] >= (hist_[i - 1] if i > 0 else 0) and hist_[i] >= (hist_[i + 1] if i < len(hist_) - 1 else 0)]
            for i in sorted(tepeler, key=lambda i: -hist_[i])[:3]:
                ekle((kenar[i] + kenar[i + 1]) / 2, "yüksek hacimli fiyat bölgesi (hacim profili)", 0.8, "hacim profili")
    son20 = d.tail(20)
    if "KUST" in d and son20["KUST"].any():
        t = son20.index[son20["KUST"].values][-1]
        ekle(d["High"].shift(1).rolling(20).max().loc[t], "yakında yukarı kırılan seviye (geri test adayı)", 1.2, "kırılım")
    if "KALT" in d and son20["KALT"].any():
        t = son20.index[son20["KALT"].values][-1]
        ekle(d["Low"].shift(1).rolling(20).min().loc[t], "yakında aşağı kırılan seviye (geri test adayı)", 1.2, "kırılım")
    try:
        w = d[["High", "Low"]].resample("W").agg({"High": "max", "Low": "min"}).dropna()
        if len(w) >= 2:
            ekle(w["High"].iloc[-2], "geçen haftanın zirvesi", 0.5, "hafta")
            ekle(w["Low"].iloc[-2], "geçen haftanın dibi", 0.5, "hafta")
    except Exception:
        pass
    fib = fibonacci(d)
    if fib:
        for r in (0.382, 0.5, 0.618):
            ekle(fib["seviye"][r], f"Fibonacci %{r * 100:.1f}", 0.4, "fibonacci")
    for tc in (ha.guvenli(lambda: trend_cizgileri(d)) or []):
        if not tc["kirildi"]:
            ekle(tc["bugun"], f"{tc['ad']} ({tc['temas']} temas)", 1.3, "trend çizgisi")
    adim = ks_yuvarlak_adim(fiyat)
    alt_y = math.floor(fiyat / adim) * adim
    for p in (alt_y, alt_y + adim):
        ekle(round(p, 6), "yuvarlak sayı (psikolojik seviye)", 0.3, "yuvarlak")
    return out


def ks_kumele(adaylar, tol):
    kume = []
    for p, ad, w, tur in sorted(adaylar, key=lambda u: u[0]):
        if kume:
            uy = kume[-1]
            m = sum(u[0] * u[2] for u in uy) / sum(u[2] for u in uy)
            if abs(p - m) <= tol:
                uy.append((p, ad, w, tur))
                continue
        kume.append([(p, ad, w, tur)])
    return kume



def trend_cizgileri(d, bakis=250, n=6):
    """Çapraz trend çizgileri: büyük tepeleri birleştiren DÜŞEN direnç ve büyük dipleri birleştiren YÜKSELEN destek.
    Model: tepe i ve j'den geçen doğru y(t) = y_i + (y_j − y_i)·(t − i)/(j − i). Geçerli sayılması için i'den bugüne kadar
    hiçbir kapanış doğrunun 0,3 ATR'den fazla öbür tarafına geçmemeli (son 10 mum hariç: kırılım olabilir).
    Puan = doğruya 0,5 ATR yakın tepe/dip sayısı (temas), eşitlikte daha uzun çizgi. Dönüş: [{ad, bugun, temas, kirildi, t0, y0, t1, y1}]"""
    x = d.tail(bakis)
    if len(x) < 80:
        return []
    a = float(x["ATR"].iloc[-1]) if pd.notna(x["ATR"].iloc[-1]) else float(x["Close"].iloc[-1]) * 0.02
    ph, pl = swing_noktalari(x, n)
    c = x["Close"].values.astype(float)
    son = len(x) - 1
    out = []
    for seri, yon, ad in ((ph, -1, "düşen trend çizgisi (direnç)"), (pl, 1, "yükselen trend çizgisi (destek)")):
        nok = [(x.index.get_loc(t), float(v)) for t, v in seri.items() if x.index.get_loc(t) <= son - 10]
        en = None
        for i in range(len(nok)):
            for j in range(i + 1, len(nok)):
                (xi, yi), (xj, yj) = nok[i], nok[j]
                if xj - xi < 15 or (yon < 0 and yj >= yi) or (yon > 0 and yj <= yi):
                    continue
                eg = (yj - yi) / (xj - xi)
                cizgi = yi + eg * (np.arange(xi, son + 1) - xi)
                ara = c[xi:son + 1 - 10] - cizgi[:len(c[xi:son + 1 - 10])]
                if (yon < 0 and (ara > 0.3 * a).any()) or (yon > 0 and (ara < -0.3 * a).any()):
                    continue
                temas = sum(1 for xk, yk in nok if xk >= xi and abs(yk - (yi + eg * (xk - xi))) <= 0.5 * a)
                skor = (temas, xj - xi)
                if en is None or skor > en[0]:
                    en = (skor, xi, yi, eg)
        if en and en[0][0] >= 2:
            _, xi, yi, eg = en
            bugun = yi + eg * (son - xi)
            kir = (c[-1] > bugun + 0.3 * a) if yon < 0 else (c[-1] < bugun - 0.3 * a)
            out.append({"ad": ad, "yon": yon, "bugun": float(bugun), "temas": en[0][0], "kirildi": bool(kir),
                        "t0": x.index[xi], "y0": float(yi), "t1": x.index[son], "y1": float(bugun)})
    return out


def keskin_seviyeler(d, a=None, fiyat=None, kumeler=None, ufuk=None, min_olas=None, maks_atr=None):
    """Dar ve bu vadede ULAŞILABİLİR alım/satım bölgeleri. Dönüş: al/sat (en fazla 2'şer bölge), uzak güçlü seviyeler, tüm bölgeler."""
    ufuk = int(ufuk or KS_AYAR["ufuk"])
    min_olas = float(min_olas if min_olas is not None else KS_AYAR["min_olas"])
    maks_atr = float(maks_atr or KS_AYAR["maks_atr"])
    s = d.iloc[-1]
    fiyat = float(fiyat if fiyat is not None else s["Close"])
    if a is None:
        a = float(s["ATR"]) if pd.notna(s["ATR"]) and s["ATR"] > 0 else fiyat * 0.02
    if kumeler is None:
        ph, pl = swing_noktalari(d.tail(250))
        kumeler = seviye_kumele(list(ph.values) + list(pl.values), 0.8 * a)
    sigma, dag = ks_sigma(d), ks_dagilim(d, ufuk)
    hw = max(min(0.25 * a, 0.0075 * fiyat), 0.001 * fiyat)
    bolgeler = []
    for uy in ks_kumele(ks_adaylar(d, a, fiyat, kumeler), 0.35 * a):
        tw = sum(u[2] for u in uy)
        m = sum(u[0] * u[2] for u in uy) / tw
        turler = sorted({u[3] for u in uy})
        kaynak = []
        for u in sorted(uy, key=lambda u: -u[2]):
            if u[1] not in kaynak:
                kaynak.append(u[1])
        p, pm, pe = ks_olasilik(m, fiyat, sigma, ufuk, dag)
        mes = (m - fiyat) / a
        gercek = [u for u in uy if u[3] in ("tepe/dip", "yakın tepe/dip", "ortalama", "VWAP", "kırılım", "hafta", "trend çizgisi")]
        capa = max(gercek, key=lambda u: u[2]) if gercek else None
        bolgeler.append({"merkez": m, "alt": m - hw, "ust": m + hw, "skor": tw + 0.3 * (len(turler) - 1),
                         "kaynaklar": kaynak, "turler": turler, "olas": p, "olas_model": pm, "olas_emp": pe,
                         "mesafe_atr": mes, "mesafe_pct": (m / fiyat - 1) * 100, "rol": "destek" if m < fiyat else "direnç",
                         "temas": sum(1 for u in uy if u[3] in ("tepe/dip", "yakın tepe/dip")),
                         "ulasilir": abs(mes) <= maks_atr and p >= min_olas,
                         "capa": capa[0] if capa else m, "capa_ad": capa[1] if capa else None})

    def sec(liste, yon):
        ul = [z for z in liste if z["ulasilir"] and z["skor"] >= 1.0]
        if not ul:
            return []
        bir = max(ul, key=lambda z: z["skor"] * z["olas"])
        daha = [z for z in liste if z["skor"] >= 1.0 and
                (z["merkez"] < bir["merkez"] - 0.5 * a if yon < 0 else z["merkez"] > bir["merkez"] + 0.5 * a)]
        guclu = [z for z in daha if z["skor"] >= 1.5] or daha
        iki = min(guclu, key=lambda z: abs(z["merkez"] - fiyat)) if guclu else None
        return [bir] + ([iki] if iki else [])

    destekler = [z for z in bolgeler if z["rol"] == "destek"]
    direncler = [z for z in bolgeler if z["rol"] == "direnç"]
    al, sat = sec(destekler, -1), sec(direncler, 1)
    secili = {id(z) for z in al + sat}
    uzak_al = sorted([z for z in destekler if not z["ulasilir"] and z["skor"] >= 2.0 and id(z) not in secili], key=lambda z: -z["merkez"])[:2]
    uzak_sat = sorted([z for z in direncler if not z["ulasilir"] and z["skor"] >= 2.0 and id(z) not in secili], key=lambda z: z["merkez"])[:2]
    return {"al": al, "sat": sat, "uzak_al": uzak_al, "uzak_sat": uzak_sat, "tum": bolgeler, "ufuk": ufuk,
            "min_olas": min_olas, "maks_atr": maks_atr, "sigma": sigma, "hw": hw, "fiyat": fiyat, "atr": a,
            "ampirik": dag is not None}


def ks_plan(motor, yon=1):
    """Keskin bölgelerden Decimal işlem planı. yon=+1 uzun (alım), -1 kısa (açığa satış / VİOP short)."""
    if not motor:
        return None
    f, a = dc(motor["fiyat"]), dc(motor["atr"])
    giris_l, karsi = (motor["al"], motor["sat"]) if yon > 0 else (motor["sat"], motor["al"])
    if not giris_l:
        return None
    z = giris_l[0]
    alt, ust, mer = dc(z["alt"]), dc(z["ust"]), dc(z["merkez"])
    giris = f if alt <= f <= ust else mer
    if yon > 0:
        stop = min(alt - Dc("0.5") * a, mer - a)
        risk = giris - stop
        hedefler = [dc(k["merkez"]) for k in karsi if dc(k["merkez"]) > giris + Dc("0.25") * a]
    else:
        stop = max(ust + Dc("0.5") * a, mer + a)
        risk = stop - giris
        hedefler = [dc(k["merkez"]) for k in karsi if dc(k["merkez"]) < giris - Dc("0.25") * a]
    if risk <= 0:
        return None
    h1 = hedefler[0] if hedefler else giris + yon * 2 * risk
    h2 = hedefler[1] if len(hedefler) > 1 else None
    odul = (h1 - giris) * yon
    return {"yon": yon, "bolge": z, "alt": alt, "ust": ust, "giris": giris, "stop": stop, "hedef1": h1, "hedef2": h2,
            "risk": risk, "rr": (odul / risk) if risk > 0 else Dc("0"), "hedef_teknik": bool(hedefler),
            "risk_pct": risk / giris * 100, "simdi": alt <= f <= ust, "olas": z["olas"]}


def ks_kaynak_metni(z, n=3):
    k = z["kaynaklar"][:n]
    return ", ".join(k) + (f" (+{len(z['kaynaklar']) - n})" if len(z["kaynaklar"]) > n else "")


def ks_olas_metni(z, ufuk):
    return f"%{z['olas'] * 100:.0f}"


def keskin_goster(d, an, plan, gun, para):
    """'Keskin Seviyeler' sekmesi."""
    mt = an.get("keskin")
    if not mt:
        st.info("Keskin seviye motoru bu sembol için çalışamadı (veri yetersiz olabilir).")
        return
    f, a, u = mt["fiyat"], mt["atr"], mt["ufuk"]
    st.markdown(f"**Neden değişti?** Eski yöntem destek-direnci son 1 yılın en çok test edilen tepe/diplerinden seçiyordu. "
                f"Fiyattan uzaklığa ve oraya inme ihtimaline bakmadığı için aylar önceki bir dip, şu anki fiyatın çok altında "
                f"'alım bölgesi' olarak çıkabiliyordu. Yeni motor **birkaç farklı yöntemin aynı fiyatta kesiştiği** dar bölgeleri arar "
                f"ve yalnızca **{u} iş günü içinde fiyatın oraya gelme olasılığı en az %{mt['min_olas'] * 100:.0f}** olan, "
                f"fiyattan en fazla **{mt['maks_atr']:g} ATR** uzaktaki bölgeleri plana alır.")
    st.caption(f"Bölge genişliği: ±{fp(mt['hw'])} {para} (fiyatın %{mt['hw'] / f * 100:.2f}'i). Olasılık: "
               + ("son ~2 yılın gerçek fiyat hareketinden (ampirik)." if mt["ampirik"] else "oynaklık modelinden (veri kısa olduğu için).")
               + " Vadeyi ve eşiği soldaki çubuktan değiştirebilirsin.")

    def tablo_(liste, rol):
        satir = []
        for i, z in enumerate(liste):
            satir.append({"": ("1. (ana)" if i == 0 else "2." if z["ulasilir"] else "2. (kırılırsa sonraki durak)"), "Bölge": f"{fp(z['alt'])} – {fp(z['ust'])}",
                          "Uzaklık": f"%{z['mesafe_pct']:+.1f} ({abs(z['mesafe_atr']):.1f} ATR)",
                          f"{u} günde gelme olasılığı": f"%{z['olas'] * 100:.0f}" + ("" if z["ulasilir"] else " (düşük)"),
                          "Güç puanı": f"{z['skor']:.1f}", "Kesişen kaynaklar": ks_kaynak_metni(z, 4)})
        return pd.DataFrame(satir)

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**🟢 Alım bölgeleri (destek)**")
        if mt["al"]:
            st.dataframe(tablo_(mt["al"], "al"), hide_index=True, use_container_width=True)
        else:
            st.warning(f"Bu vadede ({u} gün) fiyatın inmesi gerçekçi olan güçlü bir destek yok. Fiyat ortalamalardan çok uzaklaşmış "
                       "olabilir: ya geri çekilmeyi beklemek ya da kırılım/devam planı (aşağıdaki direnç üstü kapanış) daha mantıklı.")
    with c2:
        st.markdown("**🔴 Satış / kâr alma bölgeleri (direnç)**")
        if mt["sat"]:
            st.dataframe(tablo_(mt["sat"], "sat"), hide_index=True, use_container_width=True)
        else:
            st.info(f"Bu vadede ulaşılabilir direnç yok: üstte yakın engel görünmüyor, kâr almak için izleyen stop kullanılır"
                    + (f" ({fp(plan['izleyen'])})." if plan else "."))
    uz = [("Destek", z) for z in mt["uzak_al"]] + [("Direnç", z) for z in mt["uzak_sat"]]
    if uz:
        st.markdown("**Plana alınmayan uzak seviyeler (bilgi amaçlı)**")
        st.dataframe(pd.DataFrame([(r, fp(z["merkez"]), f"%{z['mesafe_pct']:+.1f}", f"{abs(z['mesafe_atr']):.1f} ATR",
                                    f"%{z['olas'] * 100:.0f}", ks_kaynak_metni(z, 2)) for r, z in uz],
                                  columns=["Rol", "Seviye", "Uzaklık", "ATR", f"{u} günde gelme olasılığı", "Neden güçlü?"]),
                     hide_index=True, use_container_width=True)
        st.caption("Bu seviyeler güçlü olabilir ama bu vadede oraya gelme ihtimali düşük. Örneğin fiyat oraya ancak sert bir satışla iner; "
                   "o durumda tablo zaten değişmiş olur. Bu yüzden 'oradan al' demek gerçekçi değil.")

    st.caption("Bu bölgelerden çıkan AL / SAT / ÇIK planı 'Karar' sekmesinde, bölgeler 'Grafik' sekmesinde şerit olarak gösterilir.")
    with st.expander("Tüm aday bölgeler (ham liste)"):
        st.dataframe(pd.DataFrame([(z["rol"], fp(z["merkez"]), f"%{z['mesafe_pct']:+.1f}", f"{z['skor']:.1f}", f"%{z['olas'] * 100:.0f}",
                                    "Evet" if z["ulasilir"] else "Hayır", ks_kaynak_metni(z, 5))
                                   for z in sorted(mt["tum"], key=lambda z: -z["merkez"])],
                                  columns=["Rol", "Merkez", "Uzaklık", "Güç", "Olasılık", "Ulaşılabilir", "Kaynaklar"]),
                     hide_index=True, use_container_width=True)
    st.caption("Olasılık, fiyatın bölgeye DOKUNMA olasılığıdır; orada döneceği anlamına gelmez. Haber/bilanço günlerinde sapabilir.")


# ======================= VİOP (pay vadeli) =======================
# Pay vadeli sözleşme: 1 kontrat = 100 adet pay, fiziki teslimat, vade = ayın son iş günü (Borsa İstanbul).
# Teorik vadeli fiyat: F = S × (1 + r × t/365) − beklenen temettü           (r: TL faiz, t: vadeye kalan gün)
# Kaldıraç = 1 / teminat oranı ; Teminat üzerindeki günlük oynaklık ≈ ATR% × kaldıraç
# Kontrat sayısı = floor( sermaye × risk% / (|giriş − stop| × 100) )  ;  gereken teminat = kontrat × 100 × F × teminat%
# Endeks hedge (BIST30 vadeli, 1 kontrat ≈ XU030 × 10 TL): kontrat ≈ pozisyon değeri × β / (XU030 × 10)
VIOP_PY = {  # piyasa yapıcılı (en likit) pay vadeli dayanak varlıkları, Borsa İstanbul (Aralık 2026). Liste değişebilir.
    "Grup 1": "AKBNK ASELS ASTOR BIMAS EKGYO EREGL GARAN ISCTR KCHOL SAHOL SASA THYAO TRALT TUPRS YKBNK",
    "Grup 2": "AEFES GUBRF HALKB KRDMD MGROS PETKM PGSUS SISE TAVHL TCELL TOASO TRMET TTKOM VAKBN",
    "Grup 3": "AKSEN ALARK ARCLK BRSAN CIMSA DOAS DOHOL ENJSA ENKAI FROTO HEKTS ODAS OYAKC SOKM TKFEN TSKB ULKER VESTL",
}
VIOP_LIKIT = {k: g for g, s in VIOP_PY.items() for k in s.split()}


def viop_vade(bugun=None):
    """En yakın pay vadeli vadesi: ayın son iş günü (resmi tatiller hesaba katılmaz). Dönüş: (tarih, kalan takvim günü)."""
    bugun = bugun or (datetime.now(timezone.utc) + timedelta(hours=3)).date()

    def son_is(y, m):
        g = date(y + (m == 12), m % 12 + 1, 1) - timedelta(days=1)
        while g.weekday() >= 5:
            g -= timedelta(days=1)
        return g
    v = son_is(bugun.year, bugun.month)
    if v <= bugun:
        y, m = (bugun.year + 1, 1) if bugun.month == 12 else (bugun.year, bugun.month + 1)
        v = son_is(y, m)
    return v, (v - bugun).days


def viop_teorik(S, r_yillik, gun, temettu=Dc("0")):
    return S * (1 + r_yillik * Dc(gun) / Dc(365)) - temettu


def viop_degerlendir(d, an, haf, teminat):
    """VİOP'ta yönlü işlem mantıklı mı? Kural tabanlı karar + gerekçeler. Olasılık ya da garanti VERMEZ."""
    ana, kisa = ana_trend_oku(d, haf), kisa_vade_oku(d)
    s = d.iloc[-1]
    adx_ = float(s["ADX"]) if pd.notna(s["ADX"]) else 0.0
    mt = an.get("keskin")
    lng, sht = ks_plan(mt, 1), ks_plan(mt, -1)
    kald = 1 / teminat
    atrp = float(s["ATR"] / s["Close"])
    oyn = atrp * kald                        # teminatın günlük ortalama dalgalanması
    neden, yon, karar = [], 0, ""
    neden.append(("+" if ana["yon"] != 0 else "-", f"Ana yön: {ana['ad']}"))
    neden.append(("+" if adx_ >= 20 else "-", f"ADX {adx_:.0f}: " + ("trend var, kaldıraç yön avantajıyla kullanılabilir" if adx_ >= 20
                                                               else "trend zayıf; yatay piyasada kaldıraç stopları sık tetikler")))
    neden.append(("+" if oyn <= 0.25 else "-", f"Günlük ortalama hareket fiyatın %{atrp * 100:.1f}'i; {kald:.1f}x kaldıraçla teminatın "
                                               f"günde ~%{oyn * 100:.0f}'i oynar" + (" (yüksek)" if oyn > 0.25 else "")))
    if ana["yon"] == 0 or adx_ < 20:
        karar = "UYGUN DEĞİL"
        acik = "Yön net değil ya da trend zayıf. Kaldıraçlı vadeli işlem, yönü belirsiz piyasada en çok zarar ettiren kurulumdur. Spot ya da bekleme daha mantıklı."
    elif ana["yon"] > 0:
        yon, p_ = 1, lng
        if p_ is None:
            karar, acik = "BEKLE", "Ana yön yukarı ama ulaşılabilir bir alım bölgesi yok (fiyat uzamış). Geri çekilme ya da kırılım onayı beklenmeli."
        elif kisa["ad"] == "ISINMIŞ":
            karar, acik = "BEKLE", f"Ana yön yukarı ama kısa vadede ısınmış (RSI yüksek). Long için {fp(p_['alt'])}–{fp(p_['ust'])} bölgesine geri çekilme beklenmeli."
        elif p_["rr"] < Dc("1.5"):
            karar, acik = "BEKLE", f"Ana yön yukarı ama risk/ödül {fp(p_['rr'])}: kaldıraçlı işlem için zayıf."
        else:
            karar, acik = "LONG MANTIKLI OLABİLİR", ("Ana yön yukarı, trend güçlü ve ulaşılabilir bir alım bölgesi var. VİOP long, spota göre daha az "
                                                     "sermaye bağlar; ama aynı hareket teminat üzerinden kaldıraç kadar büyür.")
    else:
        yon, p_ = -1, sht
        if p_ is None:
            karar, acik = "BEKLE", "Ana yön aşağı ama ulaşılabilir bir satış (direnç) bölgesi yok. Tepki yükselişi ya da destek kırılımı beklenmeli."
        elif kisa["ad"] == "AŞIRI SATILMIŞ":
            karar, acik = "BEKLE", f"Ana yön aşağı ama kısa vadede aşırı satılmış: short için {fp(p_['alt'])}–{fp(p_['ust'])} bölgesine tepki beklenmeli."
        elif p_["rr"] < Dc("1.5"):
            karar, acik = "BEKLE", f"Ana yön aşağı ama risk/ödül {fp(p_['rr'])}: kaldıraçlı short için zayıf."
        else:
            karar, acik = "SHORT MANTIKLI OLABİLİR", ("Ana yön aşağı, trend güçlü ve ulaşılabilir bir direnç bölgesi var. Spotta açığa satış çoğu bireysel "
                                                      "yatırımcı için pratik değildir; düşüş yönlü işlem VİOP kısa pozisyonla yapılabilir.")
    if karar.endswith("OLABİLİR") and oyn > 0.35:
        karar, acik = "DİKKAT: ÇOK OYNAK", acik + f" Ancak {kald:.1f}x kaldıraçta teminat günde ~%{oyn * 100:.0f} oynuyor; teminat oranını yükselt ya da kontrat sayısını küçült."
    return {"karar": karar, "acik": acik, "neden": neden, "yon": yon, "lng": lng, "sht": sht, "ana": ana, "kisa": kisa,
            "kald": kald, "oyn": oyn, "adx": adx_}


def viop_beta(hist, xu):
    if xu is None or len(xu) == 0:
        return None
    try:
        a_ = hist["Close"].copy()
        b_ = xu["Close"].copy()
        a_.index = pd.to_datetime(a_.index).tz_localize(None).normalize()
        b_.index = pd.to_datetime(b_.index).tz_localize(None).normalize()
        df = pd.concat([a_, b_], axis=1, join="inner").dropna().tail(251).pct_change().dropna()
        if len(df) < 120:
            return None
        return float(df.iloc[:, 0].cov(df.iloc[:, 1]) / df.iloc[:, 1].var()), float(b_.iloc[-1])
    except Exception:
        return None


def viop_goster(d, an, haf, sembol, para, hist):
    """'VİOP' sekmesi."""
    if not sembol.endswith(".IS"):
        st.info("VİOP (Borsa İstanbul Vadeli İşlem ve Opsiyon Piyasası) yalnızca BIST hisseleri için geçerlidir. Sembolün sonu .IS olmalı.")
        return
    if an is None or not an.get("keskin"):
        st.info("VİOP değerlendirmesi için en az ~60 günlük veri gerekir.")
        return
    kod = sembol[:-3]
    grup = VIOP_LIKIT.get(kod)
    if grup:
        st.success(f"**{kod}** için pay vadeli sözleşme var ve piyasa yapıcılı likit listede (**{grup}**). Sözleşme kodu biçimi: F_{kod}AAYY.")
        devam = True
    else:
        st.warning(f"**{kod}** piyasa yapıcılı likit 47 hisse listesinde değil. VİOP'ta 140'tan fazla pay vadeli sözleşme var; bu hissenin de olabilir "
                   "ama işlem hacmi düşük olabilir (alış-satış farkı geniş, emir dolmayabilir). Aracı kurumunun ekranından kontrol et.")
        devam = st.checkbox("Bu hissenin VİOP sözleşmesi olduğunu kontrol ettim, değerlendirmeyi göster", value=False, key=f"viop_var_{kod}")
    if not devam:
        return

    vtarih, vgun = viop_vade()
    st.markdown("**Ayarlar** (aracı kurumundaki güncel değerleri gir)")
    c1, c2, c3, c4 = st.columns(4)
    teminat = c1.number_input("Başlangıç teminatı (% sözleşme değeri)", 3.0, 60.0, 15.0, step=1.0, key="viop_tem") / 100
    faiz = c2.number_input("TL faiz (yıllık %)", 0.0, 100.0, 36.0, step=0.5, key="viop_faiz",
                           help="Teorik vadeli fiyat için. TCMB politika faizi ya da TLREF kullanılabilir; değişince güncelle.")
    gun_ = c3.number_input("Vadeye kalan gün", 1, 120, int(vgun), key="viop_gun", help=f"En yakın vade (ayın son iş günü): {vtarih:%d.%m.%Y}")
    tem_ = c4.number_input("Vadeye kadar beklenen temettü (pay başı)", 0.0, 10000.0, 0.0, key="viop_temettu")
    c5, c6, c7 = st.columns(3)
    sermaye = c5.number_input("VİOP'a ayırdığın sermaye (TL)", 1000.0, 1e9, 100000.0, step=1000.0, key="viop_serm")
    risk_y = c6.number_input("İşlem başına risk (%)", 0.1, 5.0, 1.0, step=0.1, key="viop_risk")
    f_piy = c7.number_input("Ekrandaki vadeli fiyat (isteğe bağlı, 0 = yok)", 0.0, 1e7, 0.0, key="viop_fpiy")

    v = viop_degerlendir(d, an, haf, teminat)
    S = dc(an["fiyat"])
    F = viop_teorik(S, dc(faiz) / 100, int(gun_), dc(tem_))
    fark = F / S                                   # spot seviyeleri vadeliye çevirme çarpanı (yaklaşık)
    renk = st.success if v["karar"].endswith("OLABİLİR") else st.warning if v["karar"] in ("BEKLE", "DİKKAT: ÇOK OYNAK") else st.error
    renk(f"**VİOP KARARI: {v['karar']}**  \n{v['acik']}")
    for i_, m_ in v["neden"]:
        st.write(("🟢 " if i_ == "+" else "🔴 ") + m_)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Spot", fp(S))
    m2.metric("Teorik vadeli", fp(F), f"baz +%{fp((F / S - 1) * 100)}", delta_color="off")
    m3.metric("Kaldıraç", f"{v['kald']:.1f}x")
    m4.metric("1 kontrat teminatı", f"{fp(F * 100 * dc(teminat))} TL", f"sözleşme değeri {fp(F * 100)}", delta_color="off")
    if f_piy > 0:
        sap = (dc(f_piy) / F - 1) * 100
        st.write(f"Ekrandaki vadeli fiyat teorik değerden **%{fp(sap)}** {'yukarıda' if sap > 0 else 'aşağıda'}. "
                 + ("Fark küçük: fiyatlama normal." if abs(sap) < 1 else
                    "Fark büyük: piyasa ya temettü/haber fiyatlıyor ya da likidite zayıf. Faiz ve temettü girdisini kontrol et."))

    p_ = v["lng"] if v["yon"] > 0 else v["sht"] if v["yon"] < 0 else None
    if p_ is not None:
        yon_ad = "LONG (alım)" if p_["yon"] > 0 else "SHORT (satım)"
        per = abs(p_["giris"] - p_["stop"]) * 100
        risk_tl = dc(sermaye) * dc(risk_y) / 100
        kontrat = int(risk_tl / per) if per > 0 else 0
        tem_bir = p_["giris"] * fark * 100 * dc(teminat)
        maks_k = int(dc(sermaye) * Dc("0.5") / tem_bir) if tem_bir > 0 else 0       # teminatın en fazla yarısı kullanılsın
        sinir = kontrat > maks_k
        kontrat = min(kontrat, maks_k)
        st.markdown(f"**{yon_ad} planı** (seviyeler spot fiyattır; vadeli ekranında yaklaşık karşılığı parantez içinde)")
        cv = lambda x: f"{fp(x)} (≈{fp(x * fark)})"
        tablo = [("Giriş bölgesi", f"{cv(p_['alt'])} – {cv(p_['ust'])}", "Şu an bölgede" if p_["simdi"] else
                  f"{KS_AYAR['ufuk']} günde gelme olasılığı ~%{p_['olas'] * 100:.0f}"),
                 ("Zarar kes (stop)", cv(p_["stop"]), "Günlük kapanış bu seviyenin " + ("altına" if p_["yon"] > 0 else "üstüne") + " geçerse çık"),
                 ("Hedef 1", cv(p_["hedef1"]), "Teknik seviye" if p_["hedef_teknik"] else "2R (teknik seviye yok)")]
        if p_["hedef2"] is not None:
            tablo.append(("Hedef 2", cv(p_["hedef2"]), "Hedef 1 aşılırsa"))
        st.dataframe(pd.DataFrame(tablo, columns=["", "Seviye", "Not"]), hide_index=True, use_container_width=True)
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Kontrat sayısı", f"{kontrat}", "teminat sınırına takıldı" if sinir else f"risk {fp(risk_tl)} TL", delta_color="off")
        k2.metric("Gereken teminat", f"{fp(tem_bir * kontrat)} TL")
        k3.metric("Stop'ta kayıp", f"-{fp(per * kontrat)} TL")
        k4.metric("Hedef 1'de kazanç", f"+{fp(abs(p_['hedef1'] - p_['giris']) * 100 * kontrat)} TL", f"R/Ö {fp(p_['rr'])}", delta_color="off")
        if kontrat == 0:
            st.warning("Bu risk bütçesiyle 1 kontrat bile fazla: stop mesafesi × 100 adet, izin verdiğin kayıptan büyük. Ya sermaye/risk yükselt ya da işlem yapma.")
        tem_kayip = (per / 100) / (p_["giris"] * dc(teminat)) * 100
        st.write(f"Stop'a gidilirse kontrat başına kayıp, teminatın **%{fp(tem_kayip)}**'i. "
                 + ("Bu oran yüksek: teminat tamamlama çağrısı riski var." if tem_kayip > 50 else ""))
    st.markdown("**Elindeki hisseyi korumak (hedge)**")
    pf = ha.guvenli(a3_portfoy_oku)
    adet = 0.0
    if pf is not None and not pf.empty:
        adet = float(pf.loc[pf["sembol"].astype(str).str.upper() == sembol.upper(), "adet"].fillna(0).sum())
    if adet >= 100:
        n_h = int(adet // 100)
        if v["ana"]["yon"] < 0 or v["kisa"]["ad"] in ("İVME AŞAĞI", "ISINMIŞ"):
            st.write(f"Portföyünde **{adet:,.0f} adet {kod}** var. Satmadan korumak istersen **{n_h} kontrat short** (≈{n_h * 100} adet) "
                     "düşüşte spot zararını büyük ölçüde dengeler; yükselişte de kazancı aynı ölçüde sınırlar.")
        else:
            st.write(f"Portföyünde **{adet:,.0f} adet {kod}** var. Ana yön ve kısa vade şu an koruma gerektiren bir tablo göstermiyor; "
                     f"gerekirse {n_h} kontrat short tam koruma sağlar.")
    else:
        st.write("Portföy sekmesinde bu hisseden en az 100 adet yok; birebir pay vadeli koruma hesaplanmadı.")
    bx = viop_beta(hist, benchmark_yukle("XU030.IS"))
    if bx:
        beta, xu = bx
        deger = st.number_input("Endeks vadeli ile korunacak pozisyon değeri (TL)", 0.0, 1e10, float(adet * float(S)) if adet else 100000.0,
                                step=10000.0, key="viop_hdeger")
        n_e = deger * beta / (xu * 10) if xu > 0 else 0
        st.write(f"{kod}'in BIST30'a göre betası **{beta:.2f}**. BIST30 endeks vadelisinde 1 kontrat ≈ {xu * 10:,.0f} TL. "
                 f"{deger:,.0f} TL'lik pozisyonu endeks vadeli ile korumak için ≈ **{n_e:.1f} kontrat short** gerekir "
                 "(hisseye özgü riski korumaz, yalnızca piyasa riskini).")
    st.warning("VİOP kaldıraçlıdır: kayıp yatırdığın teminatı aşabilir. Pozisyonlar her gün uzlaşma fiyatıyla değerlenir; teminat sürdürme seviyesinin altına "
               "inerse tamamlama çağrısı gelir, karşılanmazsa pozisyon kapatılır. Pay vadelinin vade sonu fiziki teslimatlıdır (short taşıyan pay teslim eder). "
               "Liste ve teminat oranları değişebilir; aracı kurumundan doğrula. Bu bölüm kural tabanlı mekanik okumadır.")


# ======================= TARAYICI & PİYASA GENİŞLİĞİ =======================
# RS puanı = 0,4·r(63g) + 0,2·r(126g) + 0,2·r(189g) + 0,2·r(252g) → evren içinde yüzdelik sıra (1–99)
# Genişlik = SMA200 üstündeki hisse sayısı / toplam ; yeni 52H zirve: kapanış ≥ 252g en yüksek × 0,98
@st.cache_data(ttl=3600, show_spinner="Tarayıcı verisi çekiliyor (ilk sefer 1-2 dakika sürebilir)...")
def tr_veri(semboller):
    out = {}
    try:
        df = yf.download(list(semboller), period="2y", auto_adjust=True, group_by="ticker", threads=True, progress=False)
    except Exception:
        return out
    for s in semboller:
        try:
            x = df[s] if isinstance(df.columns, pd.MultiIndex) else df
            x = x[["Open", "High", "Low", "Close", "Volume"]].dropna(subset=["Close"])
            if len(x) >= 210:
                out[s] = x
        except Exception:
            continue
    return out


def tr_satir(sembol, h):
    d = gostergeler(h)
    s = d.iloc[-1]
    c = d["Close"]
    f = float(s["Close"])
    r = lambda n: float(c.iloc[-1] / c.iloc[-n - 1] - 1) if len(c) > n else np.nan
    y52 = float(d["High"].tail(252).max())
    d52 = float(d["Low"].tail(252).min())
    trend = 1 if (f > s["SMA200"] and s["SMA50"] > s["SMA200"]) else -1 if (f < s["SMA200"] and s["SMA50"] < s["SMA200"]) else 0
    ev = weinstein_evresi(d)
    mt = ha.guvenli(lambda: keskin_seviyeler(d))
    pl = ks_plan(mt, 1) if mt else None
    a = float(s["ATR"])
    uzama = (f - float(s["SMA20"])) / a if a > 0 else 0
    kod = sembol[:-3] if sembol.endswith(".IS") else sembol
    viop = kod in VIOP_LIKIT
    if trend > 0 and pl and pl["rr"] >= 2:
        kur = "Trend + gerçekçi alım bölgesi"
    elif trend > 0 and f >= 0.97 * y52:
        kur = "Zirve kırılımı eşiğinde"
    elif trend > 0 and (uzama > 3 or not pl):
        kur = "Uzamış (geri çekilme bekle)"
    elif trend > 0:
        kur = "Trend yukarı, R/Ö zayıf (bekle)"
    elif trend < 0:
        kur = "Düşüş trendi" + (" (VİOP short adayı)" if viop and pd.notna(s["ADX"]) and s["ADX"] >= 20 else "")
    else:
        kur = "Yatay / net değil"
    return {"Sembol": kod, "Fiyat": f, "Trend": {1: "🟢 Yukarı", -1: "🔴 Aşağı", 0: "⚪ Karışık"}[trend], "_trend": trend,
            "Evre": ev["ad"] if ev else "—", "_evre": ev["no"] if ev else None,
            "52H zirveye uzaklık %": (f / y52 - 1) * 100, "_ust200": f > s["SMA200"], "_ust50": f > s["SMA50"],
            "_yeni_zirve": f >= 0.98 * y52, "_yeni_dip": f <= 1.02 * d52,
            "_rs": 0.4 * r(63) + 0.2 * r(126) + 0.2 * r(189) + 0.2 * r(252), "3 ay %": r(63) * 100,
            "ATR %": a / f * 100, "RSI": float(s["RSI"]),
            "Alım bölgesi": f"{fp(pl['alt'])}–{fp(pl['ust'])}" if pl else "yok (bu vadede)",
            f"Gelme olas.": f"%{pl['olas'] * 100:.0f}" if pl else "—", "R/Ö": float(pl["rr"]) if pl else np.nan,
            "VİOP": "Var" if viop else "—", "Kurulum": kur}


def tarayici_goster():
    """'Tarayıcı' sekmesi: hisse evreni üzerinde kural filtreleri + piyasa genişliği."""
    st.markdown("Birden çok hisseyi aynı kurallarla tarar: trend, evre, 52 hafta zirvesine uzaklık, göreceli güç (RS) sırası, "
                "**ulaşılabilir** alım bölgesi ve VİOP uygunluğu. Varsayılan evren: VİOP'ta piyasa yapıcılı 47 likit hisse.")
    vars_ = " ".join(VIOP_PY.values())
    metin = st.text_area("Taranacak hisseler (BIST kodları, boşlukla ayır; ABD için tam sembol yaz)", vars_, height=90, key="tr_liste")
    kodlar = []
    for k in re.split(r"[\s,;]+", metin.strip().upper()):
        if k:
            kodlar.append(k if ("." in k or "-" in k or "^" in k or not re.fullmatch(r"[A-Z0-9]{4,6}", k)) else k + ".IS")
    kodlar = tuple(dict.fromkeys(kodlar))[:120]
    if not st.toggle("Taramayı çalıştır", value=False, key="tr_calis"):
        st.caption("Çok sayıda hisse indirileceği için tarama elle başlatılır. Sonuç 1 saat önbellekte tutulur.")
        return
    veri = tr_veri(kodlar)
    if not veri:
        st.error("Veri alınamadı. İnternet bağlantısını ya da sembolleri kontrol et.")
        return
    satir = []
    for s, h in veri.items():
        r_ = ha.guvenli(lambda s=s, h=h: tr_satir(s, h))
        if r_:
            satir.append(r_)
    if not satir:
        st.error("Hiçbir hisse için yeterli veri (en az ~210 gün) yok.")
        return
    df = pd.DataFrame(satir)
    df["RS sırası"] = (df["_rs"].rank(pct=True) * 98 + 1).round().astype("Int64")
    n = len(df)
    ust200, ust50 = df["_ust200"].mean() * 100, df["_ust50"].mean() * 100
    yz, yd = int(df["_yeni_zirve"].sum()), int(df["_yeni_dip"].sum())
    st.subheader("Piyasa genişliği (bu evrende)")
    g1, g2, g3, g4 = st.columns(4)
    g1.metric("200g ort. üstünde", f"%{ust200:.0f}")
    g2.metric("50g ort. üstünde", f"%{ust50:.0f}")
    g3.metric("52H zirveye yakın", f"{yz}/{n}")
    g4.metric("52H dibe yakın", f"{yd}/{n}")
    if ust200 >= 60 and ust50 >= 50:
        st.success("Genişlik sağlıklı: hisselerin çoğu yükseliş trendinde. Yeni alımlar için piyasa zemini destekleyici.")
    elif ust200 < 40:
        st.error("Genişlik zayıf: hisselerin çoğu 200 günlük ortalamanın altında. Profesyoneller bu rejimde pozisyon riskini yarıya indirir.")
    else:
        st.warning("Genişlik karışık: seçici olmak, yalnızca en güçlü kurulumlara bakmak gerekir.")
    filtre = st.selectbox("Hazır filtre", ["Tümü", "Yükseliş trendi + gerçekçi alım bölgesi (R/Ö ≥ 2)", "Evre 2 (yükseliş) ve 52H zirveye %15 yakın",
                                           "RS sırası ≥ 80", "VİOP short adayları (düşüş trendi, ADX ≥ 20)", "Uzamış: kovalamamak gerekenler"], key="tr_filtre")
    x = df.copy()
    if filtre.startswith("Yükseliş"):
        x = x[x["Kurulum"] == "Trend + gerçekçi alım bölgesi"]
    elif filtre.startswith("Evre 2"):
        x = x[(x["_evre"] == 2) & (x["52H zirveye uzaklık %"] >= -15)]
    elif filtre.startswith("RS"):
        x = x[x["RS sırası"] >= 80]
    elif filtre.startswith("VİOP"):
        x = x[x["Kurulum"].str.contains("VİOP short")]
    elif filtre.startswith("Uzamış"):
        x = x[x["Kurulum"].str.startswith("Uzamış")]
    gos = ["Sembol", "Fiyat", "Kurulum", "Trend", "Evre", "RS sırası", "52H zirveye uzaklık %", "3 ay %", "ATR %", "RSI",
           "Alım bölgesi", "Gelme olas.", "R/Ö", "VİOP"]
    x = x.sort_values("RS sırası", ascending=False)[gos]
    st.dataframe(x.style.format({"Fiyat": "{:,.2f}", "52H zirveye uzaklık %": "{:+.1f}", "3 ay %": "{:+.1f}", "ATR %": "{:.1f}",
                                 "RSI": "{:.0f}", "R/Ö": "{:.2f}"}, na_rep="—"), hide_index=True, use_container_width=True)
    st.caption(f"{len(x)} / {n} hisse. Bir hisseyi ayrıntılı incelemek için soldaki 'Sembol' kutusuna yaz (BIST için sonuna .IS).")
    st.info("Kanıt notu: Göreceli güç (momentum) ABD ve küresel piyasalarda güçlü kanıta sahip; BIST üzerine yapılan akademik çalışmaların "
            "çoğunda ise kısa vadede (1-9 ay) tersine dönme görülmüş. Bu yüzden BIST'te RS sırası tek başına seçim gerekçesi sayılmamalı. "
            "Trend + ulaşılabilir alım bölgesi + risk/ödül birlikte değerlendirilmeli.")


# ======================= REEL VE DOLAR BAZLI GETİRİ =======================
# USD getiri = (1 + TL getiri) / (1 + USDTRY değişimi) − 1
# Reel getiri = (1 + TL getiri) / (1 + dönem enflasyonu) − 1 ;  dönem enflasyonu ≈ (1 + yıllık TÜFE)^(gün/365) − 1
def reel_tablo(hist, fx, tufe, para):
    c = hist["Close"].copy()
    c.index = pd.to_datetime(c.index).tz_localize(None).normalize()
    k = fx["Close"].copy()
    k.index = pd.to_datetime(k.index).tz_localize(None).normalize()
    df = pd.concat([c.rename("p"), k.rename("kur")], axis=1).sort_index()
    df["kur"] = df["kur"].ffill()
    df = df.dropna()
    out = []
    for ad, g in (("1 ay", 30), ("3 ay", 91), ("6 ay", 182), ("1 yıl", 365), ("3 yıl", 1095), ("5 yıl", 1825)):
        bas = df.index[-1] - pd.Timedelta(days=g)
        if df.index[0] > bas:
            continue
        b = df[df.index <= bas].iloc[-1]
        e = df.iloc[-1]
        r_yerel = e["p"] / b["p"] - 1
        r_kur = e["kur"] / b["kur"] - 1
        if para == "TRY":
            r_tl, r_usd = r_yerel, (1 + r_yerel) / (1 + r_kur) - 1
        else:
            r_usd, r_tl = r_yerel, (1 + r_yerel) * (1 + r_kur) - 1
        enf = (1 + tufe) ** (g / 365) - 1
        out.append((ad, r_tl, r_usd, enf, (1 + r_tl) / (1 + enf) - 1, r_kur))
    return out, df


def reel_goster(hist, sembol, para):
    if para not in ("TRY", "USD"):
        st.info("Bu bölüm TL veya dolar cinsinden işlem gören varlıklar içindir.")
        return
    st.markdown("Yüksek enflasyonda **nominal TL getiri yanıltır**. Burada aynı getiri dolar bazında ve enflasyondan arındırılmış (reel) olarak gösterilir.")
    tufe = st.number_input("Yıllık TÜFE (%)", 0.0, 200.0, 30.08, step=0.1, key="reel_tufe",
                           help="Varsayılan: TÜİK Kasım 2026 yıllık TÜFE %30,08. Her ayın 3'ünde yeni veri açıklanır; güncelle.") / 100
    fx = benchmark_yukle("USDTRY=X")
    if fx is None or len(fx) == 0:
        st.error("USD/TRY kuru alınamadı.")
        return
    satir, df = reel_tablo(hist, fx, tufe, para)
    if not satir:
        st.info("Yeterli ortak veri yok.")
        return
    st.dataframe(pd.DataFrame([(ad, ha.pct(tl), ha.pct(us), ha.pct(re_), ha.pct(en), ha.pct(ku)) for ad, tl, us, en, re_, ku in satir],
                              columns=["Dönem", "TL getiri", "Dolar getiri", "Reel TL getiri", "Dönem enflasyonu (yaklaşık)", "USD/TRY değişimi"]),
                 hide_index=True, use_container_width=True)
    son = satir[-1]
    st.write(f"Örnek ({son[0]}): TL bazında %{son[1] * 100:.1f} getiri, dolar bazında %{son[2] * 100:.1f}, enflasyondan arındırılmış %{son[4] * 100:.1f}. "
             + ("Reel getiri negatifse, TL olarak kazanılmış görünse de satın alma gücü kaybedilmiştir." if son[4] < 0 else
                "Reel getiri pozitif: enflasyonun üzerinde getiri sağlanmış."))
    w = df.tail(756)
    tl = w["p"] if para == "TRY" else w["p"] * w["kur"]
    us = w["p"] / w["kur"] if para == "TRY" else w["p"]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=w.index, y=tl / tl.iloc[0] * 100, name="TL bazında"))
    fig.add_trace(go.Scatter(x=w.index, y=us / us.iloc[0] * 100, name="Dolar bazında"))
    gun_ = (w.index - w.index[0]).days.values
    fig.add_trace(go.Scatter(x=w.index, y=100 * (1 + tufe) ** (gun_ / 365), name=f"Enflasyon (yıllık %{tufe * 100:.1f} sabit varsayım)", line=dict(dash="dot")))
    fig.update_layout(height=380, yaxis_title="100 ile başlayan değer", legend=dict(orientation="h"), margin=dict(l=10, r=10, t=20, b=10))
    st.plotly_chart(fig, use_container_width=True, key="reel_grafik")
    st.caption("Enflasyon tüm dönem için sabit yıllık oranla yaklaşık hesaplanır; uzun dönemlerde (3-5 yıl) gerçek TÜFE farklı olduğu için reel getiri "
               "yaklaşıktır. Kesin hesap için TCMB EVDS'den aylık TÜFE serisi kullanılmalıdır.")


# ======================= VERİ KONTROLÜ =======================
def veri_kontrol(hist, sembol):
    """Verideki olası hataları işaretler: (seviye, mesaj). BIST'te günlük fiyat limiti genelde ±%10'dur."""
    out = []
    h = hist.tail(756)
    if h.empty:
        return [("KRİTİK", "Veri yok.")]
    c = h["Close"]
    r = c.pct_change()
    bist = sembol.endswith(".IS")
    kripto = sembol.endswith(("-USD", "-EUR", "-TRY", "-USDT"))
    esik = 0.105 if bist else 0.5 if kripto else 0.35
    sic = r[r.abs() > esik]
    if len(sic):
        orn = ", ".join(f"{t:%d.%m.%Y} (%{v * 100:+.0f})" for t, v in sic.tail(3).items())
        out.append(("ORTA", f"{len(sic)} günde olağan dışı fiyat sıçraması: {orn}. "
                    + ("BIST'te günlük fiyat limiti genelde ±%10 olduğu için bu büyük ihtimalle veriye işlenmemiş bir bedelsiz/bölünme ya da veri hatası. "
                       if bist else "Bölünme/veri hatası olabilir. ")
                    + "O tarihleri kapsayan göstergeler, seviyeler ve geriye dönük test bozulabilir; KAP'tan kontrol et."))
    bozuk = int(((h["High"] < h["Low"]) | (c > h["High"] * 1.001) | (c < h["Low"] * 0.999)).sum())
    if bozuk:
        out.append(("ORTA", f"{bozuk} günde kapanış, gün içi yüksek-düşük aralığının dışında: veri tutarsız."))
    if h.index.duplicated().any():
        out.append(("ORTA", "Aynı tarih birden çok kez var (çift kayıt)."))
    if not kripto and h["Volume"].tail(250).sum() > 0:
        sifir = int((h["Volume"].tail(250) == 0).sum())
        if sifir > 10:
            out.append(("BİLGİ", f"Son 250 günün {sifir} gününde hacim sıfır: hacim tabanlı analizler (VWAP, hacim profili, kırılım teyidi) zayıflar."))
    ayni = (c.diff() == 0).astype(int)
    seri = int(ayni.groupby((ayni == 0).cumsum()).sum().max()) if len(ayni) else 0
    if seri >= 5:
        out.append(("BİLGİ", f"Fiyat {seri} gün üst üste hiç değişmemiş: işlem durdurma ya da bayat veri olabilir."))
    idx = pd.to_datetime(h.index).tz_localize(None)
    bosluk = pd.Series(idx[1:] - idx[:-1])
    if not kripto and len(bosluk) and bosluk.max() > pd.Timedelta(days=9):
        out.append(("BİLGİ", f"Veride {bosluk.max().days} günlük boşluk var (uzun tatil, işlem yasağı ya da eksik veri)."))
    simdi = datetime.now(timezone.utc) + timedelta(hours=3)
    son = idx[-1].date()
    if not kripto and (simdi.date() - son).days > 5:
        out.append(("ORTA", f"Son veri {son:%d.%m.%Y} tarihli: veri bayat olabilir."))
    if bist and son == simdi.date() and (simdi.hour, simdi.minute) < (18, 10):
        out.append(("BİLGİ", "Bugünkü mum henüz kesinleşmedi (BIST kapanış seansı 18:10'da biter). Sinyaller gün sonu kapanışla değişebilir."))
    return out


# ======================= KANIT DÜZEYİ =======================
# Akademik kanıt (özet): trend takibi / 52H zirve / momentum (ABD-küresel) güçlü; mum formasyonu, Fibonacci, Elliott zayıf.
KANIT = {"Uzun vadeli trend": "Güçlü", "ADX (trend gücü)": "Orta", "Kısa vadeli trend": "Orta", "Kırılım": "Orta",
         "RSI": "Zayıf-orta", "MACD": "Zayıf-orta", "Hacim (OBV)": "Zayıf-orta", "RSI uyumsuzluğu": "Zayıf-orta",
         "MACD uyumsuzluğu": "Zayıf-orta", "Stokastik": "Zayıf", "Bollinger": "Zayıf (yön için)", "Fibonacci": "Zayıf",
         "Mum formasyonu": "Zayıf"}
KANIT_AGIRLIK = {"Güçlü": 3.0, "Orta": 2.0, "Zayıf-orta": 1.0, "Zayıf": 0.5, "Zayıf (yön için)": 0.5}


def kanit_dengesi(oylar):
    """Kanıt ağırlıklı denge: −100 (tamamen aşağı) ile +100 (tamamen yukarı) arası."""
    top = pay = 0.0
    for ad, yon, _ in oylar:
        w = KANIT_AGIRLIK.get(KANIT.get(ad, "Zayıf"), 0.5)
        top += w
        pay += w * yon
    return (pay / top * 100) if top else 0.0


# =====================================================================
# ARAYÜZ TASARIM SİSTEMİ: koyu fintech teması · kartlar · TradingView (Lightweight Charts) grafiği
# =====================================================================
# Renkler: arka plan #0B0F19 · kart #111827 / kenar #1F2937 · yükseliş #10B981 · düşüş/risk #EF4444 · vurgu #6366F1
# Yazı: Inter (metin), JetBrains Mono + tabular-nums (fiyat, yüzde, gösterge değerleri)
import html as _html
import json as _json
import time as _time

import streamlit.components.v1 as _components

UI = {"bg": "#0B0F19", "kart": "#111827", "kenar": "#1F2937", "poz": "#10B981", "neg": "#EF4444", "ai": "#6366F1",
      "yazi": "#F9FAFB", "yazi2": "#9CA3AF"}
TV_CDN = "https://cdn.jsdelivr.net/npm/lightweight-charts@4.2.0/dist/lightweight-charts.standalone.production.js"

TEMA_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap');
:root{--bg:#0B0F19;--kart:#111827;--kenar:#1F2937;--poz:#10B981;--neg:#EF4444;--ai:#6366F1;--y1:#F9FAFB;--y2:#9CA3AF;}
html, body, .stApp, [data-testid="stAppViewContainer"]{background:var(--bg)!important;color:var(--y1);font-family:'Inter',system-ui,sans-serif;}
.stApp p, .stApp li, .stApp label, .stApp span, .stApp div{font-family:'Inter',system-ui,sans-serif;}
[data-testid="stHeader"]{background:transparent;}
#MainMenu, footer, [data-testid="stDecoration"]{visibility:hidden;height:0;}
.block-container{padding-top:1.4rem;padding-bottom:3rem;max-width:1480px;}
h1,h2,h3,h4{font-family:'Inter',sans-serif!important;font-weight:600!important;letter-spacing:-0.015em;color:var(--y1);}
h1{font-size:1.55rem!important;} h2{font-size:1.25rem!important;} h3{font-size:1.05rem!important;}
[data-testid="stSidebar"]{background:#0E1322;border-right:1px solid var(--kenar);}
[data-testid="stCaptionContainer"], .stCaption{color:var(--y2)!important;}
/* sekmeler */
.stTabs [data-baseweb="tab-list"]{gap:2px;border-bottom:1px solid var(--kenar);}
.stTabs [data-baseweb="tab"]{background:transparent;color:var(--y2);font-weight:500;padding:8px 14px;border-radius:8px 8px 0 0;}
.stTabs [aria-selected="true"]{color:var(--y1)!important;}
.stTabs [data-baseweb="tab-highlight"]{background:var(--ai)!important;}
/* metrik kutuları */
[data-testid="stMetric"]{background:var(--kart);border:1px solid var(--kenar);border-radius:12px;padding:12px 16px;}
[data-testid="stMetricLabel"] p{color:var(--y2)!important;font-size:.78rem;font-weight:500;}
[data-testid="stMetricValue"], [data-testid="stMetricValue"] div{font-family:'JetBrains Mono',monospace!important;font-variant-numeric:tabular-nums;font-size:1.35rem;}
[data-testid="stMetricDelta"] div{font-family:'JetBrains Mono',monospace!important;font-variant-numeric:tabular-nums;}
/* açılır kutular, uyarılar, tablolar */
[data-testid="stExpander"] details{background:var(--kart);border:1px solid var(--kenar)!important;border-radius:12px;}
[data-testid="stExpander"] summary{font-weight:500;color:var(--y1);}
[data-testid="stAlert"]{border-radius:12px;border:1px solid var(--kenar);}
[data-testid="stDataFrame"]{border:1px solid var(--kenar);border-radius:12px;overflow:hidden;}
.stButton button, .stDownloadButton button{border-radius:10px;border:1px solid var(--kenar);background:var(--kart);}
.stButton button:hover{border-color:var(--ai);color:var(--y1);}
/* özel bileşenler */
.mono{font-family:'JetBrains Mono',monospace!important;font-variant-numeric:tabular-nums;}
.ui-kart{background:var(--kart);border:1px solid var(--kenar);border-radius:12px;padding:16px 18px;margin-bottom:12px;}
.ui-etiket{font-size:.72rem;text-transform:uppercase;letter-spacing:.06em;color:var(--y2);font-weight:600;margin-bottom:6px;}
.bento{display:grid;grid-template-columns:repeat(auto-fit,minmax(128px,1fr));gap:10px;margin-bottom:12px;}
.bento .ui-kart{margin:0;padding:14px 16px;}
.bento .deger{font-family:'JetBrains Mono',monospace;font-variant-numeric:tabular-nums;font-size:1.12rem;font-weight:500;color:var(--y1);line-height:1.3;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.bento .alt{font-size:.78rem;color:var(--y2);margin-top:4px;}
.poz{color:var(--poz)!important;} .neg{color:var(--neg)!important;} .ai{color:#A5B4FC!important;}
.rozet{display:inline-block;padding:3px 10px;border-radius:999px;font-size:.72rem;font-weight:600;letter-spacing:.05em;}
.rozet.poz{background:rgba(16,185,129,.12);border:1px solid rgba(16,185,129,.35);}
.rozet.neg{background:rgba(239,68,68,.12);border:1px solid rgba(239,68,68,.35);}
.rozet.ai{background:rgba(99,102,241,.14);border:1px solid rgba(99,102,241,.4);}
.karar{border-left:3px solid var(--ai);} .karar.poz{border-left-color:var(--poz);} .karar.neg{border-left-color:var(--neg);}
.karar .baslik{font-size:1.05rem;font-weight:600;margin:8px 0 4px;color:var(--y1);}
.karar .metin{color:#D1D5DB;font-size:.92rem;line-height:1.55;}
.ai-baslik{display:flex;align-items:center;gap:8px;font-weight:600;color:var(--y1);margin:2px 0 10px;}
.ai-nokta{width:8px;height:8px;border-radius:50%;background:var(--ai);box-shadow:0 0 0 4px rgba(99,102,241,.18);}
.plan{display:flex;flex-direction:column;gap:0;}
.plan .satir{display:grid;grid-template-columns:118px 1fr;gap:4px 12px;padding:11px 0;border-top:1px solid var(--kenar);}
.plan .satir:first-child{border-top:none;padding-top:2px;}
.plan .ad{font-size:.78rem;font-weight:600;letter-spacing:.03em;}
.plan .sev{font-family:'JetBrains Mono',monospace;font-variant-numeric:tabular-nums;font-size:.98rem;color:var(--y1);}
.plan .sart{grid-column:2;font-size:.8rem;color:var(--y2);line-height:1.45;}
.madde{margin:0;padding-left:0;list-style:none;}
.madde li{padding:7px 0;border-top:1px solid var(--kenar);color:#D1D5DB;font-size:.9rem;line-height:1.5;}
.madde li:first-child{border-top:none;}
.akis{color:#E5E7EB;font-size:.95rem;line-height:1.6;}
/* iskelet yükleyici */
.iskelet{background:linear-gradient(90deg,#111827 25%,#1a2233 37%,#111827 63%);background-size:400% 100%;animation:parilti 1.4s ease infinite;
 border:1px solid var(--kenar);border-radius:12px;}
@keyframes parilti{0%{background-position:100% 50%}100%{background-position:0 50%}}
@media (max-width: 900px){ .plan .satir{grid-template-columns:1fr;} .plan .sart{grid-column:1;} }
</style>
"""


def tema_uygula():
    st.markdown(TEMA_CSS, unsafe_allow_html=True)


def _e(x):
    return _html.escape(str(x))


def ui_iskelet():
    """Veri gelirken gösterilen iskelet (shimmer) yerleşimi. Dönüş: temizlemek için yer tutucu."""
    yer = st.empty()
    yer.markdown(
        "<div class='bento'>" + "".join("<div class='iskelet' style='height:84px'></div>" for _ in range(5)) + "</div>"
        "<div style='display:grid;grid-template-columns:3fr 2fr;gap:16px'>"
        "<div class='iskelet' style='height:460px'></div>"
        "<div><div class='iskelet' style='height:120px;margin-bottom:12px'></div><div class='iskelet' style='height:320px'></div></div></div>",
        unsafe_allow_html=True)
    return yer


def ui_bento(kartlar):
    """kartlar: [(etiket, değer, alt satır, renk sınıfı '', 'poz', 'neg', 'ai')]"""
    h = "".join(f"<div class='ui-kart'><div class='ui-etiket'>{_e(e)}</div><div class='deger {r}'>{_e(v)}</div>"
                f"<div class='alt'>{_e(a)}</div></div>" for e, v, a, r in kartlar)
    st.markdown(f"<div class='bento'>{h}</div>", unsafe_allow_html=True)


def ui_karar_karti(durum, aciklama, renk="ai"):
    st.markdown(f"<div class='ui-kart karar {renk}'><div class='ai-baslik'><span class='ai-nokta'></span>AI Analist</div>"
                f"<span class='rozet {renk}'>ŞU AN</span><div class='baslik'>{_e(durum)}</div>"
                f"<div class='metin'>{_e(aciklama)}</div></div>", unsafe_allow_html=True)


def ui_akis_metin(metin, anahtar):
    """İlk gösterimde metni akış animasyonuyla yazar; aynı metin tekrar çizilince anında gösterir."""
    durum = st.session_state.setdefault("_akis", set())
    if anahtar in durum or not hasattr(st, "write_stream"):
        st.markdown(f"<div class='akis'>{_e(metin)}</div>", unsafe_allow_html=True)
        return

    def gen():
        for k in metin.split(" "):
            yield k + " "
            _time.sleep(0.012)
    try:
        st.write_stream(gen())
        durum.add(anahtar)
    except Exception:
        st.markdown(f"<div class='akis'>{_e(metin)}</div>", unsafe_allow_html=True)


def ui_plan_listesi(satirlar):
    """satirlar: [(ad, renk, seviye, şart)] — AL / SAT / ÇIK planı, tablo yerine sade liste."""
    h = "".join(f"<div class='satir'><div class='ad {r}'>{_e(ad)}</div><div class='sev'>{_e(sev)}</div>"
                f"<div class='sart'>{_e(sart)}</div></div>" for ad, r, sev, sart in satirlar)
    st.markdown(f"<div class='ui-kart'><div class='ui-etiket'>İşlem planı</div><div class='plan'>{h}</div></div>", unsafe_allow_html=True)


def ui_madde_listesi(baslik, maddeler):
    """maddeler HTML içerebilir (yalnızca kendi ürettiğimiz <b>/<span class='mono'>)."""
    h = "".join(f"<li>{m}</li>" for m in maddeler)
    st.markdown(f"<div class='ui-kart'><div class='ui-etiket'>{_e(baslik)}</div><ul class='madde'>{h}</ul></div>", unsafe_allow_html=True)


def tv_grafik(d, an=None, gun=250, yukseklik=500, sembol="", para="", anahtar="tv", stop=None, ns=None, analist=True, panel=False):
    """TradingView Lightweight Charts ile sade mum grafiği: mumlar, hacim, SMA50/200, AL/SAT bölgesi, stop, teyitli kırılımlar."""
    x = d.tail(max(int(gun), 30))
    t = [i.strftime("%Y-%m-%d") for i in x.index]
    fiyat = float(x["Close"].iloc[-1])
    prec = 4 if fiyat < 1 else 3 if fiyat < 10 else 2
    r_ = lambda v: round(float(v), prec)
    mum = [{"time": t[i], "open": r_(o), "high": r_(h), "low": r_(l), "close": r_(c)}
           for i, (o, h, l, c) in enumerate(zip(x["Open"], x["High"], x["Low"], x["Close"]))]
    ns = ns or {}
    hacim = []
    if x["Volume"].sum() > 0:
        hacim = [{"time": t[i], "value": float(v), "color": "rgba(16,185,129,0.28)" if c >= o else "rgba(239,68,68,0.28)"}
                 for i, (v, c, o) in enumerate(zip(x["Volume"], x["Close"], x["Open"]))]
    ort = []
    katman = ((("BBu", "rgba(59,130,246,0.75)", 1, "Bollinger"), ("BBl", "rgba(59,130,246,0.75)", 1, ""), ("SMA20", "#E5E7EB", 1, "20g ort. (orta bant)"))
              if analist else ()) + (("SMA50", "#F59E0B", 2, "50g ort."), ("SMA100", "#14B8A6", 1.5, "100g ort."), ("SMA200", "#6366F1", 2, "200g ort."))
    for kol, renk, kal, ad in katman:
        if kol in x:
            seri = [{"time": t[i], "value": r_(v)} for i, v in enumerate(x[kol]) if pd.notna(v)]
            if seri:
                ort.append({"d": seri, "c": renk, "w": kal, "ad": ad})
    for tc in ((ha.guvenli(lambda: trend_cizgileri(d)) or []) if analist else []):
        if tc["t0"] >= x.index[0]:
            ort.append({"d": [{"time": tc["t0"].strftime("%Y-%m-%d"), "value": r_(tc["y0"])}, {"time": t[-1], "value": r_(tc["y1"])}],
                        "c": "#F9FAFB" if tc["yon"] < 0 else "#10B981", "w": 1.5, "ad": "trend çizgisi" if tc["yon"] < 0 else "yükselen trend"})
    cizgi = []
    mt = (an or {}).get("keskin") or {}
    for i, r in enumerate(ns.get("R", [])[:2]):
        cizgi.append({"p": r_(r["p"]), "c": UI["neg"], "t": f"R{i + 1}", "s": 0 if i == 0 else 2})
    for i, r in enumerate(ns.get("S", [])[:2]):
        cizgi.append({"p": r_(r["p"]), "c": UI["poz"], "t": f"S{i + 1}", "s": 0 if i == 0 else 2})
    for z in ([] if ns else mt.get("al", [])[:1]):
        cizgi += [{"p": r_(z["ust"]), "c": UI["poz"], "t": "AL", "s": 2}, {"p": r_(z["alt"]), "c": UI["poz"], "t": "", "s": 2}]
    for z in ([] if ns else mt.get("sat", [])[:1]):
        cizgi += [{"p": r_(z["ust"]), "c": UI["neg"], "t": "SAT", "s": 2}, {"p": r_(z["alt"]), "c": UI["neg"], "t": "", "s": 2}]
    if stop is None:                       # varsayılan: Karar sekmesindeki planla aynı stop verilmeli
        pl = ks_plan(mt, 1) if mt else None
        stop = pl["stop"] if pl else None
    if stop is not None and float(stop) < fiyat:
        cizgi.append({"p": r_(stop), "c": "#F87171", "t": "STOP", "s": 1})
    alt_p = {}
    if panel:
        alt_p = {"h": [{"time": t[i], "value": r_(v), "color": ("rgba(16,185,129,0.65)" if v >= 0 else "rgba(239,68,68,0.65)")}
                       for i, v in enumerate(x["MACDh"]) if pd.notna(v)],
                 "m": [{"time": t[i], "value": round(float(v), 4)} for i, v in enumerate(x["MACD"]) if pd.notna(v)],
                 "s": [{"time": t[i], "value": round(float(v), 4)} for i, v in enumerate(x["MACDs"]) if pd.notna(v)],
                 "r": [{"time": t[i], "value": round(float(v), 2)} for i, v in enumerate(x["RSI"]) if pd.notna(v)]}
    isaret = []
    if "KUST" in x and "KTEYIT" in x:
        for i in range(len(x)):
            if bool(x["KUST"].iloc[i]) and bool(x["KTEYIT"].iloc[i]):
                isaret.append({"time": t[i], "position": "belowBar", "color": UI["poz"], "shape": "arrowUp", "text": "Kırılım"})
            elif bool(x["KALT"].iloc[i]) and bool(x["KTEYIT"].iloc[i]):
                isaret.append({"time": t[i], "position": "aboveBar", "color": UI["neg"], "shape": "arrowDown", "text": "Kırılım"})
    veri = {"mum": mum, "hacim": hacim, "ort": ort, "cizgi": cizgi, "isaret": isaret[-12:], "prec": prec,
            "mm": 10 ** -prec, "sym": sembol, "para": para, "alt": alt_p}
    lejant = " · ".join([f"<span style='color:{o['c']}'>━</span> {o['ad']}" for o in ort if o["ad"]] +
                        (["<span style='color:#EF4444'>━</span> R1/R2 direnç", "<span style='color:#10B981'>━</span> S1/S2 destek"] if ns else
                         ["<span style='color:#10B981'>┅</span> AL bölgesi", "<span style='color:#EF4444'>┅</span> SAT bölgesi"]) +
                        ["<span style='color:#F87171'>┄</span> Stop", "▲▼ hacim teyitli kırılım"] +
                        (["alt panel: MACD histogram + MACD/sinyal, RSI (30/70)"] if panel else []))
    sayfa = f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
<script src="{TV_CDN}"></script>
<style>
body{{margin:0;background:transparent;font-family:Inter,system-ui,sans-serif;color:#F9FAFB}}
.w{{background:#111827;border:1px solid #1F2937;border-radius:12px;overflow:hidden}}
.u{{display:flex;justify-content:space-between;align-items:center;padding:10px 14px 4px;gap:8px;flex-wrap:wrap}}
.s{{font-weight:600;font-size:14px}} .l{{font-family:'JetBrains Mono',monospace;font-variant-numeric:tabular-nums;font-size:12px;color:#9CA3AF;margin-left:10px}}
.b{{background:transparent;border:1px solid #1F2937;color:#9CA3AF;border-radius:8px;padding:3px 10px;font:500 12px Inter,sans-serif;cursor:pointer;margin-left:4px}}
.b.on{{color:#F9FAFB;border-color:#6366F1;background:rgba(99,102,241,.15)}}
#c{{height:{int(yukseklik)}px}} #m{{height:{130 if panel else 0}px;border-top:1px solid #1F2937}} #r{{height:{100 if panel else 0}px;border-top:1px solid #1F2937}}
.n{{padding:6px 14px 10px;font-size:11px;color:#6B7280}}
</style></head><body><div class="w">
<div class="u"><div><span class="s">{_e(sembol)}</span><span class="l" id="leg"></span></div><div id="btn"></div></div>
<div id="c"></div><div id="m"></div><div id="r"></div><div class="n">{lejant}</div></div>
<script>
const D = {_json.dumps(veri)};
const el = document.getElementById('c');
if (!window.LightweightCharts) {{
  el.innerHTML = '<div style="padding:48px;color:#9CA3AF;font-size:13px">Grafik kütüphanesi yüklenemedi (internet bağlantısı gerekir). Klasik grafik Teknik → Grafik sekmesindeki açılır kutuda.</div>';
}} else {{
  const LC = LightweightCharts;
  const ch = LC.createChart(el, {{autoSize:true,
    layout:{{background:{{type:'solid',color:'#111827'}},textColor:'#9CA3AF',fontFamily:'Inter, sans-serif',fontSize:11}},
    grid:{{vertLines:{{color:'rgba(31,41,55,0.35)'}},horzLines:{{color:'rgba(31,41,55,0.6)'}}}},
    rightPriceScale:{{borderColor:'#1F2937',scaleMargins:{{top:0.08,bottom:0.22}}}},
    timeScale:{{borderColor:'#1F2937',rightOffset:6,barSpacing:7}}, crosshair:{{mode:0}}, handleScale:true, handleScroll:true}});
  const s = ch.addCandlestickSeries({{upColor:'#10B981',downColor:'#EF4444',borderVisible:false,wickUpColor:'#10B981',wickDownColor:'#EF4444',
    priceFormat:{{type:'price',precision:D.prec,minMove:D.mm}}}});
  s.setData(D.mum);
  if (D.hacim.length) {{
    const v = ch.addHistogramSeries({{priceFormat:{{type:'volume'}},priceScaleId:'',lastValueVisible:false,priceLineVisible:false}});
    v.priceScale().applyOptions({{scaleMargins:{{top:0.82,bottom:0}}}}); v.setData(D.hacim);
  }}
  for (const m of D.ort) {{ const l = ch.addLineSeries({{color:m.c,lineWidth:m.w,priceLineVisible:false,lastValueVisible:false,crosshairMarkerVisible:false}}); l.setData(m.d); }}
  for (const p of D.cizgi) {{ s.createPriceLine({{price:p.p,color:p.c,lineWidth:1,lineStyle:p.s,axisLabelVisible:p.t!=='',title:p.t}}); }}
  s.setMarkers(D.isaret);
  const leg = document.getElementById('leg');
  const f = (x) => x.toFixed(D.prec);
  const yaz = (b) => {{ if(!b) return; const k = b.close>=b.open ? '#10B981':'#EF4444';
    leg.innerHTML = 'A '+f(b.open)+'  Y '+f(b.high)+'  D '+f(b.low)+'  <span style="color:'+k+'">K '+f(b.close)+'</span>'; }};
  yaz(D.mum[D.mum.length-1]);
  ch.subscribeCrosshairMove(p => {{ const b = p && p.seriesData ? p.seriesData.get(s) : null; yaz(b || D.mum[D.mum.length-1]); }});
  const n = D.mum.length, aralik = [['1A',22],['3A',66],['6A',130],['1Y',252],['Tümü',n]];
  const bt = document.getElementById('btn');
  const sec = (k, el2) => {{ ch.timeScale().setVisibleLogicalRange({{from:Math.max(n-k,0)-0.5,to:n+5}});
    bt.querySelectorAll('.b').forEach(e=>e.classList.remove('on')); el2.classList.add('on'); }};
  aralik.forEach(([ad,k]) => {{ if (k>n && ad!=='Tümü') return; const e = document.createElement('button'); e.className='b'; e.textContent=ad;
    e.onclick=()=>sec(k,e); bt.appendChild(e); if (ad==='6A' || (n<130 && ad==='Tümü')) sec(k,e); }});
  if (D.alt && D.alt.h) {{
    const ops = (h) => ({{autoSize:true, layout:{{background:{{type:'solid',color:'#111827'}},textColor:'#9CA3AF',fontFamily:'Inter, sans-serif',fontSize:10}},
      grid:{{vertLines:{{color:'rgba(31,41,55,0.35)'}},horzLines:{{color:'rgba(31,41,55,0.5)'}}}}, rightPriceScale:{{borderColor:'#1F2937',minimumWidth:ch.priceScale('right').width()}},
      timeScale:{{visible:false,rightOffset:6}}, crosshair:{{mode:0}}}});
    const cm = LC.createChart(document.getElementById('m'), ops());
    const hh = cm.addHistogramSeries({{priceLineVisible:false,lastValueVisible:false}}); hh.setData(D.alt.h);
    const ml = cm.addLineSeries({{color:'#6366F1',lineWidth:1.5,priceLineVisible:false,lastValueVisible:false}}); ml.setData(D.alt.m);
    const sl = cm.addLineSeries({{color:'#F59E0B',lineWidth:1.2,priceLineVisible:false,lastValueVisible:false}}); sl.setData(D.alt.s);
    const cr = LC.createChart(document.getElementById('r'), ops());
    const rl = cr.addLineSeries({{color:'#A78BFA',lineWidth:1.5,priceLineVisible:false}}); rl.setData(D.alt.r);
    rl.createPriceLine({{price:70,color:'#4B5563',lineWidth:1,lineStyle:2,axisLabelVisible:false,title:''}});
    rl.createPriceLine({{price:30,color:'#4B5563',lineWidth:1,lineStyle:2,axisLabelVisible:false,title:''}});
    let kilit = false;
    const esle = (kaynak, hedefler) => kaynak.timeScale().subscribeVisibleLogicalRangeChange(r => {{
      if (kilit || !r) return; kilit = true; hedefler.forEach(h => h.timeScale().setVisibleLogicalRange(r)); kilit = false; }});
    esle(ch, [cm, cr]); esle(cm, [ch, cr]); esle(cr, [ch, cm]);
    const r0 = ch.timeScale().getVisibleLogicalRange(); if (r0) {{ cm.timeScale().setVisibleLogicalRange(r0); cr.timeScale().setVisibleLogicalRange(r0); }}
  }}
}}
</script></body></html>"""
    _components.html(sayfa, height=int(yukseklik) + 92 + (232 if panel else 0), scrolling=False)


# ======================= NET SEVİYELER VE ÇİZGİ ÇİZGİ ANALİST YORUMU =======================
# Bölge yerine tek çizgi: her bölgenin içindeki en ağır GERÇEK fiyat (tepe/dip, kapanış, ortalama, VWAP, kırılım seviyesi)
# "çapa" seçilir ve borsanın fiyat adımına yuvarlanır. Ek seviyeler: Bollinger (20, 2σ), klasik pivot (P=(Y+D+K)/3,
# R1=2P−D, S1=2P−Y), son 15 günün büyük mumunun yüksek/düşük/%50'si.
# Yakın tahmin: beklenen aralık = K × e^(±σ√n)  (n=1 ve 5 gün, ~%68) · R1'e S1'den önce varma (sürüklenmesiz) = (K−S1)/(R1−S1)
# Dürüstlük kontrolü: 5 günlük aralığın son 250 günde gerçekte tutma oranı (kapsama) hesaplanıp gösterilir.
BIST_ADIM = ((20, 0.01), (50, 0.02), (100, 0.05), (250, 0.10), (500, 0.25), (1000, 0.50), (2500, 1.00))


def tr_kucuk(x):
    """Türkçe küçük harf (I→ı, İ→i)."""
    return str(x).replace("I", "ı").replace("İ", "i").lower()


def fiyat_adimi(fiyat, bist=True):
    if not bist:
        return 0.0001 if fiyat < 1 else 0.01
    for sinir, adim in BIST_ADIM:
        if fiyat < sinir:
            return adim
    return 2.50


def adima_yuvarla(x, adim):
    """Fiyatı borsanın fiyat adımına yuvarlar (Decimal ile, kayan nokta artığı bırakmaz)."""
    q = Dc(str(adim))
    return float((Dc(str(float(x))) / q).quantize(Dc("1")) * q)


def net_seviyeler(d, an, bist=True):
    """Tek çizgi seviyeler + dinamik seviyeler + yakın vade beklenen aralık. Dönüş: dict."""
    s, mt = d.iloc[-1], (an or {}).get("keskin") or {}
    k = float(s["Close"])
    a = float(s["ATR"]) if pd.notna(s["ATR"]) else k * 0.02
    adim = fiyat_adimi(k, bist)
    yv = lambda x: adima_yuvarla(x, adim)
    R, S = [], []
    for z in mt.get("sat", [])[:2]:
        R.append({"p": yv(z.get("capa", z["merkez"])), "neden": z.get("capa_ad") or ks_kaynak_metni(z, 1), "z": z})
    for z in mt.get("al", [])[:2]:
        S.append({"p": yv(z.get("capa", z["merkez"])), "neden": z.get("capa_ad") or ks_kaynak_metni(z, 1), "z": z})
    dyn = {}
    for kol, ad in (("BBu", "Bollinger üst bandı"), ("SMA20", "Bollinger orta bandı (20g ort.)"), ("BBl", "Bollinger alt bandı"),
                    ("SMA50", "50 günlük ortalama"), ("SMA100", "100 günlük ortalama"), ("SMA200", "200 günlük ortalama")):
        if pd.notna(s.get(kol)):
            dyn[kol] = (yv(s[kol]), ad)
    P = (float(s["High"]) + float(s["Low"]) + k) / 3
    piv = {"P": yv(P), "R1": yv(2 * P - float(s["Low"])), "S1": yv(2 * P - float(s["High"]))}
    # son 15 günün büyük mumu
    x = d.tail(15)
    gov = (x["Close"] - x["Open"]).abs()
    buyuk = None
    if len(x) and gov.max() > 1.5 * a:
        t = gov.idxmax()
        b = x.loc[t]
        buyuk = {"t": t, "yon": 1 if b["Close"] > b["Open"] else -1, "ust": yv(b["High"]), "alt": yv(b["Low"]),
                 "orta": yv((b["Open"] + b["Close"]) / 2), "gun_once": len(d) - 1 - d.index.get_loc(t)}
    # beklenen aralık ve kapsama (dürüstlük kontrolü)
    sig = ks_sigma(d)
    ar1 = (yv(k * math.exp(-sig)), yv(k * math.exp(sig)))
    ar5 = (yv(k * math.exp(-sig * 5 ** 0.5)), yv(k * math.exp(sig * 5 ** 0.5)))
    lr = np.log(d["Close"].astype(float))
    sg = lr.diff().pow(2).ewm(alpha=0.06, adjust=False).mean().pow(0.5)
    ileri = (lr.shift(-5) - lr).abs()
    m_ = pd.concat([ileri, sg * 5 ** 0.5], axis=1).dropna().tail(250)
    kapsama = float((m_.iloc[:, 0] <= m_.iloc[:, 1]).mean()) if len(m_) >= 60 else None
    once = None
    if R and S and R[0]["p"] > k > S[0]["p"]:
        once = (k - S[0]["p"]) / (R[0]["p"] - S[0]["p"])
    hw = ha.guvenli(lambda: haftalik_seviyeler(d, yv))
    return {"k": k, "a": a, "adim": adim, "R": R, "S": S, "dyn": dyn, "piv": piv, "buyuk": buyuk, "ar1": ar1, "ar5": ar5,
            "kapsama": kapsama, "once": once, "yv": yv, "haftalik": hw}


def _n(x):
    """Konuşma metninde sayı: kalın + eşit genişlikli."""
    return f"<b class='mono'>{fp(x)}</b>"


def analist_konusma(d, an, ns, ana, kisa, sembol, para):
    """YouTube analistleri gibi çizgi çizgi yorum. Dönüş: HTML paragrafları (yalnızca kendi ürettiğimiz etiketler)."""
    s, k, a = d.iloc[-1], ns["k"], ns["a"]
    onceki = float(d["Close"].iloc[-2])
    kod = sembol.replace(".IS", "")
    P = []
    # 1) Kapanış ve Bollinger konumu
    deg = (k / onceki - 1) * 100
    p1 = f"{_e(kod)} günlük grafikte {_n(k)}{(' ' + _e(para)) if para else ''} kapanış yaptı ({deg:+.2f}%). "
    if "SMA20" in ns["dyn"]:
        o20 = ns["dyn"]["SMA20"][0]
        son5 = d.tail(5)
        ret = int(((son5["High"] >= son5["SMA20"]) & (son5["Close"] < son5["SMA20"])).sum())
        tut = int(((son5["Low"] <= son5["SMA20"]) & (son5["Close"] > son5["SMA20"])).sum())
        if k < o20:
            p1 += f"Fiyat Bollinger orta bandının ({_n(o20)}) altında" + (f"; son 5 günde bu çizgi fiyatı {ret} kez geri itti, yani orası şu an direnç." if ret >= 2 else ".")
        else:
            p1 += f"Fiyat Bollinger orta bandının ({_n(o20)}) üstünde" + (f"; son 5 günde bu çizgiden {tut} kez tepki aldı, yani orası şu an destek." if tut >= 2 else ".")
    if "BBu" in ns["dyn"] and "BBl" in ns["dyn"]:
        ust, alt = ns["dyn"]["BBu"][0], ns["dyn"]["BBl"][0]
        gen = (d["BBu"] - d["BBl"]) / d["SMA20"]
        dar = pd.notna(gen.iloc[-1]) and gen.iloc[-1] <= gen.tail(120).quantile(0.2)
        p1 += f" Bantlar {_n(alt)} – {_n(ust)} arasında" + ("; son 6 ayın en dar bölgesinde, yani sıkışma var ve sert bir hareket yakın olabilir (yönü kırılım belirler)." if dar else ".")
        if k > ust:
            p1 += " Fiyat üst bandın dışına taştı: hareket güçlü ama kısa vadede uzamış; banda geri dönüş (soluklanma) sık görülür."
        elif k < alt:
            p1 += " Fiyat alt bandın dışına sarktı: satış sert ama kısa vadede aşırı; banda geri dönüş (tepki) sık görülür."
    P.append(p1)
    # 2) Mum okuması
    mum = []
    b = ns.get("buyuk")
    if b:
        ne_zaman = "Bugünkü" if b["gun_once"] == 0 else "Dünkü" if b["gun_once"] == 1 else f"{b['gun_once']} gün önceki"
        mum.append(f"{ne_zaman} büyük {'yeşil' if b['yon'] > 0 else 'kırmızı'} mum önemli: tepesi {_n(b['ust'])}, dibi {_n(b['alt'])}, "
                   f"gövdesinin yarısı {_n(b['orta'])}. " + ("Fiyat bu mumun yarısının üstünde tutundukça alıcılar kontrolde sayılır."
                                                              if b["yon"] > 0 else "Fiyat bu mumun yarısını geri almadıkça satıcı baskısı sürüyor sayılır."))
    son = d.iloc[-1]
    aralik = float(son["High"] - son["Low"])
    if aralik > 0:
        ust_ig = float(son["High"] - max(son["Open"], son["Close"])) / aralik
        alt_ig = float(min(son["Open"], son["Close"]) - son["Low"]) / aralik
        if ust_ig >= 0.45:
            mum.append(f"Son mumun uzun üst iğnesi var: {_n(son['High'])} civarında satış geldi.")
        elif alt_ig >= 0.45:
            mum.append(f"Son mumun uzun alt iğnesi var: {_n(son['Low'])} civarından alıcı çıktı.")
    for y_, m_ in mum_formasyonlari(d):
        if "yutan" in m_.lower():
            mum.append(m_.split(":")[0] + " oluştu: " + m_.split(":", 1)[-1].strip() + ".")
    ret = ha.guvenli(lambda: seviyeden_ret(d, ns))
    if ret:
        mum.append(f"Bugünkü mum {_n(ret['seviye'])} {_e(ret['ad'])} seviyesini iğneyle test edip "
                   + ("altında kapattı: bu seviyeden <b>reddedildi</b>, satıcılar orada bekliyor." if ret["yon"] < 0 else
                      "üstünde kapattı: bu seviyeden <b>tepki aldı</b>, alıcılar orada bekliyor."))
    if mum:
        P.append(" ".join(mum))
    bnt = ha.guvenli(lambda: yatay_bant(d, a))
    if bnt:
        P.append(f"Fiyat son {bnt['gun']} gündür {_n(ns['yv'](bnt['alt']))} – {_n(ns['yv'](bnt['ust']))} bandında yatay. "
                 + ("Bandın üst yarısında, tavana yakın." if bnt["konum"] > 0.66 else "Bandın alt yarısında, tabana yakın." if bnt["konum"] < 0.33 else "Bandın ortasında.")
                 + f" Bant içinde al-sat yapılır; {_n(ns['yv'](bnt['ust']))} üstü kapanış yukarı, {_n(ns['yv'](bnt['alt']))} altı kapanış aşağı kırılım sayılır.")
    md_ = ha.guvenli(lambda: ma_dugumu(d))
    if md_ and md_["dugum"]:
        P.append(f"<b>Ortalama düğümü:</b> {'/'.join(str(n_) for n_ in md_['dugum']['ortalamalar'])} günlük ortalamalar {_n(ns['yv'](md_['dugum']['seviye']))} "
                 "civarında üst üste binmiş. Bu, grafikteki en önemli seviye: üstünde kalıcılık güçlü yükseliş, altında kalmak baskının sürmesi demek; "
                 "ortalamalar böyle düğümlendiğinde genelde sert bir hareket gelir." + (f" Ayrıca {md_['kesisim']}." if md_["kesisim"] else ""))
    elif md_ and md_["kesisim"]:
        P.append(f"Dikkat: {md_['kesisim']}.")
    # 3) İvme: MACD + RSI
    h_ = d["MACDh"].tail(4).values
    if len(h_) == 4 and pd.notna(h_).all():
        buyuyor = abs(h_[-1]) > abs(h_[-2]) > abs(h_[-3])
        kuculuyor = abs(h_[-1]) < abs(h_[-2]) < abs(h_[-3])
        p3 = (f"MACD sıfırın {'üstünde' if s['MACD'] > 0 else 'altında'}, histogram {'pozitif' if h_[-1] > 0 else 'negatif'}"
              + (" ve büyüyor: ivme güçleniyor." if buyuyor else " ama 3 gündür küçülüyor: ivme zayıflıyor, dikkat." if kuculuyor else "."))
        p3 += f" RSI {float(s['RSI']):.0f}" + (": aşırı alım bölgesi." if s["RSI"] > 70 else ": aşırı satım bölgesi." if s["RSI"] < 30 else
                                                 ": orta bölgede, iki yöne de alan var.")
        P.append(p3)
    # 4) Ortalamalar
    ort = []
    for kol in ("SMA50", "SMA100", "SMA200"):
        if kol in ns["dyn"]:
            v_, ad = ns["dyn"][kol]
            ort.append(f"{ad} {_n(v_)} ({'üstte, direnç' if v_ > k else 'altta, destek'})")
    if ort:
        P.append("Ortalamalar: " + ", ".join(ort) + f". Büyük resim (ana yön): {_e(tr_kucuk(ana['ad']))}.")
    # 4b) Trend çizgileri ve kalabalık bölgeler (duvar)
    tcs = ha.guvenli(lambda: trend_cizgileri(d)) or []
    for tc in tcs:
        if tc["yon"] < 0:
            P.append(f"Ana tepelerden çizilen düşen trend çizgisi bugün {_n(ns['yv'](tc['bugun']))} civarından geçiyor ({tc['temas']} temas). "
                     + ("Fiyat bu çizginin üstüne çıkmış: düşüş trendi kırılmış olabilir, kırılımın kalıcılığı (geri testte tutunma) izlenmeli."
                        if tc["kirildi"] else "Fiyat hâlâ altında: bu çizgi aşılmadan büyük resimde düşüş trendi bitmiş sayılmaz."))
        else:
            P.append(f"Ana diplerden çizilen yükselen trend çizgisi bugün {_n(ns['yv'](tc['bugun']))} civarında ({tc['temas']} temas). "
                     + ("Fiyat bu çizginin altına inmiş: yükseliş trendi bozulmuş olabilir." if tc["kirildi"]
                        else "Fiyat üstünde kaldıkça yükseliş yapısı sağlam."))
    ust_s = sorted([(v_, ad_) for kol, (v_, ad_) in ns["dyn"].items() if k < v_ <= k + 2 * a and kol != "BBl"] +
                   [(ns["yv"](tc["bugun"]), "düşen trend çizgisi") for tc in tcs if tc["yon"] < 0 and not tc["kirildi"] and k < tc["bugun"] <= k + 2 * a] +
                   [(r["p"], "tepe/dip direnci") for r in ns["R"] if r["p"] <= k + 2 * a])
    if len(ust_s) >= 3:
        P.append(f"<b>Dikkat, direnç duvarı:</b> {_n(ust_s[0][0])} – {_n(ust_s[-1][0])} arasında {len(ust_s)} ayrı direnç üst üste "
                 f"({_e(', '.join(dict.fromkeys(x_[1] for x_ in ust_s)))}). Böyle kalabalık bölgeler ilk denemede genelde zor geçilir.")
    alt_s = sorted([(v_, ad_) for kol, (v_, ad_) in ns["dyn"].items() if k - 2 * a <= v_ < k and kol != "BBu"] + [(r["p"], "tepe/dip desteği") for r in ns["S"] if r["p"] >= k - 2 * a])
    if len(alt_s) >= 3:
        P.append(f"<b>Destek tabanı:</b> {_n(alt_s[0][0])} – {_n(alt_s[-1][0])} arasında {len(alt_s)} destek üst üste "
                 f"({_e(', '.join(dict.fromkeys(x_[1] for x_ in alt_s)))}); geri çekilmede güçlü bir tutunma alanı.")
    # 5) Net seviyeler
    sv = []
    if ns["R"]:
        sv.append("Yukarıda " + ", ".join(f"R{i + 1} {_n(r['p'])} ({_e(r['neden'])})" for i, r in enumerate(ns["R"])))
    if ns["S"]:
        sv.append("aşağıda " + ", ".join(f"S{i + 1} {_n(r['p'])} ({_e(r['neden'])})" for i, r in enumerate(ns["S"])))
    if sv:
        P.append("<b>Takip edilecek çizgiler:</b> " + "; ".join(sv) + f". Günlük pivot {_n(ns['piv']['P'])}.")
    hw = ns.get("haftalik")
    if hw and (hw["R"] or hw["S"]):
        P.append("<b>Haftalık grafik (büyük resim):</b> "
                 + (("üstte " + ", ".join(_n(x_) for x_ in hw["R"])) if hw["R"] else "üstte haftalık direnç yok")
                 + ("; altta " + ", ".join(_n(x_) for x_ in hw["S"]) if hw["S"] else "") + ". "
                 + (f"Fiyat 3 yıllık zirveye ({_n(hw['zirve'])}) çok yakın: üstünde tarihi direnç yok, kâr satışları sert olabilir." if hw["zirve_yakin"] else
                    "Günlük hedefler bu haftalık seviyelere çarpabilir; büyük oyuncular haftalık seviyelere bakar."))
    # 6) Senaryo ve okuma
    sen = []
    if ns["R"]:
        r1 = ns["R"][0]["p"]
        hed = ns["R"][1]["p"] if len(ns["R"]) > 1 else ns["dyn"].get("BBu", (r1 + 2 * a,))[0]
        sen.append(f"{_n(r1)} üstünde günlük kapanış gelirse önce {_n(hed)} hedeflenir")
    if ns["S"]:
        s1 = ns["S"][0]["p"]
        hed = ns["S"][1]["p"] if len(ns["S"]) > 1 else ns["dyn"].get("BBl", (s1 - 2 * a,))[0]
        sen.append(f"{_n(s1)} altında günlük kapanış gelirse {_n(hed)} seviyesine sarkma görülebilir")
    if sen:
        P.append("<b>Senaryo:</b> " + "; ".join(sen) + ".")
    if ns["R"] and ns["S"]:
        r1, s1 = ns["R"][0]["p"], ns["S"][0]["p"]
        konum = (k - s1) / (r1 - s1) if r1 > s1 else 0.5
        if ana["yon"] > 0 and konum < 0.4:
            okuma = f"yükseliş trendinde fiyat desteğe yakın; {_n(s1)} korundukça risk/ödül alıcı lehine."
        elif ana["yon"] > 0 and konum > 0.75:
            okuma = f"trend yukarı ama fiyat dirence dayanmış; {_n(r1)} hacimle aşılmadan yeni alım için erken."
        elif ana["yon"] < 0 and konum > 0.6:
            okuma = f"düşüş trendinde fiyat dirence yaklaştı; {_n(r1)} aşılmadıkça yükselişler tepki sayılır."
        elif ana["yon"] < 0:
            okuma = f"düşüş trendi sürüyor; {_n(s1)} kırılırsa satış hızlanabilir, alım için dönüş onayı beklenmeli."
        else:
            okuma = f"fiyat {_n(s1)} – {_n(r1)} arasında sıkışmış; yönü bu bandın hangi taraftan kırılacağı belirleyecek."
        P.append("<b>Benim okumam:</b> " + okuma)
    # 6b) Nereden girilir? Kademeli plan (yakın/riskli + derin/sağlam), yapısal stoplarla
    kp = ha.guvenli(lambda: kademeli_plan(d, an, ns))
    if kp:
        yk, dr = kp["yakin"], kp["derin"]
        t6 = (f"<b>Nereden girilir?</b> Şu anki fiyattan kovalamak yerine iki kademe: <b>riskli/yakın</b> giriş {_n(yk['giris'])} "
              f"(stop {_n(yk['stop'])}, hedef {_n(yk['hedef'])}, R/Ö <b class='mono'>{fp(yk['rr'])}</b>)")
        if dr:
            t6 += (f"; <b>sağlam/derin</b> giriş {_n(dr['giris'])} ({_e(dr['neden'])}; stop {_n(dr['stop'])}, hedef {_n(dr['hedef'])}, "
                   f"R/Ö <b class='mono'>{fp(dr['rr'])}</b>, ama 30 günde gelme ihtimali ~%{dr['olas'] * 100:.0f}).")
        else:
            t6 += ". Altta güçlü bir derin taban bulunmadı."
        P.append(t6)
    # 7) Yakın tahmin (dürüst)
    t7 = (f"<b>Yakın vade aralığı:</b> yarın için normal aralık {_n(ns['ar1'][0])} – {_n(ns['ar1'][1])}, 5 gün için {_n(ns['ar5'][0])} – {_n(ns['ar5'][1])} "
          "(oynaklığa göre ~%68 olasılık).")
    if ns["kapsama"] is not None:
        t7 += f" Bu 5 günlük aralık son 1 yılda %{ns['kapsama'] * 100:.0f} oranında tuttu."
    if ns["once"] is not None:
        t7 += (f" Fiyatın R1'e S1'den önce ulaşma olasılığı (yön varsayımı olmadan) ~%{ns['once'] * 100:.0f}.")
    P.append(t7)
    return P



# ======================= KADEMELİ ALIM PLANI: YAKIN (riskli) + DERİN (sağlam) =======================
# Yakın giriş  = S1 (bu vadede ulaşılabilir ilk güçlü destek; ör. kırılan aralığın geri testi)
# Derin giriş  = S1'in en az 1 ATR altında, fiyatın en fazla %20 altında, güç puanı ≥ 2 olan en güçlü taban
#                (tepe/dip kümesi, Bollinger alt bandı, aralık tabanı gibi birden çok kanıtın kesiştiği yer). Ulaşılabilirlik ŞART DEĞİL:
#                sabırlı alıcının yeridir, gelmeyebilir; gelme olasılığı ayrıca gösterilir.
# STOP KURALI (yapısal):
#   1) Girişin altındaki ilk belirgin dip (250 günlük tepe/dip noktaları) bulunur.
#   2) Stop = o dip − tampon ;  tampon = max(0,5 ATR, son likidite süpürmelerinin medyan fitil derinliği × ATR)
#      (stop avlarında fiyat dibin biraz altına iğne atıp döner; tampon bunun dışında kalmak içindir)
#   3) Girişe 1,5 ATR içinde dip yoksa stop = giriş − 1,5 ATR
#   4) Mesafe en az 1 ATR (gürültüyle tetiklenmesin); 3 ATR'yi aşarsa "geniş stop: adet küçült" uyarısı
#   5) Fiyat adımına yuvarlanır.
# Hedefler: H1 = R1 (ilk direnç), H2 = büyük direnç (R2 / kırılmamış düşen trend çizgisi; hangisi daha yukarıdaysa)
# Kademeli birleşik: ağırlıklı ortalama maliyet = Σ(w·giriş), ortak stop = derin stop, toplam risk = Σ w·(giriş − stop)


def yapisal_stop(d, an, giris, a, yv):
    """Girişin altındaki ilk belirgin dibin altına tamponlu stop. Dönüş: (stop, açıklama, uyarı|None)."""
    lik = (an or {}).get("likidite") or {}
    tampon = max(0.5, float(lik.get("med_derinlik") or 0)) * a
    _, pl = swing_noktalari(d.tail(250))
    dipler = sorted([float(v) for v in pl.values if giris - 1.5 * a <= v < giris - 0.2 * a], reverse=True)
    if dipler:
        stop, neden = dipler[0] - tampon, f"{fp(yv(dipler[0]))} dibinin {tampon / a:.1f} ATR altı (stop avı tamponu)"
    else:
        stop, neden = giris - 1.5 * a, "yakında belirgin dip yok: girişin 1,5 ATR altı"
    if giris - stop < a:
        stop, neden = giris - a, neden + "; gürültüye karşı en az 1 ATR'ye genişletildi"
    stop = yv(stop)
    uyari = "Stop 3 ATR'den uzak: geniş, adet küçük tutulmalı." if (giris - stop) > 3 * a else None
    return stop, neden, uyari


def kademeli_plan(d, an, ns):
    """İki kademeli alım planı (Decimal ile R/Ö ve maliyet). Dönüş: {'yakin', 'derin', 'birlesik', 'h1', 'h2'} ya da None."""
    if not ns or not ns.get("S"):
        return None
    mt = (an or {}).get("keskin") or {}
    k, a, yv = ns["k"], ns["a"], ns["yv"]
    s1 = ns["S"][0]["p"]
    h1 = ns["R"][0]["p"] if ns["R"] else yv(k + 2 * a)
    adaylar_h2 = [r["p"] for r in ns["R"][1:2]]
    for tc in (ha.guvenli(lambda: trend_cizgileri(d)) or []):
        if tc["yon"] < 0 and not tc["kirildi"] and tc["bugun"] > h1:
            adaylar_h2.append(yv(tc["bugun"]))
    h2 = max(adaylar_h2) if adaylar_h2 else yv(h1 + 2 * a)

    def kur(giris, ad, neden, olas, hedef):
        stop, sneden, uyari = yapisal_stop(d, an, giris, a, yv)
        g, s_, h = dc(giris), dc(stop), dc(hedef)
        rr = (h - g) / (g - s_) if g > s_ else Dc("0")
        return {"ad": ad, "giris": giris, "neden": neden, "stop": stop, "stop_neden": sneden, "uyari": uyari, "hedef": hedef,
                "rr": rr, "risk_pct": float((g - s_) / g * 100), "olas": olas, "uzaklik": (giris / k - 1) * 100}

    yakin = kur(s1, "Yakın giriş (riskli)", ns["S"][0]["neden"], ns["S"][0]["z"]["olas"], h1)
    derin_z = None
    for z in sorted((z for z in mt.get("tum", []) if z["rol"] == "destek" and z["merkez"] < s1 - 0.75 * a and z["merkez"] >= k * 0.80
                     and z["skor"] >= 2.0), key=lambda z: (-z["skor"], -z["merkez"])):
        derin_z = z
        break
    derin = None
    if derin_z:
        dg = yv(derin_z.get("capa", derin_z["merkez"]))
        olas30 = ks_olasilik(derin_z["merkez"], k, ks_sigma(d), 30, ks_dagilim(d, 30))[0]
        derin = kur(dg, "Derin giriş (sağlam)", ks_kaynak_metni(derin_z, 3), olas30, h2)
        derin["olas_ufuk"] = derin_z["olas"]
    birlesik = None
    if derin:
        g_ort = (dc(yakin["giris"]) + dc(derin["giris"])) / 2
        st_ = dc(derin["stop"])
        risk = g_ort - st_
        birlesik = {"maliyet": g_ort, "stop": derin["stop"], "risk_pct": float(risk / g_ort * 100),
                    "rr": (dc(h2) - g_ort) / risk if risk > 0 else Dc("0")}
    return {"yakin": yakin, "derin": derin, "birlesik": birlesik, "h1": h1, "h2": h2}


def ui_kademeli_plan(kp, ufuk, para=""):
    """Kademeli planı kart olarak gösterir."""
    if not kp:
        return
    sat = []
    for p_, renk in ((kp["yakin"], "ai"), (kp["derin"], "poz")):
        if not p_:
            continue
        olas = (f"{ufuk} günde gelme ~%{p_['olas'] * 100:.0f}" if p_ is kp["yakin"] else
                f"30 günde gelme ~%{p_['olas'] * 100:.0f} (gelmeyebilir; sabır ister)")
        sat.append(f"<div class='satir'><div class='ad {renk}'>{_e(p_['ad'])}</div><div class='sev'>{fp(p_['giris'])} "
                   f"<span style='color:#9CA3AF;font-size:.8rem'>(%{p_['uzaklik']:+.1f})</span></div>"
                   f"<div class='sart'>Neden: {_e(p_['neden'])} · {olas}<br>"
                   f"<span class='neg'>Stop {fp(p_['stop'])}</span> ({_e(p_['stop_neden'])}, risk %{p_['risk_pct']:.1f}) · "
                   f"<span class='poz'>Hedef {fp(p_['hedef'])}</span> · R/Ö <b class='mono'>{fp(p_['rr'])}</b>"
                   + (f"<br><span class='neg'>{_e(p_['uyari'])}</span>" if p_["uyari"] else "") + "</div></div>")
    b = kp.get("birlesik")
    if b:
        sat.append(f"<div class='satir'><div class='ad'>Kademeli (yarı yarıya)</div><div class='sev'>ort. {fp(b['maliyet'])}</div>"
                   f"<div class='sart'>İki seviyeden de alınırsa ortalama maliyet {fp(b['maliyet'])}; ortak stop {fp(b['stop'])} "
                   f"(risk %{b['risk_pct']:.1f}); büyük hedef {fp(kp['h2'])} → R/Ö <b class='mono'>{fp(b['rr'])}</b>. "
                   "Yakın giriş gelir ama derin gelmezse pozisyon yarım kalır, bu bilinçli bir tercihtir.</div></div>")
    st.markdown("<div class='ui-kart'><div class='ui-etiket'>Kademeli alım planı · stoplar grafikteki yapıya göre</div>"
                f"<div class='plan'>{''.join(sat)}</div></div>", unsafe_allow_html=True)
    st.caption("Stop kuralı: girişin altındaki ilk belirgin dibin, stop avı tamponu kadar altı (en az 0,5 ATR); girişe en az 1 ATR uzak; "
               "günlük KAPANIŞ bu seviyenin altına inerse çıkılır. Açılış boşluğunda (gap) stop fiyatından kötü çıkış olabilir.")



# ======================= USTA BORSACI MODU: DÜNYACA BİLİNEN ANALİSTLERİN TEKNİKLERİ =======================
# Her teknik kural olarak tanımlanır (önce formül):
#   Elder Üçlü Ekran / Impulse (A. Elder): haftalık trend + günlük osilatör; Impulse rengi: EMA13 yükseliyor VE MACD-h yükseliyor = YEŞİL,
#       ikisi de düşüyor = KIRMIZI, diğer = MAVİ. Kırmızı barda alım, yeşil barda açığa satış yapılmaz.
#   Holy Grail (L. Raschke): ADX(14) > 30 ve yükselirken fiyat EMA20'ye geri çekilir → tetik: o barın tepesinin üstü (yükselişte).
#   Wyckoff Spring / Upthrust: fiyat bir destek/direnci iğneyle geçip KAPANIŞTA geri döner (sahte kırılım, tuzak).
#   TD Sequential kurulum (T. DeMark): art arda 9 kapanış, 4 bar önceki kapanışın altında (alış yorgunluğu) / üstünde (satış yorgunluğu).
#   Pocket Pivot (Morales & Kacher): yükseliş günü hacmi > son 10 günün en büyük düşüş günü hacmi (kurumsal alım izi).
#   VCP (M. Minervini): ardışık geri çekilmeler daralıyor (her biri bir öncekinin ≤ %80'i, sonuncusu ≤ %10) + hacim kuruyor.
#   Ortalama düğümü: 20/50/100/200 günlük ortalamaların en az 3'ü fiyatın %1,2'si içinde → çok güçlü seviye ve yakında sert hareket.
#   Yaklaşan kesişim: SMA50 ile SMA200 farkı < %1 ve daralıyor → altın kesişim (yukarı) / ölüm kesişimi (aşağı) yaklaşıyor.
#   Seviyeden ret (fitil): günün tepesi bir dirence 0,3 ATR yaklaşıp kapanış altında, üst iğne ≥ %40 → "X'ten reddedildi".
#   Kırılım günü kuralı (P. Brandt): kırılımdan sonra fiyat kırılım gününün dibinin altında kapanırsa kırılım geçersiz.
#   200 gün kuralı (P. T. Jones): fiyat 200 günlük ortalamanın altındaysa savunmada kal.
# Usta onayı: 7 maddelik kontrol listesi (trend, ivme, yer, kurulum, R/Ö, hacim, risk) → puan ve tek cümle karar.


def elder_impulse(d):
    e13 = d["Close"].ewm(span=13, adjust=False).mean()
    h = d["MACDh"]
    if len(d) < 3 or pd.isna(h.iloc[-1]) or pd.isna(h.iloc[-2]):
        return None
    eu, hu = e13.iloc[-1] > e13.iloc[-2], h.iloc[-1] > h.iloc[-2]
    renk = "YEŞİL" if (eu and hu) else "KIRMIZI" if (not eu and not hu) else "MAVİ"
    return {"renk": renk, "ema13": float(e13.iloc[-1])}


def holy_grail(d):
    s = d.iloc[-1]
    e20 = d["Close"].ewm(span=20, adjust=False).mean()
    x = d.tail(3)
    adx_ = d["ADX"]
    if pd.isna(adx_.iloc[-1]) or adx_.iloc[-1] < 30 or adx_.iloc[-1] < adx_.iloc[-6]:
        return None
    yon = 1 if s["PDI"] > s["MDI"] else -1
    if yon > 0 and (x["Low"] <= e20.tail(3) * 1.005).any() and s["Close"] > e20.iloc[-1] * 0.99:
        return {"yon": 1, "tetik": float(d["High"].iloc[-1]), "ema20": float(e20.iloc[-1])}
    if yon < 0 and (x["High"] >= e20.tail(3) * 0.995).any() and s["Close"] < e20.iloc[-1] * 1.01:
        return {"yon": -1, "tetik": float(d["Low"].iloc[-1]), "ema20": float(e20.iloc[-1])}
    return None


def td_kurulum(d):
    c = d["Close"].values
    if len(c) < 15:
        return None
    asg = yuk = 0
    for i in range(len(c) - 1, 3, -1):
        if c[i] < c[i - 4]:
            asg += 1
        else:
            break
    for i in range(len(c) - 1, 3, -1):
        if c[i] > c[i - 4]:
            yuk += 1
        else:
            break
    return {"alis": asg, "satis": yuk}


def pocket_pivot(d):
    x = d.tail(11)
    if x["Volume"].sum() <= 0 or len(x) < 11:
        return False
    son, once = x.iloc[-1], x.iloc[:-1]
    dus = once[once["Close"] < once["Open"]]["Volume"]
    return bool(son["Close"] > son["Open"] and son["Close"] > x["Close"].iloc[-2] and len(dus) and son["Volume"] > dus.max())


def vcp(d):
    x = d.tail(130)
    ph, pl = swing_noktalari(x, 4)
    derin = []
    for t, h in ph.items():
        sonra = pl[pl.index > t]
        if len(sonra):
            derin.append((t, float(h), float(sonra.iloc[0]), (float(h) - float(sonra.iloc[0])) / float(h)))
    if len(derin) < 3:
        return None
    son3 = [z[3] for z in derin[-3:]]
    daralan = son3[1] <= 0.8 * son3[0] and son3[2] <= 0.8 * son3[1] and son3[2] <= 0.10
    hv = x["Volume"].sum() > 0 and x["Volume"].tail(10).mean() < 0.85 * x["Volume"].tail(50).mean()
    return {"var": daralan, "derinlikler": son3, "hacim_kuruyor": bool(hv), "pivot": derin[-1][1]}


def ma_dugumu(d):
    s = d.iloc[-1]
    k = float(s["Close"])
    ortlar = {n: float(s[f"SMA{n}"]) for n in (20, 50, 100, 200) if f"SMA{n}" in d and pd.notna(s.get(f"SMA{n}"))}
    en = None
    adlar = list(ortlar)
    for i in range(len(adlar)):
        grup = [adlar[i]] + [b for b in adlar if b != adlar[i] and abs(ortlar[b] - ortlar[adlar[i]]) <= 0.012 * k]
        if len(grup) >= 3 and (en is None or len(grup) > len(en)):
            en = grup
    dugum = {"ortalamalar": sorted(en), "seviye": float(np.mean([ortlar[n] for n in en]))} if en else None
    kes = None
    if "SMA50" in d and "SMA200" in d and pd.notna(s["SMA200"]):
        fark = (d["SMA50"] - d["SMA200"]) / d["SMA200"]
        if abs(fark.iloc[-1]) < 0.01 and len(fark.dropna()) > 6 and abs(fark.iloc[-1]) < abs(fark.iloc[-6]):
            kes = "altın kesişim (50 > 200) yaklaşıyor" if fark.iloc[-1] < 0 else "ölüm kesişimi (50 < 200) yaklaşıyor"
    return {"dugum": dugum, "kesisim": kes}


def seviyeden_ret(d, ns):
    """Son mum bir direnci iğneyle test edip altında kapattıysa (ya da destekte tersi) bunu söyler."""
    if not ns:
        return None
    s, a = d.iloc[-1], ns["a"]
    rng_ = float(s["High"] - s["Low"])
    if rng_ <= 0:
        return None
    ust_ig = float(s["High"] - max(s["Open"], s["Close"])) / rng_
    alt_ig = float(min(s["Open"], s["Close"]) - s["Low"]) / rng_
    ust_ad = [(r["p"], "direnç") for r in ns["R"]] + [(v_, ad_) for kol, (v_, ad_) in ns["dyn"].items() if v_ > float(s["Close"])]
    alt_ad = [(r["p"], "destek") for r in ns["S"]] + [(v_, ad_) for kol, (v_, ad_) in ns["dyn"].items() if v_ < float(s["Close"])]
    for p_, ad_ in sorted(ust_ad):
        if float(s["High"]) >= p_ - 0.3 * a and float(s["Close"]) < p_ and ust_ig >= 0.4:
            return {"yon": -1, "seviye": p_, "ad": ad_}
    for p_, ad_ in sorted(alt_ad, reverse=True):
        if float(s["Low"]) <= p_ + 0.3 * a and float(s["Close"]) > p_ and alt_ig >= 0.4:
            return {"yon": 1, "seviye": p_, "ad": ad_}
    return None


def yatay_bant(d, a, n=20):
    x = d.tail(n)
    ust, alt = float(x["High"].max()), float(x["Low"].min())
    if (ust - alt) <= 3.5 * a:
        return {"ust": ust, "alt": alt, "gun": n, "konum": (float(d["Close"].iloc[-1]) - alt) / (ust - alt) if ust > alt else 0.5}
    return None


def wyckoff(d, bant):
    if not bant:
        return None
    s = d.iloc[-1]
    once = d.iloc[-21:-1]
    u, l_ = float(once["High"].max()), float(once["Low"].min())
    if s["High"] > u and s["Close"] < u:
        return {"tip": "Upthrust", "seviye": u}
    if s["Low"] < l_ and s["Close"] > l_:
        return {"tip": "Spring", "seviye": l_}
    return None


def usta_analiz(d, an, haf, ns, kp):
    """Ustaların teknikleri + 7 maddelik kontrol listesi. Dönüş: {'teknikler': [(usta, teknik, durum, metin)], 'liste': [...], 'puan', 'karar'}"""
    s, a = d.iloc[-1], ns["a"]
    k = ns["k"]
    T = []
    ei = elder_impulse(d)
    if ei:
        T.append(("Alexander Elder", "Impulse sistemi", {"YEŞİL": "+", "KIRMIZI": "-", "MAVİ": "0"}[ei["renk"]],
                  f"Bugünkü bar {ei['renk']}: " + {"YEŞİL": "ivme ve trend birlikte yukarı, açığa satış yapılmaz.",
                                                    "KIRMIZI": "ivme ve trend birlikte aşağı; Elder'e göre bu barda ALIM YAPILMAZ.",
                                                    "MAVİ": "kararsız; iki yönde de işlem serbest ama avantaj yok."}[ei["renk"]]))
    if haf:
        hy = haf["haftalik"][0]
        osc = float(s["STK"]) if pd.notna(s.get("STK")) else 50
        if hy > 0 and osc < 30:
            T.append(("Alexander Elder", "Üçlü ekran", "+", f"Haftalık trend yukarı, günlük stokastik {osc:.0f} (geri çekilme): klasik alım kurulumu."))
        elif hy < 0 and osc > 70:
            T.append(("Alexander Elder", "Üçlü ekran", "-", f"Haftalık trend aşağı, günlük stokastik {osc:.0f} (tepki): klasik açığa satış kurulumu."))
        else:
            T.append(("Alexander Elder", "Üçlü ekran", "0", f"Haftalık trend {'yukarı' if hy > 0 else 'aşağı' if hy < 0 else 'yatay'}, günlük stokastik {osc:.0f}: kurulum yok."))
    hg = holy_grail(d)
    T.append(("Linda Raschke", "Holy Grail", "+" if hg and hg["yon"] > 0 else "-" if hg else "0",
              (f"Güçlü trendde (ADX>30) EMA20'ye ({fp(hg['ema20'])}) geri çekilme: tetik {fp(hg['tetik'])} {'üstü' if hg['yon'] > 0 else 'altı'}." if hg
               else "Kurulum yok (ADX 30 altında ya da EMA20'ye geri çekilme yok).")))
    bant = yatay_bant(d, a)
    wy = wyckoff(d, bant)
    if wy:
        T.append(("Richard Wyckoff", wy["tip"], "-" if wy["tip"] == "Upthrust" else "+",
                  (f"20 günlük tavan {fp(wy['seviye'])} iğneyle aşıldı ama kapanış altında kaldı: sahte kırılım (boğa tuzağı) riski." if wy["tip"] == "Upthrust"
                   else f"20 günlük taban {fp(wy['seviye'])} iğneyle kırıldı ama kapanış üstünde: stop avı sonrası dönüş (spring) olabilir.")))
    td = td_kurulum(d)
    if td and (td["alis"] >= 8 or td["satis"] >= 8):
        al_ = td["alis"] >= 8
        T.append(("Tom DeMark", "TD Sequential", "+" if al_ else "-",
                  f"Art arda {td['alis'] if al_ else td['satis']} kapanış {'düşüş' if al_ else 'yükseliş'} yönünde (9 = yorgunluk): "
                  + ("satış yorulmuş olabilir, tepki gelebilir." if al_ else "yükseliş yorulmuş olabilir, soluklanma gelebilir.")))
    if pocket_pivot(d):
        T.append(("Morales & Kacher", "Pocket Pivot", "+", "Bugünkü yükseliş hacmi son 10 günün en büyük düşüş hacminden fazla: kurumsal alım izi."))
    vc = ha.guvenli(lambda: vcp(d))
    if vc and vc["var"]:
        T.append(("Mark Minervini", "VCP (daralan geri çekilme)", "+",
                  "Geri çekilmeler daralıyor (" + " → ".join(f"%{x_ * 100:.0f}" for x_ in vc["derinlikler"]) + ")"
                  + (", hacim kuruyor" if vc["hacim_kuruyor"] else "") + f": pivot {fp(vc['pivot'])} üstü kırılım izlenir."))
    md = ma_dugumu(d)
    if md["dugum"]:
        T.append(("Ortalama düğümü", "/".join(str(n) for n in md["dugum"]["ortalamalar"]) + " günlük ortalamalar", "0",
                  f"{len(md['dugum']['ortalamalar'])} ortalama {fp(ns['yv'](md['dugum']['seviye']))} civarında üst üste: çok güçlü seviye; buradan çıkış genelde sert olur."))
    if md["kesisim"]:
        T.append(("Trend takipçileri", "50/200 kesişimi", "+" if "altın" in md["kesisim"] else "-", md["kesisim"].capitalize() + "."))
    pt = pd.notna(s["SMA200"]) and k > float(s["SMA200"])
    T.append(("Paul Tudor Jones", "200 gün kuralı", "+" if pt else "-",
              "Fiyat 200 günlük ortalamanın üstünde: hücum serbest." if pt else "Fiyat 200 günlük ortalamanın altında: savunmada kal, pozisyon küçük."))
    ret = seviyeden_ret(d, ns)

    # ---- 7 maddelik usta kontrol listesi ----
    kur_adlari = ("Üçlü ekran", "Holy Grail", "Spring", "TD Sequential", "Pocket Pivot", "VCP (daralan geri çekilme)")
    kurulumlar = [t_[1] for t_ in T if t_[2] == "+" and t_[1] in kur_adlari] + (["destekten tepki (fitil)"] if ret and ret["yon"] > 0 else [])
    ana = ana_trend_oku(d, haf)
    yk = (kp or {}).get("yakin")
    rr_ = float(yk["rr"]) if yk else 0.0
    ust_duvar = sum(1 for kol, (v_, _) in ns["dyn"].items() if k < v_ <= k + 1.5 * a) + sum(1 for r in ns["R"] if r["p"] <= k + 1.5 * a)
    hv = d["Volume"].tail(60).sum() > 0
    hacim_ok = hv and float(s["Volume"]) >= float(s["HACIM_ORT"]) if pd.notna(s.get("HACIM_ORT")) else False
    L = [("Trend", ana["yon"] > 0, f"Ana yön {tr_kucuk(ana['ad'])}" + ("" if ana["yon"] > 0 else ": ustalar trende karşı almaz ya da çok küçük alır")),
         ("İvme", bool(ei and ei["renk"] != "KIRMIZI"), f"Elder rengi {tr_kucuk(ei['renk']) if ei else '—'}"),
         ("Yer", ust_duvar < 2, "Üstte 1,5 ATR içinde " + (f"{ust_duvar} direnç var: duvarın dibinden alınmaz" if ust_duvar >= 2 else "kalabalık direnç yok")),
         ("Kurulum", bool(kurulumlar), "Tanımlı alım kurulumu: " + (", ".join(kurulumlar) if kurulumlar else "yok")),
         ("Risk/ödül", rr_ >= 2, f"Yakın girişte R/Ö {rr_:.1f} (ustaların alt sınırı 2)"),
         ("Hacim", bool(hacim_ok), "Bugünkü hacim ortalamanın " + ("üstünde" if hacim_ok else "altında / veri yok")),
         ("Risk yönetimi", True, "Stop yapısal (dip altı + tampon); işlem başına sermayenin en fazla %1'i riske edilir")]
    puan = sum(1 for _, ok_, _ in L if ok_)
    if puan >= 6:
        karar = "USTA ONAYI VAR: kurulum, yer ve risk/ödül uyumlu. Plan dahilinde, tanımlı stopla işlem düşünülebilir."
    elif puan >= 4:
        eksik = ", ".join(ad for ad, ok_, _ in L if not ok_)
        karar = f"YARIM ONAY: eksik olanlar {eksik}. Usta bu eksikler tamamlanana kadar bekler ya da çok küçük pozisyonla girer."
    else:
        karar = "USTA ONAYI YOK: şartların çoğu sağlanmıyor. En iyi işlem şu an işlem yapmamak; seviyeler izlenir."
    return {"teknikler": T, "liste": L, "puan": puan, "karar": karar, "ret": ret, "bant": bant, "dugum": md}


def ui_usta(u):
    if not u:
        return
    isr = {"+": ("poz", "▲"), "-": ("neg", "▼"), "0": ("", "•")}
    t = "".join(f"<li><span class='{isr[d_][0]}'>{isr[d_][1]}</span> <b>{_e(us)}</b> · {_e(tk)}: {_e(m)}</li>" for us, tk, d_, m in u["teknikler"])
    l_ = "".join(f"<li><span class='{'poz' if ok_ else 'neg'}'>{'✓' if ok_ else '✗'}</span> <b>{_e(ad)}</b>: {_e(m)}</li>" for ad, ok_, m in u["liste"])
    renk = "poz" if u["puan"] >= 6 else "ai" if u["puan"] >= 4 else "neg"
    st.markdown(f"<div class='ui-kart karar {renk}'><div class='ui-etiket'>Usta borsacı kontrolü · {u['puan']}/7</div>"
                f"<div class='metin' style='margin-bottom:10px'><b>{_e(u['karar'])}</b></div><ul class='madde'>{l_}</ul></div>",
                unsafe_allow_html=True)
    with st.expander("Ustaların teknikleri bu grafikte ne diyor?"):
        st.markdown(f"<ul class='madde'>{t}</ul>", unsafe_allow_html=True)
        st.caption("Elder (Üçlü Ekran, Impulse), Raschke (Holy Grail), Wyckoff (Spring/Upthrust), DeMark (TD Sequential), Morales & Kacher "
                   "(Pocket Pivot), Minervini (VCP), Tudor Jones (200 gün kuralı). Bu teknikler uygulayıcıların yöntemleridir; tek başına "
                   "akademik olarak kanıtlanmış değildir, bu yüzden tek bir sinyal değil kontrol listesinin bütünü önemlidir.")



# ======================= SIFIR BİLGİ İÇİN: "NE YAPMALIYIM?" KARTI + TERİMLER SÖZLÜĞÜ =======================
# Alıcı için:  AL (şimdi) / BEKLE (iki net şartla) / ALMA
#   AL    : fiyat yakın giriş seviyesine 0,5 ATR yakın, usta puanı ≥ 5 ve R/Ö ≥ 1,5
#   ALMA  : ana yön aşağı ve usta puanı ≤ 3 (yalnızca R1 üstü kalıcı kapanışta yeniden bakılır)
#   BEKLE : diğer her durum → (a) kırılım onayı: kapanış R1 + 0,25 ATR üstünde, hacim ≥ 1,5× ortalama, ertesi gün R1 altına kapanmaz
#                             (b) düşüşte alım: yakın/derin giriş seviyesinde tutunma
# Elinde olan için: TUT / AZALT / SAT
#   SAT   : son mum bir dirençten reddedildi ve ana yön aşağı, ya da kapanış S1'in altında ve ana yön aşağı
#   AZALT : fiyat R1'e 0,5 ATR yakın ve (ana yön yukarı değil ya da kısa vade ısınmış)
#   TUT   : diğer durumlar; zarar kes = yakın girişin yapısal stopu (S1 altı)
SOZLUK = [
    ("Destek", "Fiyatın düşerken durup geri döndüğü yer. Alıcıların beklediği fiyat."),
    ("Direnç", "Fiyatın yükselirken takılıp geri döndüğü yer. Satıcıların beklediği fiyat."),
    ("Kırılım", "Fiyatın bir direncin üstünde (ya da desteğin altında) günü kapatması. Yeni bir hareketin başlangıcı olabilir."),
    ("Sahte kırılım", "Fiyat gün içinde seviyeyi geçer ama gün sonunda geri döner. Bu yüzden hep 'günlük kapanış' beklenir."),
    ("Geri test", "Kırılan direncin, fiyat geri çekilince bu sefer destek gibi çalışması. En güvenli alım anlarından biri."),
    ("Günlük kapanış", "Borsa saat 18:10'da kapandığında oluşan son fiyat. Kararlar gün içi iğnelere göre değil buna göre verilir."),
    ("Zarar kes (stop)", "'Yanıldım' deyip satacağın fiyat. Alırken önceden belirlenir, sonra aşağı çekilmez."),
    ("Risk/ödül (R/Ö)", "Kazanmayı umduğun para ÷ kaybetmeyi göze aldığın para. 2 demek: 1 TL riske 2 TL hedef."),
    ("Ortalama", "Son 20/50/100/200 günün ortalama fiyatı. Fiyat üstündeyse genelde güçlü, altındaysa zayıf sayılır."),
    ("Hacim", "O gün el değiştiren hisse miktarı. Yüksek hacimli hareket daha güvenilirdir."),
    ("ATR", "Hissenin bir günde ortalama ne kadar oynadığı. Stop'u bundan daha yakına koyarsan normal dalgalanmada patlar."),
    ("Bant / yatay", "Fiyatın bir süredir aynı iki fiyat arasında gidip gelmesi. Hangi taraftan çıkarsa o yöne gitmesi beklenir."),
]


def basit_karar(d, an, haf, ns, kp, u):
    """Hiç analiz bilmeyen biri için iki net cevap: elinde yoksa ne yapmalı, elinde varsa ne yapmalı."""
    if not ns or not ns.get("R") and not ns.get("S"):
        return None
    s, k, a, yv = d.iloc[-1], ns["k"], ns["a"], ns["yv"]
    ana, kisa = ana_trend_oku(d, haf), kisa_vade_oku(d)
    puan = (u or {}).get("puan", 4)
    ret = (u or {}).get("ret") or seviyeden_ret(d, ns)
    r1 = ns["R"][0]["p"] if ns["R"] else None
    yk = (kp or {}).get("yakin")
    dr = (kp or {}).get("derin")

    # ---------- elinde yoksa ----------
    if yk and abs(k - yk["giris"]) <= 0.5 * a and puan >= 5 and float(yk["rr"]) >= 1.5:
        al = ("AL", "poz", f"Fiyat şu an alım yerinde ({fp(yk['giris'])} civarı) ve şartların çoğu uygun.",
              [f"Alırsan zarar kes fiyatın {fp(yk['stop'])}. Gün sonu fiyat bunun altında kapanırsa sat, bekleme.",
               f"İlk satış (kâr alma) yeri {fp(yk['hedef'])}."])
    elif ana["yon"] < 0 and puan <= 3:
        al = ("ALMA", "neg", "Hisse düşüş eğiliminde ve şartların çoğu olumsuz. Şimdilik alım düşünülmez.",
              [f"Ancak gün sonu fiyat {fp(r1)} üstünde kapanır ve ertesi gün de üstünde kalırsa yeniden bakılır." if r1 else
               "Yön yukarı dönene kadar beklenir."])
    else:
        sart = []
        if r1:
            esik = yv(r1 + 0.25 * a)
            kir_stop = yv(r1 - 1.2 * a)
            sart.append(f"<b>1. yol (yükselişi beklemek):</b> Gün sonu fiyat <b class='mono'>{fp(esik)}</b> üstünde kapansın, o gün işlem miktarı "
                        f"normalden belirgin fazla olsun ve ertesi gün fiyat <b class='mono'>{fp(r1)}</b> altına inmesin. Üçü olursa alınabilir; "
                        f"zarar kes <b class='mono'>{fp(kir_stop)}</b>.")
        if yk:
            sart.append(f"<b>2. yol (düşüşte almak):</b> Fiyat <b class='mono'>{fp(yk['giris'])}</b> civarına iner ve orada gün sonu tutunursa "
                        f"(altına kapanmazsa) alınabilir; zarar kes <b class='mono'>{fp(yk['stop'])}</b>.")
        if dr:
            sart.append(f"<b>Daha sabırlı yol:</b> <b class='mono'>{fp(dr['giris'])}</b> çok daha güçlü bir taban; oraya inerse alım daha güvenli "
                        f"(zarar kes <b class='mono'>{fp(dr['stop'])}</b>). Ama oraya inmeyebilir.")
        neden = ("Fiyat dirence (satıcıların beklediği yere) çok yakın; buradan almak riskli." if r1 and r1 - k <= a else
                 "Fiyat ne iyi bir alım yerinde ne de yükseliş onaylanmış durumda.")
        al = ("BEKLE", "ai", neden + " Aşağıdaki iki durumdan biri olursa alınabilir:", sart)

    # ---------- elinde varsa ----------
    zk = yk["stop"] if yk else yv(k - 2 * a)
    if (ret and ret["yon"] < 0 and ana["yon"] <= 0) or (ns["S"] and k < ns["S"][0]["p"] and ana["yon"] < 0):
        el = ("SAT", "neg", (f"Fiyat {fp(ret['seviye'])} seviyesinden geri itildi ve genel eğilim zayıf." if ret and ret["yon"] < 0 else
                             "Fiyat desteğin altına indi ve genel eğilim aşağı."),
              [f"Tamamını satmak istemezsen en azından yarısını sat; kalanı için gün sonu {fp(zk)} altına inerse sat.",
               f"Bu karar ancak gün sonu fiyat {fp(r1)} üstünde kapanırsa değişir." if r1 else "Yön yukarı dönerse karar değişir."])
    elif r1 and r1 - k <= 0.5 * a and (ana["yon"] <= 0 or kisa["ad"] == "ISINMIŞ"):
        el = ("AZALT", "ai", f"Fiyat dirence ({fp(r1)}) dayandı; buradan geri dönme ihtimali yüksek.",
              ["Bir kısmını satıp kârı cebe koymak mantıklı.",
               f"Kalan için gün sonu {fp(zk)} altına inerse sat. Gün sonu {fp(yv(r1 + 0.25 * a))} üstünde kapanırsa tutmaya devam."])
    else:
        el = ("TUT", "poz", "Şu an satmayı gerektiren bir işaret yok.",
              [f"Gün sonu fiyat {fp(zk)} altına inerse sat (zarar kes).",
               f"Fiyat {fp(r1)} civarına gelirse bir kısmını satmayı düşün." if r1 else "Fiyat yükseldikçe zarar kesi yukarı taşı."])
    return {"al": al, "el": el}


def ui_basit_karar(bk):
    if not bk:
        return

    def kutu(baslik, x):
        karar, renk, neden, maddeler = x
        m = "".join(f"<li>{m_}</li>" for m_ in maddeler)
        return (f"<div class='ui-kart karar {renk}' style='margin-bottom:10px'><div class='ui-etiket'>{_e(baslik)}</div>"
                f"<span class='rozet {renk}' style='font-size:.9rem;padding:4px 14px'>{_e(karar)}</span>"
                f"<div class='metin' style='margin:8px 0 6px'>{_e(neden)}</div><ul class='madde'>{m}</ul></div>")
    st.markdown("<div class='ai-baslik'><span class='ai-nokta'></span>Basitçe: ne yapmalıyım?</div>"
                + kutu("Elimde yok, almalı mıyım?", bk["al"]) + kutu("Elimde var, ne yapmalıyım?", bk["el"]), unsafe_allow_html=True)
    with st.expander("Bu kelimeler ne demek? (terimler sözlüğü)"):
        st.markdown("<ul class='madde'>" + "".join(f"<li><b>{_e(t)}</b>: {_e(a)}</li>" for t, a in SOZLUK) + "</ul>", unsafe_allow_html=True)
        st.caption("Kural: kararları gün içindeki anlık fiyata göre değil, gün sonu (18:10) kapanış fiyatına göre ver. Zarar kes fiyatını almadan önce belirle.")



# ======================= PİYASA BAĞLAMI: ENDEKS · OLAY/HABER RİSKİ · BÜYÜK OYUNCU İZİ · BENZER GEÇMİŞ · SONUÇ =======================
# Endeks: β = Cov(r_hisse, r_endeks) / Var(r_endeks) (son 120 gün) ; korelasyon ρ ; göreceli güç (20g) = r_hisse − r_endeks
#         "Endeks %2 düşerse beklenen hisse hareketi ≈ β × (−%2)" (ortalama ilişki, garanti değil)
# Büyük oyuncu izi (hacim anomalisi): hacim ≥ 2,5 × 20g ortalama olan günler (son 120 gün).
#         Kapanış gün aralığının üst %30'unda ve yükselişse → BİRİKİM (alım) izi; alt %30 ve düşüşse → DAĞITIM (satış) izi;
#         aralık < 0,7 ATR ise → EMİLİM (büyük el karşı tarafı topluyor). Her biri için 5 ve 10 gün sonraki getiri.
#         Not: gerçek "piyasa yapıcı / aracı kurum dağılımı (AKD) ve takas" verisi ücretlidir; burada yalnızca fiyat-hacimden çıkarım yapılır.
# Benzer geçmiş (analog): bugünün imzası = (ana yön, 20g bant içindeki konum: alt/orta/üst, RSI: <40/40-60/>60, hacim: düşük/normal/yüksek)
#         Son ~4 yılda aynı imzalı günler bulunur → 10 gün sonraki getirinin medyanı, yükselme oranı, n. n < 15 ise "güvenilmez".
BAGLAM = {}
MAKRO_TAKVIM = [  # sabit, bilinen tarihler (güncellenmeli)
    (date(2027, 1, 21), "TCMB faiz kararı (PPK)"),
]


def endeks_baglami(hist, endeks):
    if endeks is None or len(endeks) < 220:
        return None
    a_, b_ = hist["Close"].copy(), endeks["Close"].copy()
    a_.index = pd.to_datetime(a_.index).tz_localize(None).normalize()
    b_.index = pd.to_datetime(b_.index).tz_localize(None).normalize()
    df = pd.concat([a_.rename("h"), b_.rename("e")], axis=1, join="inner").dropna()
    if len(df) < 130:
        return None
    r = df.pct_change().dropna().tail(120)
    beta = float(r["h"].cov(r["e"]) / r["e"].var())
    rho = float(r["h"].corr(r["e"]))
    e = b_.dropna()
    s50, s200 = float(e.rolling(50).mean().iloc[-1]), float(e.rolling(200).mean().iloc[-1])
    ek = float(e.iloc[-1])
    trend = 1 if (ek > s200 and s50 > s200) else -1 if (ek < s200 and s50 < s200) else 0
    gun = float(e.iloc[-1] / e.iloc[-2] - 1)
    hafta = float(e.iloc[-1] / e.iloc[-6] - 1) if len(e) > 6 else 0.0
    gg = float((df["h"].iloc[-1] / df["h"].iloc[-21] - 1) - (df["e"].iloc[-1] / df["e"].iloc[-21] - 1)) if len(df) > 21 else 0.0
    e20 = e.tail(20)
    kon = (ek - float(e20.min())) / (float(e20.max()) - float(e20.min())) if e20.max() > e20.min() else 0.5
    return {"beta": beta, "rho": rho, "trend": trend, "gun": gun, "hafta": hafta, "goreli": gg, "seviye": ek, "s50": s50, "s200": s200,
            "kon": kon, "ust20": float(e20.max()), "alt20": float(e20.min())}


def olay_riski(info, haberler, sembol):
    out = []
    bugun = (datetime.now(timezone.utc) + timedelta(hours=3)).date()
    for anahtar in ("earningsTimestamp", "earningsTimestampStart"):
        ts = (info or {}).get(anahtar)
        if ts:
            try:
                t = datetime.fromtimestamp(int(ts), tz=timezone.utc).date()
                g = (t - bugun).days
                if 0 <= g <= 21:
                    out.append(("ORTA", f"Bilanço açıklaması yakın ({t:%d.%m.%Y}, {g} gün sonra): bilanço günlerinde fiyat teknik seviyeleri dinlemeden sert hareket edebilir."))
                break
            except Exception:
                pass
    if sembol.endswith(".IS"):
        for t, ad in MAKRO_TAKVIM:
            g = (t - bugun).days
            if 0 <= g <= 14:
                out.append(("ORTA", f"{ad}: {t:%d.%m.%Y} ({g} gün sonra). Karar günü tüm BIST sert oynayabilir."))
        if 1 <= bugun.day <= 5 or bugun.day >= 28:
            out.append(("BİLGİ", "TÜFE (enflasyon) her ayın 3'ünde saat 10:00'da açıklanır (hafta sonuna denk gelirse ilk iş günü); açıklama günü piyasa oynak olabilir."))
    kotu = [h for h in (haberler or []) if h.get("isaret") == "🔴"]
    if kotu:
        out.append(("ORTA", f"Son haberlerin {len(kotu)} tanesinde riskli kelimeler var (ör. \"{kotu[0]['baslik'][:80]}\"). Kötü haber teknik desteği bir günde kırabilir; KAP'ı kontrol et."))
    if sembol.endswith(".IS"):
        out.append(("BİLGİ", "KAP bildirimleri (sermaye artırımı, pay satışı, ihale, dava) burada otomatik okunmuyor; işlem öncesi kap.org.tr'den hissenin son bildirimlerine bak."))
    return out


def buyuk_oyuncu_izi(d, bakis=120):
    x = d.tail(bakis + 10)
    if x["Volume"].tail(60).sum() <= 0:
        return []
    ort = x["Volume"].rolling(20).mean().shift(1)
    out = []
    for i in range(20, len(x)):
        v, o_ = float(x["Volume"].iloc[i]), float(ort.iloc[i]) if pd.notna(ort.iloc[i]) else 0
        if o_ <= 0 or v < 2.5 * o_:
            continue
        b = x.iloc[i]
        rng_ = float(b["High"] - b["Low"])
        a_ = float(b["ATR"]) if pd.notna(b["ATR"]) else rng_
        if rng_ <= 0:
            continue
        kon = (float(b["Close"]) - float(b["Low"])) / rng_
        yuk = b["Close"] >= x["Close"].iloc[i - 1]
        if rng_ < 0.7 * a_:
            tip = "EMİLİM (büyük hacim, dar fiyat: büyük el karşı tarafı topluyor olabilir)"
        elif kon >= 0.7 and yuk:
            tip = "BİRİKİM izi (yüksek hacimle güçlü kapanış: alım)"
        elif kon <= 0.3 and not yuk:
            tip = "DAĞITIM izi (yüksek hacimle zayıf kapanış: satış)"
        else:
            tip = "Kararsız yüksek hacim"
        g5 = float(x["Close"].iloc[i + 5] / b["Close"] - 1) if i + 5 < len(x) else None
        g10 = float(x["Close"].iloc[i + 10] / b["Close"] - 1) if i + 10 < len(x) else None
        out.append({"t": x.index[i], "kat": v / o_, "tip": tip, "fiyat": float(b["Close"]), "g5": g5, "g10": g10,
                    "gun_once": len(x) - 1 - i})
    return out[-6:]


def benzer_gecmis(d, ufuk=10, yil=4):
    """Bugünün imzasına benzeyen geçmiş günler ve sonrasında ne olduğu."""
    x = d.tail(252 * yil + ufuk).copy()
    if len(x) < 300:
        return None
    c = x["Close"]
    yon = np.where((c > x["SMA200"]) & (x["SMA50"] > x["SMA200"]), 1, np.where((c < x["SMA200"]) & (x["SMA50"] < x["SMA200"]), -1, 0))
    hi20, lo20 = x["High"].rolling(20).max(), x["Low"].rolling(20).min()
    kon = ((c - lo20) / (hi20 - lo20).replace(0, np.nan)).fillna(0.5)
    kb = np.where(kon < 0.33, 0, np.where(kon > 0.66, 2, 1))
    rb = np.where(x["RSI"] < 40, 0, np.where(x["RSI"] > 60, 2, 1))
    vr = (x["Volume"] / x["HACIM_ORT"].replace(0, np.nan)).fillna(1.0)
    vb = np.where(vr < 0.8, 0, np.where(vr > 1.5, 2, 1))
    imza = pd.Series(list(zip(yon, kb, rb, vb)), index=x.index)
    ileri = c.shift(-ufuk) / c - 1
    bugun = imza.iloc[-1]
    gecmis = [(t, float(ileri.loc[t])) for t in imza.index[200:-ufuk] if imza.loc[t] == bugun and pd.notna(ileri.loc[t])]
    # aynı olayı tekrar saymamak için en az 5 gün arayla örnekle
    secili, son_t = [], None
    for t, r in gecmis:
        if son_t is None or (x.index.get_loc(t) - x.index.get_loc(son_t)) >= 5:
            secili.append((t, r))
            son_t = t
    if not secili:
        return {"n": 0}
    rr = np.array([r for _, r in secili])
    adlar = ({1: "yükseliş trendi", -1: "düşüş trendi", 0: "karışık trend"}[bugun[0]], ["bandın altı", "bandın ortası", "bandın üstü"][bugun[1]],
             ["RSI düşük", "RSI orta", "RSI yüksek"][bugun[2]], ["hacim düşük", "hacim normal", "hacim yüksek"][bugun[3]])
    return {"n": len(rr), "medyan": float(np.median(rr)), "yukselme": float((rr > 0).mean()), "en_kotu": float(rr.min()), "en_iyi": float(rr.max()),
            "ufuk": ufuk, "imza": ", ".join(adlar), "son": [(t, r) for t, r in secili[-3:]]}


def sonuc_karari(d, an, haf, ns, kp, u, eb, olay, izler, bg, sembol):
    """Hepsini tek bir sonuca bağlar: hisse planı + endeks + olay riski + büyük oyuncu izi + benzer geçmiş."""
    puan, nedenler = 0, []
    ana = ana_trend_oku(d, haf)
    puan += ana["yon"]
    nedenler.append(("+" if ana["yon"] > 0 else "-" if ana["yon"] < 0 else "0", f"Hissenin ana yönü {tr_kucuk(ana['ad'])}."))
    if u:
        p_ = 1 if u["puan"] >= 6 else -1 if u["puan"] <= 3 else 0
        puan += p_
        nedenler.append(("+" if p_ > 0 else "-" if p_ < 0 else "0", f"Usta kontrol listesi {u['puan']}/7."))
    if eb:
        p_ = eb["trend"] + (-1 if eb["gun"] < -0.015 else 0)
        puan += max(min(p_, 1), -2)
        nedenler.append(("+" if eb["trend"] > 0 else "-" if eb["trend"] < 0 else "0",
                         f"Endeks ({BAGLAM.get('endeks_ad', 'endeks')}) {'yükseliş' if eb['trend'] > 0 else 'düşüş' if eb['trend'] < 0 else 'kararsız'} eğiliminde, bugün %{eb['gun'] * 100:+.1f}; "
                         f"hisse endeksle %{eb['rho'] * 100:.0f} uyumlu hareket ediyor (beta {eb['beta']:.2f})."))
        if eb["goreli"] > 0.03:
            puan += 1
            nedenler.append(("+", f"Son 20 günde endeksten %{eb['goreli'] * 100:.1f} daha güçlü: güçlü hisse."))
        elif eb["goreli"] < -0.03:
            puan -= 1
            nedenler.append(("-", f"Son 20 günde endeksin %{abs(eb['goreli']) * 100:.1f} gerisinde: zayıf hisse."))
    if any(s_ == "ORTA" for s_, _ in olay):
        puan -= 1
        nedenler.append(("-", "Yakında sert hareket yaratabilecek bir olay/haber riski var."))
    son_iz = [z for z in izler if z["gun_once"] <= 15]
    if son_iz:
        z = son_iz[-1]
        p_ = 1 if z["tip"].startswith("BİRİKİM") else -1 if z["tip"].startswith("DAĞITIM") else 0
        puan += p_
        nedenler.append(("+" if p_ > 0 else "-" if p_ < 0 else "0", f"{z['gun_once']} gün önce {z['kat']:.1f} kat hacimle {z['tip'].split('(')[0].strip().lower()}."))
    if bg and bg.get("n", 0) >= 15:
        p_ = 1 if (bg["yukselme"] >= 0.6 and bg["medyan"] > 0) else -1 if (bg["yukselme"] <= 0.4 and bg["medyan"] < 0) else 0
        puan += p_
        nedenler.append(("+" if p_ > 0 else "-" if p_ < 0 else "0",
                         f"Benzer {bg['n']} geçmiş durumda {bg['ufuk']} gün sonra %{bg['yukselme'] * 100:.0f} oranında yükselmiş (medyan %{bg['medyan'] * 100:+.1f})."))
    hb = BAGLAM.get("haber") or {}
    if abs(hb.get("ton", 0)) >= 1.5:
        puan += 1 if hb["ton"] > 0 else -1
        nedenler.append(("+" if hb["ton"] > 0 else "-", f"Son 3 günün haber akışı ağırlıkla {'olumlu' if hb['ton'] > 0 else 'olumsuz'} (ton {hb['ton']:+.1f})."))
    for i_, m_ in BAGLAM.get("ek_neden", []) or []:
        puan += {"+": 1, "-": -1}.get(i_, 0)
        nedenler.append((i_, m_))
    if puan >= 3:
        karar, renk = "OLUMLU", "poz"
        cumle = "Hisse, endeks ve geçmiş davranış aynı yönde. Plan dahilinde, belirlenen zarar kes fiyatıyla alım düşünülebilir."
    elif puan <= -2:
        karar, renk = "OLUMSUZ", "neg"
        cumle = "Riskler ağır basıyor. Yeni alım için uygun değil; elinde olan için zarar kes seviyesine sadık kalmak gerekir."
    else:
        karar, renk = "BEKLE / TEMKİNLİ", "ai"
        cumle = "Tablo karışık. Net bir onay (seviye kırılımı ya da destekte tutunma) gelmeden acele etmemek daha doğru."
    risk = []
    if eb:
        r1 = ns["R"][0]["p"] if ns and ns.get("R") else None
        risk.append(f"Endeks yarın %2 düşerse bu hissede ortalama ilişkiye göre ~%{abs(eb['beta']) * 2:.1f} düşüş beklenir; "
                    + ("bu, hisseyi zarar kes seviyesine yaklaştırabilir." if kp and kp.get("yakin") and (ns["k"] * (1 - abs(eb['beta']) * 0.02)) <= kp["yakin"]["stop"] * 1.02
                       else "zarar kes seviyesi bu hareketin altında kalıyor."))
        if eb["kon"] > 0.85:
            risk.append(f"Endeks 20 günlük bandının tepesinde ({fp(eb['ust20'])}); endeks geri çekilirse güçlü hisseler de etkilenir.")
        elif eb["kon"] < 0.15:
            risk.append(f"Endeks 20 günlük bandının dibinde ({fp(eb['alt20'])}); burası kırılırsa piyasa geneli satış hızlanabilir.")
    return {"karar": karar, "renk": renk, "cumle": cumle, "nedenler": nedenler, "puan": puan, "risk": risk}


def ui_sonuc(sk, eb, olay, izler, bg):
    if not sk:
        return
    isr = {"+": ("poz", "▲"), "-": ("neg", "▼"), "0": ("", "•")}
    ned = "".join(f"<li><span class='{isr[i_][0]}'>{isr[i_][1]}</span> {m}</li>" for i_, m in sk["nedenler"])
    rsk = "".join(f"<li><span class='neg'>!</span> {_e(m)}</li>" for m in sk["risk"]) + \
          "".join(f"<li><span class='{'neg' if s_ == 'ORTA' else ''}'>{'!' if s_ == 'ORTA' else '•'}</span> {_e(m)}</li>" for s_, m in olay)
    st.markdown(f"<div class='ui-kart karar {sk['renk']}'><div class='ui-etiket'>SONUÇ · hisse + endeks + olaylar + geçmiş</div>"
                f"<span class='rozet {sk['renk']}' style='font-size:.9rem;padding:4px 14px'>{_e(sk['karar'])}</span>"
                f"<div class='metin' style='margin:8px 0'>{_e(sk['cumle'])}</div><ul class='madde'>{ned}</ul>"
                + (f"<div class='ui-etiket' style='margin-top:12px'>Dikkat edilecek riskler</div><ul class='madde'>{rsk}</ul>" if rsk else "")
                + "</div>", unsafe_allow_html=True)
    with st.expander("Büyük oyuncu izi ve geçmişte benzer durumlar"):
        if izler:
            st.markdown("**Olağan dışı hacim günleri (son ~6 ay)**")
            st.dataframe(pd.DataFrame([(f"{z['t']:%d.%m.%Y}", f"{z['kat']:.1f}x", z["tip"], fp(z["fiyat"]),
                                        f"%{z['g5'] * 100:+.1f}" if z["g5"] is not None else "henüz yok",
                                        f"%{z['g10'] * 100:+.1f}" if z["g10"] is not None else "henüz yok") for z in reversed(izler)],
                                      columns=["Tarih", "Hacim (normalin)", "Ne oldu?", "Fiyat", "5 gün sonra", "10 gün sonra"]),
                         hide_index=True, use_container_width=True)
            st.caption("Büyük alıcı/satıcıların izi hacimden tahmin edilir. Gerçek aracı kurum dağılımı (AKD) ve takas verisi ücretlidir; burada yoktur. "
                       "Aynı fiyat bölgesine dönüldüğünde bu günlerdeki davranış (alım ya da satış) tekrar edebilir.")
        else:
            st.write("Son 6 ayda olağan dışı (2,5 katı aşan) hacim günü yok ya da hacim verisi yok.")
        if bg and bg.get("n", 0) > 0:
            st.markdown(f"**Bugüne benzeyen geçmiş günler** ({_e(bg['imza'])})")
            st.write(f"Son ~4 yılda {bg['n']} kez benzer durum oldu. {bg['ufuk']} iş günü sonra fiyat bunların %{bg['yukselme'] * 100:.0f}'inde yüksekti; "
                     f"medyan sonuç %{bg['medyan'] * 100:+.1f}, en kötü %{bg['en_kotu'] * 100:+.1f}, en iyi %{bg['en_iyi'] * 100:+.1f}."
                     + (" Örnek sayısı az (15'in altı): sonuç güvenilir değil." if bg["n"] < 15 else ""))
            st.caption("Son benzer tarihler: " + ", ".join(f"{t:%d.%m.%Y} (%{r * 100:+.1f})" for t, r in bg["son"]))
        if eb:
            st.markdown("**Endeksle ilişki**")
            st.write(f"Beta {eb['beta']:.2f}: endeks %1 hareket ettiğinde hisse ortalama %{abs(eb['beta']):.2f} hareket ediyor. "
                     f"Uyum (korelasyon) %{eb['rho'] * 100:.0f}: " + ("hisse büyük ölçüde endeksle birlikte hareket ediyor; endeks düşerken tek başına yükselmesi zor."
                                                                     if eb["rho"] > 0.6 else "hisse kendi hikâyesiyle de hareket edebiliyor."))



# ======================= TAHMİN KARNESİ · TAHMİN DEFTERİ · İŞLEM GÜNLÜĞÜ · YEDEKLE/GERİ YÜKLE =======================
# Tahmin karnesi (dürüstlük ölçümü):
#   Geçmişe dönük tekrar: son ~150 günün her 3. gününde, YALNIZCA o güne kadarki veriyle seviyeler yeniden hesaplanır
#   (ileriye bakma yok). R1'e S1'den önce dokunma olasılığı p = (K − S1)/(R1 − S1); sonuç o = 1 (önce R1) / 0 (önce S1), 20 gün içinde.
#   Brier skoru = ort[(p − o)²]  → 0 mükemmel, 0,25 = yazı-tura. Kalibrasyon: p kovaları (<%35, %35-65, >%65) için ort. p ↔ gerçekleşen oran.
#   5 günlük aralık kapsaması: |ln(K₍t+5₎/K_t)| ≤ σ_t·√5 olan günlerin oranı (hedef ~%68).
# Tahmin defteri: her açılışta (sembol, son veri günü) başına bir satır: fiyat, 5g aralık, R1, S1, p, SONUÇ kararı. Vadesi dolanlar puanlanır.
# İşlem günlüğü: R çarpanı = (çıkış − giriş)/(giriş − stop) (açığa satışta işaret ters); beklenen değer = ort(R).
TAHMIN_DEFTERI = Path(__file__).with_name("tahmin_defteri.csv")
GUNLUK = Path(__file__).with_name("islem_gunlugu.csv")
GUNLUK_KOLON = ["tarih", "sembol", "yon", "giris", "stop", "hedef", "adet", "cikis_tarihi", "cikis", "hata_etiketi", "not"]
HATA_ETIKETLERI = ["", "Plana uydum", "Erken çıktım", "Geç çıktım", "Stop'u kaydırdım", "Kovaladım (plan dışı giriş)",
                   "Haberle işlem", "Fazla büyük pozisyon", "Stop koymadım"]


def tahmin_geri_test(d, adim=3, bakis=150, ufuk=20):
    """Geçmişe dönük, ileriye bakmadan: seviye olasılıklarının ve 5 günlük aralığın gerçekte tutma oranı."""
    n = len(d)
    if n < bakis + 260:
        return None
    kayit, kaps = [], []
    for t in range(n - bakis, n - 5, adim):
        sub = d.iloc[:t + 1]
        mt = ha.guvenli(lambda: keskin_seviyeler(sub))
        k = float(sub["Close"].iloc[-1])
        sig = ks_sigma(sub)
        kaps.append(abs(math.log(float(d["Close"].iloc[t + 5]) / k)) <= sig * 5 ** 0.5)
        if not mt or not mt["al"] or not mt["sat"]:
            continue
        r1, s1 = mt["sat"][0].get("capa", mt["sat"][0]["merkez"]), mt["al"][0].get("capa", mt["al"][0]["merkez"])
        if not (s1 < k < r1):
            continue
        p = (k - s1) / (r1 - s1)
        o = None
        for j in range(t + 1, min(t + 1 + ufuk, n)):
            ust, alt = d["High"].iloc[j] >= r1, d["Low"].iloc[j] <= s1
            if ust and alt:
                break
            if ust or alt:
                o = 1 if ust else 0
                break
        if o is not None:
            kayit.append((p, o))
    if not kayit:
        return {"n": 0, "kapsama": float(np.mean(kaps)) if kaps else None, "n_kaps": len(kaps)}
    p = np.array([x[0] for x in kayit])
    o = np.array([x[1] for x in kayit])
    kova = []
    for ad, lo, hi in (("%35 altı", 0, 0.35), ("%35–65", 0.35, 0.65), ("%65 üstü", 0.65, 1.01)):
        m = (p >= lo) & (p < hi)
        if m.sum():
            kova.append((ad, int(m.sum()), float(p[m].mean()), float(o[m].mean())))
    return {"n": len(kayit), "brier": float(np.mean((p - o) ** 2)), "kova": kova,
            "kapsama": float(np.mean(kaps)) if kaps else None, "n_kaps": len(kaps)}


@st.cache_data(ttl=3600, show_spinner="Tahmin karnesi hesaplanıyor (geçmişe dönük tekrar)...")
def tahmin_geri_test_onbellek(sembol, son_tarih, ufuk_ayar, d):
    return tahmin_geri_test(d)


def tahmin_deftere_yaz(sembol, d, ns, sonuc):
    """Bugünkü tahmini deftere ekler (aynı sembol + aynı veri günü ikinci kez yazılmaz)."""
    try:
        son = f"{d.index[-1]:%Y-%m-%d}"
        satir = {"kayit": f"{datetime.now(timezone.utc) + timedelta(hours=3):%Y-%m-%d %H:%M}", "sembol": sembol, "veri_gunu": son,
                 "fiyat": round(ns["k"], 4), "ar5_alt": ns["ar5"][0], "ar5_ust": ns["ar5"][1],
                 "r1": ns["R"][0]["p"] if ns["R"] else "", "s1": ns["S"][0]["p"] if ns["S"] else "",
                 "p_r1_once": round(ns["once"], 4) if ns.get("once") is not None else "",
                 "sonuc": (sonuc or {}).get("karar", "")}
        if TAHMIN_DEFTERI.exists():
            eski = pd.read_csv(TAHMIN_DEFTERI, dtype=str, encoding="utf-8-sig")
            if ((eski["sembol"] == sembol) & (eski["veri_gunu"] == son)).any():
                return 0
        yeni = not TAHMIN_DEFTERI.exists()
        with open(TAHMIN_DEFTERI, "a", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=list(satir))
            if yeni:
                w.writeheader()
            w.writerow(satir)
        return 1
    except Exception:
        return -1


def tahmin_defteri_puanla(sembol, d):
    """Bu sembolün vadesi dolmuş canlı tahminlerini gerçekleşenle karşılaştırır."""
    if not TAHMIN_DEFTERI.exists():
        return None
    try:
        df = pd.read_csv(TAHMIN_DEFTERI, encoding="utf-8-sig")
    except Exception:
        return None
    df = df[df["sembol"] == sembol]
    if df.empty:
        return {"toplam": 0}
    idx = pd.to_datetime(d.index).tz_localize(None).normalize()
    c = pd.Series(d["Close"].values, index=idx)
    sonuc, kaps, karar = [], [], []
    for _, r in df.iterrows():
        t = pd.Timestamp(r["veri_gunu"])
        if t not in c.index:
            continue
        i = c.index.get_loc(t)
        if i + 5 < len(c):
            kaps.append(float(r["ar5_alt"]) <= c.iloc[i + 5] <= float(r["ar5_ust"]))
        if i + 10 < len(c) and isinstance(r.get("sonuc"), str) and r["sonuc"]:
            g = c.iloc[i + 10] / c.iloc[i] - 1
            if r["sonuc"] == "OLUMLU":
                karar.append(g > 0)
            elif r["sonuc"] == "OLUMSUZ":
                karar.append(g < 0)
        sonuc.append(r)
    return {"toplam": len(df), "kaps": (float(np.mean(kaps)), len(kaps)) if kaps else None,
            "karar": (float(np.mean(karar)), len(karar)) if karar else None, "son": df.tail(8)}


def karne_goster(sembol, d):
    st.markdown("Panel her gün tahmin üretiyor: seviyeler, olasılıklar, beklenen aralık, SONUÇ kararı. Burada bu tahminlerin **gerçekte ne kadar tuttuğu** ölçülür. "
                "Profesyoneller bir sisteme ancak bu karne iyiyse güvenir.")
    gt = tahmin_geri_test_onbellek(sembol, f"{d.index[-1]:%Y-%m-%d}", KS_AYAR.get("ufuk"), d)
    st.subheader("1) Geçmişe dönük karne (son ~150 gün, ileriye bakmadan)")
    if not gt:
        st.info("Bu ölçüm için en az ~1,5 yıllık veri gerekir.")
    else:
        c1, c2, c3 = st.columns(3)
        if gt.get("kapsama") is not None:
            c1.metric("5 günlük aralık tuttu", f"%{gt['kapsama'] * 100:.0f}", f"hedef ~%68 · {gt['n_kaps']} gün", delta_color="off")
        if gt["n"]:
            c2.metric("Brier skoru (R1/S1)", f"{gt['brier']:.3f}", "0,25 = yazı-tura; düşük = iyi", delta_color="off")
            c3.metric("Ölçülen tahmin", f"{gt['n']}")
            iyi = gt["brier"] < 0.22
            (st.success if iyi else st.warning)(
                "R1'e mi S1'e mi önce gidileceği olasılığı yazı-turadan daha iyi tahmin ediliyor." if iyi else
                "R1/S1 olasılığı bu hissede yazı-turadan belirgin şekilde iyi değil: seviyeleri yön tahmini olarak değil, risk sınırı olarak kullan.")
            if gt["kova"]:
                st.dataframe(pd.DataFrame([(ad, n_, f"%{p_ * 100:.0f}", f"%{o_ * 100:.0f}") for ad, n_, p_, o_ in gt["kova"]],
                                          columns=["Panelin verdiği olasılık", "Kaç kez", "Ortalama tahmin", "Gerçekleşen"]),
                             hide_index=True, use_container_width=True)
                st.caption("Kalibrasyon: 'ortalama tahmin' ile 'gerçekleşen' birbirine ne kadar yakınsa olasılıklar o kadar dürüst. "
                           "Örnek: panel %70 dediğinde gerçekten ~%70'inde R1'e önce gidilmişse kalibrasyon iyi.")
        else:
            st.write("Seçilen dönemde puanlanabilir R1/S1 tahmini çıkmadı.")
    st.subheader("2) Canlı tahmin defteri (bu sembol)")
    tp = tahmin_defteri_puanla(sembol, d)
    if not tp or not tp.get("toplam"):
        st.info("Henüz bu sembol için kayıtlı canlı tahmin yok. Panel her açılışta günün tahminini otomatik kaydeder; vadesi dolunca burada puanlanır.")
    else:
        k1, k2 = st.columns(2)
        k1.metric("5 günlük aralık (canlı)", f"%{tp['kaps'][0] * 100:.0f}" if tp["kaps"] else "—", f"{tp['kaps'][1]} tahmin" if tp["kaps"] else "vade dolmadı",
                  delta_color="off")
        k2.metric("SONUÇ kararı isabeti (10 gün)", f"%{tp['karar'][0] * 100:.0f}" if tp["karar"] else "—",
                  f"{tp['karar'][1]} karar" if tp["karar"] else "vade dolmadı / BEKLE kararları sayılmaz", delta_color="off")
        st.dataframe(tp["son"], hide_index=True, use_container_width=True)
        if tp["karar"] and tp["karar"][1] < 30:
            st.caption("30'dan az karar: isabet oranı henüz istatistiksel olarak anlamlı değil.")


def gunluk_oku():
    try:
        if GUNLUK.exists():
            df = pd.read_csv(GUNLUK, encoding="utf-8-sig", dtype=str).fillna("")
            for k in GUNLUK_KOLON:
                if k not in df:
                    df[k] = ""
            return df[GUNLUK_KOLON]
    except Exception:
        pass
    return pd.DataFrame({k: pd.Series(dtype="object") for k in GUNLUK_KOLON})


def gunluk_istatistik(df):
    R = []
    for _, r in df.iterrows():
        g, s_, c_ = a3_dec(r["giris"]), a3_dec(r["stop"]), a3_dec(r["cikis"])
        if g is None or s_ is None or c_ is None or g == s_:
            continue
        yon = -1 if str(r["yon"]).strip().lower() in ("short", "açığa", "kısa", "sat") else 1
        R.append((r, float((c_ - g) / (g - s_)) if yon > 0 else float((g - c_) / (s_ - g))))
    return R


def gunluk_goster():
    st.markdown("Yaptığın her işlemi buraya yaz: **planın** (giriş, stop, hedef) ve **ne olduğu** (çıkış). Ustaların en önemli alışkanlığı budur: "
                "hangi hatayı tekrar ettiğini görürsün. Kazanç TL ile değil **R** ile ölçülür: 1R = stop'ta kaybetmeyi göze aldığın tutar.")
    df = gunluk_oku()
    duz = st.data_editor(df, num_rows="dynamic", use_container_width=True, key="gunluk_editor",
                         column_config={"yon": st.column_config.SelectboxColumn("Yön", options=["long", "short"]),
                                        "hata_etiketi": st.column_config.SelectboxColumn("Hata / not etiketi", options=HATA_ETIKETLERI),
                                        "tarih": st.column_config.TextColumn("Giriş tarihi (GG.AA.YYYY)"),
                                        "cikis_tarihi": st.column_config.TextColumn("Çıkış tarihi")})
    if st.button("Günlüğü kaydet", key="gunluk_kaydet"):
        try:
            if GUNLUK.exists():
                shutil.copy2(GUNLUK, GUNLUK.with_name("islem_gunlugu_yedek.csv"))
            duz.to_csv(GUNLUK, index=False, encoding="utf-8-sig")
            st.success("Kaydedildi.")
        except Exception as e:
            st.error(f"Kaydedilemedi: {e}")
    R = gunluk_istatistik(duz)
    if not R:
        st.info("Kapanmış (çıkış fiyatı girilmiş) işlem yok. Giriş, stop ve çıkış dolunca istatistik çıkar.")
        return
    rr = np.array([x[1] for x in R])
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Kapanan işlem", f"{len(rr)}")
    k2.metric("Kazanma oranı", f"%{(rr > 0).mean() * 100:.0f}")
    k3.metric("Ortalama sonuç", f"{rr.mean():+.2f}R", "işlem başına beklenen değer", delta_color="off")
    k4.metric("En kötü işlem", f"{rr.min():+.2f}R", "−1R'den kötüyse stop'a uyulmamış", delta_color="off")
    if (rr < -1.2).any():
        st.warning(f"{int((rr < -1.2).sum())} işlemde kayıp 1,2R'yi aşmış: stop'a uyulmamış ya da açılış boşluğu olmuş.")
    et = {}
    for r, x in R:
        e_ = str(r["hata_etiketi"]).strip()
        if e_:
            et.setdefault(e_, []).append(x)
    if et:
        st.dataframe(pd.DataFrame([(e_, len(v_), f"{np.mean(v_):+.2f}R") for e_, v_ in sorted(et.items(), key=lambda z: np.mean(z[1]))],
                                  columns=["Etiket", "Kaç kez", "Ortalama sonuç"]), hide_index=True, use_container_width=True)
        st.caption("En kötü ortalamalı etiket, en pahalıya mal olan alışkanlığındır.")
    if len(rr) < 20:
        st.caption("20'den az işlem: istatistikler henüz güvenilir değil.")


def yedek_goster():
    st.markdown("Sitede (Streamlit Cloud) sunucu yeniden başlayınca kayıtlar silinebilir. Ara ara **yedeğini indir**; gerekince **geri yükle**.")
    dosyalar = [("Portföy", PORTFOY), ("Sinyal defteri", DEFTER), ("Tahmin defteri", TAHMIN_DEFTERI), ("İşlem günlüğü", GUNLUK)]
    kol = st.columns(len(dosyalar))
    for (ad, yol), c_ in zip(dosyalar, kol):
        with c_:
            if yol.exists():
                st.download_button(f"⬇ {ad}", data=yol.read_bytes(), file_name=yol.name, mime="text/csv", key=f"ind_{yol.name}")
            else:
                st.caption(f"{ad}: henüz dosya yok")
    yuk = st.file_uploader("Geri yükle (CSV seç: dosya adı aynı olmalı, ör. portfoy.csv)", type=["csv"], accept_multiple_files=True, key="geri_yukle")
    if yuk and st.button("Seçilen dosyaları geri yükle", key="geri_yukle_btn"):
        adlar = {yol.name: yol for _, yol in dosyalar}
        for f in yuk:
            hedef = adlar.get(f.name)
            if not hedef:
                st.error(f"{f.name}: tanınmayan dosya adı ({', '.join(adlar)} olmalı).")
                continue
            try:
                pd.read_csv(io.BytesIO(f.getvalue()), encoding="utf-8-sig")
                if hedef.exists():
                    shutil.copy2(hedef, hedef.with_name(hedef.stem + "_onceki.csv"))
                hedef.write_bytes(f.getvalue())
                st.success(f"{f.name} geri yüklendi.")
            except Exception as e:
                st.error(f"{f.name} okunamadı: {e}")



# ======================= ÇOKLU VARLIK: ALTIN · EMTİA · DÖVİZ · ENDEKS · KRİPTO =======================
# Gram altın (TL)  = Ons altın (USD, GC=F) × USD/TRY ÷ 31,1035   (1 ons = 31,1035 gram)
# Gram gümüş (TL)  = Ons gümüş (USD, SI=F) × USD/TRY ÷ 31,1035
# Hesaplanan seriler kapalıçarşı/banka fiyatından makas ve vergi kadar farklı olabilir; teknik seviyeler için yön ve yapı aynıdır.
# Gram getirisi ayrıştırma: (1 + r_gram) = (1 + r_ons) × (1 + r_kur)  → ons etkisi ve kur etkisi ayrı gösterilir.
VARLIKLAR = {
    "Altın & Emtia": [("Gram altın (TL)", "GRAM-ALTIN"), ("Ons altın (USD)", "GC=F"), ("Gram gümüş (TL)", "GRAM-GUMUS"),
                      ("Ons gümüş (USD)", "SI=F"), ("Brent petrol", "BZ=F"), ("Ham petrol (WTI)", "CL=F"), ("Doğalgaz", "NG=F"),
                      ("Bakır", "HG=F"), ("Platin", "PL=F")],
    "Döviz": [("Dolar/TL", "USDTRY=X"), ("Euro/TL", "EURTRY=X"), ("Sterlin/TL", "GBPTRY=X"), ("Euro/Dolar", "EURUSD=X"),
              ("Dolar endeksi (DXY)", "DX-Y.NYB")],
    "Endeksler": [("BIST 100", "XU100.IS"), ("BIST 30", "XU030.IS"), ("BIST Banka", "XBANK.IS"), ("BIST Sınai", "XUSIN.IS"),
                  ("S&P 500", "^GSPC"), ("Nasdaq", "^IXIC"), ("DAX", "^GDAXI")],
    "Kripto": [("Bitcoin", "BTC-USD"), ("Ethereum", "ETH-USD"), ("Solana", "SOL-USD"), ("XRP", "XRP-USD"), ("BNB", "BNB-USD")],
}
SENTETIK = {"GRAM-ALTIN": ("GC=F", "Gram Altın (TL, hesaplanan)"), "GRAM-GUMUS": ("SI=F", "Gram Gümüş (TL, hesaplanan)")}
ONS_GRAM = 31.1035


def varlik_turu(sembol):
    if sembol in SENTETIK or sembol.endswith("=F"):
        return "emtia"
    if sembol.endswith("=X") or sembol == "DX-Y.NYB":
        return "doviz"
    if sembol.startswith("^") or sembol in ("XU100.IS", "XU030.IS", "XBANK.IS", "XUSIN.IS", "XU050.IS", "XUTUM.IS"):
        return "endeks"
    if sembol.endswith(("-USD", "-EUR", "-TRY", "-USDT")):
        return "kripto"
    return "hisse"


def sentetik_gram(ons, kur):
    """Ons (USD) OHLC × USD/TRY kapanışı ÷ 31,1035 → gram TL OHLC. Hacim anlamsız olduğu için 0."""
    o = ons[["Open", "High", "Low", "Close"]].copy()
    o.index = pd.to_datetime(o.index).tz_localize(None).normalize()
    k = kur["Close"].copy()
    k.index = pd.to_datetime(k.index).tz_localize(None).normalize()
    k = k[~k.index.duplicated()].sort_index()
    o = o[~o.index.duplicated()].sort_index()
    k = k.reindex(o.index.union(k.index)).ffill().reindex(o.index)
    g = o.mul(k, axis=0) / ONS_GRAM
    g["Volume"] = 0.0
    return g.dropna()


@st.cache_data(ttl=900, show_spinner="Veri çekiliyor...")
def yukle_varlik(sembol):
    """Sentetik (gram) seriler dahil her varlık için (hist, v). Hisse olmayanlarda bilanço yoktur (v yalnızca info taşır)."""
    if sembol in SENTETIK:
        ana, ad = SENTETIK[sembol]
        try:
            ons = yf.Ticker(ana).history(period="max", auto_adjust=True)
            kur = yf.Ticker("USDTRY=X").history(period="max", auto_adjust=True)
            hist = sentetik_gram(ons, kur)
        except Exception:
            hist = None
        return hist, {"info": {"currency": "TRY", "longName": ad}, "fin": None, "bs": None, "cf": None}
    hist, v = yukle(sembol)
    if varlik_turu(sembol) != "hisse":
        info = (v or {}).get("info", {}) or {}
        v = {"info": info, "fin": None, "bs": None, "cf": None}
    return hist, v


def _ayni_gun(*seriler):
    out = []
    for s_ in seriler:
        x = s_["Close"].copy() if isinstance(s_, pd.DataFrame) else s_.copy()
        x.index = pd.to_datetime(x.index).tz_localize(None).normalize()
        out.append(x[~x.index.duplicated()])
    return pd.concat(out, axis=1, join="inner").dropna()


def altin_baglami(sembol, hist):
    """Altın/gümüşü etkileyenler: dolar endeksi, ABD 10 yıllık faiz, kur (gram için), altın/gümüş oranı. Dönüş: (satırlar, ek_nedenler)."""
    if sembol not in ("GRAM-ALTIN", "GC=F", "GRAM-GUMUS", "SI=F"):
        return None
    sat, ek = [], []
    dxy, tnx = benchmark_yukle("DX-Y.NYB"), benchmark_yukle("^TNX")
    ons = benchmark_yukle("GC=F" if "ALTIN" in sembol or sembol == "GC=F" else "SI=F")
    if dxy is not None and len(dxy) > 130 and ons is not None:
        df = _ayni_gun(ons, dxy)
        r = df.pct_change().dropna().tail(120)
        rho = float(r.iloc[:, 0].corr(r.iloc[:, 1]))
        d20 = float(df.iloc[-1, 1] / df.iloc[-21, 1] - 1)
        sat.append(("Dolar endeksi (DXY)", f"%{d20 * 100:+.1f} (20 gün)", f"Ons ile ilişki {rho:+.2f}: dolar güçlenince altın genelde zayıflar."
                    + (" Son 20 günde dolar zayıfladı: altın için destekleyici." if d20 < -0.01 else
                       " Son 20 günde dolar güçlendi: altın için baskı." if d20 > 0.01 else "")))
        if d20 < -0.01:
            ek.append(("+", f"Dolar endeksi son 20 günde %{d20 * 100:.1f}: zayıf dolar altını destekler."))
        elif d20 > 0.01:
            ek.append(("-", f"Dolar endeksi son 20 günde %{d20 * 100:+.1f}: güçlü dolar altına baskı yapar."))
    if tnx is not None and len(tnx) > 30:
        t_ = tnx["Close"].dropna()
        df_ = float(t_.iloc[-1] - t_.iloc[-21])
        sat.append(("ABD 10 yıllık faiz", f"%{float(t_.iloc[-1]):.2f} ({df_:+.2f} puan, 20 gün)",
                    "Faiz düşünce faiz getirmeyen altının cazibesi artar, yükselince azalır."))
        if df_ < -0.15:
            ek.append(("+", "ABD faizleri son 20 günde düştü: altın lehine."))
        elif df_ > 0.15:
            ek.append(("-", "ABD faizleri son 20 günde yükseldi: altın aleyhine."))
    if sembol.startswith("GRAM"):
        kur = benchmark_yukle("USDTRY=X")
        if kur is not None and ons is not None:
            df = _ayni_gun(ons, kur)
            for ad, g in (("1 ay", 21), ("3 ay", 63), ("1 yıl", 252)):
                if len(df) > g:
                    ro = float(df.iloc[-1, 0] / df.iloc[-g - 1, 0] - 1)
                    rk = float(df.iloc[-1, 1] / df.iloc[-g - 1, 1] - 1)
                    sat.append((f"Gram getirisi ({ad})", f"%{((1 + ro) * (1 + rk) - 1) * 100:+.1f}",
                                f"ons etkisi %{ro * 100:+.1f}, kur (dolar/TL) etkisi %{rk * 100:+.1f}"))
            rk20 = float(df.iloc[-1, 1] / df.iloc[-21, 1] - 1) if len(df) > 21 else 0
            ek.append(("+" if rk20 > 0 else "0", f"Dolar/TL son 20 günde %{rk20 * 100:+.1f}: kur yükseldikçe gram altın ons düşse bile destek bulur."))
    au, ag = benchmark_yukle("GC=F"), benchmark_yukle("SI=F")
    if au is not None and ag is not None:
        df = _ayni_gun(au, ag)
        if len(df) > 260:
            oran = df.iloc[:, 0] / df.iloc[:, 1]
            o_, ort = float(oran.iloc[-1]), float(oran.tail(252 * 5).mean())
            sat.append(("Altın/gümüş oranı", f"{o_:.1f} (5 yıl ort. {ort:.1f})",
                        "Ortalamanın çok üstündeyse gümüş görece ucuz, altındaysa altın görece ucuz sayılır."))
    return {"satir": sat, "ek": ek}


def ui_varlik_baglami(sembol, hist):
    ab = ha.guvenli(lambda: altin_baglami(sembol, hist))
    if not ab or not ab["satir"]:
        return
    h = "".join(f"<li><b>{_e(a)}</b>: <span class='mono'>{_e(b)}</span> · {_e(c)}</li>" for a, b, c in ab["satir"])
    st.markdown(f"<div class='ui-kart'><div class='ui-etiket'>Altını etkileyenler</div><ul class='madde'>{h}</ul></div>", unsafe_allow_html=True)
    if sembol.startswith("GRAM"):
        st.caption("Gram fiyatı ons × dolar/TL ÷ 31,1035 ile hesaplanır; kuyumcu/banka fiyatı makas ve vergi kadar farklı olabilir. Hacim verisi yoktur.")


def haftalik_seviyeler(d, yv, n=3):
    """Haftalık grafikteki büyük tepe/dipler: fiyatın üstündeki en yakın 2 direnç, altındaki en yakın 2 destek."""
    try:
        w = d[["Open", "High", "Low", "Close"]].resample("W").agg({"Open": "first", "High": "max", "Low": "min", "Close": "last"}).dropna().tail(156)
    except Exception:
        return None
    if len(w) < 30:
        return None
    k = float(d["Close"].iloc[-1])
    ph, pl = swing_noktalari(w, n)
    a_w = float((w["High"] - w["Low"]).tail(20).mean())
    kum = seviye_kumele(list(ph.values) + list(pl.values), 0.5 * a_w)
    ust = sorted([p for p, c in kum if p > k * 1.003])[:2]
    alt = sorted([p for p, c in kum if p < k * 0.997], reverse=True)[:2]
    zirve = float(w["High"].max())
    return {"R": [yv(x) for x in ust], "S": [yv(x) for x in alt], "zirve": yv(zirve), "zirve_yakin": k >= zirve * 0.97}



# ======================= HABER AKIŞI: TÜRKÇE (Google Haberler RSS) + YAHOO · VARLIĞA ÖZEL ETKİ KURALLARI =======================
# Her varlık için Türkçe arama sorguları + ilgili Yahoo sembolleri birleştirilir, başlıklar tekilleştirilir.
# Etki: başlık, varlığın türüne göre kural listesinde taranır → (+1 / −1, neden). Örn. altın: "savaş, gerilim" → +1 (güvenli liman),
#       "Fed faiz artırımı" → −1; petrol: "OPEC kesinti" → +1, "stoklar arttı" → −1. Kural yoksa genel olumlu/olumsuz kelimeler.
# Haber tonu = son 3 gündeki haberlerin etki toplamı (yeni haber daha ağır: 1, 2. gün 0,7, 3. gün 0,4). |ton| ≥ 1,5 ise SONUÇ'a girer.
# Sınır: kelime kuralıdır, haberi "anlamaz"; ironi, yalanlama, "beklentiden az düştü" gibi cümleleri yanlış okuyabilir.
import urllib.parse as _uparse
import urllib.request as _ureq
import xml.etree.ElementTree as _ET
from email.utils import parsedate_to_datetime as _rfc_tarih

HABER_SORGU = {
    "GRAM-ALTIN": ["gram altın", "altın fiyatları ons"], "GC=F": ["altın fiyatları ons", "gold price"],
    "GRAM-GUMUS": ["gümüş fiyatları"], "SI=F": ["gümüş fiyatları", "silver price"], "PL=F": ["platin fiyatı"],
    "BZ=F": ["brent petrol", "petrol fiyatları OPEC"], "CL=F": ["petrol fiyatları", "WTI petrol"], "NG=F": ["doğalgaz fiyatları"],
    "HG=F": ["bakır fiyatları"], "USDTRY=X": ["dolar kuru TL", "Merkez Bankası faiz kararı"], "EURTRY=X": ["euro kuru TL"],
    "GBPTRY=X": ["sterlin TL"], "EURUSD=X": ["euro dolar paritesi"], "DX-Y.NYB": ["dolar endeksi Fed"],
    "XU100.IS": ["Borsa İstanbul BIST 100", "borsa günü"], "XU030.IS": ["BIST 30 borsa"], "XBANK.IS": ["bankacılık endeksi borsa"],
    "XUSIN.IS": ["sanayi endeksi borsa"], "^GSPC": ["S&P 500 Wall Street"], "^IXIC": ["Nasdaq teknoloji hisseleri"], "^GDAXI": ["DAX Avrupa borsaları"],
    "BTC-USD": ["bitcoin"], "ETH-USD": ["ethereum"], "SOL-USD": ["solana kripto"], "XRP-USD": ["XRP ripple"], "BNB-USD": ["BNB binance coin"],
}
YAHOO_EK = {"GRAM-ALTIN": ["GC=F", "GLD"], "GC=F": ["GC=F", "GLD"], "GRAM-GUMUS": ["SI=F", "SLV"], "SI=F": ["SI=F", "SLV"],
            "BZ=F": ["BZ=F", "CL=F"], "CL=F": ["CL=F", "BZ=F"], "USDTRY=X": ["USDTRY=X", "TUR"], "XU100.IS": ["TUR"], "XU030.IS": ["TUR"]}

_K = lambda *w: "|".join(w)
ETKI_KURALLARI = {
    "altin": [
        (_K("savaş", "çatışma", "gerilim", "saldırı", "füze", "jeopolitik", "kriz", "war", "conflict", "tension", "attack"), 1, "gerilim/kriz: güvenli liman talebi altını destekler"),
        (_K("faiz indirim", "faizi indir", "gevşeme", "rate cut", "cuts rates", "dovish"), 1, "faiz indirimi: faiz getirmeyen altının cazibesi artar"),
        (_K("faiz artır", "faizi artır", "sıkılaştır", "rate hike", "hawkish"), -1, "faiz artışı: altın aleyhine"),
        (_K("merkez bankaları altın al", "altın rezerv", "central bank buying", "gold reserves"), 1, "merkez bankası alımı: altın talebini artırır"),
        (_K("dolar güçlen", "dolar yüksel", "dollar strengthens", "dollar rises", "dollar gains"), -1, "güçlü dolar: altına baskı"),
        (_K("dolar zayıfla", "dolar geriled", "dollar weakens", "dollar falls"), 1, "zayıf dolar: altını destekler"),
        (_K("ateşkes", "barış", "ceasefire", "peace deal"), -1, "gerilimin azalması: güvenli liman talebi düşer"),
        (_K("enflasyon yüksel", "enflasyon arttı", "inflation rises", "hot inflation"), 1, "enflasyon: değer saklama talebi"),
        (_K("rekor", "zirve", "all-time high", "record high"), 1, "rekor seviye: güçlü ivme (ama kâr satışı riski de artar)"),
    ],
    "petrol": [
        (_K("kesinti", "üretimi azalt", "arzı kıs", "production cut", "cuts output", "supply cut"), 1, "arz kesintisi: fiyatı destekler"),
        (_K("üretimi artır", "arzı artır", "output hike", "raise output", "boost production"), -1, "arz artışı: fiyata baskı"),
        (_K("orta doğu", "ortadoğu", "iran", "hürmüz", "kızıldeniz", "savaş", "saldırı", "gerilim", "middle east", "strait of hormuz", "attack"), 1, "bölgesel risk: arz endişesi fiyatı yükseltir"),
        (_K("yaptırım", "sanction"), 1, "yaptırım: arzı azaltabilir"),
        (_K(r"stok\w* art", "stok artışı", "inventories rose", "stockpiles rise", "crude build"), -1, "stok artışı: talep zayıf"),
        (_K(r"stok\w* (azal|düş|geriled)", "inventories fell", "crude draw"), 1, "stok düşüşü: talep güçlü"),
        (_K("resesyon", "talep endişe", "çin talebi zayıf", "recession", "demand concern", "weak demand"), -1, "talep endişesi: fiyata baskı"),
        (_K("ateşkes", "barış", "ceasefire", "peace"), -1, "gerilimin azalması: risk primi düşer"),
    ],
    "doviz_try": [  # USD/TRY, EUR/TRY: kur yukarı = TL değer kaybı
        (r"fed\b.*(faiz\w* artır|sıkılaştır|hawkish)|(faiz\w* artır|sıkılaştır).*\bfed\b", 1, "Fed sıkılaştırması: dolar küresel olarak güçlenir, kur yukarı"),
        (r"fed\b.*(faiz\w* indir|gevşe)|(faiz\w* indir|gevşe).*\bfed\b", -1, "Fed gevşemesi: dolar küresel olarak zayıflar"),
        (_K("faiz artır", "faizi artırdı", "sıkılaştır"), -1, "TCMB sıkılaştırması: TL'yi destekler, kur baskılanır"),
        (_K("faiz indir", "faizi indirdi", "gevşeme"), 1, "faiz indirimi: TL üzerinde baskı, kur yukarı eğilimli"),
        (_K("rezerv arttı", "rezervler yüksel", "not artır", "kredi notu yüksel"), -1, "rezerv/not iyileşmesi: TL'yi destekler"),
        (_K("rezerv azal", "not düşür", "kredi notu düş", "siyasi belirsizlik", "erken seçim"), 1, "risk artışı: kur yukarı"),
        (_K("enflasyon yüksel", "enflasyon beklenti", "enflasyon arttı"), 1, "yüksek enflasyon: TL'de değer kaybı baskısı"),
    ],
    "bist": [
        (_K("faiz indir", "faizi indirdi", "gevşeme"), 1, "faiz indirimi: hisse senetlerini destekler"),
        (_K("faiz artır", "faizi artırdı", "sıkılaştır"), -1, "faiz artışı: hisselere baskı"),
        (_K("yabancı alım", "yabancı girişi", "not artır", "kredi notu yüksel"), 1, "yabancı ilgisi/not artışı: olumlu"),
        (_K("yabancı çıkış", "yabancı satış", "not düşür", "siyasi belirsizlik", "erken seçim"), -1, "risk artışı: olumsuz"),
        (_K("rekor", "yükseldi", "yükseliş", "rally", "record"), 1, "olumlu fiyat haberi"),
        (_K("sert düştü", "çöktü", "geriledi", "satış baskısı", "plunge", "selloff"), -1, "olumsuz fiyat haberi"),
    ],
    "hisse": [
        (_K("temettü", "bedelsiz", "geri alım", "pay geri alım", "dividend", "buyback"), 1, "temettü/bedelsiz/geri alım: genelde olumlu karşılanır"),
        (_K("rekor kâr", "kâr arttı", "net kâr yüksel", "beklentiyi aştı", "beats", "record profit", "raises guidance"), 1, "güçlü sonuç: olumlu"),
        (_K("ihale kazan", "sözleşme imzala", "anlaşma imzala", "sipariş aldı", "contract", "wins order"), 1, "yeni iş: olumlu"),
        (_K("zarar açıkla", "kâr düştü", "beklentinin altında", "misses", "cuts guidance", "net zarar"), -1, "zayıf sonuç: olumsuz"),
        (_K("bedelli", "sermaye artırımı", "pay satışı", "halka arz ek", "secondary offering"), -1, "bedelli/pay satışı: hisse sayısı artar, kısa vadede baskı"),
        (_K("soruşturma", "dava", "ceza", "spk ceza", "kayyum", "investigation", "lawsuit", "fraud", "probe"), -1, "hukuki risk: olumsuz"),
        (_K("işlem yasağı", "tedbir", "brüt takas", "açığa satış yasağı"), -1, "borsa tedbiri: likidite ve fiyata baskı"),
    ],
}


def haber_kategorisi(sembol):
    if sembol in ("GRAM-ALTIN", "GC=F", "GRAM-GUMUS", "SI=F", "PL=F"):
        return "altin"
    if sembol in ("BZ=F", "CL=F", "NG=F"):
        return "petrol"
    if sembol in ("USDTRY=X", "EURTRY=X", "GBPTRY=X"):
        return "doviz_try"
    if sembol.startswith("XU") or sembol in ("XBANK.IS", "XUSIN.IS"):
        return "bist"
    return "hisse"


def haber_etkisi(baslik, kategori):
    """(etki −1/0/+1, neden). Önce varlığa özel kurallar, sonra genel olumlu/olumsuz kelimeler."""
    k = tr_kucuk(baslik)
    for desen, yon, neden in ETKI_KURALLARI.get(kategori, []):
        if yon and re.search(desen, k):
            return yon, neden
    if kategori == "doviz_try":            # kurda "iyi haber" TL için mi dolar için mi belli değil: genel kelimeyle yorumlanmaz
        return 0, ""
    i_ = haber_isareti(baslik)
    return {"🔴": (-1, "riskli kelime"), "🟢": (1, "olumlu kelime")}.get(i_, (0, ""))


@st.cache_data(ttl=900, show_spinner=False)
def google_haber(sorgu, n=10):
    """Google Haberler RSS (Türkçe). Ağ yoksa boş liste."""
    url = "https://news.google.com/rss/search?" + _uparse.urlencode({"q": f"{sorgu} when:7d", "hl": "tr", "gl": "TR", "ceid": "TR:tr"})
    try:
        req = _ureq.Request(url, headers={"User-Agent": "Mozilla/5.0 (YatirimPaneli kisisel kullanim)"})
        with _ureq.urlopen(req, timeout=8) as r:
            return rss_coz(r.read(), n)
    except Exception:
        return []


def rss_coz(xml_bayt, n=10):
    out = []
    try:
        kok = _ET.fromstring(xml_bayt)
    except Exception:
        return out
    for it in kok.iter("item"):
        baslik = (it.findtext("title") or "").strip()
        if not baslik:
            continue
        kaynak = (it.findtext("source") or "").strip()
        if kaynak and baslik.endswith(" - " + kaynak):
            baslik = baslik[: -len(kaynak) - 3]
        try:
            t = _rfc_tarih(it.findtext("pubDate") or "")
            t = t.astimezone(timezone.utc).replace(tzinfo=None) if t.tzinfo else t
        except Exception:
            t = None
        out.append({"baslik": baslik, "link": it.findtext("link"), "kaynak": kaynak, "zaman": t})
        if len(out) >= n:
            break
    return out


def haber_akisi(sembol, info, yahoo_haberler=None):
    """Türkçe + Yahoo haberlerini birleştirir, etkisini işaretler, tonu hesaplar."""
    kat = haber_kategorisi(sembol)
    sorgular = list(HABER_SORGU.get(sembol, []))
    if not sorgular:
        kod = sembol.replace(".IS", "")
        ad = ((info or {}).get("shortName") or (info or {}).get("longName") or "").split(" ")[0]
        sorgular = [f"{kod} hisse"] + ([f"{ad} {kod}"] if ad and ad.upper() != kod else [])
    ham = []
    for q in sorgular[:2]:
        ham += google_haber(q)
    for ys in YAHOO_EK.get(sembol, []):
        for h in (haberleri_yukle(ys) or []):
            ham.append({"baslik": h["baslik"], "link": h["link"], "kaynak": h["kaynak"], "zaman": pd.to_datetime(h["tarih"], errors="coerce")})
    for h in (yahoo_haberler or []):
        ham.append({"baslik": h["baslik"], "link": h["link"], "kaynak": h["kaynak"], "zaman": pd.to_datetime(h["tarih"], errors="coerce")})
    gor, out = set(), []
    for h in ham:
        anahtar = re.sub(r"\W+", "", tr_kucuk(h["baslik"]))[:60]
        if anahtar in gor:
            continue
        gor.add(anahtar)
        e_, n_ = haber_etkisi(h["baslik"], kat)
        z = h.get("zaman")
        z = None if z is None or (isinstance(z, float) and np.isnan(z)) or pd.isna(z) else pd.Timestamp(z).to_pydatetime()
        out.append({**h, "zaman": z, "etki": e_, "neden": n_})
    out.sort(key=lambda h: h["zaman"] or datetime(1970, 1, 1), reverse=True)
    simdi = datetime.utcnow()
    ton = 0.0
    for h in out:
        if h["zaman"] and h["etki"]:
            g = (simdi - h["zaman"]).days
            ton += h["etki"] * (1.0 if g <= 1 else 0.7 if g <= 2 else 0.4 if g <= 3 else 0)
    return {"haberler": out[:20], "ton": ton, "kategori": kat}


def ui_haber_karti(ha_, n=6):
    if not ha_ or not ha_["haberler"]:
        st.caption("Son 7 günde bu varlıkla ilgili haber alınamadı (internet bağlantısı ya da kaynak erişimi olmayabilir).")
        return
    isr = {1: ("poz", "▲"), -1: ("neg", "▼"), 0: ("", "•")}
    satir = []
    for h in ha_["haberler"][:n]:
        zm = (h["zaman"] + timedelta(hours=3)).strftime("%d.%m %H:%M") if h["zaman"] else ""
        bag = f"<a href='{_e(h['link'])}' target='_blank' style='color:#E5E7EB;text-decoration:none'>{_e(h['baslik'])}</a>" if h.get("link") else _e(h["baslik"])
        satir.append(f"<li><span class='{isr[h['etki']][0]}'>{isr[h['etki']][1]}</span> {bag}<br><span style='color:#9CA3AF;font-size:.78rem'>"
                     f"{_e(h['kaynak'])} · {zm}" + (f" · <i>{_e(h['neden'])}</i>" if h["neden"] else "") + "</span></li>")
    t = ha_["ton"]
    ton_m = ("son 3 günün haberleri ağırlıkla OLUMLU" if t >= 1.5 else "son 3 günün haberleri ağırlıkla OLUMSUZ" if t <= -1.5 else "haber akışı karışık / nötr")
    st.markdown(f"<div class='ui-kart'><div class='ui-etiket'>Son gelişmeler · {ton_m}</div><ul class='madde'>{''.join(satir)}</ul></div>",
                unsafe_allow_html=True)
    st.caption("▲/▼ işaretleri bu varlık için kural tabanlı tahmini etkidir (ör. altında 'savaş' → güvenli liman talebi). Başlığı okur, haberi anlamaz; "
               "önemli haberleri tıklayıp kendin oku.")


def karar_ozet_hesapla(d, an, plan, haf, flags, haberler, para):
    """Karar sekmesindeki metrik kartları için tek seferlik hesap (Sade Anlatım ile aynı plan)."""
    ana, kisa = ana_trend_oku(d, haf), kisa_vade_oku(d)
    lv = seviye_haritasi(d, an, plan)
    gk = gecersiz_kilma(d, an, ana, lv, plan, flags, haberler, para)
    ns = ha.guvenli(lambda: net_seviyeler(d, an, KS_AYAR.get("bist", True)))
    return {"ana": ana, "kisa": kisa, "lv": lv, "gk": gk, "ns": ns}


def main():
    st.set_page_config(page_title="Yatırım Paneli", page_icon="📊", layout="wide")
    tema_uygula()
    st.caption("Tüm çıktılar geçmiş veriden kural tabanlı mekanik hesaplamadır; haber, bilanço ve makro olayları görmez, hiçbir seviye garanti değildir. "
               "Yatırım tavsiyesi değildir (YTD).")

    with st.sidebar:
        tur_sec = st.selectbox("Varlık türü", ["Hisse (BIST / ABD)", "Altın & Emtia", "Döviz", "Endeksler", "Kripto"])
        if tur_sec.startswith("Hisse"):
            sembol = st.text_input("Sembol", "AAPL").strip().upper()
            st.caption("ABD: AAPL · BIST: THYAO.IS")
        else:
            _ad = st.selectbox("Varlık", [a for a, _ in VARLIKLAR[tur_sec]])
            sembol = dict(VARLIKLAR[tur_sec])[_ad]
            st.caption(f"Sembol: {sembol}")
        gun = st.slider("Grafikte gösterilecek gün", 60, 750, 250, step=10)
        if st.button("Verileri yenile"):
            st.cache_data.clear()
        usta_mod = st.toggle("🎓 Usta borsacı modu", value=True,
                             help="Dünyaca bilinen analistlerin tekniklerini (Elder, Raschke, Wyckoff, DeMark, Minervini, Tudor Jones) ve 7 maddelik "
                                  "usta kontrol listesini açar; seviye vadesini 15 güne, en düşük gelme olasılığını %20'ye ayarlar.")
        gel = st.expander("⚙️ Gelişmiş ayarlar")
    with gel:
        bench_sembol = st.text_input("Karşılaştırma endeksi", "XU100.IS").strip().upper()
        maliyet = st.number_input("İşlem maliyeti: komisyon + kayma (%)", 0.0, 2.0, 0.10, step=0.05) / 100
        k_stop = st.slider("ATR planı: stop çarpanı", 1.0, 5.0, 2.0, step=0.5)
        k_hedef = st.slider("ATR planı: hedef çarpanı", 1.0, 8.0, 3.0, step=0.5)
        kayit_ac = st.checkbox("Sinyalleri kayıt defterine yaz (sinyal_defteri.csv)", value=True)
        st.markdown("**Alım/satım bölgesi ayarları**")
        KS_AYAR["ufuk"] = st.slider("Vade: kaç iş günü içinde ulaşılabilir olsun?", 5, 40, 10, step=1,
                                    help="Alım/satım bölgesi yalnızca bu süre içinde fiyatın gelme ihtimali yeterliyse plana alınır.")
        KS_AYAR["min_olas"] = st.slider("En düşük gelme olasılığı (%)", 10, 60, 25, step=5) / 100
        KS_AYAR["maks_atr"] = st.slider("Fiyattan en fazla uzaklık (ATR)", 1.5, 6.0, 3.0, step=0.5)
        st.caption("Fiyatlar bölünme ve temettüye göre düzeltilmiştir.")
    KS_AYAR["usta"] = usta_mod
    if usta_mod:
        KS_AYAR.update(ufuk=15, min_olas=0.20, maks_atr=3.5)
        st.sidebar.caption("Usta modu açık: vade 15 gün, en düşük olasılık %20, en fazla 3,5 ATR (gelişmiş ayarlardaki seviye ayarlarının yerine geçer).")
    if not sembol:
        st.stop()

    iskelet = ui_iskelet()
    hist, v = yukle_varlik(sembol)
    haberler = haberleri_yukle(SENTETIK.get(sembol, (sembol,))[0])
    if hist is None or hist.empty:
        iskelet.empty()
        st.error(f"'{sembol}' için veri bulunamadı. Sembolü kontrol et (BIST için sonuna .IS ekle).")
        st.stop()

    vturu = varlik_turu(sembol)
    kripto = vturu == "kripto"
    KS_AYAR["bist"] = sembol.endswith(".IS") and vturu == "hisse"
    KS_AYAR["sembol"] = sembol
    gun_yil = 365 if kripto else 252
    dtum = gostergeler(hist)
    dtest = dtum.dropna(subset=["SMA200"])
    info = (v or {}).get("info", {})
    para = info.get("currency", "")
    son, onceki = float(hist["Close"].iloc[-1]), float(hist["Close"].iloc[-2])

    ts, neden = teknik_skor(dtum)
    fskor, kapsam, m, flags, bil = temel_ozet(v, hist)
    birlesik = round(0.5 * ts + 0.5 * fskor) if fskor is not None and kapsam >= 50 else None

    try:
        an, an_hata = teknik_analiz(dtum), None
    except Exception as e:  # yorum üretilemezse panelin geri kalanı çalışsın
        an, an_hata = None, e

    plan = atr_plani(dtum, k_stop, k_hedef) if len(dtum) >= 60 and pd.notna(dtum["ATR"].iloc[-1]) else None
    haf = ha.guvenli(lambda: haftalik_trend(dtum))
    uyum_liste = (ha.guvenli(lambda: uyumsuzluk_listesi(dtum)) or []) if len(dtum) >= 60 else []
    bench = benchmark_yukle(bench_sembol) if bench_sembol else None
    gor = ha.guvenli(lambda: goreceli_performans(hist, bench))
    yazilan = None
    if kayit_ac and plan is not None:
        yazilan = deftere_yaz(ha.guvenli(lambda: sinyal_olaylari(dtum, uyum_liste)) or [], sembol)

    if vturu != "hisse":
        _end, _end_ad = None, ""                    # emtia/döviz/endeks/kripto: hisse-endeks ilişkisi yerine kendi bağlamı
    elif sembol.endswith(".IS"):
        _end, _end_ad = (bench if bench_sembol == "XU100.IS" else benchmark_yukle("XU100.IS")), "BIST100"
    else:
        _end, _end_ad = bench, bench_sembol
    _ab = ha.guvenli(lambda: altin_baglami(sembol, hist)) if vturu == "emtia" else None
    haber_ak = ha.guvenli(lambda: haber_akisi(sembol, info, haberler))
    BAGLAM.update(endeks=_end, endeks_ad=_end_ad, info=info, hist=hist, sembol=sembol, ek_neden=(_ab or {}).get("ek", []), haber=haber_ak)
    kz = ha.guvenli(lambda: karar_ozet_hesapla(dtum, an, plan, haf, flags, haberler, para)) if an is not None and plan is not None else None
    iskelet.empty()
    ad_ = info.get("longName") or sembol
    st.markdown(f"<div style='display:flex;align-items:baseline;gap:12px;flex-wrap:wrap;margin-bottom:6px'>"
                f"<span style='font-size:1.45rem;font-weight:600;letter-spacing:-.02em'>{_e(ad_)}</span>"
                f"<span class='mono' style='color:#9CA3AF'>{_e(sembol)}</span>"
                f"<span class='mono' style='font-size:1.2rem'>{son:,.2f} {_e(para)}</span>"
                f"<span class='mono {'poz' if son >= onceki else 'neg'}'>{(son / onceki - 1) * 100:+.2f}%</span></div>",
                unsafe_allow_html=True)
    kontrol_bayrak = ha.guvenli(lambda: veri_kontrol(hist, sembol)) or []
    if any(s_ in ("KRİTİK", "ORTA") for s_, _ in kontrol_bayrak):
        with st.expander(f"⚠️ Veri kontrolü: {len(kontrol_bayrak)} uyarı (analizlerin güvenilirliğini etkileyebilir)", expanded=False):
            for s_, x in kontrol_bayrak:
                {"KRİTİK": st.error, "ORTA": st.warning}.get(s_, st.info)(f"[{s_}] {x}")

    # Sade düzen: 7 ana sekme. Ayrıntılar alt sekmelerde; her bilgi tek yerde.
    T_karar, T_tek, T_tem, T_test, T_islem, t_tara, T_pf = st.tabs(
        ["🎯 Karar", "📈 Teknik", "🏢 Temel", "🧪 Test & Olasılık", "⚖️ İşlem & VİOP", "🔍 Tarayıcı", "💼 Portföy & Rapor"])
    with T_karar:
        sol_k, sag_k = st.columns([3, 2], gap="large")
        with sol_k:
            t_ozet = st.container()
        with sag_k:
            t_sade = st.container()
            detay_ac = st.toggle("Ayrıntılı anlatı: ana yön ↔ kısa vade, senaryolar, fiyat merdiveni", value=False)
            t_net = st.container()
            t_analist = st.expander("Analist yorumu (uzun metin)")
    with T_tek:
        t_grafik, t_keskin, t_yorum, t_yapi, t_kontrol = st.tabs(["Grafik", "Alım/Satım Bölgeleri", "Göstergeler", "Yapı & Likidite", "Analist Kontrolü"])
    with T_tem:
        t_temel, t_a2, t_reel, t_haber = st.tabs(["Bilanço & Değerleme", "Kalite & Sektör", "Reel & Dolar Getiri", "Haberler"])
    with T_test:
        t_karne, t_test, t_a1, t_defter, t_gunluk = st.tabs(["Tahmin Karnesi", "Geriye Dönük Test", "Walk-Forward & Monte Carlo", "Sinyal Defteri", "İşlem Günlüğü"])
    with T_islem:
        t_poz, t_viop = st.tabs(["Pozisyon Hesabı", "VİOP"])
    with T_pf:
        t_pf, t_pdf, t_yedek = st.tabs(["Portföy", "PDF Rapor", "Yedekle / Geri yükle"])

    # ---- Aşama 4: keskin seviyeler, VİOP, tarayıcı, reel getiri ----
    with t_keskin:
        if an is None:
            st.info("Bu analiz için en az ~60 günlük veri gerekir." + (f" (Hata: {an_hata})" if an_hata else ""))
        else:
            try:
                keskin_goster(dtum, an, plan, gun, para)
            except Exception as e:
                st.error(f"Keskin seviyeler üretilemedi: {e}")
    with t_viop:
        try:
            viop_goster(dtum, an, haf, sembol, para, hist)
        except Exception as e:
            st.error(f"VİOP bölümü üretilemedi: {e}")
    with t_tara:
        try:
            tarayici_goster()
        except Exception as e:
            st.error(f"Tarayıcı üretilemedi: {e}")
    with t_reel:
        try:
            reel_goster(hist, sembol, para)
        except Exception as e:
            st.error(f"Reel getiri bölümü üretilemedi: {e}")

    # ---- Net anlatı: tek hikaye + koşullu senaryolar + geçersiz kılma ----
    with t_net:
        if not detay_ac:
            pass
        elif an is None or plan is None:
            st.info("Net anlatı için en az ~60 günlük veri gerekir." + (f" (Hata: {an_hata})" if an_hata else ""))
        else:
            try:
                net_anlati_goster(dtum, an, plan, haf, flags, haberler, para, gor)
            except Exception as e:
                st.error(f"Net anlatı üretilemedi: {e}")

    # ---- Sade anlatım: mala anlatır gibi ----
    with t_sade:
        if an is None or plan is None:
            st.info("Sade anlatım için en az ~60 günlük veri gerekir." + (f" (Hata: {an_hata})" if an_hata else ""))
        else:
            try:
                sade_anlatim_goster(dtum, an, plan, haf, flags, haberler, para)
            except Exception as e:
                st.error(f"Sade anlatım üretilemedi: {e}")

    # ---- Analist kontrolü: evre, trend şablonu, çaba/sonuç ----
    with t_kontrol:
        if an is None:
            st.info("Analist kontrolü için en az ~60 günlük veri gerekir." + (f" (Hata: {an_hata})" if an_hata else ""))
        else:
            try:
                analist_kontrol_goster(dtum, an, gor, sembol, para)
            except Exception as e:
                st.error(f"Analist kontrolü üretilemedi: {e}")

    # ---- Analist yorumu (sade Türkçe) ----
    with t_analist:
        if an is None:
            st.info("Yorum için en az ~60 günlük veri gerekir." + (f" (Hata: {an_hata})" if an_hata else ""))
        else:
            try:
                st.markdown(analist_yorumu(sembol, info.get("longName") or sembol, para, dtum, an, m, flags, haberler))
            except Exception as e:
                st.error(f"Yorum üretilemedi: {e}")

    # ---- Özet ----
    with t_ozet:
        kart = []
        if kz:
            ay = kz["ana"]["yon"]
            kart.append(("Ana yön", kz["ana"]["ad"], f"kısa vade: {tr_kucuk(kz['kisa']['ad'])}", "poz" if ay > 0 else "neg" if ay < 0 else ""))
            zd_ = kz["lv"].get("zd")
            kart.append(("Alım bölgesi", f"~{fp(zd_['merkez'])}" if zd_ else "yok",
                         f"{fp(zd_['alt'])}–{fp(zd_['ust'])} · gelme ~%{zd_['olas'] * 100:.0f}" if zd_ else "bu vadede gerçekçi destek yok", "poz" if zd_ else ""))
            rr_ = kz["gk"]["rr"]
            kart.append(("Risk / ödül", fp(rr_), f"stop {fp(kz['gk']['stop'])}", "poz" if rr_ >= 2 else "neg" if rr_ < 1 else ""))
        kart.append(("Teknik skor", f"{ts}/100", tr_kucuk(etiket(ts)), "poz" if ts >= 55 else "neg" if ts < 40 else ""))
        kart.append(("Temel skor", f"{fskor}/100" if fskor is not None else "—",
                     f"veri kapsamı %{kapsam}" if fskor is not None else "veri doğrulanamadı",
                     "" if fskor is None else "poz" if fskor >= 55 else "neg" if fskor < 40 else ""))
        ui_bento(kart)
        tv_grafik(dtum, an, min(gun, 400), 470, sembol, para, "tv_karar", stop=kz["gk"]["stop"] if kz else None,
                  ns=kz.get("ns") if kz else None, analist=True, panel=False)
        if vturu == "emtia":
            ui_varlik_baglami(sembol, hist)
        ui_haber_karti(haber_ak)
        kritik_ = [x for s_, x in (flags or []) if s_ == "KRİTİK"]
        if kritik_:
            st.error(f"Bilançoda {len(kritik_)} kritik risk bayrağı var (ör. {kritik_[0]}).")
        with st.expander("Skorların gerekçeleri ve temel risk bayrakları"):
            for isaret, metin in neden:
                st.write(("🟢 " if isaret == "+" else "🔴 ") + metin)
            for s_, x in (flags or []):
                {"KRİTİK": st.error, "ORTA": st.warning}.get(s_, st.info)(f"[{s_}] {x}")
            _tms = tms29_notu(sembol, para)
            if _tms:
                st.info(_tms)
        if len(dtest) < 250:
            st.info("Veri geçmişi kısa; uzun vadeli göstergeler ve geriye dönük test güvenilir değil.")

    # ---- Teknik yorum ----
    with t_yorum:
        if an is None:
            st.info("Teknik yorum için en az ~60 günlük veri gerekir." + (f" (Hata: {an_hata})" if an_hata else ""))
        else:
            st.subheader("Analist özeti")
            for satir in an["ozet"]:
                st.write("• " + satir)
            st.caption("Alım/satım bölgeleri: 'Alım/Satım Bölgeleri' sekmesi · Grafik: 'Grafik' sekmesi · Senaryolar: 'Karar' sekmesi.")

            st.markdown("**Gösterge gösterge okuma**")
            isaret = {1: "🟢 Yukarı", 0: "⚪ Nötr", -1: "🔴 Aşağı"}
            st.dataframe(pd.DataFrame([(o[0], isaret[o[1]], KANIT.get(o[0], "Zayıf"), o[2]) for o in an["oylar"]],
                                      columns=["Gösterge", "Yön", "Akademik kanıt düzeyi", "Yorum"]), hide_index=True, use_container_width=True)
            kd_ = an.get("kanit_denge", 0.0)
            st.write(f"**Kanıt ağırlıklı denge: {kd_:+.0f}** (−100 tamamen aşağı, +100 tamamen yukarı). Basit sayımda her gösterge 1 oy; burada trend gibi "
                     "kanıtı güçlü göstergeler 3, mum formasyonu ve Fibonacci gibi kanıtı zayıf olanlar 0,5 ağırlık alır.")
            st.caption("Kanıt düzeyi, göstergenin tek başına getiri tahmin gücüne dair akademik bulguların özetidir (çoğu ABD verisi): trend takibi ve "
                       "52 hafta zirvesine yakınlık güçlü; RSI/MACD tek başına zayıf-orta; mum formasyonları ve Fibonacci zayıf. BIST'te doğrulanmamıştır.")

            if an["fib"]:
                f_ = an["fib"]
                st.markdown(f"**Fibonacci** (son {f_['yon_ad']} dalgası: {fp(f_['lo'])} ↔ {fp(f_['hi'])})")
                st.dataframe(pd.DataFrame([(f"%{r * 100:.1f}", fp(v_), f"%{(v_ / an['fiyat'] - 1) * 100:.1f}")
                                           for r, v_ in f_["seviye"].items()],
                                          columns=["Düzeltme oranı", "Fiyat", "Uzaklık"]), hide_index=True,
                             use_container_width=True)
                st.caption("Hedef (uzatma) seviyeleri: " + ", ".join(f"{r} → {fp(v_)}" for r, v_ in f_["hedef"].items()))

            st.markdown("---")
            st.markdown("**Planın mantıklı mı?** Giriş, stop ve hedefini yaz; teknik seviyelere göre kontrol edeyim.")
            kolon = st.columns(3)
            ks_ = an["destek"][0][0] if an["destek"] else son - 2 * an["atr"]
            kr_ = an["direnc"][0][0] if an["direnc"] else son + 3 * an["atr"]
            g_ = kolon[0].number_input("Planlanan giriş", min_value=0.0, value=son, key=f"plan_giris_{sembol}")
            s_ = kolon[1].number_input("Planlanan stop", min_value=0.0, value=max(ks_ - 0.5 * an["atr"], 0.0), key=f"plan_stop_{sembol}")
            h_ = kolon[2].number_input("Planlanan hedef", min_value=0.0, value=kr_, key=f"plan_hedef_{sembol}")
            for simge, metin in plan_degerlendir(an, g_, s_, h_):
                st.write(f"{simge} {metin}")

            st.markdown("---")
            st.markdown("**Zaman dilimi uyumu (günlük ↔ haftalık)**")
            if haf:
                isr = {1: "🟢 Yukarı", 0: "⚪ Karışık", -1: "🔴 Aşağı"}
                st.dataframe(pd.DataFrame([("Günlük", isr[haf["gunluk"][0]], haf["gunluk"][1]),
                                           ("Haftalık", isr[haf["haftalik"][0]], haf["haftalik"][1])],
                                          columns=["Zaman dilimi", "Trend", "Gerekçe"]),
                             hide_index=True, use_container_width=True)
                st.write(haf["uyum"])
                st.caption(f"Haftalık RSI {haf['haf_rsi']:.0f}, haftalık MACD histogramı "
                           f"{'pozitif' if haf['haf_macd_pozitif'] else 'negatif'}. Haftalık veri günlükten türetilir; son hafta tamamlanmamış olabilir.")
            else:
                st.info("Haftalık trend için en az ~35 haftalık veri gerekir.")

            st.markdown("**Trend gücü (ADX) ve yalnızca volatiliteye dayalı alternatif plan**")
            st.caption("Bu plan destek/direnç kullanmaz, sadece ATR'ye bakar; ana plan 'Karar' sekmesindedir. Çarpanlar: Gelişmiş ayarlar.")
            if plan:
                q1, q2, q3, q4 = st.columns(4)
                q1.metric("ADX", f"{plan['adx']:.0f}", adx_yorum(plan["adx"]))
                q2.metric("ATR (günlük ort. hareket)", f"{plan['atr']:.2f}", f"fiyatın %{plan['atr_yuzde']:.1f}'i", delta_color="off")
                q3.metric("Stop", fp(plan["stop"]), f"-%{plan['risk_yuzde']:.1f}", delta_color="off")
                q4.metric("Hedef", fp(plan["hedef"]), f"+%{plan['kazanc_yuzde']:.1f}", delta_color="off")
                st.write(f"Risk/getiri oranı: **{plan['rr']:.2f}** (stop {k_stop:g}×ATR, hedef {k_hedef:g}×ATR; soldaki çubuktan değiştirilebilir). "
                         f"+DI {plan['pdi']:.0f} / -DI {plan['mdi']:.0f}. İzleyen stop (22 günlük zirve − 3×ATR): {fp(plan['izleyen'])}.")
                st.caption("ATR seviyeleri volatiliteye dayanır, destek-direnç gibi teknik anlam taşımaz. Giriş fiyatı olarak son kapanış alınmıştır.")

            st.markdown("**Fiyat ↔ RSI/MACD uyumsuzlukları (son 250 gün)**")
            if uyum_liste:
                st.dataframe(pd.DataFrame([(u["gosterge"], "Pozitif (dip)" if u["yon"] > 0 else "Negatif (tepe)",
                                            f"{u['t1']:%d.%m.%Y}", f"{u['t2']:%d.%m.%Y}",
                                            f"{fp(u['p1'])} → {fp(u['p2'])}", f"{u['i1']:.1f} → {u['i2']:.1f}")
                                           for u in uyum_liste[-6:]],
                                          columns=["Gösterge", "Tür", "Başlangıç", "Bitiş", "Fiyat", "Gösterge değeri"]),
                             hide_index=True, use_container_width=True)
                st.caption("Tepe/dipler 5 mum sonra teyit edildiği için uyumsuzluk geç görünür; güçlü trendde aylarca sonuçsuz kalabilir. Grafikte kesikli çizgilerle işaretlidir.")
            else:
                st.write("Son 250 günde belirgin bir uyumsuzluk bulunmadı.")

            st.markdown(f"**Göreceli performans: {sembol} ↔ {bench_sembol}**")
            if gor:
                if bench_sembol.endswith(".IS") and para and para != "TRY":
                    st.warning(f"{sembol} {para} cinsinden, {bench_sembol} ise TL cinsinden: kur farkı karşılaştırmayı bozar. "
                               "Başka bir endeks seçmek için soldaki 'Karşılaştırma endeksi' kutusunu kullan (örn. ^GSPC).")
                st.dataframe(pd.DataFrame([(ad, ha.pct(h_), ha.pct(e_), f"{f_ * 100:+.1f} puan") for ad, h_, e_, f_ in gor["satir"]],
                                          columns=["Dönem", sembol, bench_sembol, "Fark"]),
                             hide_index=True, use_container_width=True)
                if gor["guc"] is not None:
                    st.write("Göreceli güç (hisse/endeks oranı) 50 günlük ortalamasının " +
                             ("üstünde: hisse son dönemde endeksten güçlü seyrediyor." if gor["guc"] else
                              "altında: hisse son dönemde endeksin gerisinde kalıyor."))
                w = gor["df"].tail(min(gun, len(gor["df"])))
                nrm = w / w.iloc[0] * 100
                rs = (w["hisse"] / w["endeks"])
                rs = rs / rs.iloc[0] * 100
                gf = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.65, 0.35], vertical_spacing=0.05)
                gf.add_trace(go.Scatter(x=nrm.index, y=nrm["hisse"], name=sembol), row=1, col=1)
                gf.add_trace(go.Scatter(x=nrm.index, y=nrm["endeks"], name=bench_sembol), row=1, col=1)
                gf.add_trace(go.Scatter(x=rs.index, y=rs, name="Göreceli güç (hisse/endeks)"), row=2, col=1)
                gf.update_layout(height=520, legend=dict(orientation="h"), margin=dict(l=10, r=10, t=20, b=10))
                st.plotly_chart(gf, use_container_width=True, key="goreceli_grafik")
                st.caption("İki seri de pencerenin başında 100'e eşitlenmiştir. Göreceli güç yükseliyorsa hisse endeksten hızlı artıyor/yavaş düşüyor demektir.")
            else:
                st.info(f"{bench_sembol} verisi alınamadı ya da ortak tarih sayısı yetersiz.")

            st.caption("Göstergelerin çoğu fiyattan türetildiği için birbirini tekrar eder; 8 'olumlu' sinyal 8 bağımsız onay değildir.")

    # ---- Grafik ----
    # ---- Seviye kalitesi, likidite, piyasa yapısı ----
    with t_yapi:
        if an is None:
            st.info("Bu analiz için en az ~60 günlük veri gerekir.")
        else:
            fx = lambda v_, dec=1, suf="": f"{v_:.{dec}f}{suf}" if ha.ok(v_) else "—"
            y = an.get("yapi") or {}
            st.subheader("Piyasa yapısı: yatay bant mı, trend kanalı mı?")
            st.write(y.get("ozet", ha.YOK))
            if y.get("tip") and y["tip"] != "Belirsiz":
                m1, m2, m3, m4 = st.columns(4)
                m1.metric("Yapı", y["tip"])
                m2.metric("Yapı içindeki konum", f"%{y['konum']:.0f}" if y.get("konum") is not None else "—")
                m3.metric("Genişlik", f"{y['genislik_atr']:.1f} ATR")
                m4.metric("Güvenilirlik", y["guven"])
            st.caption("Bant/kanal sınırları 'Grafik' sekmesinde mavi kesikli çizgilerle gösterilir. Sınırlar tepe/diplere geriye dönük uydurulur; "
                       "pencere (60/90/120 gün) en uygun olanı seçilir.")

            st.subheader("Seviye kalitesi (yalnızca temas sayısına bakmaz)")
            satir = []
            for rol, liste in (("Direnç", an["direnc"]), ("Destek", an["destek"])):
                for k in liste:
                    q = (an.get("kalite") or {}).get(round(float(k[0]), 6))
                    if q:
                        satir.append((rol, fp(k[0]), q["n"], fx(q["rev_atr"]), fx(q["goreli"], 1, "x"), fx(q["fitil"], 2), fx(q["hacim"], 1, "x"),
                                      "—" if q["yas"] is None else q["yas"], "Evet" if q["polarite"] else "Hayır",
                                      f"{q['puan']}/100 ({q['etiket']})", "; ".join(q["yorumlar"]) or "—"))
            if satir:
                st.dataframe(pd.DataFrame(satir, columns=["Rol", "Seviye", "Test sayısı", "Ort. reddedilme (ATR)", "Tipik salınıma oranı", "Fitil oranı",
                                                          "Dönüş hacmi (ort.=1x)", "Son test (mum önce)", "Rol değişimi",
                                                          "Kalite", "Değerlendirme"]), hide_index=True, use_container_width=True)
            else:
                st.write("Değerlendirilecek seviye bulunamadı.")
            st.caption("Kalite (0-100): test sayısı, reddedilmenin sertliği (dönüşün, aynı dönemdeki sıradan tepe/dip salınımına oranı), fitil oranı, dönüşlerdeki hacim, "
                       "son testin güncelliği, rol değişimi ve fiyatın seviyenin iki yanında kaç kez gidip geldiği birlikte değerlendirilir. "
                       "45 altı zayıf, 70 üstü güçlü sayılır. Test sayısı yüksek ama kalite düşükse seviye 'kalabalık ama yumuşak' demektir.")

            st.subheader("Likidite ve stop birikimi")
            lik = an.get("likidite")
            if lik:
                havuz = ([("Eşit tepeler", fp(k[0]), k[1], f"{fp(k[0])} – {fp(k[0] + lik['tampon'] * an['atr'])}") for k in lik["esit_tepe"]] +
                         [("Eşit dipler", fp(k[0]), k[1], f"{fp(k[0] - lik['tampon'] * an['atr'])} – {fp(k[0])}") for k in lik["esit_dip"]])
                if havuz:
                    st.dataframe(pd.DataFrame(havuz, columns=["Tür", "Seviye", "Tepe/dip sayısı", "Stop birikim bölgesi (tahmini)"]),
                                 hide_index=True, use_container_width=True)
                else:
                    st.write("Son 120 mumda belirgin eşit tepe/dip havuzu yok.")
                yakin = [o for o in lik["olaylar"] if o["bar_once"] <= 120][-6:]
                if yakin:
                    st.dataframe(pd.DataFrame([(f"{o['t']:%d.%m.%Y}", "Üst süpürme (zirve aşıldı, kapanış geri döndü)" if o["tip"] == "üst"
                                                else "Alt süpürme (dip kırıldı, kapanış geri döndü)", fx(o["derinlik"]), fx(o["hacim"], 1, "x"),
                                                fx(o["sonuc"]) if o["sonuc"] is not None else "henüz belli değil")
                                               for o in yakin],
                                              columns=["Tarih", "Olay", "Fitil derinliği (ATR)", "Hacim", "5 mum sonra geri dönüş (ATR)"]),
                                 hide_index=True, use_container_width=True)
                else:
                    st.write("Son 120 mumda likidite süpürmesi görülmedi.")
                if lik["med_derinlik"] is not None:
                    st.write(f"Son 250 mumdaki süpürmelerin medyan fitil derinliği **{lik['med_derinlik']:.1f} ATR**"
                             + (f"; bunların %{lik['geri_donus_orani'] * 100:.0f}'inde 5 mum içinde en az 1 ATR'lik geri dönüş oldu" if lik["geri_donus_orani"] is not None else "")
                             + f". Önerilen stop tamponu: **{lik['tampon']:.1f} ATR**.")
                if plan:
                    simge, metin, _ = stop_degerlendir(plan["stop"], an["fiyat"], an["atr"], an, lik)
                    st.write(f"{simge} ATR planındaki stop ({fp(plan['stop'])}): {metin}")
                st.caption("Eşit tepeler/dipler piyasada yaygın stop emirlerinin biriktiği yerler olarak kabul edilir; fiyatın buraya çekilip "
                           "geri dönmesi 'stop avı' olarak da adlandırılır. Bu, niyet değil, geçmiş fiyat davranışından yapılan bir çıkarımdır.")
            else:
                st.info("Likidite analizi hesaplanamadı.")

            st.subheader("Formasyonlar: bağlamla okuma")
            fm = an.get("formasyonlar") or []
            if fm:
                for f_ in fm:
                    st.write(f"**{f_['ad']}** ({'yükseliş' if f_['yon'] > 0 else 'düşüş' if f_['yon'] < 0 else 'nötr'}): "
                             f"{f_['etiket']} ({f_['puan']}/100) — " + "; ".join(f_["nedenler"]) + ". " + f_["teyit"])
            else:
                st.write("Son mumda ya da yakın geçmişte belirgin bir formasyon yok.")
            st.caption("Bağlam puanı: formasyonun kaliteli bir seviyede oluşması, yapının sınırına yakın olması, hacim ve önceki hareketin tersine dönüş "
                       "bağlamı. Bağlamsız formasyon (düşük puan) çoğunlukla gürültüdür; bu yüzden tek başına işlem gerekçesi sayılmaz.")

            st.subheader("Bağlamlı özet")
            for satir_ in baglamli_ozet(an):
                st.write(satir_)
            st.warning("Seviye ve yapı tespiti kural tabanlıdır; farklı pencere ya da tolerans farklı sonuç verebilir. Tepe/dipler 4-5 mum sonra "
                       "teyit edildiği için geç görünür, kırılımlar sahte olabilir, likidite süpürmesi tek başına dönüş garantisi değildir. "
                       "")

    with t_grafik:
        tv_grafik(dtum, an, gun, 520, sembol, para, "tv_teknik", stop=kz["gk"]["stop"] if kz else None,
                  ns=kz.get("ns") if kz else None, analist=True, panel=True)
        st.caption("Grafik: TradingView Lightweight Charts. Kaydır/yakınlaştır; üstteki düğmelerle 1A–Tümü aralığı seç.")
        klasik_ = st.expander("Klasik gösterge grafiği: RSI, MACD, Bollinger, uyumsuzluklar, bant/kanal")
        with klasik_:
            fig_ana = grafik(dtum, gun, an["grafik"] if an else None, uyum_liste, an["yapi"]["cizgiler"] if an and an.get("yapi") else None)
            for z_, renk_, ad_ in ([(z, "#10B981", "AL") for z in ((an or {}).get("keskin") or {}).get("al", [])[:1]] +
                                   [(z, "#EF4444", "SAT") for z in ((an or {}).get("keskin") or {}).get("sat", [])[:1]]):
                fig_ana.add_hrect(y0=z_["alt"], y1=z_["ust"], fillcolor=renk_, opacity=0.18, line_width=0, row=1, col=1,
                                  annotation_text=f"{ad_} bölgesi", annotation_position="left")
            st.plotly_chart(fig_ana, use_container_width=True, key="grafik_ana")
            st.caption("Yeşil/kırmızı şerit: ana alım/satım bölgesi. Mavi kesikli: bant/kanal. Üçgenler: 20 günlük zirve/dip kırılımı "
                       "(dolu = hacim 20 günlük ortalamanın 1.5 katından fazla, içi boş = hacim teyidi yok). "
                       "Kesikli çizgiler: fiyat ile RSI/MACD arasındaki uyumsuzluk.")
        if an is not None and plan is not None:
            with st.expander("Grafiğin kural tabanlı yorumu"):
                st.markdown(otomatik_yorum_grafik(dtum, an, plan, haf, k_stop, k_hedef))

    # ---- Haberler ----
    with t_haber:
        ui_haber_karti(haber_ak, 20)
        st.markdown("**Yahoo Finance haberleri (İngilizce)**")
        if not haberler:
            st.info("Bu sembol için haber gelmedi. BIST hisselerinde bu sık olur; kap.org.tr (KAP) açıklamalarına bak.")
        else:
            rn = sum(1 for h in haberler if h["isaret"] == "🔴")
            on = sum(1 for h in haberler if h["isaret"] == "🟢")
            st.write(f"Son {len(haberler)} haber: {rn} başlıkta riskli, {on} başlıkta olumlu kelime geçiyor.")
            for h in haberler:
                baslik = f"[{h['baslik']}]({h['link']})" if h["link"] else h["baslik"]
                st.markdown(f"{h['isaret']} **{baslik}**  \n{h['kaynak']} · {h['tarih']}")
            st.caption("İşaretler yalnızca başlıktaki kelimelere bakar (🔴 riskli, 🟢 olumlu, ⚪ nötr); haberin içeriğini okuyup yorumlamaz. "
                       "Başlıklar çoğunlukla İngilizcedir; anlamadığın bir haberi sohbette bana yapıştırırsan Türkçe açıklarım.")

    # ---- Geriye dönük test ----
    with t_test:
        st.markdown("Aynı kuralları geçmişte uygulasaydık ne olurdu? Sinyal bugün oluşur, işlem **ertesi gün** yapılır; "
                    f"her pozisyon değişiminde %{maliyet * 100:.2f} komisyon+kayma düşülür. Veri zaman sırasıyla "
                    "**%70 eğitim / %30 test** olarak ayrılır; kurallar sabittir, optimize edilmemiştir.")
        if len(dtest) < 400:
            st.warning("Test için yeterli veri yok (eğitim/test ayrımı için en az ~2 yıllık veri gerekir).")
        else:
            sonuc, egriler, kes_t = bolunmus_backtest(dtest, maliyet, gun_yil)
            bh = {donem: mt for ad, donem, mt in sonuc if ad.startswith("Al-Tut")}
            fig = go.Figure()
            for ad, e_ in egriler.items():
                fig.add_trace(go.Scatter(x=e_.index, y=e_ * 100, name=ad))
            fig.add_shape(type="line", x0=kes_t, x1=kes_t, y0=0, y1=1, yref="paper", line=dict(dash="dash", color="gray"))
            fig.add_annotation(x=kes_t, y=1, yref="paper", text="Eğitim ◀ | ▶ Test", showarrow=False, yshift=10)
            fig.update_layout(height=420, yaxis_title="100 ile başlayan portföy değeri", yaxis_type="log",
                              legend=dict(orientation="h"), margin=dict(l=10, r=10, t=30, b=10))
            st.plotly_chart(fig, use_container_width=True, key="backtest_egri")
            pz = lambda x: ha.pct(x) if ha.ok(x) else "—"
            fz = lambda x: ha.f(x) if ha.ok(x) else "—"
            satirlar = []
            for ad, donem, mt in sonuc:
                al_tut = ad.startswith("Al-Tut")
                satirlar.append({
                    "Strateji": ad, "Dönem": donem, "Toplam getiri": pz(mt["toplam"]),
                    "Al-tut (aynı dönem)": pz(bh[donem]["toplam"]),
                    "Fark (puan)": "—" if al_tut else f"{(mt['toplam'] - bh[donem]['toplam']) * 100:+.1f}",
                    "Maks. düşüş": pz(mt["mdd"]), "İşlem sayısı": mt["islem"],
                    "İsabet oranı": "—" if al_tut else pz(mt["kazanma"]),
                    "Ort. kazanç": "—" if al_tut else pz(mt["ort_kazanc"]),
                    "Ort. kayıp": "—" if al_tut else pz(mt["ort_kayip"]),
                    "Sharpe": fz(mt["sharpe"]),
                    "Uyarı": "" if al_tut or mt["islem"] >= 20 else "⚠️ İstatistiksel olarak yetersiz (<20 işlem)"})
            st.dataframe(pd.DataFrame(satirlar), use_container_width=True, hide_index=True)
            yetersiz = sorted({f"{ad} ({donem})" for ad, donem, mt in sonuc if not ad.startswith("Al-Tut") and mt["islem"] < 20})
            if yetersiz:
                st.warning("İstatistiksel olarak yetersiz (20'den az işlem): " + ", ".join(yetersiz) +
                           ". Az işlemle hesaplanan isabet oranı ve ortalamalar şansa bağlı olabilir; bu satırlardan sonuç çıkarmak güvenilir değil.")
            st.info("Nasıl okunur: Eğitim dönemi kuralı tanımak içindir; asıl bakılacak yer, kuralın daha sonraki (test) dönemde "
                    "al-tuttan daha az düşüşle benzer getiri verip vermediğidir. Sınırlar: sabit %{:.2f} maliyet gerçek işlem koşullarını "
                    "tam yansıtmaz, vergi ve açığa satış yoktur, dönem başında açık olan pozisyon o dönemin ilk işlemi sayılır, "
                    "geçmiş performans gelecekteki sonuçların garantisi değildir. Hisse sayısı arttıkça bile tek bir hissenin "
                    "geçmişi sınırlı bir örnektir.".format(maliyet * 100))

    # ---- Temel & Risk ----
    with t_temel:
        _tms = tms29_notu(sembol, para)
        if _tms:
            st.warning(_tms)
        if v:
            tablo, ham = yil_tablosu(v)
            if tablo is not None:
                st.markdown("**Yıllık bilanço ve büyüme tablosu** (en yeni yıl solda)")
                st.dataframe(tablo, use_container_width=True)
                for satir in temel_hikaye(ham, m, info, son):
                    st.write("• " + satir)
                st.caption("Veriler Yahoo Finance'ten gelir; eksik ya da gecikmeli olabilir. Resmi bilanço için KAP (BIST) veya SEC (ABD) kaynaklarına bak.")
            else:
                st.info(f"Yıllık tablo: {ha.YOK}")
        else:
            st.info(f"Bilanço verisi: {ha.YOK} (kripto paralarda bilanço yoktur).")
        st.markdown("---")
        sol, sag = st.columns(2)
        with sol:
            st.markdown("**Temel metrikler**" + (f" (son yıllık dönem: {m['donem'] or ha.YOK})" if m else ""))
            if m:
                satir = [("F/K", ha.f(m["pe"])), ("İleriye dönük F/K", ha.f(m["fpe"])),
                         ("FD/FAVÖK", ha.f(m["ev_ebitda"])), ("PD/DD", ha.f(m["pb"])),
                         ("Gelir büyümesi", ha.pct(m["rev_g"])), ("Brüt marj", ha.pct(m["gm"])),
                         ("Net marj", ha.pct(m["nm"])),
                         ("Faaliyet nakit akışı", ha.f(m["ocf"], 0)), ("Serbest nakit akışı", ha.f(m["fcf"], 0)),
                         ("Net borç/FAVÖK", ha.f(m["nd_ebitda"], 1, "x")), ("Cari oran", ha.f(m["cur_ratio"]))]
                st.dataframe(pd.DataFrame(satir, columns=["Metrik", "Değer"]), hide_index=True, use_container_width=True)
                st.caption("Skor bileşenleri: " + ", ".join(f"{a} {p}/{k}" for a, p, k in bil))
            else:
                st.info(f"Temel veri: {ha.YOK} (kripto paralarda bilanço yoktur).")
        with sag:
            r = hist["Close"].pct_change().dropna().tail(gun_yil)
            egri = (1 + r).cumprod()
            st.markdown("**Risk ölçüleri (son 1 yıl)**")
            satir = [("Yıllık oynaklık", ha.pct(r.std() * np.sqrt(gun_yil))),
                     ("En büyük düşüş", ha.pct((egri / egri.cummax() - 1).min())),
                     ("Günlük VaR %95 (kötü gün)", ha.pct(-r.quantile(0.05))),
                     ("En kötü gün", ha.pct(r.min())), ("En iyi gün", ha.pct(r.max())),
                     ("1 yıllık getiri", ha.pct(egri.iloc[-1] - 1))]
            st.dataframe(pd.DataFrame(satir, columns=["Ölçü", "Değer"]), hide_index=True, use_container_width=True)
            st.caption("VaR %95: günlerin %95'inde zarar bu oranı aşmadı. Geri kalan %5'te aşabilir.")

        if v:
            st.markdown("---")
            try:
                degerleme_goster(v, m, info, son, para, sembol)
            except Exception as e:
                st.error(f"Değerleme üretilemedi: {e}")

    # ---- Pozisyon hesabı ----
    with t_poz:
        st.markdown("Bir işlemde **en fazla ne kadar kaybetmeyi göze aldığına** göre kaç adet alman gerektiğini hesaplar.")
        a = float(dtum["ATR"].iloc[-1])
        c1, c2 = st.columns(2)
        sermaye = c1.number_input("Toplam sermaye", min_value=1.0, value=10000.0, step=100.0)
        risk = c2.number_input("İşlem başına riske atılacak sermaye (%)", 0.1, 10.0, 1.0, step=0.1)
        giris = c1.number_input("Giriş fiyatı", min_value=0.0, value=son)
        _ks_ = float(kz["gk"]["stop"]) if kz else None
        _kh_ = float(kz["gk"]["hedef"]) if kz else None
        st.caption("Varsayılan stop/hedef 'Karar' sekmesindeki plandan gelir" if kz else "Varsayılan stop/hedef ATR planından gelir")
        stop = c2.number_input("Stop-loss fiyatı", min_value=0.0, value=_ks_ if _ks_ is not None and _ks_ < son else max(son - k_stop * a, 0.0))
        hedef = c1.number_input("Hedef fiyat", min_value=0.0, value=_kh_ if _kh_ is not None and _kh_ > son else son + k_hedef * a)
        if stop >= giris:
            st.error("Stop-loss, giriş fiyatından düşük olmalı.")
        else:
            risk_tutar = sermaye * risk / 100
            adet = risk_tutar / (giris - stop)
            if adet * giris > sermaye:
                adet = sermaye / giris
                st.warning("Sermayeyi aşıyordu; adet sermayeye göre sınırlandı (gerçek risk daha düşük).")
            adet = round(adet, 6) if kripto else int(adet)
            k1, k2, k3 = st.columns(3)
            k1.metric("Alınacak adet", f"{adet}")
            k2.metric("Pozisyon değeri", f"{adet * giris:,.2f}")
            k3.metric("Stop'ta kayıp", f"{adet * (giris - stop):,.2f}")
            if an is not None and an.get("likidite"):
                simge_, metin_, _ = stop_degerlendir(stop, son, an["atr"], an, an["likidite"])
                st.write(f"{simge_} Stop avı kontrolü: {metin_}")
            if hedef > giris:
                st.write(f"Risk/ödül oranı: **{(hedef - giris) / (giris - stop):.2f}** "
                         f"(1'in altı, kazanç beklentisi kayıptan küçük demektir)")


    with t_defter:
        st.markdown("Panelin ürettiği sinyaller (tarih, sinyal, fiyat) **`sinyal_defteri.csv`** dosyasına eklenir. "
                    "Panel bu dosyadan hiçbir satırı silmez, değiştirmez veya üzerine yazmaz; aynı sinyal ikinci kez yazılmaz.")
        st.caption(f"Dosya konumu: {DEFTER}")
        if yazilan is not None and yazilan > 0:
            st.success(f"Bu açılışta {yazilan} yeni sinyal deftere yazıldı.")
        elif yazilan == -1:
            st.error("Deftere yazılamadı (dosya başka bir programda açık ya da klasör yazmaya kapalı olabilir).")
        elif not kayit_ac:
            st.info("Kayıt kapalı: soldaki 'Sinyalleri kayıt defterine yaz' kutusu işaretli değil.")
        df_def = defteri_oku()
        if df_def is None or df_def.empty:
            st.info("Henüz kayıt yok.")
        else:
            st.dataframe(df_def.iloc[::-1], hide_index=True, use_container_width=True)
            st.download_button("CSV kopyasını indir", data=df_def.to_csv(index=False).encode("utf-8-sig"),
                               file_name="sinyal_defteri_kopya.csv", mime="text/csv")
        st.caption("Kayıtlar bilgi amaçlıdır; alım-satım önerisi değildir. Dosyayı elle silersen geçmiş kayıtlar kaybolur, kopyasını saklamanı öneririm.")

    # ---- Aşama 1: rejim + walk-forward + Monte Carlo ----
    with t_a1:
        try:
            a1_goster(hist, sembol, maliyet, gun_yil)
        except Exception as e:
            st.error(f"Bu bölüm üretilemedi: {e}")

    # ---- Aşama 2: kalite skorları + DCF duyarlılık + sektör karşılaştırma ----
    with t_a2:
        try:
            a2_goster(hist, v, info, sembol, para, son)
        except Exception as e:
            st.error(f"Bu bölüm üretilemedi: {e}")

    # ---- Aşama 3: portföy ----
    with t_pf:
        try:
            a3_portfoy_goster()
        except Exception as e:
            st.error(f"Portföy bölümü üretilemedi: {e}")

    # ---- Aşama 3: PDF rapor (Portföy sekmesinden sonra gelir: portföy özeti rapora girebilsin) ----
    with t_pdf:
        try:
            a3_pdf_goster(dict(sembol=sembol, ad=info.get("longName") or sembol, para=para, dtum=dtum, an=an, plan=plan, haf=haf, flags=flags,
                               haberler=haberler, gor=gor, info=info, hist=hist, v=v, m=m, son=son, onceki=onceki, ts=ts, fskor=fskor, kapsam=kapsam,
                               birlesik=birlesik, gun=gun, bench=bench_sembol, uyum=uyum_liste, maliyet=maliyet, gun_yil=gun_yil))
        except Exception as e:
            st.error(f"PDF bölümü üretilemedi: {e}")

    with t_karne:
        try:
            karne_goster(sembol, dtum)
        except Exception as e:
            st.error(f"Tahmin karnesi üretilemedi: {e}")
    with t_gunluk:
        try:
            gunluk_goster()
        except Exception as e:
            st.error(f"İşlem günlüğü üretilemedi: {e}")
    with t_yedek:
        try:
            yedek_goster()
        except Exception as e:
            st.error(f"Yedek bölümü üretilemedi: {e}")
    if kayit_ac and BAGLAM.get("son_ns"):
        tahmin_deftere_yaz(sembol, dtum, BAGLAM["son_ns"], BAGLAM.get("son_sonuc"))

    st.markdown("---")
    st.caption("**Yatırım tavsiyesi değildir.** Bu panel geçmiş fiyat verisinden kural tabanlı hesaplamalar yapar; haber, bilanço ve "
               "makro gelişmeleri görmez, sinyaller yanıltabilir ve hiçbir yöntem kazanç garantisi vermez. Veriler Yahoo Finance'ten "
               "gelir, gecikmeli ya da eksik olabilir.")


if __name__ == "__main__":
    main()
