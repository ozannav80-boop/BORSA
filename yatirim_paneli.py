"""Yatırım Paneli: teknik analiz + temel analiz + geriye dönük test + risk hesabı.

Kurulum:  pip install streamlit plotly yfinance pandas numpy
Çalıştır: python -m streamlit run yatirim_paneli.py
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
    for n in (20, 50, 200):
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
    destek, direnc = en_guclu_seviyeler(kumeler, fiyat)
    kalite = {}
    for k_ in list(destek) + list(direnc):
        q_ = ha.guvenli(lambda k_=k_: seviye_kalitesi(d, k_[0], a))
        if q_:
            kalite[round(float(k_[0]), 6)] = q_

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
        ozet.append(f"Üstte yakın direnç görünmüyor (fiyat yıllık aralığın üst bölgesinde); en yakın destek {fp(ks)}.")
    elif kr:
        ozet.append(f"Altta yakın destek görünmüyor (fiyat yıllık aralığın alt bölgesinde); en yakın direnç {fp(kr)}.")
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
    sonuc = dict(fiyat=fiyat, atr=a, oylar=oylar, yuk=yuk, asg=asg, nt=nt, destek=destek[:3], direnc=direnc[:3],
                 destek_tum=destek, direnc_tum=direnc, fib=fib, ozet=ozet, senaryolar=senaryolar, grafik=gs)
    sonuc["kalite"] = kalite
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


def haber_isareti(baslik):
    k = baslik.lower()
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
            L.append(f"- **{fp(k[0])}**: fiyat buradan {k[1]} kez dönüş yapmış ({kalite_notu(an, k[0], k[1])}), şu anki fiyata %{abs(k[0] / fiyat - 1) * 100:.1f} uzak.")
        tehlike = ks - 0.5 * a
        L.append(f"- **Tehlike çanı:** günlük kapanış **{fp(tehlike)}** altına inerse destek kırılmış sayılır ve havası bozulur.")
    else:
        L.append("- Altta yakın bir destek görünmüyor; fiyat yıllık aralığın alt bölgesinde, tutunacak teknik zemin zayıf.")
    L.append("**Direnç (fiyat yükselirse satışla karşılaşabileceği bölgeler):**")
    if an["direnc"]:
        for k in an["direnc"][:2]:
            L.append(f"- **{fp(k[0])}**: burada {k[1]} kez satış baskısı gelmiş ({kalite_notu(an, k[0], k[1])}), şu anki fiyata %{abs(k[0] / fiyat - 1) * 100:.1f} uzak.")
        L.append(f"- **Yol açıcı seviye:** günlük kapanış **{fp(kr)}** üstüne atarsa önü açılmış olur.")
    else:
        L.append("- Üstte yakın bir direnç görünmüyor; fiyat yıllık zirve bölgesinde, önünde tarihi engel yok.")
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
    L.append("\n*Bu analiz grafik verilerinin teknik okumasından ibarettir, yatırım tavsiyesi değildir.*")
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
          "\n**Yatırım tavsiyesi değildir.**"]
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
                                 close=x["Close"], name="Fiyat"), row=rw["fiyat"], col=1)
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
    tehlike = ks - Dc("0.5") * a if ks is not None else fiyat - 2 * a
    kal = an.get("kalite") or {}
    kq = lambda k_: (kal.get(round(float(k_), 6)) or {}).get("puan") if k_ is not None else None
    return {"fiyat": fiyat, "a": a, "ks": ks, "kr": kr, "ust_h": ust_h, "alt_h": alt_h, "tehlike": tehlike,
            "s20": dc(s["SMA20"]), "ks_q": kq(ks), "kr_q": kq(kr)}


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
    st.subheader("1) Tek cümlelik anlatı")
    kutu = st.success if ana["yon"] > 0 else st.error if ana["yon"] < 0 else st.info
    kutu(f"**{baslik}**  \n{aciklama}")
    _ev, _mv = weinstein_evresi(d), minervini_listesi(d, gor)
    st.caption((f"Evre: {_ev['ad']} · " if _ev else "") + f"Minervini trend şablonu: {_mv['gecen']}/{_mv['toplam']} · Ayrıntı için 'Analist Kontrolü' sekmesi.")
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
    m1, m2, m3 = st.columns(3)
    m1.metric("Stop", fp(gk["stop"]), f"-%{fp(((lv['fiyat'] - gk['stop']) / lv['fiyat']) * 100)}", delta_color="off")
    m2.metric("İlk hedef", fp(gk["hedef"]), f"+%{fp(((gk['hedef'] - lv['fiyat']) / lv['fiyat']) * 100)}", delta_color="off")
    m3.metric("Risk/ödül", fp(gk["rr"]))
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
    st.warning("Bu bölüm kural tabanlı mekanik okumadır. Haber, bilanço, makro olaylar ve açılış boşlukları planı bir günde geçersiz kılabilir. "
               "Hiçbir seviyenin tutacağı garanti değildir. Yatırım tavsiyesi değildir (YTD).")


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

    # ---------- 1. ŞU AN NE OLUYOR ----------
    st.subheader("Mala anlatır gibi")

    # ---------- PLAN KARTI: AL / SAT / ÇIK ----------
    al_ust = (ks + Dc("0.5") * a) if ks is not None else None
    if ks is not None and ana["yon"] >= 0 and f <= al_ust and f > stop:
        durum = ("AL BÖLGESİNDE", "Fiyat alım bölgesinde. Tutunma onayı (ertesi gün yeşil kapanış) gelirse plan çalışıyor.")
    elif kr is not None and ana["yon"] >= 0 and (kr - f) / f < Dc("0.02"):
        durum = ("KIRILIM ONAYI BEKLE", f"Fiyat dirence çok yakın. {fp(kr)} üstünde günlük kapanış gelirse AL sinyali oluşur.")
    elif ana["yon"] < 0:
        durum = ("BEKLE", "Ana yön aşağı. Güçlü bir dönüş onayı gelene kadar yeni alım için erken.")
    else:
        durum = ("BEKLE", "Fiyat alım bölgesinin üstünde. Alım bölgesine inmesi ya da kırılım onayı beklenir.")
    kutu_ = st.success if durum[0] == "AL BÖLGESİNDE" else st.warning if durum[0] == "KIRILIM ONAYI BEKLE" else st.info
    kutu_(f"**ŞU AN: {durum[0]}**  \n{durum[1]}")
    plan_satir = []
    if ks is not None:
        plan_satir.append(("🟢 AL", f"{fp(ks)} – {fp(al_ust)}",
                           "Destek bölgesine inip tutunursa" + (" (ana yön aşağı: trene ters, küçük adet)" if ana["yon"] < 0 else "")))
    if kr is not None:
        plan_satir.append(("🟢 AL (kırılım)", f"{fp(kr)} üstü", "Günlük kapanış bu seviyenin üstüne atarsa ve hacim artarsa"))
        plan_satir.append(("🔴 SAT / kâr al (1. durak)", fp(kr), "Direnç: buraya gelince kısmen kâr al ya da stop'u yukarı çek"))
        if uh is not None:
            plan_satir.append(("🔴 SAT / kâr al (2. durak)", fp(uh), "Kırılım olursa sıradaki hedef"))
    else:
        plan_satir.append(("🔴 SAT (izleyen stop)", fp(plan["izleyen"]), "Üstte direnç yok: fiyat yükseldikçe bu seviyeyi yukarı taşı"))
    plan_satir.append(("⛔ ÇIK (zarar kes)", f"{fp(stop)} altı", "Günlük kapanış bu seviyenin altına inerse plan iptal"))
    st.dataframe(pd.DataFrame(plan_satir, columns=["İşlem", "Seviye", "Şart"]), hide_index=True, use_container_width=True)
    st.caption("Bu kart kuralların ürettiği mekanik plandır: seviyeler destek/direnç ve ATR'den gelir, her satır bir şarta bağlıdır. "
               "Plan, haber ve bilanço gibi olayları görmez. Karar ve sorumluluk sende. Yatırım tavsiyesi değildir (YTD).")

    st.markdown("### 1) Şu an ne oluyor?")
    yon_c = {1: "Fiyat uzun süredir **yukarı** doğru akıyor.", -1: "Fiyat uzun süredir **aşağı** doğru akıyor.",
             0: "Fiyatın net bir yönü yok; bir aşağı, bir yukarı gidip geliyor."}[ana["yon"]]
    kisa_c = {"ISINMIŞ": "Son günlerde hızlı yükselmiş, biraz şişmiş; kısa süreli soluklanma gelebilir.",
              "AŞIRI SATILMIŞ": "Son günlerde sert satılmış; kısa süreli bir toparlanma gelebilir.",
              "İVME YUKARI": "Son günlerin havası yukarı.", "İVME AŞAĞI": "Son günlerin havası aşağı.",
              "KARARSIZ": "Son günlerde net bir yön yok."}[kisa["ad"]]
    if not ana["yeterli"]:
        yon_c = "Uzun vadeli yön için yeterli geçmiş veri yok."
    st.write(f"Güncel fiyat **{fp(f)}{p}**. {yon_c} {kisa_c}")
    st.info(f"**Özet:** {baslik}")
    _ev = weinstein_evresi(d)
    if _ev:
        st.write(f"Büyük resimde evre: **{_ev['ad']}**. {_ev['ac']}")
    st.caption("Benzetme: ana yön nehrin akış yönü, kısa vadeli hareket dalgadır. Dalga bir süre ters gidebilir ama nehrin yönünü tek başına değiştirmez.")

    # ---------- 2. ALIM BÖLGESİ ----------
    st.markdown("### 2) Alım için bakılacak yer neresi?")
    if ks is not None:
        al_ust = ks + Dc("0.5") * a
        if ana["yon"] >= 0:
            st.write(f"Teknik olarak alım düşünülebilecek bölge: **{fp(ks)} – {fp(al_ust)}**. Burası, fiyatın daha önce birkaç kez dönüş yaptığı destek bölgesi.")
            if f <= al_ust and f > stop:
                st.write("Fiyat **şu an bu bölgede veya çok yakınında**. Yine de bölgede tutunma (ertesi gün yeşil kapanış gibi) görmek daha güvenli bir onaydır.")
            else:
                st.write(f"Fiyat şu an bu bölgenin **%{fp((f - al_ust) / f * 100)} üstünde**. Yani şimdi almak yerine fiyatın oraya inmesini beklemek, zararı kesme mesafesini kısaltır.")
        else:
            st.write(f"Ana yön aşağı olduğu için **acele alım için sağlam bir neden yok**. Tepki alımı düşünen biri için en yakın destek **{fp(ks)} – {fp(al_ust)}** bölgesi, ama bu trene ters bir alımdır: adet küçük tutulmalı.")
            if pd.notna(s["SMA50"]) and f < dc(s["SMA50"]):
                st.write(f"Daha güçlü onay: günlük kapanışın 50 günlük ortalamanın (**{fp(s['SMA50'])}**) üstüne çıkması.")
    else:
        st.write("Altta teyitli bir destek görünmüyor. Net bir alım bölgesi çıkaramıyorum; bu durumda beklemek daha dengeli olur.")
    if kr is not None:
        st.write(f"İkinci yol (kırılım): günlük kapanış **{fp(kr)}** üstüne atarsa ve hacim artarsa, yükseliş devam edebilir. Bu yolda önce onayı beklemiş olursun.")

    # ---------- 3. SATIŞ / KÂR ALMA ----------
    st.markdown("### 3) Nerede kâr alınır / satış düşünülür?")
    if kr is not None:
        st.write(f"**1. durak: {fp(kr)}**. Fiyat burada daha önce satışa takılmış. Buraya gelince kısmen kâr almak ya da stop'u yukarı çekmek düşünülebilir.")
        if uh is not None:
            st.write(f"**2. durak: {fp(uh)}**. {fp(kr)} üstünde kapanış gelirse bir sonraki hedef bu bölge.")
    else:
        st.write(f"Üstte yakın direnç görünmüyor. Bu durumda kâr almak yerine izleyen stop kullanılır: **{fp(plan['izleyen'])}** (yükseldikçe yukarı taşınır).")

    # ---------- 4. ZARAR KES ----------
    st.markdown("### 4) Nerede vazgeçilir (zarar kes)?")
    st.error(f"**{fp(stop)}** altında günlük kapanış gelirse plan iptal: 'yanıldım' deyip çıkmak gerekir. " + gk["cop"])
    st.write(f"Bu, güncel fiyata göre **%{fp((f - stop) / f * 100)}** aşağıda.")

    # ---------- 5. EĞER ... O ZAMAN ----------
    st.markdown("### 5) Eğer ... o zaman ...")
    L = []
    if ks is not None:
        L.append(f"Fiyat **{fp(ks)}** civarına iner ve tutunursa → destek çalışıyor demektir"
                 + ("; alım düşünülebilecek yer burası." if ana["yon"] >= 0 else "; ama ana yön aşağı olduğundan tutunma kalıcı olmayabilir."))
    if kr is not None:
        L.append(f"Fiyat **{fp(kr)}** üstünde günlük kapanış yaparsa → direnç aşıldı, ilk durak {fp(uh)}.")
    if ks is not None and kr is not None:
        L.append(f"Fiyat **{fp(ks)} – {fp(kr)}** arasında gidip gelirse → yön belli değil, beklemek mantıklı.")
    L.append(f"Fiyat **{fp(stop)}** altında günlük kapanış yaparsa → plan iptal, çıkış.")
    for x in L:
        st.write("• " + x)

    # ---------- 6. KAÇ LİRA ----------
    st.markdown("### 6) Sayıyla: kazanç ve kayıp nasıl olur?")
    adet = Dc(100)
    hedef = uh if uh is not None else kr if kr is not None else gk["hedef"]
    kazanc, kayip = (hedef - f) * adet, (f - stop) * adet
    c1, c2, c3 = st.columns(3)
    c1.metric("Hedefe giderse", f"+{fp(kazanc)}{p}", f"hedef {fp(hedef)}", delta_color="off")
    c2.metric("Stop'a giderse", f"-{fp(kayip)}{p}", f"stop {fp(stop)}", delta_color="off")
    c3.metric("Kazanç / kayıp oranı", fp(gk["rr"]))
    st.write(f"Örnek: güncel fiyattan **100 adet** alınmış olsaydı, hedefte yaklaşık {fp(kazanc)}{p} kazanç, stop'ta yaklaşık {fp(kayip)}{p} kayıp olurdu. "
             + gk["rr_cumle"])
    st.caption("Alım bölgesinden (daha aşağıdan) girersen kayıp küçülür, oran iyileşir. Kaç adet alınacağı için Pozisyon Hesabı sekmesini kullan.")

    # ---------- 7. GÜVEN ----------
    st.markdown("### 7) Sinyaller ne kadar uyumlu?")
    top = max(an["yuk"] + an["asg"] + an["nt"], 1)
    bask = max(an["yuk"], an["asg"])
    yonu = "olumlu" if an["yuk"] >= an["asg"] else "olumsuz"
    guven = "yüksek" if bask / top >= 0.6 else "orta" if bask / top >= 0.45 else "düşük"
    st.write(f"Göstergelerin {an['yuk']} tanesi olumlu, {an['asg']} tanesi olumsuz, {an['nt']} tanesi nötr. "
             f"Ağırlık {yonu} yönde; göstergeler arası uyum **{guven}**. "
             + ("Gösterge çoğu fiyattan türediği için bunlar bağımsız onay sayılmaz." if guven != "düşük" else "Tablo karışık: bu yüzden yukarıdaki seviyelere daha çok güvenmek gerekir."))
    if celisiyor:
        st.write("Dikkat: büyük resim ile kısa vade ters yönde. Bu yüzden önce ana yöne, sonra zamanlamaya bak.")
    for e_ in gk["ek"][:-1]:
        st.write("• " + e_)
    st.warning("Bu bölüm kural tabanlı mekanik okumadır; emir ya da öneri değildir. Haber, bilanço ve ani boşluklar planı bir günde bozabilir, "
               "hiçbir seviyenin tutacağı garanti değildir. Karar sana aittir. Yatırım tavsiyesi değildir (YTD).")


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
               "akademik çalışmalar da basit kural tabanlı yöntemlerin gücünün zamanla azaldığını gösteriyor. Haber ve bilanço gibi olayları görmez. Yatırım tavsiyesi değildir (YTD).")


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
    st.caption("DCF ve çarpan, kullanılan varsayımlara çok duyarlıdır; sonuç bir 'hedef fiyat' değil, varsayımlarının sonucudur. Yatırım tavsiyesi değildir (YTD).")


# ======================= ARAYÜZ =======================
def main():
    st.set_page_config(page_title="Yatırım Paneli", layout="wide")
    st.title("📊 Yatırım Paneli")
    st.caption("Teknik + temel analiz + geriye dönük test + risk hesabı. Yatırım tavsiyesi değildir.")

    with st.sidebar:
        sembol = st.text_input("Sembol", "AAPL").strip().upper()
        st.caption("ABD: AAPL · BIST: THYAO.IS · Kripto: BTC-USD")
        gun = st.slider("Grafikte gösterilecek gün", 60, 750, 250, step=10)
        maliyet = st.number_input("İşlem maliyeti: komisyon + kayma (%)", 0.0, 2.0, 0.10, step=0.05) / 100
        k_stop = st.slider("Stop için ATR çarpanı", 1.0, 5.0, 2.0, step=0.5)
        k_hedef = st.slider("Hedef için ATR çarpanı", 1.0, 8.0, 3.0, step=0.5)
        bench_sembol = st.text_input("Karşılaştırma endeksi", "XU100.IS").strip().upper()
        kayit_ac = st.checkbox("Sinyalleri kayıt defterine yaz (sinyal_defteri.csv)", value=True)
        st.caption("Fiyatlar bölünme ve temettüye göre düzeltilmiştir.")
        if st.button("Verileri yenile"):
            st.cache_data.clear()
    if not sembol:
        st.stop()

    hist, v = yukle(sembol)
    haberler = haberleri_yukle(sembol)
    if hist is None or hist.empty:
        st.error(f"'{sembol}' için veri bulunamadı. Sembolü kontrol et (BIST için sonuna .IS ekle).")
        st.stop()

    kripto = sembol.endswith(("-USD", "-EUR", "-TRY", "-USDT"))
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

    t_net, t_sade, t_kontrol, t_analist, t_ozet, t_yorum, t_yapi, t_grafik, t_temel, t_haber, t_test, t_poz, t_defter = st.tabs(
        ["Net Anlatı", "Sade Anlatım", "Analist Kontrolü", "Analist Yorumu", "Özet", "Teknik Detay", "Seviye & Yapı", "Grafik", "Bilanço & Büyüme", "Haberler",
         "Geriye Dönük Test", "Pozisyon Hesabı", "Sinyal Defteri"])

    # ---- Net anlatı: tek hikaye + koşullu senaryolar + geçersiz kılma ----
    with t_net:
        if an is None or plan is None:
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
        st.subheader(info.get("longName") or sembol)
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Fiyat", f"{son:,.2f} {para}", f"{(son / onceki - 1) * 100:.2f}%")
        c2.metric("Teknik skor", f"{ts}/100", etiket(ts))
        c3.metric("Temel skor", f"{fskor}/100" if fskor is not None else "Yok",
                  f"veri kapsamı %{kapsam}" if fskor is not None else "Güncel veri doğrulanamadı")
        c4.metric("Birleşik skor", f"{birlesik}/100" if birlesik is not None else "Yok",
                  etiket(birlesik) if birlesik is not None else "Temel veri yetersiz")
        st.markdown("**Teknik görünümün gerekçeleri**")
        for isaret, metin in neden:
            st.write(("🟢 " if isaret == "+" else "🔴 ") + metin)
        if flags:
            st.markdown("**Temel risk bayrakları**")
            for s_, x in flags:
                {"KRİTİK": st.error, "ORTA": st.warning}.get(s_, st.info)(f"[{s_}] {x}")
        _tms = tms29_notu(sembol, para)
        if _tms:
            st.info(_tms)
        st.warning("Skorlar mekanik kurallardan çıkar. Haber, sektör, yönetim kalitesi ve makro ortamı görmez. "
                   "Yatırım tavsiyesi değildir.")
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
            st.plotly_chart(grafik(dtum, min(gun, 250), an["grafik"], uyum_liste), use_container_width=True, key="grafik_yorum")

            k1, k2 = st.columns(2)
            with k1:
                st.markdown("**Direnç bölgeleri (en güçlü, en fazla 2 tane)**")
                if an["direnc"]:
                    st.dataframe(pd.DataFrame([(fp(k[0]), k[1], f"%{(k[0] / an['fiyat'] - 1) * 100:.1f}")
                                               for k in reversed(an["direnc"])],
                                              columns=["Seviye", "Kaç kez test edildi", "Uzaklık"]), hide_index=True, use_container_width=True)
                else:
                    st.write("Yakın direnç yok (fiyat yıllık aralığın üst bölgesinde).")
            with k2:
                st.markdown("**Destek bölgeleri (en güçlü, en fazla 2 tane)**")
                if an["destek"]:
                    st.dataframe(pd.DataFrame([(fp(k[0]), k[1], f"%{(k[0] / an['fiyat'] - 1) * 100:.1f}")
                                               for k in an["destek"]],
                                              columns=["Seviye", "Kaç kez test edildi", "Uzaklık"]), hide_index=True, use_container_width=True)
                else:
                    st.write("Yakın destek yok (fiyat yıllık aralığın alt bölgesinde).")
            st.caption("Test sayısı: fiyatın o bölgeden dönüş yaptığı tepe/dip sayısı. Sadece en az 2 kez test edilmiş, en güçlü seviyeler gösterilir; hiç yoksa o yöndeki en yakın seviye 'zayıf' (1 test) olarak kalır.")

            st.markdown("**Gösterge gösterge okuma**")
            isaret = {1: "🟢 Yukarı", 0: "⚪ Nötr", -1: "🔴 Aşağı"}
            st.dataframe(pd.DataFrame([(o[0], isaret[o[1]], o[2]) for o in an["oylar"]],
                                      columns=["Gösterge", "Yön", "Yorum"]), hide_index=True, use_container_width=True)

            if an["fib"]:
                f_ = an["fib"]
                st.markdown(f"**Fibonacci** (son {f_['yon_ad']} dalgası: {fp(f_['lo'])} ↔ {fp(f_['hi'])})")
                st.dataframe(pd.DataFrame([(f"%{r * 100:.1f}", fp(v_), f"%{(v_ / an['fiyat'] - 1) * 100:.1f}")
                                           for r, v_ in f_["seviye"].items()],
                                          columns=["Düzeltme oranı", "Fiyat", "Uzaklık"]), hide_index=True,
                             use_container_width=True)
                st.caption("Hedef (uzatma) seviyeleri: " + ", ".join(f"{r} → {fp(v_)}" for r, v_ in f_["hedef"].items()))

            st.markdown("**Senaryolar**")
            for isaret_, metin in an["senaryolar"]:
                st.write(("🟢 Yükseliş: " if isaret_ == "+" else "🔴 Düşüş: ") + metin)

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

            st.markdown("**Trend gücü (ADX) ve ATR tabanlı işlem planı**")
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

            st.warning("Teknik analiz yorum gerektirir: aynı grafiğe farklı analistler farklı çizgiler çizer. "
                       "Göstergelerin çoğu fiyattan türetildiği için birbirini tekrar eder; 8 'olumlu' sinyal 8 bağımsız onay değildir. "
                       "Haber, bilanço ve makro olaylar bu yorumu bir günde geçersiz kılabilir. Yatırım tavsiyesi değildir.")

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
            st.plotly_chart(grafik(dtum, min(gun, 250), an["grafik"], uyum_liste, y.get("cizgiler")),
                            use_container_width=True, key="grafik_yapi")
            st.caption("Mavi kesikli çizgiler tespit edilen bant/kanal sınırlarıdır. Sınırlar tepe ve dip noktalarına geriye dönük uydurulur; "
                       "pencere (60/90/120 gün) en uygun olanı seçilir. Farklı pencere farklı sonuç verebilir.")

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
                       "Yatırım tavsiyesi değildir.")

    with t_grafik:
        st.plotly_chart(grafik(dtum, gun, an["grafik"] if an else None, uyum_liste, an["yapi"]["cizgiler"] if an and an.get("yapi") else None), use_container_width=True, key="grafik_ana")
        st.caption("Fiyatlar bölünme ve temettüye göre düzeltilmiştir. Üçgenler: 20 günlük zirve/dip kırılımı "
                   "(dolu = hacim 20 günlük ortalamanın 1.5 katından fazla, içi boş = hacim teyidi yok). "
                   "Kesikli çizgiler: fiyat ile RSI/MACD arasındaki uyumsuzluk.")
        if an is not None and plan is not None:
            st.markdown(otomatik_yorum_grafik(dtum, an, plan, haf, k_stop, k_hedef))
        else:
            st.info("Otomatik yorum için en az ~60 günlük veri gerekir.")

    # ---- Haberler ----
    with t_haber:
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
        stop = c2.number_input("Stop-loss fiyatı", min_value=0.0, value=max(son - k_stop * a, 0.0))
        hedef = c1.number_input("Hedef fiyat", min_value=0.0, value=son + k_hedef * a)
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

    st.markdown("---")
    st.caption("**Yatırım tavsiyesi değildir.** Bu panel geçmiş fiyat verisinden kural tabanlı hesaplamalar yapar; haber, bilanço ve "
               "makro gelişmeleri görmez, sinyaller yanıltabilir ve hiçbir yöntem kazanç garantisi vermez. Veriler Yahoo Finance'ten "
               "gelir, gecikmeli ya da eksik olabilir.")


if __name__ == "__main__":
    main()
