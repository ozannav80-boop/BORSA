"""Yatırım Paneli: teknik analiz + temel analiz + geriye dönük test + risk hesabı.

Kurulum:  pip install streamlit plotly yfinance pandas numpy
Çalıştır: python -m streamlit run yatirim_paneli.py
(hisse_analiz.py dosyası bu dosyayla AYNI klasörde olmalı)

Yatırım tavsiyesi değildir. Geçmiş performans gelecek garantisi değildir.
"""
import re
from datetime import datetime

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
    destek = sorted([k for k in kumeler if k[0] < fiyat], key=lambda k: -k[0])
    direnc = sorted([k for k in kumeler if k[0] > fiyat], key=lambda k: k[0])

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
    gs = [(k[0], f"Destek {fp(k[0])}", "green") for k in destek[:3]] + [(k[0], f"Direnç {fp(k[0])}", "red") for k in direnc[:3]]
    if fib:
        gs += [(fib["seviye"][r], f"Fib {r}", "orange") for r in (0.382, 0.5, 0.618)]
    return dict(fiyat=fiyat, atr=a, oylar=oylar, yuk=yuk, asg=asg, nt=nt, destek=destek[:3], direnc=direnc[:3],
                destek_tum=destek, direnc_tum=direnc, fib=fib, ozet=ozet, senaryolar=senaryolar, grafik=gs)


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
            L.append(f"- **{fp(k[0])}**: fiyat buradan {k[1]} kez dönüş yapmış ({_guc(k[1])} bölge), şu anki fiyata %{abs(k[0] / fiyat - 1) * 100:.1f} uzak.")
        tehlike = ks - 0.5 * a
        L.append(f"- **Tehlike çanı:** günlük kapanış **{fp(tehlike)}** altına inerse destek kırılmış sayılır ve havası bozulur.")
    else:
        L.append("- Altta yakın bir destek görünmüyor; fiyat yıllık aralığın alt bölgesinde, tutunacak teknik zemin zayıf.")
    L.append("**Direnç (fiyat yükselirse satışla karşılaşabileceği bölgeler):**")
    if an["direnc"]:
        for k in an["direnc"][:2]:
            L.append(f"- **{fp(k[0])}**: burada {k[1]} kez satış baskısı gelmiş ({_guc(k[1])} bölge), şu anki fiyata %{abs(k[0] / fiyat - 1) * 100:.1f} uzak.")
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
def grafik(d, gun, seviyeler=None):
    x = d.tail(gun)
    fig = make_subplots(rows=3, cols=1, shared_xaxes=True, row_heights=[0.55, 0.2, 0.25],
                        vertical_spacing=0.03)
    fig.add_trace(go.Candlestick(x=x.index, open=x["Open"], high=x["High"], low=x["Low"],
                                 close=x["Close"], name="Fiyat"), row=1, col=1)
    for n in (20, 50, 200):
        fig.add_trace(go.Scatter(x=x.index, y=x[f"SMA{n}"], name=f"SMA{n}", line=dict(width=1.3)), row=1, col=1)
    for k, ad in (("BBu", "Bollinger üst"), ("BBl", "Bollinger alt")):
        fig.add_trace(go.Scatter(x=x.index, y=x[k], name=ad, line=dict(width=1, dash="dot", color="gray")), row=1, col=1)
    fig.add_trace(go.Scatter(x=x.index, y=x["RSI"], name="RSI", line=dict(width=1.3)), row=2, col=1)
    fig.add_hline(y=70, line_dash="dot", row=2, col=1)
    fig.add_hline(y=30, line_dash="dot", row=2, col=1)
    fig.add_trace(go.Bar(x=x.index, y=x["MACDh"], name="MACD hist."), row=3, col=1)
    fig.add_trace(go.Scatter(x=x.index, y=x["MACD"], name="MACD", line=dict(width=1.2)), row=3, col=1)
    fig.add_trace(go.Scatter(x=x.index, y=x["MACDs"], name="Sinyal", line=dict(width=1.2)), row=3, col=1)
    for fiyat_, ad_, renk_ in (seviyeler or []):
        fig.add_hline(y=fiyat_, line_dash="dot", line_color=renk_, line_width=1, annotation_text=ad_,
                      annotation_position="right", row=1, col=1)
    fig.update_layout(height=780, xaxis_rangeslider_visible=False, legend=dict(orientation="h"),
                      margin=dict(l=10, r=10, t=30, b=10))
    return fig


# ======================= VERİ =======================
@st.cache_data(ttl=900, show_spinner="Veri çekiliyor...")
def yukle(sembol):
    try:
        hist = yf.Ticker(sembol).history(period="5y")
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


# ======================= ARAYÜZ =======================
def main():
    st.set_page_config(page_title="Yatırım Paneli", layout="wide")
    st.title("📊 Yatırım Paneli")
    st.caption("Teknik + temel analiz + geriye dönük test + risk hesabı. Yatırım tavsiyesi değildir.")

    with st.sidebar:
        sembol = st.text_input("Sembol", "AAPL").strip().upper()
        st.caption("ABD: AAPL · BIST: THYAO.IS · Kripto: BTC-USD")
        gun = st.slider("Grafikte gösterilecek gün", 60, 750, 250, step=10)
        maliyet = st.number_input("İşlem maliyeti (%)", 0.0, 2.0, 0.10, step=0.05) / 100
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

    t_analist, t_ozet, t_yorum, t_grafik, t_temel, t_haber, t_test, t_poz = st.tabs(
        ["Analist Yorumu", "Özet", "Teknik Detay", "Grafik", "Bilanço & Büyüme", "Haberler",
         "Geriye Dönük Test", "Pozisyon Hesabı"])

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
            st.plotly_chart(grafik(dtum, min(gun, 250), an["grafik"]), use_container_width=True, key="grafik_yorum")

            k1, k2 = st.columns(2)
            with k1:
                st.markdown("**Direnç bölgeleri (yukarıdan aşağı)**")
                if an["direnc"]:
                    st.dataframe(pd.DataFrame([(fp(k[0]), k[1], f"%{(k[0] / an['fiyat'] - 1) * 100:.1f}")
                                               for k in reversed(an["direnc"])],
                                              columns=["Seviye", "Temas", "Uzaklık"]), hide_index=True, use_container_width=True)
                else:
                    st.write("Yakın direnç yok (fiyat yıllık aralığın üst bölgesinde).")
            with k2:
                st.markdown("**Destek bölgeleri (yakından uzağa)**")
                if an["destek"]:
                    st.dataframe(pd.DataFrame([(fp(k[0]), k[1], f"%{(k[0] / an['fiyat'] - 1) * 100:.1f}")
                                               for k in an["destek"]],
                                              columns=["Seviye", "Temas", "Uzaklık"]), hide_index=True, use_container_width=True)
                else:
                    st.write("Yakın destek yok (fiyat yıllık aralığın alt bölgesinde).")
            st.caption("Temas sayısı: fiyatın o bölgeden dönüş yaptığı tepe/dip sayısı. Temas arttıkça seviye daha anlamlı sayılır.")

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

            st.warning("Teknik analiz yorum gerektirir: aynı grafiğe farklı analistler farklı çizgiler çizer. "
                       "Göstergelerin çoğu fiyattan türetildiği için birbirini tekrar eder; 8 'olumlu' sinyal 8 bağımsız onay değildir. "
                       "Haber, bilanço ve makro olaylar bu yorumu bir günde geçersiz kılabilir. Yatırım tavsiyesi değildir.")

    # ---- Grafik ----
    with t_grafik:
        st.plotly_chart(grafik(dtum, gun, an["grafik"] if an else None), use_container_width=True, key="grafik_ana")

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
        st.markdown("Aynı kuralları geçmişte uygulasaydık ne olurdu? Sinyal bugün oluşur, işlem ertesi gün yapılır; "
                    "işlem maliyeti dahildir.")
        if len(dtest) < 250:
            st.warning("Test için yeterli veri yok (en az ~1.5 yıl gerekir).")
        else:
            satirlar, fig = [], go.Figure()
            for ad, sin in stratejiler(dtest).items():
                net, egri, poz = backtest(dtest["Close"], sin, maliyet)
                mt = metrikler(net, egri, poz, gun_yil)
                satirlar.append({"Strateji": ad, "Toplam getiri": ha.pct(mt["toplam"]),
                                 "Yıllık getiri": ha.pct(mt["cagr"]), "En büyük düşüş": ha.pct(mt["mdd"]),
                                 "Sharpe": ha.f(mt["sharpe"]), "İşlem sayısı": mt["islem"],
                                 "Kazanma oranı": ha.pct(mt["kazanma"])})
                fig.add_trace(go.Scatter(x=egri.index, y=egri * 100, name=ad))
            fig.update_layout(height=420, yaxis_title="100 ile başlayan portföy değeri",
                              legend=dict(orientation="h"), margin=dict(l=10, r=10, t=20, b=10))
            st.plotly_chart(fig, use_container_width=True, key="backtest_egri")
            st.dataframe(pd.DataFrame(satirlar), use_container_width=True, hide_index=True)
            st.info("Bu tabloyu en çok kazananı seçmek için değil, bir stratejinin al-tuttan daha az düşüşle "
                    "benzer getiri verip vermediğine bakmak için kullan. Kuralları geçmişe bakıp seçmek "
                    "'geçmişe uydurma' riski taşır; geçmiş performans geleceği garanti etmez.")

    # ---- Temel & Risk ----
    with t_temel:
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

    # ---- Pozisyon hesabı ----
    with t_poz:
        st.markdown("Bir işlemde **en fazla ne kadar kaybetmeyi göze aldığına** göre kaç adet alman gerektiğini hesaplar.")
        a = float(dtum["ATR"].iloc[-1])
        c1, c2 = st.columns(2)
        sermaye = c1.number_input("Toplam sermaye", min_value=1.0, value=10000.0, step=100.0)
        risk = c2.number_input("İşlem başına riske atılacak sermaye (%)", 0.1, 10.0, 1.0, step=0.1)
        giris = c1.number_input("Giriş fiyatı", min_value=0.0, value=son)
        stop = c2.number_input("Stop-loss fiyatı", min_value=0.0, value=max(son - 2 * a, 0.0))
        hedef = c1.number_input("Hedef fiyat", min_value=0.0, value=son + 3 * a)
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
            if hedef > giris:
                st.write(f"Risk/ödül oranı: **{(hedef - giris) / (giris - stop):.2f}** "
                         f"(1'in altı, kazanç beklentisi kayıptan küçük demektir)")


if __name__ == "__main__":
    main()
