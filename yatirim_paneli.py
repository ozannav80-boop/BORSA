"""Yatırım Paneli. Karar tek kaynaktan gelir: motor.karar() (kısa ve uzun vade). Ekran 3 sekmedir:
Karar (iki motor kartı + seviye grafiği + canlı karne), Detay (teknik, temel, haberler, test sonuçları) ve Araçlar
(portföy, tarayıcı, risk hesabı, VİOP, işlem günlüğü, PDF rapor, yedekleme).

Kurulum:  pip install streamlit plotly yfinance pandas numpy reportlab
Çalıştır: python -m streamlit run yatirim_paneli.py
Tema: aynı klasördeki .streamlit/config.toml koyu temayı açar.
(hisse_analiz.py dosyası bu dosyayla AYNI klasörde olmalı)

Yatırım tavsiyesi değildir. Geçmiş performans gelecek garantisi değildir.
"""
if __name__ == "__main__":
    # "python yatirim_paneli.py" ile açıldıysa paneli "streamlit run" ile başlat.
    from streamlit import runtime as _rt
    if not _rt.exists():
        import subprocess
        import sys
        sys.exit(subprocess.call([sys.executable, "-m", "streamlit", "run", __file__, *sys.argv[1:]]))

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



def _program_damgasi(kok):
    """Programın bütün .py dosyalarının (ad, zaman, boyut) özeti; yaklaşık 200 dosya, birkaç milisaniye."""
    import os
    kls = [str(kok)] + [d.path for d in os.scandir(kok) if d.is_dir() and not d.name.startswith((".", "_")) and d.name not in ("eski", "tests", "yedek", "venv")]
    return hash(tuple(sorted((d.path, d.stat().st_mtime_ns, d.stat().st_size) for k in kls for d in os.scandir(k) if d.name.endswith(".py"))))


def _eski_modulleri_birak(kok, moduller):
    """Bellekteki program modüllerini siler; sonraki import diskteki yeni dosyayı okur. Kütüphanelere ve ana dosyaya dokunmaz. Dönüş: silinen adlar."""
    import os
    duz = lambda y: os.path.normcase(os.path.abspath(str(y)))
    k = duz(kok) + os.sep

    def bizim(m):
        yol = [getattr(m, "__file__", None)] if getattr(m, "__file__", None) else list(getattr(m, "__path__", None) or [])
        return any(duz(y).startswith(k) and "site-packages" not in str(y) for y in yol)
    out = [ad for ad, m in list(moduller.items()) if ad != "__main__" and m is not None and bizim(m)]
    for ad in out:
        moduller.pop(ad, None)
    return out


def _ana_dosyayi_tazele():
    """Streamlit ana dosyanın derlenmiş halini, siteye bağlı biri olduğu sürece bellekte tutar (29.12.2026: yeni kutu iki sayfada çıkmadı, yardımcı dosyalar yeniydi). Boşaltır; boşaltamazsa False."""
    try:
        from streamlit.runtime import get_instance
        get_instance()._script_cache.clear()
        return True
    except Exception:                                      # Streamlit'in iç yapısı değişirse site eskisi gibi sürer
        return False


if __name__ == "__main__":
    # 27.12.2026: site her gönderimde ana dosyayı yeniler ama yardımcı dosyaların eski halini bellekte tutuyordu
    # ("teknik_ekrani() got an unexpected keyword argument 'hesap'"). Program dosyası değiştiyse hepsi yeniden okunur.
    import sys
    import threading
    import types
    if "pytest" not in sys.modules:
        _dm = sys.modules.setdefault("_panel_damga", types.ModuleType("_panel_damga"))
        with _dm.__dict__.setdefault("kilit", threading.Lock()):
            _yeni = _program_damgasi(Path(__file__).resolve().parent)
            _eski, _taze = getattr(_dm, "damga", None), False
            if _eski != _yeni:
                if _eski_modulleri_birak(Path(__file__).resolve().parent, sys.modules):
                    st.cache_data.clear()              # eski kodun ürettiği sonuçlar yeni ekrana uymayabilir
                    st.cache_resource.clear()
                _dm.damga = _yeni
                _taze = _eski is not None and _ana_dosyayi_tazele()
        if _taze:                                          # ilk açılışta değil, yalnız program değişince: sayfa yeni ana dosyayla baştan çalışır
            st.rerun()

import enstruman as _ens  # noqa: E402  (enstrüman profilleri: tür, seans, kesin mum, likidite)
import hisse_analiz as ha

# ======================= GÖSTERGELER (gostergeler.py) =======================
# atr/obv/stoch/yukle/sentetik_gram/ONS_GRAM panelde kullanılmıyor; testler ve geriye uyum için aynı isimlerle duruyor.
from gostergeler import _tr, adx, atr, gostergeler, macd, obv, rsi, stoch  # noqa: E402,F401

# ======================= VERİ (veri.py) =======================
from veri import (ONS_GRAM, SENTETIK, benchmark_yukle, bolunme_duzelt, canli_ekle, kaynak_duzelt, kucuk_bolunmeler, canli_gun, sentetik_gram, vade_farki, vadeli_duzelt, varlik_turu,  # noqa: E402,F401
                  veri_kontrol, yukle, yukle_varlik)


def etiket(p):
    return "GÜÇLÜ" if p >= 75 else "OLUMLU" if p >= 55 else "NÖTR" if p >= 40 else "ZAYIF"


# ======================= TEKNİK YORUM =======================
def fp(x):
    return f"{x:,.2f}"


from seviyeler import swing_noktalari  # noqa: E402  (taşındı)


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
    sonuc["yapi"] = ha.guvenli(lambda: piyasa_yapisi(d, a))
    sonuc["likidite"] = ha.guvenli(lambda: likidite_analizi(d, a))
    sonuc["formasyonlar"] = ha.guvenli(lambda: formasyon_baglami(d, sonuc, a)) or []
    return sonuc


# ======================= HABER VE BİLANÇO DETAYI =======================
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
        ham["FAVÖK"].append(ha.favok(fin, i))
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


# ======================= PROFESYONEL EK MODÜLLER =======================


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


def backtest(c, sinyal, maliyet=0.001):
    """Sinyal bugün oluşur, pozisyon yarın alınır (ileriye bakma hatası yok)."""
    getiri = c.pct_change().fillna(0)
    poz = sinyal.shift(1).fillna(0)
    islem = poz.diff().abs().fillna(poz.abs())
    net = poz * getiri - islem * maliyet
    return net, (1 + net).cumprod(), poz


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
# yukle() veri.py'ye taşındı.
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
    return skor, round(tm / 90 * 100), m, ha.bayraklar(m, t52, finans=(v.get("info") or {}).get("sector") == "Financial Services"), bil


# ======================= YARDIMCI =======================


def dc(x):
    """float / numpy / pandas değerini güvenli biçimde Decimal'e çevirir."""
    return Dc(str(float(x)))


# ======================= DEĞERLEME =======================


def tablo_tl(info, para, sembol):
    """Şirketin tabloları TL mi? Faiz, vergi ve büyüme varsayımları tablonun parasına göre seçilir."""
    t = ha.para_uyusmaz(info)
    return t == "TRY" if t else para == "TRY" or sembol.endswith(".IS")


def tms29_notu(sembol, para):
    """BIST şirketlerinin bilançosu için enflasyon muhasebesi (TMS 29) uyarısı."""
    if not (sembol.endswith(".IS") or para == "TRY"):
        return None
    return ("**BIST uyarısı (TMS 29):** Borsa İstanbul şirketleri 2023 yıl sonu finansallarından itibaren enflasyon muhasebesine (TMS 29) göre rapor veriyor. "
            "Aracı kurum raporları FAVÖK ve net kârı genelde hem TMS 29 dahil hem hariç ayrı veriyor ve aradaki fark çok büyük olabiliyor. "
            "Yahoo Finance verisinin hangi versiyonu taşıdığı belli olmayabilir ve eski yıllarla yeni yıllar aynı bazda olmayabilir. "
            "Bu yüzden yıllar arası büyüme, marj ve F/K karşılaştırmalarını resmi kaynaktan (KAP finansal raporu, şirket sunumundaki 'TMS 29 hariç' rakamlar) doğrula.")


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
    if ha.para_uyusmaz(info):
        st.info(ha.para_notu(info))
        return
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
                         hide_index=True, width="stretch")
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
    return rsi(close, n, kayip_sifirsa_nan=True)


def a1_sig_sma(close, hizli=50, yavas=200):
    return (close.rolling(hizli).mean() > close.rolling(yavas).mean()).astype(int)


def a1_sig_rsi(close, n=14, alt=30, ust=70):
    r = _a1_rsi(close, n)
    ham = pd.Series(np.nan, index=close.index)
    ham[r < alt] = 1
    ham[r > ust] = 0
    return ham.ffill().fillna(0).astype(int)


def a1_sig_macd(close, hizli=12, yavas=26, sinyal=9):
    m, s, _ = macd(close, hizli, yavas, sinyal)
    return (m > s).astype(int)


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
    return adx(df, n)[0]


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
        st.dataframe(tablo.astype(str), width="stretch")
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
        E, D = None if ha.para_uyusmaz(info) else a2_d(info.get("marketCap")), y0["debt"]      # ağırlık ancak ikisi aynı paradaysa hesaplanır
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
    if ha.para_uyusmaz(info):
        return None, ha.para_notu(info)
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
        z.append(list(zz))
        tx.append(list(tt))
    st.plotly_chart(a2_izgara_grafik(z, tx, [f"%{x * 100:.1f}" for x in gtl], [f"%{r * 100:.1f}" for r in rl],
                                     "Sonsuz büyüme", "WACC", f"Hisse başı DCF değeri ({para}) ve fiyata göre fark: WACC × sonsuz büyüme"),
                    width="stretch", key=f"a2_izg1_{sembol}")
    ic = [mat[i][j] for i in (1, 2, 3) for j in (1, 2, 3) if mat[i][j] is not None]
    if ic:
        sonuc["dcf"] = (min(ic), baz, max(ic))
    # Izgara 2: WACC × FCF büyümesi
    gl = [g + o * adim_g for o in ofs]
    mat2 = [[a2_dcf_deger(gir, r, x, gt) for x in gl] for r in rl]
    z2, tx2 = [], []
    for satir in mat2:
        zz, tt = zip(*[a2_izgara_hucre(d, f) for d in satir])
        z2.append(list(zz))
        tx2.append(list(tt))
    st.plotly_chart(a2_izgara_grafik(z2, tx2, [f"%{x * 100:.1f}" for x in gl], [f"%{r * 100:.1f}" for r in rl],
                                     "İlk 5 yıl FCF büyümesi", "WACC", f"Hisse başı DCF değeri ({para}) ve fiyata göre fark: WACC × FCF büyümesi"),
                    width="stretch", key=f"a2_izg2_{sembol}")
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
    k1.metric("Bilanço kalite skoru", f"{kp['puan']:.0f}/100" if kp else "Yok", f"{kp['n']} bileşen" if kp else "yetersiz veri", delta_color="off")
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
        st.dataframe(pd.DataFrame(satir, columns=["Ölçü", "Değer", "Durum", "Ne demek?"]), hide_index=True, width="stretch")
    if kp:
        st.caption("Bilanço kalite skoru (kazanma olasılığı değildir) = eldeki bileşenlerin (Piotroski, Altman, Beneish, tahakkuk, ROIC-WACC farkı, nakit dönüşümü) basit ortalaması. "
                   "Her bileşen yeşil=100, sarı=50-60, kırmızı=0 olarak puanlanır; mekanik bir özettir, tek başına karar gerekçesi değildir.")

    with st.expander("Piotroski testleri (hangisi geçti, hangisi kaldı)"):
        if pio:
            st.dataframe(pd.DataFrame([(t[0], isik(t[1]), t[2]) for t in pio["tablo"]], columns=["Test", "Sonuç", "Geçerse ne demek?"]),
                         hide_index=True, width="stretch")
            st.caption("— : o testin verisi Yahoo'da yok. Test sayısı 6'nın altındaysa skor güvenilir sayılmaz.")
    with st.expander("Altman Z'' bileşenleri"):
        if alt:
            st.dataframe(pd.DataFrame([(a, a2_f(x, 3)) for a, x in alt["x"]], columns=["Oran", "Değer"]), hide_index=True, width="stretch")
            st.caption("Z'' formülü üretici olmayan ve gelişen piyasa şirketleri için uyarlanmış sürümdür. Finans şirketlerinde kullanılmaz.")
        else:
            st.write("Veri eksik: işletme sermayesi, birikmiş kâr, FVÖK, özkaynak ya da toplam yükümlülük bulunamadı.")
    with st.expander("Beneish M göstergeleri"):
        if ben and "idx" in ben:
            st.dataframe(pd.DataFrame([(k, a2_f(x, 3), _A2_BENEISH_NORMAL[k], _A2_BENEISH_ACIK[k]) for k, x in ben["idx"].items()],
                                      columns=["Gösterge", "Değer", "Normal şirket (yakl.)", "Anlamı"]), hide_index=True, width="stretch")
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
        st.dataframe(pd.DataFrame(rows, index=kol).T, width="stretch")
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
                   "marketCap", "ebitda", "totalDebt", "totalCash", "sharesOutstanding", "bookValue", "trailingEps", "sector", "industry", "currency", "financialCurrency")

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
    if anahtar in ("enterpriseToEbitda", "priceToBook", "priceToSalesTrailing12Months", "_fcfy") and ha.para_uyusmaz(d):
        return None                                        # fiyat ile tablo ayrı parada: çarpan anlamsız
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
    if ha.para_uyusmaz(info):
        return []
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
    st.dataframe(pd.DataFrame(satir, columns=["Metrik", sembol, "Rakip medyanı", "Fark", "Sıra"]), hide_index=True, width="stretch")
    st.caption(f"{len(veri)} rakip: " + ", ".join(veri) + ". Negatif ya da uç değerler (örn. zarardaki şirketin F/K'sı) medyandan çıkarılır; bir metrikte 3'ten az geçerli rakip kalırsa medyan gösterilmez.")

    f = a2_d(fiyat)
    ima = a2_peer_degerler(info, dag)
    sonuc["peer"] = ima
    if ima:
        st.markdown("**Rakip çarpanlarıyla ima edilen hisse başı değer**")
        st.dataframe(pd.DataFrame([(ad, a2_f(a), a2_f(b), a2_f(c), f"{(b / f - 1) * 100:+.0f}%") for ad, a, b, c in ima],
                                  columns=["Yöntem", f"Düşük (Q1, {para})", "Medyan", "Yüksek (Q3)", "Medyanın fiyata göre farkı"]),
                     hide_index=True, width="stretch")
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
    st.plotly_chart(fig, width="stretch", key="a2_saha")
    st.caption("Çubuk: yöntemin değer aralığı, siyah elmas: orta değer, kırmızı çizgi: güncel fiyat. Yöntemler çizginin aynı tarafında toplanıyorsa "
               "sinyal daha tutarlıdır; dağınıksa değerleme belirsizdir. DCF aralığı WACC ve büyümenin iç 3×3 duyarlılık bölgesidir; "
               "çarpan aralıkları rakiplerin Q1-Q3 aralığıdır. Aralığın genişliği ne kadar belirsiz olduğunu gösterir.")


def a2_goster(hist, v, info, sembol, para, fiyat):
    st.subheader("Aşama 2: Kalite skorları, DCF duyarlılığı ve sektör karşılaştırması")
    if not v:
        st.info("Bu sembol için bilanço verisi yok (kripto paralarda bilanço olmaz); bu bölüm çalışamaz.")
        return
    info = info or {}
    tl = tablo_tl(info, para, sembol)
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

import kayitlar as _kayit  # noqa: E402  (kişisel kayıtların tek kapısı: bilgisayarda CSV, sitede kullanıcının veritabanı kaydı)

A3_KOLON = _kayit.TURLER["portfoy"]["kolon"]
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
    """Portföy kayıtları -> DataFrame (sayısal sütunlar float). Kayıt yoksa ya da sitede giriş yoksa boş tablo;
    okunamazsa None (üzerine yazılmasın diye)."""
    try:
        df = _kayit.oku("portfoy")
    except _kayit.GirisGerekli:
        df = _kayit.df_satirlar([], "portfoy")
    except Exception:
        return None
    df = df[A3_KOLON].copy()
    for k in ("adet", "maliyet", "hedef_pay"):
        df[k] = pd.Series([float(a3_dec(x)) if a3_dec(x) is not None else np.nan for x in df[k]], index=df.index,
                          dtype="float64")
    return df


def a3_portfoy_yaz(df):
    """Tabloyu kaydeder (kayitlar.py; bilgisayarda önceki sürüm portfoy_yedek.csv). Dönüş: (kaydedildi mi, hata mesajı)."""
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
        _kayit.yaz("portfoy", cikti)
        return True, ""
    except _kayit.GirisGerekli:
        return False, "Kaydetmek için giriş yap."
    except _kayit.KayitHatasi as ex:
        return False, str(ex)
    except Exception:
        return False, "Tablo kaydedilemedi."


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
def a3_fiyat_gecmisi(semboller, periyot="2y"):
    """Kapanış DataFrame'i (kolon = sembol), tarih tz'siz ve gün başına normalize.
    Önbellek hisse hissedir (_a3_fiyat_tek): kişinin elindeki hisselerin listesi ortak önbelleğe (st.cache_data) girmez."""
    seriler = {}
    for s_ in dict.fromkeys(semboller):
        k = _a3_fiyat_tek(s_, periyot)
        if k is not None and len(k):
            seriler[s_] = k
    if not seriler:
        return pd.DataFrame()
    return pd.DataFrame(seriler).sort_index().dropna(how="all")


@st.cache_data(ttl=900, show_spinner="Fiyatlar çekiliyor...")
def _a3_fiyat_tek(sembol, periyot="2y"):
    """Tek sembolün kapanış serisi (herkese açık piyasa verisi; önbellekte yalnızca sembol + dönem anahtarı)."""
    kap = _a3_fiyat_indir((sembol,), periyot)
    return kap[sembol].dropna() if sembol in kap else None


def _a3_fiyat_indir(semboller, periyot="2y"):
    """Toplu indirme (yf.download), önbelleksiz."""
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
    if not kisisel_kapi("Portföy"):
        return
    st.markdown(f"Pozisyonlarını aşağıdaki tabloya gir; {kayit_yeri('portfoy')}. Maliyet, o sembolün kote olduğu para "
                "cinsinden **birim fiyat** olmalı.")
    if "a3_pf_taban" not in st.session_state:
        d0 = a3_portfoy_oku()
        if d0 is None:          # okunamadı: boş tablo gösterilmez (kaydedilince eskisinin üzerine yazılmasın)
            st.error("Portföy okunamadı (dosya bozuk / başka programda açık ya da veritabanına ulaşılamadı). "
                     "Okunana kadar tablo ve kaydetme kapalı.")
            st.button("Yeniden dene", key="a3_pf_yeniden")
            return
        st.session_state["a3_pf_taban"] = d0

    c1, c2 = st.columns(2)
    baz = c1.selectbox("Baz para birimi (toplamlar bu cinsten gösterilir)", ["TRY", "USD", "EUR"], key="a3_baz")
    bench_s = c2.text_input("Beta için karşılaştırma endeksi", A3_BENCH[baz], key=f"a3_bench_{baz}").strip().upper()

    ed = st.data_editor(
        st.session_state["a3_pf_taban"], num_rows="dynamic", width="stretch", key="a3_editor",
        column_config={
            "sembol": st.column_config.TextColumn("Sembol", help="AAPL, THYAO.IS, BTC-USD ..."),
            "adet": st.column_config.NumberColumn("Adet", min_value=0.0, format="%.8g"),
            "maliyet": st.column_config.NumberColumn("Ortalama maliyet (birim, sembolün parasıyla)", min_value=0.0, format="%.8g"),
            "hedef_pay": st.column_config.NumberColumn("Hedef pay % (isteğe bağlı)", min_value=0.0, max_value=100.0, format="%.4g"),
            "para": st.column_config.TextColumn("Para (boş = otomatik)", help="Otomatik bulunamazsa USD, TRY, EUR gibi yaz."),
            "not": st.column_config.TextColumn("Not")})
    k1, k2 = st.columns([1, 3])
    if k1.button("Kaydet"):
        ok, hata = a3_portfoy_yaz(ed)
        if ok:
            yeni_df = a3_portfoy_oku()
            st.session_state["a3_pf_taban"] = yeni_df if yeni_df is not None else ed
            k2.success("Kaydedildi.")
        else:
            k2.error(f"Kaydedilemedi: {hata} Değişiklik saklanmadı.")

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
    st.dataframe(tablo, hide_index=True, width="stretch")
    gec = [x["sembol"] for x in satirlar if (pd.Timestamp.now().normalize() - x["tarih"]).days > 5]
    if gec:
        st.info("Son fiyatı 5 günden eski olanlar: " + ", ".join(gec) + " (işlem durmuş, tatil ya da veri gecikmesi olabilir).")

    ozet_yeri = st.container()                                                   # sade özet: risk hesabı aşağıda bitince burada yazılır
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
    from risk import portfoy_ozet as _po
    _pb, _pm = ha.guvenli(lambda: _po.ozet(satirlar, risk, float(tp["deger"]), baz)) or ("", [])
    if _pm:
        with ozet_yeri.container(border=True, key="a3_sade_ozet"):
            st.markdown(f"##### Kısaca: {_pb}")
            st.markdown("\n".join(f"- {q}" for q in _pm).replace("$", "\\$"))
            st.caption("Geçmiş fiyatlardan hesaplanır; gerçek kayıp farklı olabilir. " + _po.TAVSIYE)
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
        st.dataframe(rt, hide_index=True, width="stretch")
        st.caption("Risk katkısı, her pozisyonun portföy oynaklığına yaptığı pay (toplam %100). Ağırlığından çok yüksekse o pozisyon portföyü olduğundan fazla sallıyor demektir.")
        for c in risk["kol"]:
            if risk["rc"][c] > 0.40 and len(risk["kol"]) > 1:
                st.warning(f"{c} portföy riskinin %{risk['rc'][c] * 100:.0f}'ini taşıyor (ağırlığı %{risk['w'][c] * 100:.0f}).")

        if len(risk["kol"]) > 1:
            cr = risk["corr"]
            fig = go.Figure(go.Heatmap(z=cr.values, x=list(cr.columns), y=list(cr.index), zmin=-1, zmax=1, colorscale="RdBu", reversescale=True,
                                       text=np.round(cr.values, 2), texttemplate="%{text}", hoverinfo="skip", showscale=False))
            fig.update_layout(height=max(280, 60 * len(cr)), margin=dict(l=10, r=10, t=30, b=10), title="Günlük getiri korelasyonu")
            st.plotly_chart(fig, width="stretch", key="a3_korelasyon")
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
                                      columns=["Senaryo", "Tahmini değer değişimi", "Portföye etkisi"]), hide_index=True, width="stretch")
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
                                  columns=["Sembol", "Güncel pay", "Hedef pay", "Eylem", "Fark", "Yaklaşık adet"]), hide_index=True, width="stretch")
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
    hes, _, _, _ = a2_wacc_hesapla(a2_d(rf) / 100, a2_d(erp) / 100, a2_d(beta), a2_d(fark) / 100, y0["vo"], None if ha.para_uyusmaz(info) else a2_d(info.get("marketCap")), y0["debt"])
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
    an, flags, haberler, mk = c["an"], c["flags"], c.get("haberler") or [], c.get("mk")
    info, hist, v = c["info"], c["hist"], c["v"]
    haf = ha.guvenli(lambda: haftalik_trend(d))
    gor = ha.guvenli(lambda: goreceli_performans(hist, benchmark_yukle(c["bench"]))) if c.get("bench") else None
    c.setdefault("uyum", (ha.guvenli(lambda: uyumsuzluk_listesi(d)) or []) if len(d) >= 60 else [])
    tl = tablo_tl(info, para, sembol)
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
        sk = lambda k: k["sinyal"] + (f" (teknik uyum puanı {k['guven']}/100)" if k["sinyal"] in ("AL", "SAT") else "")
        yeni_ = c.get("teknik")                # yeni motorun satırları varsa önceki motorun kararı yazılmaz (23.12.2026, kullanıcı isteği)
        satir = [["Fiyat", "Kısa vade (1–2 gün)", "Uzun vade (~1 ay)", "Temel skor", "Bilanço kalite skoru"],
                 [f"{c['son']:,.2f} {para} ({(c['son'] / c['onceki'] - 1) * 100:+.2f}%)", sk(mk["kisa"]) if mk else "—", sk(mk["uzun"]) if mk else "—",
                  f"{c['fskor']}/100 (kapsam %{c['kapsam']})" if c["fskor"] is not None else "Yok", kalite_metin]]
        if yeni_:
            satir = [[r_[0], *r_[3:]] for r_ in satir]
        ekle(tablo(satir, [0.4, 0.3, 0.3] if yeni_ else [0.24, 0.2, 0.2, 0.2, 0.16]), rl.Spacer(1, 4))
        if yeni_:
            ekle(P("Teknik analiz", "h1"))
            for s_ in yeni_["kisa"]:
                ekle(P(s_))
            ekle(rl.Spacer(1, 4))
            return
        am_ = c.get("analiz")
        if am_ is not None:                    # karar yalnız burada: ekrandaki Analiz nesnesinin aynısı (analiz_ekran.pdf_bolumu)
            import analiz_ekran as _ae
            ekle(P("Analiz motoru kararı", "h1"))
            for s_ in _ae.pdf_bolumu(am_).split("\n"):
                if s_.strip():
                    ekle(P(s_))
            ekle(rl.Spacer(1, 4))
        pl, nk = c.get("plan"), c.get("net")
        if nk:
            if am_ is None:
                ekle(P(f"NET KARAR: {nk['etiket']}", "h2"), P(nk["cumle"]))
            else:
                ekle(P(f"Eski motorun görünümü (yalnız bilgi, karar değildir): {nk['etiket']}", "h2"), P(nk["cumle"]))
            if pl and pl.get("alim_ust") is not None:
                ekle(tablo([["Alım bölgesi", "Zarar kes", "Hedef 1", "Hedef 2", "Risk/ödül"],
                            [f"{fp(pl['alim_alt'])} – {fp(pl['alim_ust'])}", f"{fp(pl['stop'])} ({pl['stop_yuzde'] * 100:+.1f}%)",
                             f"{fp(pl['hedef1'])} ({pl['hedef1_yuzde'] * 100:+.1f}%)", f"{fp(pl['hedef2'])} ({pl['hedef2_yuzde'] * 100:+.1f}%)",
                             f"1:{pl['risk_odul']:.1f}"]], [0.24, 0.19, 0.19, 0.19, 0.19]))
            if pl and pl.get("kirilim"):
                ekle(P(f"Plan B: {fp(pl['kirilim'])} üzerinde günlük kapanış olursa al; zarar kes {fp(pl['kirilim_stop'])}, "
                       f"hedef {fp(pl['kirilim_hedef'])}."))
            ekle(P(nk["elinde"]), rl.Spacer(1, 4))
        if mk and mk.get("celiski"):
            ekle(P(mk["celiski"], "kutu"))

    bolum("Kapak", kapak)

    # ---------- Motor kararı ----------
    def motor_():
        ekle(P("1) İstatistik motoru (ayrıca test edilen sinyal)", "h1"))
        if not mk:
            ekle(P("Motor yalnızca hisseler için çalışır ve en az ~1 yıllık günlük veri ister.", "k"))
            return
        for hz, ad_v in (("kisa", "Kısa vade (1–2 gün)"), ("uzun", "Uzun vade (yaklaşık 1 ay)")):
            k = mk[hz]
            ekle(P(f"{ad_v}: {k['sinyal']}", "h2"))
            if k["sinyal"] in ("AL", "SAT"):
                ekle(tablo([["Giriş", "Stop", "Hedef", "Risk/ödül", "Teknik uyum puanı"],
                            [fp(k["giris"]), fp(k["stop"]), fp(k["hedef"]), fp(k["risk_odul"]), f"{k['guven']}/100"]], [0.2] * 5))
                ekle(P(f"Gün sonu {fp(k['gecersiz'])} {'altında' if k['sinyal'] == 'AL' else 'üstünde'} kapanırsa analiz geçersizdir."))
            for n_ in k["nedenler"]:
                ekle(P("- " + n_))
            ekle(P(k["kanit"], "k"))
        sv = mk.get("seviyeler") or []
        if sv:
            ekle(P("En güçlü seviyeler: " + "; ".join(f"{r_} {fp(p_)} ({k_})" for r_, p_, k_ in sv), "k"))
        ekle(P("Eşikler sabittir; paneldeki ayarlar kararı değiştirmez. Test sonuçları: olcum/RAPOR_3.md.", "k"))

    if sec.get("motor") and not c.get("teknik"):
        bolum("Motor kararı", motor_)

    # ---------- Grafik ----------
    def grafik_():
        dr = a3_fiyat_cizim(rl, d, min(c["gun"], 250), an["destek"], an["direnc"], f, fb, T, W)
        if dr is not None:
            ekle(P("Fiyat grafiği", "h1"), dr, P("Fiyatlar bölünme ve temettüye göre düzeltilmiştir. D/R: en güçlü destek/direnç bölgeleri (rapor tarihindeki hesap).", "k"))

    def yeni_teknik():
        tk_ = c["teknik"]
        if tk_.get("seri") is not None:        # fiyat ve çizgiler ekrandaki Teknik'le aynı seriden (24.12.2026)
            dr = a3_fiyat_cizim(rl, tk_["seri"].assign(SMA50=tk_["seri"]["S50"], SMA200=tk_["seri"]["S200"]), 250, tk_["destek"], tk_["direnc"], f, fb, T, W)
            if dr is not None:
                ekle(P("Fiyat grafiği", "h1"), dr, P("Son 250 gün, temettüye göre düzeltilmemiş fiyat. D: en yakın üç desteğin üst kenarı, R: en yakın üç direncin alt kenarı.", "k"))
        ekle(P("Teknik detay", "h1"))
        for bas_, m_ in c["teknik"]["ayrinti"]:
            ekle(P(bas_, "h2"), P(m_))

    if sec.get("teknik") and c.get("teknik"):
        bolum("Teknik detay", yeni_teknik)
    elif sec.get("teknik") and an is not None:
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
        tm = tms29_notu(sembol, para) if tablo_tl(info, para, sembol) else ha.para_notu(info)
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
                sat.append(["Bilanço kalite skoru (kazanma olasılığı değildir)", f"{kp['puan']:.0f}/100", f"{kp['n']} bileşenin basit ortalaması"])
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
                       "maliyet sabit %0,15 (komisyon + kayma, tek yön).", "k"))
            except Exception as e:
                ekle(P(f"Walk-forward test çalışmadı: {e}", "k"))
        else:
            ekle(P("Walk-forward test için en az ~650 günlük veri gerekir; bu sembolde geçmiş kısa.", "k"))
        if len(dd) >= 100:
            k_al = next((x for x in ((mk or {}).get("kisa"), (mk or {}).get("uzun")) if x and x.get("sinyal") == "AL"), None)
            hedef = float(k_al["hedef"]) if k_al else c["son"] * 1.10
            stop = float(k_al["stop"]) if k_al else c["son"] * 0.93
            mc = a1_monte_carlo(dd["Close"], gun=30, hedef=hedef, stop=stop)
            b = mc["fiyat_bandi"]
            ekle(P("Olasılık bandı (Monte Carlo, 30 gün)", "h2"),
                 tablo([["Kötü senaryo (%10)", "Orta (%50)", "İyi senaryo (%90)", "Yüksekte olma", "Önce hedef", "Önce stop", "İkisi de değil"],
                        [str(b[10]), str(b[50]), str(b[90]), f"%{mc['yukselis'] * 100:.0f}", f"%{mc['once_hedef'] * 100:.0f}", f"%{mc['once_stop'] * 100:.0f}",
                         f"%{mc['hicbiri'] * 100:.0f}"]], [0.15, 0.13, 0.15, 0.14, 0.14, 0.14, 0.15]),
                 P(f"Hedef {hedef:,.2f} ve stop {stop:,.2f} ({'motorun AL planı' if k_al else 'sabit +%10 / −%7 varsayımı; Teknik planı değildir'}). "
                   "Sıfır sürüklenme varsayımı; haber ve gap şokları modellenmez. "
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
    sec = {"motor": "teknik_f" not in c and s1.checkbox("Motor kararı", True, key="a3_s_motor"),
           "teknik": s1.checkbox("Grafik ve teknik detay", True, key="a3_s_teknik"),
           "temel": s2.checkbox("Temel analiz, kalite, DCF", True, key="a3_s_temel"),
           "risk": s3.checkbox("Risk, walk-forward, Monte Carlo", True, key="a3_s_risk"),
           "haber": s3.checkbox("Haber başlıkları", True, key="a3_s_haber")}
    pf_var = bool(st.session_state.get("a3_pf_sonuc"))
    sec["portfoy"] = st.checkbox("Portföy bölümünü ekle" + ("" if pf_var else " (Portföy sekmesinde geçerli pozisyon yok)"), pf_var, disabled=not pf_var, key="a3_s_pf")
    if st.button("PDF raporu hazırla", type="primary"):
        with st.spinner("Rapor hazırlanıyor..."):
            try:
                c = dict(c)
                if "an_f" in c:
                    c["an"] = c.pop("an_f")()
                if "teknik_f" in c:
                    c["teknik"] = c.pop("teknik_f")()
                c.setdefault("haberler", ha.guvenli(lambda: haberleri_yukle(SENTETIK.get(c["sembol"], (c["sembol"],))[0])) or [])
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


from seviyeler import trend_cizgileri  # noqa: E402  (taşındı)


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


TEKNIK_GOZLEM = "Bu alım kuralı geçmiş sınavı geçemedi; plan yalnız gözlemdir."


def _teknik_karari(a):
    """Araçlar'ın ortak başlığı: Teknik'in kararı ve nedeni. Dönüş: söylenebilecek planlar (UZAK DUR'da boş)."""
    if a is None or not a["gecerli"]:
        st.info("Teknik analiz şu an yapılamadı; bu araç plan gösteremiyor.")
        return []
    from kurum import pazar
    from kurum.an_dili import ne_zaman
    pazar.ayarla(a)
    k, pl = a["karar"], a["anlam"]["planlar"]
    renk = {"AL": "green", "GÖZLEM": "blue", "BEKLE": "orange"}.get(k["etiket"], "red")
    st.markdown(f"**Teknik kararı: :{renk}[{k['etiket']}]** · {k['neden']} · {ne_zaman(a)}")
    if not pl:
        st.caption("UZAK DUR kararında alım planı yazılmaz." if k["karar"] == "UZAK DUR" else "Kazancı riskine değen bir alım yeri yok.")
    return pl


def _plan_sec(planlar, anahtar):
    """Birden çok plan varsa seçtirir. Yalnız biri geçerlidir: hangisinin şartı önce gelirse."""
    ad = {p["ad"]: p for p in planlar}
    sec = next(iter(ad))
    if len(ad) > 1:
        sec = st.segmented_control("Hangi plan?", list(ad), default=sec, key=anahtar, help="Hangisinin şartı önce gelirse yalnız o geçerlidir.") or sec
    return ad[sec]


def _viop_sinir(sembol, sermaye, hs):
    """Açık işlemler, sektör sınırı, kayıp ve düşüş freni: Teknik ile Risk'in okuduğu yerden (risk/boyut.sinirla). VİOP kartı da, listesi de bunu okur."""
    from risk.boyut import paraya_ayir, sinirla
    kp = (hs.get("kapanan") or {}).get("TL")
    sn = sinirla(sermaye, paraya_ayir(hs.get("acik"), "TL")[0], sembol, hs.get("fren") or {}, sermaye - kp["toplam"] + kp["zirve"] if kp else None)
    return {**sn, "engel": sn["engel"] or ("açık işlemlerinin toplam riski paranın %4 sınırına dayandı, yeni işlem yok" if sn["kalan"] <= 0 else None)}


def viop_goster(d, sembol, para, hist, mk):
    """'VİOP' aracı. Karar ve plan hisse sayfasındaki Teknik'ten gelir; burası kontrat, teminat, sözleşme sayısı ve koruma hesabı yapar."""
    if varlik_turu(sembol) != "hisse" or not sembol.endswith(".IS"):
        from sayfalar import viop as _vd
        if not _vd.diger_kart(sembol, viop_analiz):
            st.info("Bu varlığın VİOP'ta sözleşmesi yok. VİOP'ta BIST hisseleri, gram altın, ons altın, ons gümüş, dolar ve BIST 30 vadeli sözleşmeleri var." + (" Gram gümüş için ons gümüş sayfasına bak." if sembol == "GRAM-GUMUS" else ""))
        return
    if len(d) < 60 or not pd.notna(d["ATR"].iloc[-1]):
        st.info("VİOP değerlendirmesi için en az ~60 günlük veri gerekir.")
        return
    kod = sembol[:-3]
    grup = VIOP_LIKIT.get(kod)
    from sayfalar import viop as _vs
    bugun, bulten = _vs.bugun(), _vs.bulten()
    sozler = (bulten or {}).get("pay", {}).get(kod) or []                      # Borsa İstanbul'un günlük bülteni: elle yazılan listeden önce gelir
    if sozler or (grup and not bulten):
        st.success(f"**{kod}** için VİOP'ta sözleşme var: " + ", ".join(f"{c['kod']} (son gün {c['vade']:%d.%m.%Y})" for c in sozler) + "." if sozler else
                   f"**{kod}** için pay vadeli sözleşme var ve piyasa yapıcılı likit listede (**{grup}**). Sözleşme kodu biçimi: F_{kod}AAYY.")
    else:
        st.warning(f"**{kod}** için Borsa İstanbul'un {bulten['tarih']:%d.%m.%Y} VİOP bülteninde sözleşme yok: bu hisseyle VİOP işlemi yapılamıyor, yalnız hisse olarak alınabilir." if bulten else
                   f"**{kod}** piyasa yapıcılı likit 47 hisse listesinde değil. Sözleşme olabilir ama işlem hacmi düşük olabilir "
                   "(alış-satış farkı geniş, emir dolmayabilir). Aracı kurumunun ekranından kontrol et.")
        if not st.checkbox("Bu hissenin VİOP sözleşmesi olduğunu kontrol ettim, hesabı göster", value=False, key=f"viop_var_{kod}"):
            return

    # Karar, plan ve seviyeler hisse sayfasındaki Teknik'tendir (24.12.2026, kullanıcı isteği: tek motor); önceki motorun açığa satış planı kaldırıldı (RAPOR_28'de tutmamıştı).
    # Üstte sade kart (27.12.2026, kullanıcı isteği: "ben VİOP'tan anlamıyorum"), altında ayrıntılı hesap; ikisi aynı sözleşme, aynı fiyat ve aynı adedi okur.
    import para_kutusu
    from kurum import ekran as _ke, pazar as _pz
    from kurum.bicim import adet as _ad, f as _f, s as _s, y as _y
    from kurum.islem_plani import _sart
    from risk import viop_kiyas as _vk
    from kurum.kutu import senaryolar as _senaryolar
    a = ha.guvenli(lambda: kurum_nesne(sembol, "hisse", hist))
    planlar = _teknik_karari(a)
    _pz.ayarla("bist")
    _vs.nedir()
    kart_yeri = st.container()

    secili = _vk.sec(sozler, bugun)
    st.markdown("**Ayrıntılı hesap** (aracı kurumundaki güncel değerleri gir)")
    if sozler:
        acik_v = [c for c in sozler if c["vade"] > bugun]
        vd = {f"{c['vade']:%d.%m.%Y}": c for c in acik_v}
        if secili and len(vd) > 1:
            sc = st.segmented_control("Hangi vade?", list(vd), default=f"{secili['vade']:%d.%m.%Y}", key=f"viop_vade_{kod}", help="Seçili gelen: planın süresinden (20 iş günü) sonra biten ve yeterince işlem gören ilk sözleşme.")
            secili = vd.get(sc, secili)
    vtarih, vgun = (secili["vade"], (secili["vade"] - bugun).days) if secili else viop_vade()
    c1, c2, c3, c4 = st.columns(4)
    teminat = c1.number_input("Başlangıç teminatı (% sözleşme değeri)", 3.0, 100.0, 15.0, step=1.0, key="viop_tem",
                              help="%15 bir varsayımdır. Oranı Takasbank belirler, aracı kurumlar daha fazlasını isteyebilir; kendi ekranından bak.") / 100
    faiz = c2.number_input("TL faiz (yıllık %)", 0.0, 100.0, 36.0, step=0.5, key="viop_faiz",
                           help="Yalnız teorik vadeli fiyat için. TCMB politika faizi ya da TLREF kullanılabilir; değişince güncelle.")
    gun_ = c3.number_input("Vadeye kalan gün", 1, 120, max(1, int(vgun)), key=f"viop_gun_{vtarih:%m%y}", help=f"Seçili sözleşmenin son günü: {vtarih:%d.%m.%Y}")
    tem_ = c4.number_input("Vadeye kadar beklenen temettü (pay başı)", 0.0, 10000.0, 0.0, key="viop_temettu")
    c5, c6, c7 = st.columns(3)
    para_kutusu.kutu("Yatırıma ayırdığın toplam para (TL)", "TL", "viop_serm", yer=c5, help="Teknik ve Risk'teki kutuyla aynı sayıdır. En fazla yarısı teminata bağlanır.")
    risk_y = c6.number_input("İşlem başına risk (%)", 0.1, 5.0, 1.0, step=0.1, key="viop_risk")
    f_piy = c7.number_input("Ekrandaki vadeli fiyat (isteğe bağlı, 0 = yok)", 0.0, 1e7, 0.0, key="viop_fpiy", help="Aracı kurumunda gördüğün anlık vadeli fiyat. Yazarsan bütün hesap bu fiyata göre yapılır.")

    son = float(a["fiyat"]) if a is not None and a["gecerli"] else float(d["Close"].iloc[-1])
    S = dc(son)
    F = viop_teorik(S, dc(faiz) / 100, int(gun_), dc(tem_))
    # vadeli / hisse oranı: önce kullanıcının yazdığı fiyat, sonra Borsa İstanbul'un gün sonu fiyatı, ikisi de yoksa teorik değer
    ham_ = ha.guvenli(lambda: ham_fiyat(sembol)["Close"].dropna()) if secili else None
    spot_o_gun = next((float(v) for t, v in ham_.iloc[-15:].items() if pd.Timestamp(t).date() == bulten["tarih"]), None) if ham_ is not None else None
    fark_b = _vk.fark(secili, spot_o_gun, bulten["tarih"], bugun) if secili else None
    if f_piy > 0 and abs(f_piy / son - 1) <= _vk.AYKIRI:
        fark, kaynak = f_piy / son, "yazdığın vadeli fiyat"
    elif fark_b is not None:
        fark, kaynak = fark_b, f"Borsa İstanbul VİOP bülteni, {bulten['tarih']:%d.%m.%Y} gün sonu"
    else:
        fark, kaynak = float(F / S), "gerçek vadeli fiyat okunamadı; faizden hesaplanan teorik fiyat"
    if f_piy > 0 and abs(f_piy / son - 1) > _vk.AYKIRI:
        st.warning(f"Yazdığın vadeli fiyat ({_f(f_piy)}) hisseden ({_f(son)}) çok uzak; hesaba katılmadı. Başka hisseden kalmış olabilir.")
    soz = secili or dict(kod=f"F_{kod}{vtarih:%m%y}", vade=vtarih, fiyat=float(F), miktar=_vk.INCE, acik=0, carpan=None)
    soz = {**soz, "vade": bugun + timedelta(days=int(gun_))}
    buyukluk = soz["carpan"] or _vk.STANDART
    kald = 1 / teminat
    atrp = float(d["ATR"].iloc[-1]) / son
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Hisse", _f(son))
    m2.metric("Vadeli fiyat (yaklaşık)", _f(round(son * fark, 2)), f"hisseden {_y(fark - 1, 1, True)}", delta_color="off")
    m3.metric("Kaldıraç", f"{_s(kald)}x")
    m4.metric("1 sözleşme teminatı", _vk.tl(son * fark * buyukluk * teminat), f"sözleşme değeri {_vk.tl(son * fark * buyukluk)}", delta_color="off")
    st.caption(f"Vadeli fiyatın kaynağı: {kaynak}. Teorik vadeli (faiz ve temettüyle): {_f(round(float(F), 2))}." + (f" {soz['kod']} o gün {_ad(soz['miktar'])} sözleşme işlem gördü." if secili else ""))
    st.write(f"Günlük ortalama hareket fiyatın {_y(atrp, 1)}'i; {_s(kald)}x kaldıraçla teminat günde yaklaşık {_y(atrp * kald, 0)} oynar.")
    if f_piy > 0 and kaynak.startswith("yazdığın"):
        sap = float(dc(f_piy) / F - 1)
        st.write(f"Ekrandaki vadeli fiyat teorik değerden **{_y(abs(sap), 1)}** {'yukarıda' if sap > 0 else 'aşağıda'}. "
                 + ("Fark küçük: fiyatlama normal." if abs(sap) < .01 else
                    "Fark büyük: piyasa ya temettü/haber fiyatlıyor ya da likidite zayıf. Faiz ve temettü girdisini kontrol et."))

    if planlar:
        from risk.viop import viop_risk_hesabi
        with kart_yeri:
            p_ = _plan_sec(planlar, "viop_plan")
        from kurum.pozisyon import fren_metni
        hs = ha.guvenli(kisisel_hesap) or {}
        fren = hs.get("fren") or {}                                            # kayıp freni hisse sayfasındakiyle aynı: vadeli işlem de yeni işlemdir
        if fren.get("durum"):
            st.warning(fren_metni(fren), title="Kayıp freni", icon=":material/front_hand:")
        # açık işlemler, sektör sınırı ve düşüş freni Teknik ile Risk'in okuduğu yerden (risk/boyut.sinirla)
        sermaye = _ke.sermaye("TL", hs)
        if sermaye <= 0:
            with kart_yeri:
                st.warning("Günlükteki kapanan zararlar kutuya yazdığın paradan büyük. Kutuya zararlardan önceki paranı yaz; yoksa hesap yapılamaz.")
        else:
            sn = _viop_sinir(sembol, sermaye, hs)
            h_ = _vk.hesap(p_, fark, soz, bugun, sermaye, teminat, risk_y / 100, sn["carpan"], sn["kalan"], sn["engel"])
            with kart_yeri:
                _vs.kart(kod, son, h_, _sart(p_), geldi=bool(p_.get("calisti") or p_.get("son_calisti")), canli=bool(a.get("canli")))
            st.markdown("**Alım (uzun) planı** (seviyeler hisse fiyatıdır; vadeli ekranındaki yaklaşık karşılığı parantez içinde)")
            cv = lambda x: f"{_f(x)} (≈{_f(round(x * fark, 2))})"
            v_, tek_ = h_["viop"], h_["tek_satis"]
            vr = viop_risk_hesabi(sermaye, p_["giris"], p_["stop"], p_["h1"], p_["h2"], carpan=buyukluk, teminat_orani=teminat, risk=max(h_["pay"] / sermaye, 1e-9), fark=fark, yari=True)
            rr_ = lambda q: f"masraf sonrası 1 lira riske {_s(float(vr['tek'][q] / vr['tek']['kayip']), 2)} lira kazanç yeri"      # sözleşme sığmasa da yazılır
            st.dataframe(pd.DataFrame([("Giriş şartı", cv(p_["tetik"]), _sart(p_)), ("Zarar kes", cv(p_["stop"]), "fiyat değerse çıkılır, kapanış beklenmez"),
                                       ("Satış 1 (yarısı)" if not tek_ else "Satış 1 (tek sözleşmenin tamamı)", cv(p_["h1"]), rr_("k1")),
                                       ("Satış 2 (kalanı)", cv(p_["h2"]), rr_("k2") if not tek_ else "tek sözleşmede kalan olmaz")],
                                      columns=["", "Seviye", "Not"]), hide_index=True, width="stretch", alt="Alım planının vadeli karşılığı")
            if h_["engel"] or not h_["sigar"]:
                st.warning((h_["engel"][0].upper() + h_["engel"][1:] if h_["engel"] else "Bu paraya göre 1 sözleşme bile fazla") + ". İşlem yok.")
            else:
                k1, k2, k3, k4 = st.columns(4)
                k1.metric("Sözleşme sayısı", _ad(h_["n"]), f"göze alınan kayıp {_vk.tl(h_['pay'])}", delta_color="off")
                k2.metric("Gereken teminat", _vk.tl(v_["bagli"]))
                k3.metric("Zarar keste en çok kayıp", _vk.tl(-v_["kayip_gec"]), f"paranın {_y(v_['kayip_gec'] / sermaye, 2)}'i", delta_color="off")
                k4.metric("Satışlar hemen gelirse kazanç", _vk.tl(v_["kazanc"]))
                if h_["teminat_siniri"]:
                    st.caption("Teminat sınırına takıldı (paranın en fazla yarısı teminata bağlanır); gerçek risk daha düşük.")
                for n_ in vr["uyarilar"]:
                    st.caption(n_)
                if sn["yari"]:
                    st.caption((" ve ".join(sn["yari"]) + ".").capitalize())
            st.caption(TEKNIK_GOZLEM + " Komisyon varsayımı: tek yön sözleşme değerinin %0,03'ü.")
    elif a is not None and a["gecerli"]:
        with kart_yeri:
            k_ = a["karar"]
            _vs.kart(kod, son, None, neden=f"Teknik kararı {k_['etiket']}: {k_['neden']}.", tanit=_vk.tanit(kod, son, soz, fark, teminat), senaryo=ha.guvenli(lambda: _senaryolar(a)) or [])
        st.caption("Bu yüzden sözleşme sayısı çıkarılmadı; yukarıdaki hesaplar bilgi amaçlıdır. Motor açığa satış planı üretmez.")

    st.markdown("**Elindeki hisseyi korumak (hedge)**")
    pf = ha.guvenli(a3_portfoy_oku)
    adet = 0.0
    if pf is not None and not pf.empty:
        adet = float(pf.loc[pf["sembol"].astype(str).str.upper() == sembol.upper(), "adet"].fillna(0).sum())
    if adet >= buyukluk:
        n_h = int(adet // buyukluk)
        if a is not None and a["gecerli"] and a["karar"]["karar"] == "UZAK DUR":
            st.write(f"Portföyünde **{_ad(round(adet))} adet {kod}** var ve Teknik kararı UZAK DUR. Satmadan korumak istersen **{n_h} kontrat short** "
                     f"(≈{_ad(n_h * buyukluk)} adet) düşüşte spot zararını büyük ölçüde dengeler; yükselişte de kazancı aynı ölçüde sınırlar.")
        else:
            st.write(f"Portföyünde **{_ad(round(adet))} adet {kod}** var. Teknik şu an uzak dur demiyor; gerekirse {n_h} kontrat short tam koruma sağlar.")
    else:
        st.write(f"Portföy sekmesinde bu hisseden en az {buyukluk} adet yok; birebir pay vadeli koruma hesaplanmadı.")
    bx = viop_beta(hist, benchmark_yukle("XU030.IS"))
    if bx:
        beta, xu = bx
        deger = st.number_input("Endeks vadeli ile korunacak pozisyon değeri (TL)", 0.0, 1e10, float(adet * float(S)) if adet else 100000.0,
                                step=10000.0, key="viop_hdeger")
        n_e = deger * beta / (xu * 10) if xu > 0 else 0
        st.write(f"{kod}'in BIST30'a göre betası **{_s(beta, 2)}**. BIST30 endeks vadelisinde 1 kontrat ≈ {_vk.tl(xu * 10)}. "
                 f"{_vk.tl(deger)}'lik pozisyonu endeks vadeli ile korumak için ≈ **{_s(n_e)} kontrat short** gerekir "
                 "(hisseye özgü riski korumaz, yalnızca piyasa riskini).")
    st.warning("VİOP kaldıraçlıdır: kayıp yatırdığın teminatı aşabilir. Pozisyonlar her gün uzlaşma fiyatıyla değerlenir; teminat sürdürme seviyesinin altına "
               "inerse tamamlama çağrısı gelir, karşılanmazsa pozisyon kapatılır. Pay vadelinin vade sonu fiziki teslimatlıdır. "
               "Liste ve teminat oranları değişebilir; aracı kurumundan doğrula. Yatırım tavsiyesi değildir.")
    st.caption("Bütün hisselerde VİOP fırsatı var mı: menüden Araçlarım > VİOP.")


# ======================= BIST 50 TARAYICI (PLAN.md 35) =======================
# Hesap tarayici.py'de (Streamlit'siz); burada yalnızca düğme, ilerleme çubuğu ve sonuçlar gösterilir.
import tarayici as _tara  # noqa: E402


def _analize_git(kod):
    """Karttaki düğme: üstteki sembolü değiştirip Özet'e geçer (widget'lar çizilmeden önce, callback içinde)."""
    st.session_state["tur_sec"] = _ara.HISSE
    st.session_state["sembol_girdi"] = kod
    st.session_state["gorunum"] = "Özet"


def _tarayicidan_ac(kod):
    """Tarayıcı listesinden hisse aç. Araçlarım sayfasındayken de Analiz'e geçer: eskiden yalnız sayfa yenileniyor, düğme bir şey yapmıyordu (27.12.2026)."""
    _bugun_ac(kod)


def b50_tara_dugmesi(anahtar):
    """BIST 50'yi güncel veriyle yeniden okur; seans açıksa o anki fiyatla (25.12.2026). Deftere ve dosyaya yazmaz."""
    from kurum import liste as _kl
    if st.button("BIST 50'yi şimdi tara", key=anahtar, type="primary", icon=":material/radar:", width="stretch"):
        try:
            with st.spinner("50 hissenin verisi alınıyor ve okunuyor (yaklaşık yarım dakika)..."):
                yeni = _kl.hesapla(canli_oku=True)
            if not yeni:
                raise ValueError("veri gelmedi")
            st.session_state["b50_teknik"] = yeni
        except Exception as ex:
            st.error(f"Tarama yapılamadı: {ex}. Biraz sonra yeniden dene.")


def b50_liste():
    """(gösterilecek liste, düğmeyle yenilenen liste ya da None): hangisi yeniyse o."""
    from kurum import liste as _kl
    kayit, yeni = ha.guvenli(_kl.oku), st.session_state.get("b50_teknik")
    return (yeni if yeni and (not kayit or yeni["yazildi"] >= kayit["yazildi"]) else kayit), yeni


def yatay_tablosu(d, yer, ac):
    """Tarayıcı: yatay bantta gidip gelen hisseler (kurum/yatay.py). Karar üretmez; UZAK DUR denen hissede de bant yazar ama öyle olduğunu söyler."""
    from kurum import yatay as _yt
    st.markdown("##### Yatay gidenler")
    if not _yt.var_mi(d):
        st.caption("Bu kayıt eski; liste bu akşam dolar. Beklemek istemezsen yukarıdaki düğmeyle şimdi tara.")
        return
    l = _yt.satirlar(d)
    if not l:
        st.caption("Şu an BIST 50'de iki sınır arasında düzenli gidip gelen hisse yok.")
        return
    st.caption("Son haftalarda aynı alt ve üst sınır arasında en az üç kez uçtan uca gidip gelenler. Üstte UZAK DUR denmeyenler durur.")
    s = st.dataframe(pd.DataFrame(_yt.tablo(l)), hide_index=True, on_select="rerun", selection_mode="single-cell", key=f"yatay_{yer}", width="stretch", alt="Yatay bantta gidip gelen BIST 50 hisseleri").selection.cells
    st.caption("Bir satıra dokununca hisse açılır. " + _yt.NOT)
    if s:
        ac(l[s[0][0]]["kod"])


def alis_tablosu(d, yer, ac):
    """Tarayıcı: fiyatı yakın desteğinin üstünde duran hisseler (kurum/kisa_trade.py). İzleme listesidir, karar üretmez."""
    from kurum import kisa_trade as _kt
    st.markdown("##### Alış tarafındakiler")
    if not _kt.var_mi(d):
        st.caption("Bu kayıt eski; liste bu akşam dolar. Beklemek istemezsen yukarıdaki düğmeyle şimdi tara.")
        return
    l = _kt.satirlar(d)
    if not l:
        st.caption("Şu an BIST 50'de yakın desteğinin hemen üstünde duran ve satış tarafına yeri olan hisse yok.")
        return
    st.caption("Kısa trade aralığının alt ucunda duranlar: destekten alıp ilk dirençte satmak için bakılacak yerler. Üstte UZAK DUR denmeyenler durur.")
    s = st.dataframe(pd.DataFrame(_kt.tablo(l)), hide_index=True, on_select="rerun", selection_mode="single-cell", key=f"alis_{yer}", width="stretch", alt="Fiyatı alış tarafında olan BIST 50 hisseleri").selection.cells
    st.caption("Bir satıra dokununca hisse açılır. " + _kt.notu())
    if s:
        ac(l[s[0][0]]["kod"])


def bist50_tarayici(yer="araclar"):
    """Araçlar → Tarayıcı: BIST 50'nin Teknik kararları; düğme aynı motoru güncel veriyle yeniden çalıştırır (deftere ve dosyaya yazmaz)."""
    from kurum import liste as _kl
    st.markdown("#### BIST 50 tarayıcı")
    st.caption("Hisse sayfasındaki Teknik kararıyla aynı motor, aynı sayılar. Akşam görevi her iş günü yazar; istersen şimdi yenile (seans açıksa o anki fiyatla okur).")
    b50_tara_dugmesi(f"b50_tara_{yer}")
    d, yeni = b50_liste()
    with st.container(border=True, key=f"kt_b50_{yer}"):
        if not kurum_listesi_kutusu(d, f"b50_{yer}", _tarayicidan_ac):
            st.markdown("**BIST 50 Teknik kararları:** kayıt yok. Akşam görevi her iş günü 19:00'dan sonra yazar.")
        elif d is yeni:
            st.caption(f"Bu liste {yeni['yazildi'][11:]} itibarıyla yeniden hesaplandı.")
    if d:
        with st.container(border=True, key=f"kt_alis_{yer}"):
            alis_tablosu(d, yer, _tarayicidan_ac)
        with st.container(border=True, key=f"kt_yatay_{yer}"):
            yatay_tablosu(d, yer, _tarayicidan_ac)
    st.caption(TEKNIK_GOZLEM)
    if st.button("Risk hesabı: kaç lot almalıyım?", key=f"b50_rh_bos_{yer}", icon=":material/calculate:", width="stretch"):
        risk_penceresi()


# ======================= RİSK HESABI (PLAN.md 36) =======================
# Hesap risk/boyut.risk_hesabi'de (Decimal, tarayıcıyla aynı maliyet). Tahmin yapmaz; burada yalnız form ve sonuç.
RH_RISK = {"%0,25": "0.0025", "%0,5": "0.005", "%1": "0.01"}
RH_VARSAYILAN = "%1"            # Teknik'teki adetle aynı (kurum/risk.RISK_PAY): aynı plana iki farklı adet çıkmasın


def _rh_sakla(anahtar, hedef):
    st.session_state[hedef] = st.session_state[anahtar]


def _rh_tl(x, isaret="", para="TL"):
    from decimal import ROUND_HALF_UP, Decimal
    return f"{isaret}{_tara.fiyat_yaz(Decimal(str(x)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))} {para}"


def _rh_yz(x, h=1):
    from risk.boyut import yz_ek
    return yz_ek(x, h)


def risk_formu(on, g0=None, s0=None, h0=None, bist=True, kesirli=False, sembol=None, h20=None, plan_giris=None):
    """Para, risk ve fiyatlar → kaç lot, zarar keste / hedefte kaç para. on: widget anahtar öneki (aynı sayfada çakışmasın).
    Para, açık işlemler, frenler ve sınırlar Teknik'teki adetle aynı kaynaktandır (para_kutusu, kisisel_hesap, risk/boyut.sinirla).
    plan_giris: form Teknik'in planıyla doluysa planın kendi giriş fiyatı (kutuda izin verilen en yüksek fiyat durur)."""
    import para_kutusu
    from kurum import pozisyon
    from kurum.ekran import para_adi, sermaye
    from risk.boyut import POZ_SINIR, paraya_ayir, risk_hesabi
    para = para_adi(sembol or ".IS")
    birim = "lot" if bist else "adet"
    if para == "puan":
        st.caption(":material/info: Endeks doğrudan alınmaz; bu hesap yalnız alıştırmadır.")
        para = "TL" if str(sembol).endswith(".IS") else "dolar"
    T = lambda x, isaret="": _rh_tl(x, isaret, para)
    hs = kisisel_hesap()
    fm = pozisyon.fren_metni(hs["fren"])
    if fm:
        st.warning(fm, title="Kayıp freni", icon=":material/front_hand:")
    c1, c2 = st.columns(2)
    para_kutusu.kutu(f"Yatırıma ayırdığın toplam para ({para})", para, f"{on}_serm", yer=c1,
                     help="Teknik'teki kutuyla aynı sayıdır. Günlükte kapanan işlemlerin sonucu kendiliğinden eklenir.")
    risk_ad = c2.segmented_control("Bir işlemde en çok kaybedeceğin", list(RH_RISK), key=f"{on}_risk",
                                   default=st.session_state.get("rh_risk", RH_VARSAYILAN),
                                   on_change=_rh_sakla, args=(f"{on}_risk", "rh_risk")) or RH_VARSAYILAN
    c3, c4, c5, c6 = st.columns(4)
    from kurum.pazar import PAZAR, bul
    fmt = "%.6f" if kesirli else "%.4f" if PAZAR[bul(sembol or ".IS")].get("ondalik") else "%.2f"
    g = c3.number_input("Giriş", min_value=0.0, value=None if g0 is None else float(g0), format=fmt,
                        placeholder="ör. 50,00", key=f"{on}_g")
    s_ = c4.number_input("Zarar kes", min_value=0.0, value=None if s0 is None else float(s0), format=fmt,
                         placeholder="girişin altında", key=f"{on}_s")
    h = c5.number_input("TP1 (isteğe bağlı)", min_value=0.0, value=None if h0 is None else float(h0), format=fmt,
                        key=f"{on}_h")
    h2 = c6.number_input("TP2 (isteğe bağlı)", min_value=0.0, value=None if h20 is None else float(h20), format=fmt,
                         key=f"{on}_h2")
    if hs["uyari"]:
        st.caption(hs["uyari"])
    acik, diger = paraya_ayir(hs["acik"], para)
    serm, kp = sermaye(para, hs), hs["kapanan"].get(para)
    zirve = serm - kp["toplam"] + kp["zirve"] if kp else None
    if acik or diger or kp:
        st.caption(" ".join(m for m in (
            f"İşlem günlüğüne göre {len(acik)} açık işlemin var; toplam açık risk ve sektör sınırı bunlara göre hesaplanır." if acik else "",
            f"Başka para birimindeki {diger} açık işlem bu toplama girmez." if diger else "",
            pozisyon.kapanan_metni(kp, serm, para) if kp else "") if m))
    if serm <= 0:
        st.warning("Günlükteki kapanan zararlar kutuya yazdığın paradan büyük. Kutuya zararlardan önceki paranı yaz; yoksa adet hesaplanamaz.")
        return
    if g is None or s_ is None:
        st.caption("Giriş ve zarar kes fiyatını gir.")
        return
    hesapla = lambda giris: risk_hesabi(serm, giris, s_, h, risk=RH_RISK[risk_ad], zirve=zirve, acik=acik, sembol=sembol, bist=bist,
                                        kesirli=kesirli, hedef2=h2, fren=hs["fren"], poz_sinir=POZ_SINIR, yari=True)
    r = hesapla(g)
    if r["engel"]:
        st.warning(f"**Bu işlem açılmaz:** {r['engel']}.")
        return
    lot = f"{r['lot']:,.6f}".rstrip("0").rstrip(".") if kesirli else f"{int(r['lot']):,}".replace(",", ".")
    with st.container(border=True):
        st.markdown(f"### {lot} {birim}")
        st.caption(f"≈ {T(r['pozisyon_tl'])} · sermayenin {_rh_yz(r['sermaye_payi'], 0)} · giriş "
                   f"{_tara.fiyat_yaz(r['giris'])}, zarar kes {_tara.fiyat_yaz(r['stop'])}"
                   + (f", hedef {_tara.fiyat_yaz(r['hedef'])}" if r["hedef"] else ""))
        with st.container(horizontal=True, gap="medium"):
            st.markdown(f"Zarar keste  \n**:red[{T(r['stop_kayip'], '−')}]**  \nsermayenin {_rh_yz(r['stop_oran'], 2)}")
            if r["hedef_kazanc"] is not None:
                st.markdown(f"TP1'de  \n**:green[{T(r['hedef_kazanc'], '+')}]**  \n"
                            f"R/Ö {_tara.rr_yaz(r['rr_net'])} (masraf sonrası)")
            if r.get("hedef2_kazanc") is not None:
                st.markdown(f"TP2'de  \n**:green[{T(r['hedef2_kazanc'], '+')}]**  \n"
                            f"R/Ö {_tara.rr_yaz(r['rr2_net'])} (masraf sonrası)")
        if r["rr_ort"] is not None:
            st.caption(f"Yarısı TP1'de, yarısı TP2'de satılırsa ortalama R/Ö {_tara.rr_yaz(r['rr_ort'])}.")
        gec = None                          # Teknik'in uygun bulduğu plan: yalnız en geç girişte oran düşüyorsa plan "pas" değildir, fiyat geçtir
        if r["kalite"] == "dusuk" and plan_giris and (g, s_, h, h2) == tuple(float(v) for v in (g0, s0, h0, h20)):
            gec = hesapla(plan_giris)
            gec = gec if gec["kalite"] == "yeterli" else None
        if gec:
            st.markdown(f":orange[**En yüksek fiyattan girilirse oran düşer:** planın kendi girişi {_tara.fiyat_yaz(gec['giris'])} için ortalama R/Ö {_tara.rr_yaz(gec['rr_ort'])}.]")
            r["uyarilar"] = [u for u in r["uyarilar"] if not u.startswith("Hedef riske göre küçük")]
        elif r.get("kalite") == "dusuk":
            st.markdown(":orange[**Pas – düşük kalite:** masraf sonrası R/Ö 1,5'in altında. Bu işlem açılmaz sayılır.]")
        if r["taban_kayip"] is not None:
            st.caption(f"Kötü gün: fiyat bir günde %10 düşüp {'(BIST günlük alt sınırı) ' if bist else ''}zarar kesin altında açılırsa kayıp "
                       f"≈ {T(r['taban_kayip'], '−')}. Zarar kes her zaman o fiyattan çalışmaz.")
    if r["uyarilar"]:
        st.warning("\n".join(f"- {u}" for u in r["uyarilar"]))
    if r["notlar"]:
        st.caption(" · ".join(r["notlar"]) + ".")
    st.caption(("Masraf dahil: her yönde %0,15 komisyon ve 1 fiyat adımı kayma. " if bist else
                "Masraf dahil: her yönde %0,15 komisyon. ")
               + "Kurallar: bir işlemde en çok %1, açık işlemlerin toplamı en çok %4, aynı sektörde en çok 2 işlem, tek varlığa paranın en çok %20'si. "
               "Bu bir hesap, tahmin değil; al/sat önerisi değildir.")


@st.dialog("Risk hesabı", width="medium")
def risk_penceresi(kod=None, giris=None, stop=None, hedef=None):
    if kod:
        st.markdown(f"**{_e(kod)}** · fiyatlar tarayıcı kartından geldi, değiştirebilirsin.")
    risk_formu(f"rhd_{kod or 'bos'}", giris, stop, hedef, bist=True, sembol=f"{kod}.IS" if kod else None)
    st.caption(f"**{_tara.TAVSIYE_NOTU}**")


def risk_goster(dtum, sembol, bist, kesirli):
    """Araçlar → Risk: o anki hisse için. 'Planı doldur' Teknik'in planındaki giriş / stop / satış yerlerini getirir; UZAK DUR'da plan yoktur."""
    st.markdown("#### Risk hesabı: kaç lot almalıyım?")
    st.caption("Girdiğin fiyatlara göre kaç lot alacağını ve en çok ne kaybedeceğini gösterir. Tahmin yapmaz.")
    dolu = st.session_state.get("rha_dolu") or {}
    if dolu.get("sembol") != sembol:
        dolu = {"sembol": sembol, "n": dolu.get("n", 0) + 1}
    if bist:
        with st.container(border=True):
            pl = _teknik_karari(ha.guvenli(lambda: kurum_nesne(sembol, "hisse")))
            if pl:
                p_ = _plan_sec(pl, "risk_plan")
                if st.button(f"{sembol.replace('.IS', '')} planını doldur: {p_['ad'].lower()}", icon=":material/input:", key="risk_doldur"):
                    dolu = {"sembol": sembol, "n": dolu["n"] + 1, "g": p_["giris_ust"], "s": p_["stop"], "h": p_["h1"], "h2": p_["h2"], "pg": p_["giris"]}
                st.caption("Giriş kutusuna planın izin verdiği **en yüksek** alış fiyatı yazılır; Teknik'teki adet de ona göre hesaplanır.")
                st.caption(TEKNIK_GOZLEM)
    st.session_state["rha_dolu"] = dolu
    risk_formu(f"rha_{dolu['n']}", dolu.get("g"), dolu.get("s"), dolu.get("h"), bist=bist, kesirli=kesirli,
               sembol=sembol, h20=dolu.get("h2"), plan_giris=dolu.get("pg"))
    st.caption(f"**{_tara.TAVSIYE_NOTU}**")


def _json_oku(yol):
    try:
        return _json.loads(Path(yol).read_text(encoding="utf-8"))
    except Exception:
        return None


def siralama_goster():
    """'Sıralama' aracı: testlerde geçen tek kural (aylık, en güçlü 5 hisse) ve geniş evren kontrolü."""
    k = _siralama.son_siralama_oku()
    if not k or not k.get("son"):
        st.info("Sıralama henüz hesaplanmadı. Akşam defteri (python -m olcum.gunluk_defter) her iş günü günceller.")
        return
    son, ilk = k["son"], k.get("ilk_n", _siralama.ILK_N)
    liste = son.get("liste") or []
    tarih = pd.Timestamp(son["tarih"])
    degisim = (tarih + pd.offsets.BMonthEnd(0)).normalize()
    st.markdown(f"**Hisseler arası sıralama** · {tarih:%d.%m.%Y} kapanışı · {len(liste)} BIST hissesi")
    st.markdown("Kural: her ayın son işlem günü kapanışında beş işarete göre (12 aylık momentum, 6 aylık endekse göre güç, "
                "200 gün ortalama eğimi, trend gücü, düşük oynaklık) hisseler sıralanır; en güçlü "
                f"{ilk} hisse ertesi gün açılışta eşit ağırlıkla alınır ve bir ay tutulur. Ay içinde liste değişse de "
                f"portföy ay sonuna kadar değişmez. Sonraki değişim: **{degisim:%d.%m.%Y}** kapanışından sonra.")
    dg = k.get("dogrulama") or {}
    yz = lambda x: f"%{(x or 0) * 100:+.2f}".replace(".", ",")
    if k.get("gecti"):
        st.success(f"Bu kural testi geçti (olcum/RAPOR_5_SIRALAMA.md): test görmemiş dönemde (2024 – 10.12.2025) aylık ortalama, "
                   f"maliyet sonrası XU100'ün {yz(dg.get('fazla_xu'))} üstünde. Uygulamadaki testlerden geçen tek kural budur.")
    else:
        st.warning("Bu kural son testte güvenilirlik şartlarını sağlamadı; liste yalnızca bilgi amaçlıdır.")
    df = pd.DataFrame([{"Sıra": i + 1, "Hisse": x["sembol"].replace(".IS", ""), "Puan": x["puan"],
                        "Durum": f"ilk {ilk}" if i < ilk else ""} for i, x in enumerate(liste)])
    st.dataframe(df.style.format({"Puan": "{:.0f}"}).apply(
        lambda r: ["background-color: rgba(34,197,94,.12)" if r["Durum"] else ""] * len(r), axis=1),
        hide_index=True, width="stretch", height=min(38 * (len(df) + 1), 520))
    ay_satir, ay_ozet = _kanit.aylar_satirlari(k)
    if ay_satir:
        st.markdown("**Son aylarda ne seçti, ne yaptı?**")
        if ay_ozet:
            st.markdown(ay_ozet)
        st.dataframe(pd.DataFrame(ay_satir), hide_index=True, width="stretch",
                     column_config={c: st.column_config.NumberColumn(c, format="percent") for c in ("Portföy", "XU100", "Fark")})
        st.caption("Her ayın son iş günü seçilen 5 hisse, ertesi açılıştan sonraki ay sonunun ertesi açılışına kadar (maliyetsiz). "
                   "Bu aylar geçmiş testin son 12 ayıdır, canlı kayıt değildir; canlı kayıt 31.12.2026'dan itibaren akşam "
                   "defterine yazılır. Yatırım tavsiyesi değildir.")
    g = _json_oku(Path(__file__).with_name("olcum") / "sonuclar" / "genis_evren.json")
    with st.expander("Geniş evren kontrolü (en likit 100 BIST hissesi) ve riskler"):
        if not g:
            st.caption("Henüz çalıştırılmadı: python -m olcum.genis_evren")
        else:
            o = g["ozet"]["likit100_ilk5"]
            st.markdown(
                f"Bu liste bugünün büyük hisselerinden seçildiği için iyimser olabilir (hayatta kalma yanlılığı). Aynı kural her ay "
                f"o günkü en likit 100 hisseye ({g['hisse_sayisi']} hisselik veriden, bugün endekste olmayanlar dahil) uygulandığında da "
                f"{'geçti' if g['gecti'] else 'geçmedi'}: doğrulamada aylık fazla getiri XU100'e göre {yz(o['dogrulama']['fazla_xu'])}. "
                "**Ama** geniş evrende kural küçük ve spekülatif hisseleri seçti; bazı aylarda seçilen hisseler %60–80 düştü ve en büyük "
                "düşüş %50'yi aştı. Bu yüzden panel listeyi büyük hisselerle sınırlı tutar. Ayrıntı: olcum/RAPOR_7_GENIS_EVREN.md.")
            gl = (g.get("son") or {}).get("liste") or []
            if gl:
                st.caption(f"Geniş evrende bugünkü ilk 10 ({pd.Timestamp(g['son']['tarih']):%d.%m.%Y}): " + ", ".join(x["sembol"].replace(".IS", "") for x in gl[:10]))
    erken_satis_goster(_json_oku(Path(__file__).with_name("olcum") / "sonuclar" / "erken_satis.json"))
    import trader as _tr
    _ro = _tr.rejim_ozeti().get("siralama")
    if _ro:
        st.caption(_ro)
    _sg = ha.guvenli(lambda: _kanit.saglamlik_cumlesi())
    if _sg:
        st.caption(_sg)
    _dn = ha.guvenli(lambda: _kanit.siralama_denemeleri_notu())
    if _dn:
        st.caption(_dn)
    st.caption("Sıralama tek başına al/sat kararı değildir; Bugün sayfası bu listenin ilk 5'ini gösterir, istatistik motorunu değiştirmez. Aylık değişimde maliyet (komisyon + kayma) "
               "ödenir; seçilen hisseler aynı ayda birlikte düşebilir. Pozisyon büyüklüğünü toplam sermayene göre sınırla. "
               "Yatırım tavsiyesi değildir.")


import degisim as _dg  # noqa: E402
from olcum import aksam_gorevi as _aksam  # noqa: E402


def _tl(x, nd=0):
    return "—" if x is None else f"{x:,.{nd}f} TL".replace(",", "X").replace(".", ",").replace("X", ".")


def _kisa(s):
    return s.replace(".IS", "")


def _siralama_defteri():
    try:
        return pd.read_csv(Path(__file__).with_name("siralama_defteri.csv"), dtype={"veri_gunu": str, "sembol": str},
                           encoding="utf-8-sig")
    except Exception:
        return None


def _bugun():
    """İstanbul saatiyle şimdi (site sunucusu UTC'de çalışır; ay sonu listesi İstanbul gününe göre seçilir)."""
    return pd.Timestamp(_aksam.istanbul_simdi())


# ======================= KİŞİSEL KAYITLAR: giriş, kapı, Verilerim (kayitlar.py) =======================
def _telegramdan():
    """Site botun menü düğmesinden (?kaynak=telegram) açıldı mı. Sayfa değişip parametre kaybolsa da oturum boyunca
    hatırlanır."""
    if _kayit.telegramdan_mi(st.query_params):
        st.session_state["_telegram"] = True
    return bool(st.session_state.get("_telegram"))


def _tarayicida_ac(anahtar):
    """Telegram içinde giriş düğmesinin yerine: siteyi normal tarayıcıda açma bağlantısı ve kopyalanacak adres."""
    try:
        url = st.context.url
    except Exception:
        url = None
    adres = _kayit.site_adresi(url=url)
    if adres:
        st.link_button(_kayit.TELEGRAM_NOTU, adres, icon=":material/open_in_new:", key=f"tg_ac_{anahtar}")
        st.caption("Bağlantı açılmazsa bu adresi kopyalayıp tarayıcına yapıştır:")
        st.code(adres, language=None)


def oturum_cubugu():
    """Sitede (Streamlit Secrets'ta [auth] varsa) sağ üstte Google girişi / çıkışı. Bilgisayarda hiçbir şey göstermez."""
    if _kayit.mod() == "csv":
        return
    c1, c2 = st.columns([6, 1], vertical_alignment="center")
    if _kayit.giris_var_mi():
        ad = st.user.get("name") or st.user.get("email") or "hesabın"
        c1.caption(f":material/person: {ad} · kayıtların yalnızca sana görünür")
        if c2.button("Çıkış", key="oturum_cikis", width="stretch"):
            st.logout()
    elif _telegramdan():
        c1.caption(f"Analizler herkese açık. {_kayit.TELEGRAM_NOTU}: {_kayit.TELEGRAM_NEDEN}")
    else:
        c1.caption("Analizler herkese açık. Portföy, takip ve işlem kayıtların için giriş yap.")
        if c2.button("Giriş yap", key="oturum_giris", icon=":material/login:", width="stretch"):
            st.login()


def kisisel_kapi(ad):
    """Kişisel bölüm açılabilir mi. Sitede girişsiz ziyaretçi kayıt göremez/ekleyemez: yalnızca giriş daveti görür."""
    m = _kayit.mod()
    if m == "csv":
        return True
    if m == "kapali":
        st.info(f"{ad}: sitede kişisel kayıt şu an kapalı (veritabanı ayarlanmamış). Analizler açık.")
        return False
    if not _kayit.yetkili() and _telegramdan():
        st.info(f"{ad} kişiye özeldir. {_kayit.TELEGRAM_NOTU}: {_kayit.TELEGRAM_NEDEN} Analizler burada da açık.")
        _tarayicida_ac(ad)
        return False
    if not _kayit.yetkili():
        st.info(f"{ad} kişiye özeldir: görmek ve kaydetmek için Google ile giriş yap. Analizler girişsiz de açık.")
        if st.button("Google ile giriş yap", key=f"kapi_giris_{ad}", icon=":material/login:"):
            st.login()
        return False
    return True


def kayit_yeri(tur):
    if _kayit.mod() == "csv":
        return f"**`{_kayit.TURLER[tur]['dosya']}`** dosyasına kaydedilir (önceki sürüm `_yedek` adıyla saklanır)"
    return "**hesabına** kaydedilir; yalnızca sen görürsün"


def _kisisel_onbellek_temizle():
    for k in ("a3_pf_taban", "a3_pf_sonuc", "_kisisel_hesap", "_kayip_freni"):
        st.session_state.pop(k, None)


def verilerim_goster():
    """Verilerimi indir (bütün kişisel kayıtlar, tek ZIP), CSV'lerimi aktar (aynı kayıt iki kez eklenmez), Verilerimi sil."""
    st.markdown("**Verilerim** · portföy, takip, işlem günlüğü, sanal/gerçek işlemler, analist çağrıları, trader ayarı")
    if not kisisel_kapi("Verilerim"):
        return
    yerel = _kayit.mod() == "csv"
    st.caption("Bilgisayarındaki panel: kayıtlar proje klasöründeki CSV dosyalarında." if yerel else
               "Kayıtların veritabanında, yalnızca senin hesabına bağlı. Ücretsiz veritabanında otomatik yedek yok: "
               "ara ara buradan indir.")
    try:
        zip_ = _kayit.disa_aktar()
        st.download_button("Verilerimi indir (ZIP)", data=zip_, file_name=f"verilerim_{_bugun():%Y%m%d}.zip",
                           mime="application/zip", icon=":material/download:", key="verilerim_indir")
    except _kayit.KayitHatasi as ex:
        st.error(f"Veriler okunamadı: {ex} İndirme şu an kapalı.")

    st.markdown("**CSV'lerimi aktar**")
    st.caption("Dosya adları: " + ", ".join(z["dosya"] for z in _kayit.TURLER.values()) + " (ya da buradan indirdiğin ZIP). "
               "Zaten kayıtlı satırlar ikinci kez eklenmez.")
    yuk = st.file_uploader("Dosya seç", type=["csv", "json", "zip"], accept_multiple_files=True, key="verilerim_yukle",
                           label_visibility="collapsed")
    if yuk and st.button("Seçilenleri aktar", key="verilerim_aktar"):
        parca = []
        for f in yuk:
            if f.name.lower().endswith(".zip"):
                import zipfile as _zf
                try:
                    with _zf.ZipFile(io.BytesIO(f.getvalue())) as z:
                        parca += [(ad, z.read(ad)) for ad in z.namelist() if _kayit.tur_bul(ad)]
                except _zf.BadZipFile:
                    st.error(f"{f.name}: ZIP açılamadı.")
            else:
                parca.append((f.name, f.getvalue()))
        for ad, veri in parca:
            try:
                tur, icerik = _kayit.dosya_oku(ad, veri)
                n = _kayit.ice_aktar(tur, icerik)
                toplam = 1 if _kayit.TURLER[tur].get("json") else len(_kayit.satirlar_df(icerik, tur))
                st.success(f"{ad}: {n} yeni kayıt eklendi" + (f", {toplam - n} zaten vardı." if toplam - n else "."))
            except ValueError as ex:
                st.error(str(ex))
            except (_kayit.KayitHatasi, _kayit.GirisGerekli) as ex:
                st.error(f"{ad}: kaydedilemedi ({ex or 'giriş yap'}). Hiçbir satırı eklenmedi.")
            except Exception:
                st.error(f"{ad}: okunamadı (CSV / JSON biçimi bozuk).")
        _kisisel_onbellek_temizle()

    st.markdown("**Verilerimi sil**")
    st.caption("Bütün kişisel kayıtların silinir; geri alınamaz. Önce yukarıdan indir." if not yerel else
               "Bilgisayarda dosyalar silinmez, proje klasöründe yedek/ altına taşınır.")
    c1, c2, c3 = st.columns([1.2, 1, 1], vertical_alignment="bottom")
    onay = c1.checkbox("Bütün kayıtlarımın silineceğini anladım", key="verilerim_sil_onay")
    yazi = c2.text_input("Onay için SİL yaz", key="verilerim_sil_yazi")
    if c3.button("Verilerimi sil", key="verilerim_sil", type="primary",
                 disabled=not (onay and yazi.strip().upper() in ("SİL", "SIL"))):
        try:
            n = _kayit.hepsini_sil()
            _kisisel_onbellek_temizle()
            st.success(f"Silindi ({n} kayıt)." if not yerel else f"{n} dosya yedek/ klasörüne taşındı.")
        except (_kayit.KayitHatasi, _kayit.GirisGerekli) as ex:
            st.error(f"Silinemedi: {ex or 'giriş yap.'} Kayıtların duruyor.")


def aksam_uyarisi_goster():
    """Akşam defteri geride kaldıysa (çalışmadı / hata) en üstte tek satır 'son kayıt: tarih' uyarısı; BIST 50 listesinin
    süresi dolduysa (Ocak başı) yenileme hatırlatması. Durum olcum/sonuclar/aksam_durum.json'dan (olcum/aksam_gorevi.py)."""
    try:
        u = _aksam.aksam_uyarisi()
        if u:
            st.warning(u)   # simge yok: tema yazı tipi uyarı simgesini metin gibi gösteriyordu
        h = _aksam.bist50_hatirlatma()
        if h:
            st.caption(":material/event: " + h)
    except Exception:
        pass


# ======================= BUGÜN: açılış sayfası (bugun.py) =======================
# Telefondan, borsa bilmeyen kullanıcı için: kaydırmadan piyasa ışığı, BIST 50 taraması ve aylık ilk-5. Ağdan veri
# indirmez; akşam görevinin yazdığı olcum/sonuclar/tarama_ozeti.json, siralama.json ve siralama_defteri.csv okunur.
import arayuz as _arayuz  # noqa: E402
import bugun as _bg  # noqa: E402
import al_sinyali as _als  # noqa: E402

GUN_ADI = ("Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar")


def analiz_sayfasi():
    return st.Page(main, title="Analiz", icon=":material/search:", default=True)


def bugun_sayfa_nesnesi():
    return st.Page(bugun_sayfasi, title="Bugün", icon=":material/today:", url_path="bugun")


def sirketler_sayfasi():
    from sayfalar import sirketler
    sirketler.sayfa(_temel_ac)


def ustalar_sayfasi():
    from sayfalar import ustalar
    ustalar.sayfa(_temel_ac)


def enflasyon_sayfasi():
    from sayfalar import enflasyon
    enflasyon.sayfa(_ara.coz, _ara.adi)


def sektor_sayfasi():
    from sayfalar import ana, sektor
    sektor.sayfa(_bugun_ac, ana._kotasyon)


def karsilastir_sayfasi():
    from sayfalar import karsilastir
    karsilastir.sayfa(_temel_ac)


def viop_analiz(sembol):
    """VİOP ekranlarının okuduğu Teknik analizi: varlığın kendi sayfasındakiyle aynı nesne; okunamazsa None."""
    return ha.guvenli(lambda: kurum_nesne(sembol, varlik_turu(sembol), yukle_varlik(sembol)[0] if sembol in SENTETIK else None))


def viop_hazirla(semboller):
    """VİOP listesinin ek hisse ve emtia verilerini aynı anda ister; sonra viop_analiz hepsini önbellekten okur."""
    from kurum.ekran import _saatlik
    ag = [s for s in semboller if s not in SENTETIK] + ["USDTRY=X", "XU100.IS"]
    _on_yukle_bekle(_on_yukle([(yukle_varlik, s) for s in semboller if s in SENTETIK] + [(fn, s) for s in dict.fromkeys(ag) for fn in (ham_fiyat, canli_gun, _saatlik)] + [(_analiz_evren,)]), 20)


def viop_listesi():
    """Araçlarım > VİOP: "şu an VİOP'ta fırsat var mı?"; hisseye basınca o hissenin VİOP ekranı açılır."""
    from kurum import ekran as _ke
    from sayfalar import viop
    hs = ha.guvenli(kisisel_hesap) or {}
    para = lambda: _ke.sermaye("TL", hs)

    def kapanis(sembol, gun):
        k = ha.guvenli(lambda: ham_fiyat(sembol)["Close"].dropna().iloc[-15:])
        return next((float(v) for t, v in k.items() if pd.Timestamp(t).date() == gun), None) if k is not None else None

    def sinir(sembol):
        sn = _viop_sinir(sembol, para(), hs)
        return {k: sn[k] for k in ("carpan", "kalan", "engel")}

    def ac(kod):
        st.session_state.update(acilacak_gorunum="Araçlar", arac_sec="VİOP")
        _bugun_ac(kod)
    viop.liste(lambda: b50_liste()[0], ac, para, lambda: b50_tara_dugmesi("viop_tara"), kapanis, sinir, viop_analiz, viop_hazirla)


def araclar_sayfasi():
    """Hisse seçmeden açılan araçlar; aynı işlevler hisse sayfasındaki Araçlar sekmesinde de durur."""
    from sayfalar import araclar
    import trader_ekran as _tre
    oturum_cubugu()
    araclar.sayfa({"Portföy": a3_portfoy_goster, "Takip": takip_goster, "Sıralama": siralama_goster, "Ay sonu": ay_sonu_goster, "Tarayıcı": tarayici_goster, "İşlem günlüğü": gunluk_goster,
                   "VİOP": viop_listesi, "Analist karnesi": _tre.kayit_ekrani, "Canlı karne": canli_karne_goster, "Verilerim": verilerim_goster}, _guvenli)


def sayfa_nesneleri():
    """Menüdeki bütün sayfalar: {anahtar: st.Page}. Adları ve simgeleri arayuz.SAYFALAR'dadır."""
    islev = dict(sirketler=sirketler_sayfasi, sektorler=sektor_sayfasi, karsilastir=karsilastir_sayfasi, ustalar=ustalar_sayfasi, enflasyon=enflasyon_sayfasi, araclar=araclar_sayfasi)
    return {"ana": analiz_sayfasi(), "bugun": bugun_sayfa_nesnesi(), **{k: st.Page(islev[k], title=ad, icon=simge, url_path=yol) for k, ad, _, simge, yol, _, _ in _arayuz.SAYFALAR if k in islev}}


def _temel_ac(kod):
    """Başka bir sayfadan bir şirketin Temel bölümüne geç."""
    st.session_state["acilacak_gorunum"] = "Temel"
    _bugun_ac(kod)


def _bugun_ac(kod):
    """Bugün sayfasından bir hissenin analizine geç; sembol kutusu main() başında doldurulur."""
    st.session_state["acilacak_sembol"] = kod
    st.switch_page(analiz_sayfasi())


def al_listesi_kutusu(simdi, durum=None):
    """Bugün sayfasının en üstü: AL listesi. Hesap yapmaz; akşam görevinin yazdığı dosyayı gösterir (al_sinyali.py)."""
    d = _als.oku()
    bek = _bg.beklenen_veri_gunu(simdi, durum, date.fromisoformat(d["veri_gunu"])) if d else None
    g = _als.gorunum(d, _als.olcum_oku(), bek)
    with st.container(border=True, key="bg_al"):
        st.markdown("**Bugünün AL sinyalleri**" + (f" · {g['tarih']} kapanışı" if g["tarih"] else ""))
        if g["uyari"]:
            st.warning(g["uyari"])
        for i, z in enumerate(g["al"]):
            with st.container(border=True, key=f"bg_al_{i}"):
                st.markdown(f"### {z['kod']} · :{z['renk']}[{z['etiket']}]")
                st.markdown(z["durum"])
                st.markdown(z["plan"])
                st.caption(z["gecmis"])
                if z["motor"]:
                    st.caption(z["motor"])
                if st.button("Analizi aç", key=f"bg_al_ac_{i}", icon=":material/chevron_right:"):
                    _bugun_ac(z["kod"])
        if g["yok"]:
            st.markdown(f"**:blue[{g['yok']}]**")
            st.caption(g["neden"])
        if g["yakin"]:
            with st.expander("AL'a en yakın 5 hisse ve eksikleri", expanded=False):
                for m in g["yakin"]:
                    st.markdown("- " + m)
        if g["diger"]:
            with st.expander(f"Şartı oluşan ama AL verilmeyen {len(g['diger'])} durum", expanded=False):
                for m in g["diger"]:
                    st.markdown("- " + m)
        st.caption(_als.TAVSIYE)


import motor_liste as _ml  # noqa: E402
import arama as _ara  # noqa: E402


def yakin_tablosu(d):
    """Şarta en yakın hisseler (25.12.2026, kullanıcı isteği). Akşam Telegram mesajı da aynı satırları yazar (kurum/yakin.py)."""
    from kurum import yakin as _yk
    from kurum.bicim import f as _f, s as _s, y as _y
    if not any("planlar" in z for z in d["kararlar"]):     # eski kayıt: plan alanı yok
        return
    l = _yk.satirlar(d)
    if l and _yk.yeni_gun_var(d, _aksam.istanbul_simdi()):       # seansta: plan dünkü, fiyat bugünkü
        _on_yukle_bekle(_on_yukle([(canli_gun, q["kod"] + ".IS") for q in l]), 8)
        l = _yk.bugunku(l, d["tarih"], canli_gun)
    st.markdown("**Şarta en yakın hisseler**")
    if not l:
        st.caption("Yakınında alım şartı olan hisse yok.")
        return
    st.dataframe(pd.DataFrame([{"Hisse": q["kod"], "Fiyat": _f(q["fiyat"]), "Uzaklık": "geldi" if q["geldi"] else _y(q["uzak"], 1, True), **({"Bugün": _yk.HAL.get(q.get("hal"), "daha gelmedi" if q.get("hal") else "")} if any(z.get("saat") for z in l) else {}), "En çok alış": _f(q["ust"]),
                                "Stop": _f(q["stop"]), "Satış": f"{_f(q['h1'])} / {_f(q['h2'])}", "1 TL riske": _s(q["oran"]) if q.get("oran") else "", "Durum": _yk.HAL[q["hal"]] if q.get("hal") in _yk.BITTI else "şart geldi" if q["geldi"] else "alış bölgesinde" if q["bolgede"] else "bekliyor", "Beklenen şart": q["sart"], "Başka eksiği": q["eksik"] or "yok"} for q in l]), hide_index=True, width="stretch")
    st.caption(" ".join(m for m in (_yk.saat_notu(l, d["tarih"]), "Satış: yarısı ilk, kalanı ikinci fiyatta.", _yk.NOT) if m))


def destek_tablosu(d):
    """Güçlü desteğine inen ya da oradan dönen, şişmemiş hisseler; stop ve satış yerleriyle (29.12.2026, kullanıcının tarifi; kurum/destek_donus.py)."""
    from kurum import destek_donus as _dd
    from kurum.bicim import f as _f, s as _s, y as _y
    if not _dd.var_mi(d):                                  # eski kayıt: alan yok
        return
    from kurum import yakin as _yk
    l, sis = _dd.satirlar(d), _dd.sismis(d)
    if l and _yk.yeni_gun_var(d, _aksam.istanbul_simdi()):       # seansta: stopa değen ya da destekten uzaklaşan satır düşer
        _on_yukle_bekle(_on_yukle([(canli_gun, q["kod"] + ".IS") for q in l]), 8)
        l = _dd.bugunku(l, d["tarih"], canli_gun)
    st.markdown("**Güçlü desteğindekiler**")
    if l:
        st.dataframe(pd.DataFrame([{"Hisse": q["kod"], "Fiyat": _f(q["fiyat"]), "Durum": "destekten döndü" if q["hal"] == "dondu" else "desteğe yakın", "Destek": _f(q["giris"]), "Uzaklık": _y(q["uzak"], 1, True), "En çok alış": _f(q["en_cok"]), "Stop": _f(q["stop"]),
                                    "Satış": f"{_f(q['h1'])} / {_f(q['h2'])}", "1 TL riske": _s(q["oran"]), "Teknik kararı": q["etiket"]} for q in l]), hide_index=True, width="stretch")
    else:
        st.caption("Güçlü desteğine inmiş, kazancı riskine değen hisse yok.")
    st.caption("Fiyat desteğe değip yükselişle kapanırsa ertesi açılışta alınır; stop fiyat değince çalışır, en çok 20 gün tutulur. " + (f"Fazla şiştiği için alınmayanlar: {', '.join(sis)}. " if sis else "") + _dd.gecmis() + " İzleme listesidir.")


def firsat_tablosu(d):
    """Trende bakmadan en az dört alım sebebi bir arada olan hisseler (29.12.2026, kullanıcı isteği). Hisse kartındaki "Alım sebepleri" sayısının listesidir (kurum/sebep.py)."""
    from kurum import sebep as _sb
    from kurum.bicim import f as _f
    if not _sb.var_mi(d):                                  # eski kayıt: alan yok
        return
    l = _sb.satirlar(d)
    st.markdown("**Fırsat gözlemi olanlar**")
    if not l:
        st.caption(f"Hiçbir hissede {_sb.FIRSAT} alım sebebi bir araya gelmedi.")
        return
    st.dataframe(pd.DataFrame([{"Hisse": q["kod"], "Fiyat": _f(q["fiyat"]), "Sebep": f"{q['n']}/{len(_sb.KOD)}", "Neler var": ", ".join(q["var"]), "Teknik kararı": q["etiket"]} for q in l]), hide_index=True, width="stretch")
    st.caption("Sekiz sebebin hiçbiri fiyatın 200 günlük ortalamanın üstünde olmasını şart koşmaz; bu yüzden UZAK DUR denen hisse de listeye girebilir. Geçmişte böyle günlerde alım endeksi geçmedi (RAPOR_55): izleme listesidir, alım listesi değildir.")


def kurum_listesi_kutusu(d, yer, ac):
    """BIST 50'nin Teknik kararları (yeni motor): hisse sayfasının üstündeki kararla aynıdır."""
    from kurum import liste as _kl
    if not d:
        return False
    k = d["kararlar"]
    g = {e: [z for z in k if z["etiket"] == e] for e in _kl.SIRA}
    st.markdown(f"**BIST 50 Teknik kararları** · " + _kl.zaman(d))
    if d.get("canli"):
        st.caption("Gün bitmedi: bu liste gün içi fiyatla okundu, kapanışa kadar değişebilir. Kesin karar kapanışta oluşur.")
    st.markdown(f"{len(k)} hisse: " + ", ".join(f"{len(v)} {e}" for e, v in g.items() if v) + ".")
    destek_tablosu(d)
    firsat_tablosu(d)
    yakin_tablosu(d)
    from kurum import denetim as _dn
    dm = _dn.metin(d.get("denetim"))
    if dm and dm[0]:
        st.caption(f":material/fact_check: {dm[1]}")
    elif dm:
        st.warning(dm[1], icon=":material/report:")
    for e, ad in (("AL", "Şartları tamam"), ("GÖZLEM", "Alım yeri çalıştı, yalnız izlenir"), ("BEKLE", "Beklenenler"), ("UZAK DUR", "Uzak dur"), ("VERİ YETERSİZ", "Veri yetersiz")):
        if g[e]:
            with st.expander(f"{ad} ({len(g[e])})", expanded=e in ("AL", "GÖZLEM")):
                for z in g[e]:
                    st.markdown("- " + _kl.metin(z))
    c1, c2 = st.columns([2, 1], vertical_alignment="bottom")
    sec = c1.selectbox("Bir hissenin analizini aç", sorted(z["sembol"][:-3] for z in k), key=f"kl_sec_{yer}", index=None, placeholder="Hisse seç")
    if c2.button("Aç", key=f"kl_ac_{yer}", width="stretch", disabled=not sec):
        ac(sec)
    st.caption("Hisse sayfasındaki Teknik bölümüyle aynı karardır. Yatırım tavsiyesi değildir.")
    return True


def motor_listesi_kutusu(d, yer, ac):
    """BIST 50 kararları (analiz_motoru). Bugün sayfası ve BIST 50 tarayıcısı aynı kutuyu gösterir. ac(kod): hisseyi açar."""
    g = _ml.gorunum(d)
    if not g:
        st.markdown("**BIST 50 kararları:** kayıt yok. Akşam görevi her iş günü 19:00'dan sonra yazar.")
        st.caption(_als.TAVSIYE)
        return
    st.markdown("**BIST 50 kararları**" + (f" · {g['tarih']:%d.%m.%Y} kapanışı" if g["tarih"] else ""))
    st.markdown(g["sayim"])
    if not g["tamam"]:
        st.markdown("**:blue[Bugün şartları tamam hisse yok.]**" + (" Borsanın geneli zayıfken hiçbir hissede şartlar tamam sayılmaz."
                                                                  if g["isik"] == "kirmizi" else ""))
    for z in g["tamam"]:
        st.markdown("- " + _ml.satir_metni(z) + f" **Kanıt: {z['kanit']}.**")
    for ad, liste in (("Alım yeri izlenenler", g["yerli"]), ("Bekle, uygun alım yeri yok", g["yersiz"]), ("Uzak dur", g["uzak"]),
                      ("Veri yetersiz", g["veri"])):
        if liste:
            with st.expander(f"{ad} ({len(liste)})", expanded=False):
                for z in liste:
                    st.markdown("- " + _ml.satir_metni(z))
    c1, c2 = st.columns([2, 1], vertical_alignment="bottom")
    sec = c1.selectbox("Bir hissenin analizini aç", [z["sembol"][:-3] for z in d["kararlar"]], key=f"ml_sec_{yer}", index=None,
                       placeholder="Hisse seç")
    if c2.button("Aç", key=f"ml_ac_{yer}", width="stretch", disabled=not sec):
        ac(sec)
    st.caption("Kanıt: bu kararların şartları geçmiş veride henüz ölçülmedi; gözlemdir. " + _als.TAVSIYE)


def bugun_sayfasi():
    simdi = _aksam.istanbul_simdi()
    try:
        durum = _aksam.durum_oku()
    except Exception:
        durum = None
    g = _bg.gorunum(_bg.ozet_oku(), simdi, durum)
    g = ha.guvenli(lambda: _bg.canli_gorunum(g, canli_gun("XU100.IS"), simdi)) or g      # önce günün hareketi, sonra uzun vadeli yön
    try:
        i5 = _bg.ilk5(_bugun(), _siralama.son_siralama_oku(), _siralama_defteri(), simdi, durum)
    except Exception:
        i5 = None
    st.markdown(f"**Bugün** · {GUN_ADI[simdi.weekday()]} {simdi:%d.%m.%Y}")
    try:
        au = _aksam.aksam_uyarisi(simdi, durum)
    except Exception:
        au = None
    uy = _bg.eski_uyarisi(g, au)
    if uy:
        st.warning(uy)
    elif au:
        st.warning(au)

    # 1) tek cümlelik durum
    with st.container(border=True, key="bg_durum"):
        isik = {"red": "🔴", "orange": "🟡", "green": "🟢"}.get(g["renk"], "⚪")
        st.markdown(f"{isik} **:{g['renk']}[{g['cumle']}]**")
        st.caption(g["anlam"])

    # 2) BIST 50 kararları: hisse sayfasındaki motorun aynısı (akşam görevi yazar). 23.12.2026, kullanıcı isteği: önceki motorun AL listesi, kararları ve taraması ekrandan kaldırıldı; dosyaları akşam görevi yazmayı sürdürür
    with st.container(border=True, key="bg_motor"):
        if simdi.weekday() < 5 and (10, 0) <= (simdi.hour, simdi.minute) < (18, 30):       # seans saatleri: akşam kaydı dünkü kapanıştır, istenirse şimdiki fiyatla okunur
            st.caption("Seans saatlerindeyiz. Kayıtlı liste son kapanışa göredir; şimdiki fiyatla (Yahoo, yaklaşık 15 dk gecikmeli) okumak için düğmeye bas.")
            b50_tara_dugmesi("bg_tara")
        if not kurum_listesi_kutusu(b50_liste()[0], "bg", _bugun_ac):
            st.markdown("**BIST 50 Teknik kararları:** kayıt yok. Akşam görevi her iş günü 19:00'dan sonra yazar.")
    # 3) aylık ilk-5
    with st.container(border=True, key="bg_ilk5"):
        if not i5:
            st.markdown("**Aylık ilk 5**")
            st.info("Sıralama henüz hesaplanmadı. Akşam görevi her iş günü günceller.")
        else:
            with st.container(horizontal=True, vertical_alignment="center", gap="small"):
                st.markdown("**Aylık ilk 5**")
                if i5["kesin"]:
                    st.badge("Kesin", icon=":material/verified:", color="green")
                else:
                    st.badge("Önizleme", icon=":material/visibility:", color="orange")
            sec = st.pills("Aylık ilk 5 hisse", i5["kodlar"], key="bg_ilk5_sec", label_visibility="collapsed",
                           format_func=lambda k: f"{i5['kodlar'].index(k) + 1}. {k}")
            if sec:
                _bugun_ac(sec)
            st.markdown(f"Sonraki değişim: **{_bg.tarih_yaz(i5['degisim'])}** kapanışı · "
                        + ("o güne kadar değişmez." if i5["kesin"] else "değişebilir, şimdi işlem yapma."))
            if i5["eski"]:
                st.caption(f":orange[Liste {_bg.tarih_yaz(i5['tarih'])} kapanışına göre, güncel değil.]")
            _in = ha.guvenli(lambda: __import__("kurum.liste", fromlist=["x"]).ilk5_notu(i5["kodlar"], __import__("kurum.liste", fromlist=["x"]).oku()))
            if _in:
                st.caption(f":material/info: {_in}")
            st.caption(f":orange[{_bg.ILK5_NOTU}] Ayrıntı: Araçlar → Sıralama.")

    # altında: arama ve verinin tarihi
    with st.form("bg_ara", border=False, enter_to_submit=True):
        with st.container(horizontal=True, vertical_alignment="bottom", gap="small"):
            metin = st.text_input("Hisse ara", placeholder="THYAO, ASELS ya da AAPL", key="bg_ara_metin")
            ara = st.form_submit_button("Aç", icon=":material/search:")
    if ara:
        k = _bg.ara_kodu(metin)
        if k:
            _bugun_ac(k)
        st.warning("Bir hisse kodu yaz (ör. THYAO).")
    tarihler = []
    if g["var"]:
        tarihler.append(f"piyasa durumu {_bg.tarih_yaz(g['veri_gunu'])} kapanışı"
                        + (f" (kayıt {g['yazildi']:%d.%m.%Y %H:%M})" if g.get("yazildi") else ""))
    else:
        tarihler.append("piyasa durumu kaydı yok")
    if i5:
        tarihler.append(f"aylık liste {_bg.tarih_yaz(i5['tarih'])} kapanışı")
    st.caption((":orange[:material/history:] " if g["eski"] else ":material/event: ") + "Verinin tarihi: "
               + " · ".join(tarihler) + ". Kaynak Yahoo Finance (gecikmeli); yalnız kapanmış günler kullanılır.")
    if g.get("liste_eski"):
        st.caption(":orange[BIST 50 listesi eski olabilir; taramanın hisseleri yenilenmeli.]")
    try:
        h = _aksam.bist50_hatirlatma(simdi.date())
        if h:
            st.caption(":material/event: " + h)
    except Exception:
        pass
    oturum_cubugu()
    st.caption(f"**{_tara.TAVSIYE_NOTU}**")


def uygulama():
    """Giriş noktası: site arama çubuğuyla (Analiz) açılır. Menü masaüstünde üstte, telefonda ekranın altındadır (arayuz.py)."""
    st.set_page_config(page_title="Yatırım Paneli", page_icon="📊", layout="wide")
    tema_uygula()
    sayfalar = sayfa_nesneleri()
    secili = st.navigation(list(sayfalar.values()), position="top")
    _arayuz.alt_menu(sayfalar, next((k for k, p in sayfalar.items() if p == secili), "ana"))       # sayfadan önce çizilir: sayfa st.stop ile bitse de menü durur
    secili.run()


def ay_sonu_goster():
    """'Ay sonu' aracı: sermaye girilir, kuralın listesine göre hangi hisseden kaç adet satılıp alınacağı ve masraf."""
    g = _dg.gecerli_liste(_bugun(), _siralama.son_siralama_oku(), _siralama_defteri())
    if not g:
        st.info("Sıralama henüz hesaplanmadı. Akşam defteri (python -m olcum.gunluk_defter) her iş günü günceller.")
        return
    liste = g["liste"]
    st.markdown("**Ay sonu değişim** · sermayeni gir, kuralın listesine göre ne alıp satacağını gör")
    (st.success if g["kesin"] else st.info)(_bg.ilk5_cumlesi(g))      # Bugün sayfasıyla aynı cümle
    try:
        elde_takip = _dg.eldekiler(_dg.takip_temizle(_dg.takip_oku())) if _kayit.yetkili() else {}
    except _kayit.KayitHatasi as ex:
        elde_takip = {}
        st.caption(f"Takip kayıtların okunamadı ({ex}); elindeki hisseler hesaba katılmadı.")
    c1, c2 = st.columns(2, vertical_alignment="bottom")
    nakit = c1.number_input("Eklenecek nakit (TL)", 0.0, 1e10, 100_000.0, 1000.0, format="%.0f", key="as_nakit")
    tek_yon = c2.number_input("Masraf, tek yön (%)", 0.0, 2.0, _dg.TEK_YON * 100, 0.01, format="%.2f", key="as_masraf",
                              help="Komisyon + alış/satış farkı (kayma). Testlerde %0,10 + %0,05 = %0,15 kullanıldı. "
                                   "Kendi aracı kurumunun oranını yaz.") / 100
    hesaba = False
    if elde_takip:
        hesaba = st.toggle(f"Takip ekranındaki hisselerimi hesaba kat ({', '.join(f'{_kisa(s)} {a}' for s, a in elde_takip.items())})",
                           True, key="as_takip")
    esitle = st.toggle("Listede kalan hisseleri de eşit ağırlığa getir", False, key="as_esitle",
                       help="Kapalıyken testteki kural uygulanır: listede kalan hisseye dokunulmaz, yalnızca listeden çıkan satılır. "
                            "Açıkken hepsi eşit tutara getirilir; daha çok işlem ve masraf demektir.")
    mevcut = elde_takip if hesaba else {}
    semboller = tuple(sorted(set(liste) | set(mevcut)))
    kap = a3_fiyat_gecmisi(semboller, "1mo")
    fiyat = {s: float(kap[s].dropna().iloc[-1]) for s in semboller if s in kap and kap[s].notna().any()}
    if not kap.empty:
        st.caption(f"Fiyatlar: {kap.index[-1]:%d.%m.%Y} son kapanış (Yahoo Finance, gecikmeli). Gerçek işlem fiyatı açılışta farklı olur; "
                   "adetler bu yüzden yaklaşıktır.")
    try:
        p = _dg.degisim_plani(nakit, liste, fiyat, mevcut, tek_yon, esitle)
    except ValueError as e:
        st.error(f"Hesaplanamadı: {e}. Biraz sonra yeniden dene.")
        return
    if not p["satirlar"]:
        st.info("Nakit ya da elde hisse yok; yapılacak işlem yok.")
        return
    m1, m2, m3 = st.columns(3)
    m1.metric("Toplam masraf", _tl(p["masraf"], 2))
    m2.metric("Alış / satış", f"{_tl(p['alis'])} / {_tl(p['satis'])}")
    m3.metric("Artan nakit", _tl(p["kalan_nakit"], 2))
    ad = {"Sat": "Sat", "Al": "Al", "Tut": "Dokunma"}
    df = pd.DataFrame([{"İşlem": ad[r["islem"]], "Hisse": _kisa(r["sembol"]), "Adet": r["adet"] or None, "Fiyat": r["fiyat"],
                        "Tutar": r["tutar"] or None, "Masraf": r["masraf"] or None, "Sonra elde": r["sonra_adet"],
                        "Sonra değer": r["sonra_deger"]} for r in p["satirlar"]])
    st.dataframe(df, hide_index=True, width="stretch",
                 column_config={"Fiyat": st.column_config.NumberColumn(format="%.2f"),
                                "Tutar": st.column_config.NumberColumn(format="%.0f TL"),
                                "Masraf": st.column_config.NumberColumn(format="%.2f TL"),
                                "Sonra değer": st.column_config.NumberColumn(format="%.0f TL")})
    st.caption("Sıra: önce satışlar, sonra alışlar. Satıştan gelen para yeni girenlere eşit bölünür. Bu bir hesap aracıdır: "
               "kural geçmiş testte endeksi geçti ama her ay kazandırmaz; seçilen hisseler aynı ayda birlikte düşebilir. "
               "İşlemi yaptıktan sonra Takip ekranına yaz. Yatırım tavsiyesi değildir.")


def takip_goster():
    """'Takip' aracı: gerçekte yapılan işlemler, kuralın seçtikleri ve XU100 kıyası (takip.csv)."""
    st.markdown("**Takip** · gerçekte aldıkların, kuralın seçtikleri ve XU100 kıyası")
    if not kisisel_kapi("Takip"):
        return
    try:
        ham = _dg.takip_oku()
    except _kayit.KayitHatasi as ex:
        st.error(f"Takip kayıtları okunamadı: {ex} Okunana kadar tablo ve kaydetme kapalı.")
        return
    goster = ham.copy()
    from risk.gunluk import _gun, _sayi
    goster["tarih"] = pd.to_datetime(goster["tarih"].map(_gun), errors="coerce").dt.date
    goster["sembol"] = goster["sembol"].astype("string").str.replace(".IS", "", regex=False)
    for k in ("adet", "fiyat", "masraf"):
        goster[k] = goster[k].map(_sayi).astype(float)
    with st.form("takip_form", border=False):
        yeni = st.data_editor(goster, num_rows="dynamic", hide_index=True, width="stretch", key="takip_tablo",
                              column_config={
                                  "tarih": st.column_config.DateColumn("Tarih", format="DD.MM.YYYY", required=True),
                                  "sembol": st.column_config.TextColumn("Hisse", help="BIST için kod yeter (THYAO).", required=True),
                                  "islem": st.column_config.SelectboxColumn("İşlem", options=["Al", "Sat"], required=True),
                                  "adet": st.column_config.NumberColumn("Adet", min_value=0, step=1, required=True),
                                  "fiyat": st.column_config.NumberColumn("Fiyat", min_value=0.0, format="%.2f", required=True),
                                  "masraf": st.column_config.NumberColumn("Masraf (TL)", min_value=0.0, format="%.2f",
                                                                          help="Boş bırakırsan tutarın %0,15'i sayılır.")})
        if st.form_submit_button("Kaydet"):
            try:
                n = _dg.takip_yaz(yeni)
                st.toast(f"{n} işlem kaydedildi.")
                ham = _dg.takip_oku()
            except (_kayit.KayitHatasi, _kayit.GirisGerekli) as ex:
                st.error(f"Kaydedilemedi: {ex or 'giriş yap.'} Değişiklik saklanmadı.")
    isl = _dg.takip_temizle(ham)
    g = _dg.gecerli_liste(_bugun(), _siralama.son_siralama_oku(), _siralama_defteri())
    if isl.empty:
        st.info("Henüz işlem yok. Ay sonu ekranındaki işlemleri yaptıktan sonra buraya tarih, hisse, adet ve fiyatı yaz.")
        if g:
            st.caption(f"Kuralın {'bu ayki' if g['kesin'] else 'şu anki (önizleme)'} listesi: " + ", ".join(_kisa(s) for s in g["liste"]))
        return
    elde = _dg.eldekiler(isl)
    semboller = tuple(sorted(set(isl["sembol"]) | {"XU100.IS"}))
    bas = isl["tarih"].min()
    periyot = "5y" if (pd.Timestamp.now() - bas).days > 700 else "2y"
    kap = a3_fiyat_gecmisi(semboller, periyot)
    fiyat = {s: float(kap[s].dropna().iloc[-1]) for s in elde if s in kap and kap[s].notna().any()}
    o = _dg.takip_ozeti(isl, fiyat, kap["XU100.IS"] if "XU100.IS" in kap else None)
    m1, m2, m3 = st.columns(3)
    m1.metric("Eldekilerin değeri", _tl(o["deger"]))
    m2.metric("Kâr / zarar (masraf dahil)", _tl(o["kz"]),
              f"%{o['kz_yuzde'] * 100:+.1f}".replace(".", ",") if o["kz_yuzde"] is not None else None)
    m3.metric("Aynı parayla XU100", _tl(o["xu_kz"]) if o["xu_kz"] is not None else "—",
              (f"fark %{o['fark_yuzde'] * 100:+.1f}".replace(".", ",")) if o["fark_yuzde"] is not None else None,
              delta_color="normal")
    st.caption("XU100 kıyası: her alışta aynı tutarla o günün kapanışından XU100 alınmış, her satışta aynı tutar çekilmiş sayılır "
               "(masrafsız). Yüzdeler alışlara giden toplam paraya göredir.")
    if elde:
        st.dataframe(pd.DataFrame([{"Hisse": _kisa(s), "Adet": a, "Son fiyat": fiyat.get(s), "Değer": a * fiyat[s] if s in fiyat else None}
                                   for s, a in elde.items()]), hide_index=True, width="stretch",
                     column_config={"Son fiyat": st.column_config.NumberColumn(format="%.2f"),
                                    "Değer": st.column_config.NumberColumn(format="%.0f TL")})
    if g:
        k = _dg.kural_kiyasi(elde, g["liste"])
        baslik = "Kuralın bu ayki listesi" if g["kesin"] else f"Kuralın şu anki listesi (önizleme; {g['degisim']:%d.%m.%Y} kapanışında kesinleşir)"
        satir = [f"{baslik}: " + ", ".join(_kisa(s) for s in g["liste"]) + "."]
        if k["eksik"]:
            satir.append("Sende olmayan: " + ", ".join(_kisa(s) for s in k["eksik"]) + ".")
        if k["fazla"]:
            satir.append("Listede olmayan ama sende olan: " + ", ".join(_kisa(s) for s in k["fazla"]) + ".")
        if not k["eksik"] and not k["fazla"]:
            satir.append("Eldekiler kuralla birebir aynı.")
        st.markdown(" ".join(satir))
    ay_satir, _ = _kanit.aylar_satirlari()
    if ay_satir:
        st.caption("Kuralın kendi sonucu (XU100'e göre, ay ay) Araçlar → Sıralama'da; canlı aylar 31.12.2026'dan itibaren "
                   "Canlı karne'de. Yatırım tavsiyesi değildir.")


def _yz(x, nd=2):
    return "—" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"%{x * 100:+.{nd}f}".replace(".", ",")


def erken_satis_metni(es):
    """RAPOR_12 sonucu tek paragraf (Sıralama aracı ve testler için). es: sonuclar/erken_satis.json."""
    if not es:
        return None
    a = (es.get("evren") or {}).get("A", {}).get("ozet", {}).get("dogrulama")
    b = (es.get("evren") or {}).get("B", {}).get("ozet", {}).get("dogrulama")
    bs = (es.get("evren") or {}).get("B", {}).get("ozet", {}).get("son_sinav")
    if not a:
        return None
    if es.get("gecti"):
        return ("**Ay içinde uyarı gelirse:** seçilen hisse ay içinde kanıtlı zayıflık uyarısı (aşağı kırılım sonrası geri test ya da "
                "başarısız yukarı kırılım) verirse ertesi gün açılışta satmak testte hem getiriyi hem en büyük düşüşü iyileştirdi "
                f"(doğrulamada aylık {_yz(a['fark'])}, en büyük düşüş {_yz(a['dusus_tut'], 1)} → {_yz(a['dusus_erken'], 1)}). "
                "Ayrıntı: olcum/RAPOR_12_ERKEN_SATIS.md.")
    t = ("**Ay içinde uyarı gelirse erken satmalı mı? Ölçüldü: hayır.** Seçilen hisse ay içinde kanıtlı zayıflık uyarısı "
         "(aşağı kırılım sonrası geri test ya da başarısız yukarı kırılım) verdiğinde ertesi gün satmak en büyük düşüşü azalttı "
         f"(doğrulamada {_yz(a['dusus_tut'], 1)} → {_yz(a['dusus_erken'], 1)}) ama getiriyi düşürdü (aylık ortalama "
         f"{_yz(a['fark'])}, %90 aralık {_yz(a['fark_alt'])} … {_yz(a['fark_ust'])}). Seçilen hisselerde ay içinde en az bir "
         f"uyarı görülme oranı yaklaşık %{a['satis_orani'] * 100:.0f}; satılanlar ay sonuna kadar ortalama "
         f"{_yz(a['kalan_ort'])} toparladı.")
    if b:
        t += f" Geniş evrende (en likit 100) de aynı: doğrulamada aylık {_yz(b['fark'])}"
        t += (f"; son 12 aydaki sert düşüşte erken satış neredeyse korumadı (en büyük düşüş {_yz(bs['dusus_tut'], 1)} → "
              f"{_yz(bs['dusus_erken'], 1)})." if bs else ".")
    return t + (" **Kural: seçilen hisse ay sonuna kadar tutulur; uyarılar yalnızca yeni alım için.** "
                "Ayrıntı: olcum/RAPOR_12_ERKEN_SATIS.md.")


def erken_satis_goster(es):
    m = erken_satis_metni(es)
    if not m:
        return
    (st.success if es.get("gecti") else st.info)(m)


def _kucuk(m_):
    """Türkçe küçük harf: Python'un lower() işlevi İ ve I harflerini bozar."""
    return m_.replace("İ", "i").replace("I", "ı").lower()


def teknik_karnesi():
    """Teknik motorunun canlı sınavı (kurum_defteri): kurallar ilk kayıttan önce yazıldı (PLAN.md madde 48)."""
    from olcum import kurum_defteri as _kdf
    k = ha.guvenli(_kdf.karne_oku)
    st.markdown("##### Teknik motoru (hisse sayfasındaki karar) · canlıda puanlanıyor")
    if not k or not k.get("kayit"):
        st.caption("Henüz kayıt yok. Akşam görevi her iş günü yazar.")
        return
    tar = lambda t: f"{pd.Timestamp(t):%d.%m.%Y}"
    st.caption(f"{tar(k['ilk_gun'])} – {tar(k['son_gun'])} arasında {k['kayit']} karar yazıldı. Bir kararın sonucu {_kdf.SURE} işlem günü sonra belli olur; hüküm için en az {_kdf.MIN_N} sonuç ve {_kdf.MIN_HAFTA} ayrı hafta gerekir.")
    yz = lambda x: "—" if x is None else f"%{x * 100:+.1f}".replace(".", ",")
    st.dataframe(pd.DataFrame([
        {"Ne sınanıyor?": "Alım kuralı kazandırıyor mu?", "Sonuç sayısı": f"{k['gozlem']['n']} / {_kdf.MIN_N}", "Şu ana kadar": "—" if k["gozlem"]["ort_R"] is None else f"1 lira riske {k['gozlem']['ort_R']:+.2f} lira".replace(".", ","), "Hüküm": k["gozlem"]["hukum"]},
        {"Ne sınanıyor?": "UZAK DUR denen hisse geride kalıyor mu?", "Sonuç sayısı": f"{k['uzak']['n']} / {_kdf.MIN_N}", "Şu ana kadar": "—" if k["uzak"]["fark"] is None else f"endekse göre {yz(k['uzak']['fark'])}", "Hüküm": k["uzak"]["hukum"]},
        {"Ne sınanıyor?": "Olağan hareket alanı doğru mu?", "Sonuç sayısı": f"{k['alan']['n']} / {_kdf.MIN_N}", "Şu ana kadar": "—" if k["alan"]["pay"] is None else f"içinde kalma {yz(k['alan']['pay']).replace('+', '')} (beklenen %68)", "Hüküm": k["alan"]["hukum"]}]), hide_index=True, width="stretch")


def _onceki_motor_karnesi(k):
    """Akşam görevinin yazmayı sürdürdüğü eski defterlerin özeti. Hisse sayfasındaki karar ve planla ilgisi yoktur."""
    # 3) motor
    st.markdown("##### 3. İstatistik motoru · geçmiş testte tutmadı (bilgi)")
    t = k.get("tahmin") or {}
    if t:
        st.dataframe(pd.DataFrame([{"Vade": _motor.VADE_AD.get(hz, hz), "Puanlanan nihai karar": z.get("n", 0),
                                    "İsabet": "—" if z.get("isabet") is None else f"%{z['isabet'] * 100:.0f}",
                                    "Kural görüşü (ham)": z.get("ham_n", 0),
                                    "Ham isabet": "—" if z.get("ham_isabet") is None else f"%{z['ham_isabet'] * 100:.0f}",
                                    "Bekleyen": z.get("bekleyen", 0)} for hz, z in t.items()]),
                     hide_index=True, width="stretch")
        st.caption("Motor iki vadede de BEKLE dediği sürece puanlanan nihai karar az olur; 'kural görüşü' motorun eşik altında kalan "
                   "ham yönüdür ve canlıda ayrıca puanlanır.")
    st.markdown("##### 4. Grafik okuması senaryoları · canlıda puanlanıyor (PLAN.md 24), geçmişte ölçüldü (RAPOR_24)")
    import senaryo as _sn
    st.caption(_sn.gecmis_cumlesi(_sn.gecmis_oku()))
    _v2 = _sn.v2_cumlesi(_sn.gecmis_oku(_sn.GECMIS_V2))
    if _v2:
        st.caption(_v2)
    st.caption(_sn.karne_cumlesi(k.get("senaryo")))
    st.caption("Alım kurulumu: kart 'alım düşünülebilir' dediğinde ertesi gün açılıştan giriş, zarar kes ya da satış yeri ya da "
               "10 gün. Karar için en az 30 işlem gerekir; şart: maliyet sonrası ortalama > 0 ve endeksi geçmesi.")
    st.markdown("##### 5. İşlem planı v2 · kısa ve uzun vade ayrı (PLAN.md 29) · canlıda puanlanıyor, geçmişte ölçüldü (RAPOR_28)")
    import islem_defteri as _id
    import islem_plani as _ip
    ist_ = _json_oku(Path(__file__).with_name("olcum") / "sonuclar" / _ip.SONUC_JSON)
    for v_, ad_ in (("kisa", "Kısa vade"), ("uzun", "Uzun vade")):
        g_ = ((ist_ or {}).get("gecti") or {}).get(v_)
        if g_:
            st.caption(f"{ad_} (geçmiş veri): " + " · ".join(f"{_kucuk(_ip.DURUM_AD[d])}: {'tuttu' if b else 'tutmadı'}"
                                                             for d, b in g_.items()))
    st.caption(_id.karne_cumlesi(k.get("islem_plani")))
    st.caption("Her akşam iki vadenin kararı ayrı deftere yazılır. Şimdi al ertesi gün açılışta, bekleme / kırılım / açığa satış "
               "emirleri yalnızca tetiklenirse sayılır; kısa vadede zarar kes / TP1 / 5 gün, uzun vadede TP1 / haftalık kapanışla "
               "zarar kes / 40 gün. Karar için her vadede en az 30 işlem gerekir.")
    st.markdown("##### 6. BIST 50 tarayıcı (PLAN.md 35) · canlıda puanlanıyor, geçmişte ölçüldü (RAPOR_32)")
    st.caption(_tara.karne_cumlesi(_tara.canli_oku(), _tara.olcum_oku()))
    st.caption("Her akşam 50 hissenin sonucu deftere yazılır; UYGUN olanlar ertesi gün açılışta alınmış sayılır, zarar kes / hedef "
               "/ 5 iş günüyle kapanır (komisyon ve fiyat adımı dahil). Kanıt için en az 30 sonuçlanan işlem ve geçmiş testin "
               "geçmesi gerekir.")


def canli_karne_goster():
    """'Canlı karne' aracı: akşam defterinin (olcum/gunluk_defter.py) yazdığı canli_karne.json'u okur; ağ kullanmaz.
    Kurallar 11.12.2026'ya kadarki veriyle ölçüldü; sonrası tek temiz sınavdır."""
    k = _json_oku(Path(__file__).with_name("olcum") / "sonuclar" / "canli_karne.json")
    st.markdown("**Canlı karne** · testlerde seçilen kuralların, ölçüm bittikten sonraki gerçek sonucu")
    st.caption("Kurallar 11.12.2026'ya kadarki veriyle ölçüldü. Bundan sonraki her gün kuralların görmediği veridir: "
               "geçmiş testin aksine burada uydurma yapılamaz. Akşam görevi (her iş günü 19:00) bu sayfayı günceller.")
    if not k:
        st.info("Canlı karne henüz oluşmadı. İlk akşam çalışmasından sonra burada görünür (elle: python -m olcum.gunluk_defter).")
        return
    st.caption(f"Son güncelleme: {pd.Timestamp(k['uretim']):%d.%m.%Y %H:%M}")

    ha.guvenli(teknik_karnesi)

    # 1) aylık sıralama
    s = k.get("siralama") or {}
    st.markdown("##### 1. Aylık sıralama (en güçlü 5 hisse) · geçmiş testte tuttu")
    aylar = s.get("aylar") or []
    if not aylar:
        ilk = (pd.Timestamp.today().normalize() + pd.offsets.BMonthEnd(0))
        st.info(f"Henüz canlı kayıt yok. İlk kayıt ayın son işlem günü ({ilk:%d.%m.%Y}) kapanışında yazılır; "
                f"sonuç {s.get('ufuk', 21)} işlem günü sonra belli olur.")
    else:
        c1, c2, c3 = st.columns(3)
        c1.metric("Tamamlanan ay", f"{s['n']} / {s['olcut_ay']}")
        c2.metric("XU100'e göre ortalama fark", _yz(s.get("ort_fark")))
        c3.metric("Endeksi geçtiği ay", "—" if s.get("kazanan") is None else f"%{s['kazanan'] * 100:.0f}")
        st.dataframe(pd.DataFrame([{
            "Kayıt günü": f"{pd.Timestamp(z['gun']):%d.%m.%Y}", "Hisseler": ", ".join(x.replace(".IS", "") for x in z["semboller"]),
            "Gün": f"{z['gun_sayisi']}/{s.get('ufuk', 21)}", "İlk 5 getiri": _yz(z["getiri"]), "XU100": _yz(z["endeks"]),
            "Fark": _yz(z["fark"]), "Durum": "tamamlandı" if z["tamam"] else "sürüyor"} for z in reversed(aylar)]),
            hide_index=True, width="stretch")
    if s.get("canlida_tuttu") is None:
        st.caption(f"Karar ölçütü (önceden yazıldı): en az {s.get('olcut_ay', 12)} tamamlanan ay; ortalama fark > 0 ve endeksi geçtiği "
                   "ay oranı > %50. Ölçüt dolana kadar sonuç 'henüz belli değil'.")
    elif s["canlida_tuttu"]:
        st.success("Sıralama kuralı canlıda da tuttu (önceden yazılan ölçüte göre).")
    else:
        st.error("Sıralama kuralı canlıda tutmadı (önceden yazılan ölçüte göre). Kuralın panelde gösterilme biçimi yeniden düşünülmeli.")

    # 2) kanıtlı uyarılar
    st.markdown("##### 2. Zayıflık uyarıları · geçmiş testte tuttu")
    olay = k.get("olay") or []
    kan = [z for z in olay if z["kanitli"]]
    if not kan:
        st.info("Henüz canlı kayıt yok. Kanıtlı uyarılar (aşağı kırılım sonrası geri test, başarısız yukarı kırılım) görüldükçe yazılır.")
    for z in kan:
        n, hedef = z["n"], z.get("olcut_n", 30)
        st.markdown(f"**{z['ad']}** · vadesi dolan {n}, bekleyen {z['bekleyen']}")
        st.progress(min(n / hedef, 1.0), text=f"Karar için {hedef} kayıt gerekir: {n}/{hedef}")
        if n:
            st.caption(f"{k.get('olay_ufuk', 10)} gün sonra endekse göre ortalama {_yz(z['fazla'])}, evrenin aynı gün ortalamasına göre "
                       f"{_yz(z['evrene_gore'])}; beklenen yönde (endeksin gerisinde) %{(z['beklenen_yonde'] or 0) * 100:.0f}.")
        if z.get("canlida_tuttu") is True:
            st.success("Bu uyarı canlıda da tuttu.")
        elif z.get("canlida_tuttu") is False:
            st.error("Bu uyarı canlıda tutmadı; panelde 'testte tuttu' rozeti yeniden değerlendirilmeli.")
    st.caption("Karar ölçütü (önceden yazıldı): en az 30 canlı kayıt; endekse göre ortalama < 0 ve beklenen yönde oranı > %50.")
    diger = [z for z in olay if not z["kanitli"]]
    if diger:
        with st.expander(f"Kanıtsız olaylar da kaydediliyor ({len(diger)} tür) · bilgi"):
            st.dataframe(pd.DataFrame([{"Olay": z["ad"], "Vadesi dolan": z["n"], "Bekleyen": z["bekleyen"],
                                        "Endekse göre": _yz(z["fazla"]),
                                        "Beklenen yönde": "—" if z["beklenen_yonde"] is None else f"%{z['beklenen_yonde'] * 100:.0f}"}
                                       for z in diger]), hide_index=True, width="stretch")

    with st.expander("Önceki motorların kayıtları (karara ve plana girmez)", icon=":material/history:"):
        _guvenli(lambda: _onceki_motor_karnesi(k), "Önceki motorların kayıtları")
    st.caption("Getiriler kapanıştan kapanışa ve maliyet öncesidir. Yatırım tavsiyesi değildir.")


def tarayici_goster():
    """'Tarayıcı' aracı (tek tarayıcı budur)."""
    bist50_tarayici("araclar")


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
                 hide_index=True, width="stretch")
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
    st.plotly_chart(fig, width="stretch", key="reel_grafik")
    st.caption("Enflasyon tüm dönem için sabit yıllık oranla yaklaşık hesaplanır; uzun dönemlerde (3-5 yıl) gerçek TÜFE farklı olduğu için reel getiri "
               "yaklaşıktır. Kesin hesap için TCMB EVDS'den aylık TÜFE serisi kullanılmalıdır.")


# ======================= KANIT DÜZEYİ =======================
# Akademik kanıt (özet): trend takibi / 52H zirve / momentum (ABD-küresel) güçlü; mum formasyonu, Fibonacci, Elliott zayıf.
KANIT = {"Uzun vadeli trend": "Güçlü", "ADX (trend gücü)": "Orta", "Kısa vadeli trend": "Orta", "Kırılım": "Orta",
         "RSI": "Zayıf-orta", "MACD": "Zayıf-orta", "Hacim (OBV)": "Zayıf-orta", "RSI uyumsuzluğu": "Zayıf-orta",
         "MACD uyumsuzluğu": "Zayıf-orta", "Stokastik": "Zayıf", "Bollinger": "Zayıf (yön için)", "Fibonacci": "Zayıf",
         "Mum formasyonu": "Zayıf"}


# =====================================================================
# ARAYÜZ TASARIM SİSTEMİ: koyu fintech teması · kartlar
# =====================================================================
# Renkler: arka plan #0B0F19 · kart #111827 / kenar #1F2937 · yükseliş #10B981 · düşüş/risk #EF4444 · vurgu #6366F1
# Yazı: Inter (metin), JetBrains Mono + tabular-nums (fiyat, yüzde, gösterge değerleri)
import html as _html

UI = {"bg": "#0B0F19", "kart": "#111827", "kenar": "#1F2937", "poz": "#10B981", "neg": "#EF4444", "ai": "#6366F1",
      "yazi": "#F9FAFB", "yazi2": "#9CA3AF"}

TEMA_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap');
:root{--bg:#0B0F19;--kart:#111827;--kenar:#1F2937;--poz:#10B981;--neg:#EF4444;--ai:#6366F1;--y1:#F9FAFB;--y2:#9CA3AF;}
html, body, .stApp, [data-testid="stAppViewContainer"]{background:var(--bg)!important;color:var(--y1);font-family:'Inter',system-ui,sans-serif;}
.stApp p, .stApp li, .stApp label, .stApp span, .stApp div{font-family:'Inter',system-ui,sans-serif;}
.stApp [data-testid="stIconMaterial"], .stApp [data-testid="stAlertDynamicIcon"], .stApp [data-testid="stExpanderIcon"]{font-family:'Material Symbols Rounded'!important;}
.stApp textarea{color:#F9FAFB!important;-webkit-text-fill-color:#F9FAFB!important;caret-color:#F9FAFB;opacity:1!important;}
.plan-izgara{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin:12px 0 8px}
.plan-kutu{background:#0B0F19;border:1px solid var(--kenar);border-radius:10px;padding:10px 12px}
.plan-kutu .e{font-size:.68rem;color:var(--y2);text-transform:uppercase;letter-spacing:.06em}
.plan-kutu .d{font-family:'JetBrains Mono',monospace;font-size:1.05rem;font-weight:600;margin:2px 0;white-space:nowrap}
.plan-kutu .y{font-size:.78rem;color:var(--y2)}
@media (max-width:900px){.plan-izgara{grid-template-columns:repeat(2,minmax(0,1fr));}}
.tm-liste{display:flex;flex-direction:column;gap:8px;margin-top:6px}
.tm{border:1px solid var(--kenar);border-radius:10px;padding:8px 12px;background:var(--kart)}
.tm-b{font-weight:600;display:flex;align-items:center;gap:8px}
.tm-b .nokta{width:9px;height:9px;border-radius:50%;display:inline-block;flex:none}
.tm-etiket{margin-left:auto;font-size:.72rem;font-weight:500;text-transform:uppercase;letter-spacing:.05em}
.tm-d{font-size:.82rem;color:var(--y1);margin:2px 0 2px 17px}
.tm-ne{font-size:.78rem;color:var(--y2);margin-left:17px}
.tm-y{font-size:.86rem;margin-left:17px;margin-top:2px}
[data-testid="stHeader"]{background:#0B0F19;}
#MainMenu, footer, [data-testid="stDecoration"]{visibility:hidden;height:0;}
.block-container{padding-top:4.2rem;padding-bottom:3rem;max-width:1480px;}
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
.karar .baslik.buyuk{font-size:1.6rem;font-weight:700;letter-spacing:.02em;margin:2px 0 4px;}
.karar.poz .baslik.buyuk{color:var(--poz);} .karar.neg .baslik.buyuk{color:var(--neg);}
.karar .madde li{padding:4px 0;font-size:.86rem;}
.karar .kanit,.ui-kart .kanit{font-size:.78rem;color:var(--y2);line-height:1.45;margin-top:8px;border-top:1px solid var(--kenar);padding-top:8px;}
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
/* trader analizi */
.ta-ust{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:10px;}
.ta-grid{display:grid;grid-template-columns:1.25fr 1fr;gap:14px 22px;}
.ta-sen .s{padding:8px 0;border-top:1px solid var(--kenar);font-size:.9rem;color:#D1D5DB;line-height:1.5;}
.ta-sen .s:first-child{border-top:none;padding-top:0;}
.ta-sen .s b{font-weight:600;}
.ta-onay{font-size:.84rem;color:#D1D5DB;line-height:1.5;}
.ta-onay div{padding:3px 0;} .ta-onay .ok{color:var(--poz);font-weight:700;width:18px;display:inline-block;}
.ta-onay .yok{color:var(--y2);width:18px;display:inline-block;}
.ks-sat{display:grid;grid-template-columns:150px 1fr auto;gap:4px 14px;align-items:baseline;padding:8px 0;border-top:1px solid var(--kenar);}
.ks-sat:first-of-type{border-top:none;}
.ks-sat .a{font-size:.8rem;font-weight:600;color:#D1D5DB;}
.ks-sat .d{font-size:.92rem;}
.ks-sat .n{grid-column:2/4;font-size:.76rem;color:var(--y2);}
.ks-rozet{font-size:.68rem;font-weight:600;padding:2px 8px;border-radius:999px;white-space:nowrap;}
.ks-rozet.tuttu{color:#34D399;border:1px solid rgba(16,185,129,.45);}
.ks-rozet.tutmadi,.ks-rozet.olculmedi{color:var(--y2);border:1px solid var(--kenar);}
@media (max-width:640px){.ks-sat{grid-template-columns:1fr auto;}.ks-sat .a{grid-column:1/3;}.ks-sat .n{grid-column:1/3;}}
.ta-bol{padding:10px 0;border-top:1px solid var(--kenar);}
.ta-bol .b{font-size:.8rem;font-weight:600;letter-spacing:.03em;margin-bottom:3px;}
.ta-bol .m{font-size:.88rem;color:#D1D5DB;line-height:1.55;}
.ta-bol .k{font-size:.77rem;color:var(--y2);line-height:1.45;margin-top:4px;padding-left:10px;border-left:2px solid var(--kenar);}
@media (max-width: 900px){ .ta-grid{grid-template-columns:1fr;} }
/* iskelet yükleyici */
.iskelet{background:linear-gradient(90deg,#111827 25%,#1a2233 37%,#111827 63%);background-size:400% 100%;animation:parilti 1.4s ease infinite;
 border:1px solid var(--kenar);border-radius:12px;}
@keyframes parilti{0%{background-position:100% 50%}100%{background-position:0 50%}}
@media (max-width: 900px){ .plan .satir{grid-template-columns:1fr;} .plan .sart{grid-column:1;} }
/* arama çubuğu: kutu kalan genişliği alır; telefonda türler üstte, kutu ve Yenile altta tek satırda */
.st-key-ust_satir > div:has(> .st-key-ara_satir){flex:1 1 300px!important;min-width:0!important;}
</style>
"""


def tema_uygula():
    st.markdown(TEMA_CSS + _arayuz.CSS, unsafe_allow_html=True)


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


def tr_kucuk(x):
    """Türkçe küçük harf (I→ı, İ→i)."""
    return str(x).replace("I", "ı").replace("İ", "i").lower()


# Panelin o anki bağlamı (endeks, şirket bilgisi, sembol): teknik analiz ve haber akışı buradan okur.
BAGLAM = {}


# ======================= İŞLEM GÜNLÜĞÜ · YEDEKLE/GERİ YÜKLE (tahmin defteri: defter.py) =======================
GUNLUK_KOLON = _kayit.TURLER["islem_gunlugu"]["kolon"]
HATA_ETIKETLERI = ["", "Plana uydum", "Erken çıktım", "Geç çıktım", "Stop'u kaydırdım", "Kovaladım (plan dışı giriş)",
                   "Haberle işlem", "Fazla büyük pozisyon", "Stop koymadım"]


def gunluk_oku():
    """İşlem günlüğü (metin kolonlu). Okunamazsa kayitlar.KayitHatasi (boş tablo gösterilip üzerine yazılmasın)."""
    try:
        return _kayit.oku("islem_gunlugu")
    except _kayit.GirisGerekli:
        return _kayit.df_satirlar([], "islem_gunlugu")


def gunluk_istatistik(df):
    from risk.gunluk import yon_oku
    R = []
    for _, r in df.iterrows():
        g, s_, c_ = a3_dec(r["giris"]), a3_dec(r["stop"]), a3_dec(r["cikis"])
        if g is None or s_ is None or c_ is None or g == s_:
            continue
        yon = yon_oku(r["yon"])
        R.append((r, float((c_ - g) / (g - s_)) if yon > 0 else float((g - c_) / (s_ - g))))
    return R


def gunluk_goster():
    st.markdown("Yaptığın her işlemi buraya yaz: **planın** (giriş, stop, hedef) ve **ne olduğu** (çıkış). Ustaların en önemli alışkanlığı budur: "
                "hangi hatayı tekrar ettiğini görürsün. Kazanç TL ile değil **R** ile ölçülür: 1R = stop'ta kaybetmeyi göze aldığın tutar.")
    if not kisisel_kapi("İşlem günlüğü"):
        return
    try:
        df = gunluk_oku()
    except _kayit.KayitHatasi as ex:
        st.error(f"İşlem günlüğü okunamadı: {ex} Okunana kadar tablo ve kaydetme kapalı.")
        return
    duz = st.data_editor(df, num_rows="dynamic", width="stretch", key="gunluk_editor",
                         column_config={"yon": st.column_config.SelectboxColumn("Yön", options=["long", "short"]),
                                        "hata_etiketi": st.column_config.SelectboxColumn("Hata / not etiketi", options=HATA_ETIKETLERI),
                                        "tarih": st.column_config.TextColumn("Giriş tarihi (GG.AA.YYYY)"),
                                        "cikis_tarihi": st.column_config.TextColumn("Çıkış tarihi")})
    if st.button("Günlüğü kaydet", key="gunluk_kaydet"):
        try:
            _kayit.yaz("islem_gunlugu", duz)
            for k in ("_kisisel_hesap", "_kayip_freni"):       # adet ve kayıp freni yeni kayda göre hemen yenilensin
                st.session_state.pop(k, None)
            st.success("Kaydedildi.")
        except (_kayit.KayitHatasi, _kayit.GirisGerekli) as e:
            st.error(f"Kaydedilemedi: {e or 'giriş yap.'} Değişiklik saklanmadı.")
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
                                  columns=["Etiket", "Kaç kez", "Ortalama sonuç"]), hide_index=True, width="stretch")
        st.caption("En kötü ortalamalı etiket, en pahalıya mal olan alışkanlığındır.")
    if len(rr) < 20:
        st.caption("20'den az işlem: istatistikler henüz güvenilir değil.")


def yedek_goster():
    verilerim_goster()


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
# SENTETIK, ONS_GRAM, varlik_turu, sentetik_gram, yukle_varlik veri.py'ye taşındı.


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


def haber_sorgulari(sembol, info):
    """Google Haberler'de aranacak en çok 2 sorgu."""
    sorgular = list(HABER_SORGU.get(sembol, []))
    if not sorgular:
        kod = sembol.replace(".IS", "")
        ad = ((info or {}).get("shortName") or (info or {}).get("longName") or "").split(" ")[0]
        sorgular = [f"{kod} hisse"] + ([f"{ad} {kod}"] if ad and ad.upper() != kod else [])
    return sorgular[:2]


# Yahoo altın ve petrol için konuyla ilgisiz haberler de yolluyor (27.12.2026: gram altın sayfasında Bitcoin haberi); başlığında konu geçmeyen gösterilmez
HABER_KONU = {"altin": r"gold|silver|platin|bullion|precious|xau|altın|gümüş|\bfed\b|inflation|enflasyon", "petrol": r"oil|crude|brent|opec|\bgas\b|energy|petrol|doğalgaz"}


def haber_akisi(sembol, info, yahoo_haberler=None):
    """Türkçe + Yahoo haberlerini birleştirir, etkisini işaretler, tonu hesaplar."""
    kat = haber_kategorisi(sembol)
    konu = lambda baslik: kat not in HABER_KONU or re.search(HABER_KONU[kat], baslik.lower()) is not None
    ham = []
    for q in haber_sorgulari(sembol, info):
        ham += google_haber(q)
    for ys in YAHOO_EK.get(sembol, []):
        for h in (q for q in haberleri_yukle(ys) or [] if konu(q["baslik"])):
            ham.append({"baslik": h["baslik"], "link": h["link"], "kaynak": h["kaynak"], "zaman": pd.to_datetime(h["tarih"], errors="coerce")})
    for h in (q for q in yahoo_haberler or [] if konu(q["baslik"])):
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
    simdi = datetime.now(timezone.utc).replace(tzinfo=None)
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


# ======================= MOTOR: TEK KARAR KAYNAĞI =======================
import defter as _defter  # noqa: E402
import motor as _motor  # noqa: E402
from olcum.evren import KAYMA as _KAYMA, KOMISYON as _KOMISYON  # noqa: E402
from ozellikler import hazirla as _hazirla  # noqa: E402
from veri import saatlik_yukle  # noqa: E402

MOTOR_ENDEKS = {True: "XU100.IS", False: "^GSPC"}   # motor bu endekslerle eğitildi
MALIYET = _KOMISYON + _KAYMA                         # tek yön komisyon + kayma (geriye dönük testler için, sabit)
GUN = 250                                            # detay grafiklerinde gösterilen gün


@st.cache_data(ttl=900, show_spinner="Motor kararı hesaplanıyor...")
def motor_karari_onbellek(sembol, son_gun, hist, kritik):
    endeks = benchmark_yukle(MOTOR_ENDEKS[sembol.endswith(".IS")])
    return _motor.karar(hist, endeks, {"kritik": kritik}, saatlik_yukle(sembol), sembol=sembol)


@st.cache_data(ttl=900, show_spinner=False)
def seviye_listesi_onbellek(sembol, son_gun, hist):
    try:
        return _motor._seviye_listesi(_hazirla(hist))
    except Exception:
        return []


def _fpn(x):
    return fp(x) if x is not None else "—"


def ui_motor_karti(baslik, k):
    renk = {"AL": "poz", "SAT": "neg"}.get(k["sinyal"], "ai")
    satir = []
    if k["sinyal"] in ("AL", "SAT"):
        satir.append(f"Teknik uyum puanı <b class='mono'>{k['guven']}/100</b> (kazanma olasılığı değildir) · Giriş <span class='mono'>{_fpn(k['giris'])}</span> · "
                     f"Stop <span class='mono'>{_fpn(k['stop'])}</span> · Hedef <span class='mono'>{_fpn(k['hedef'])}</span>")
        satir.append(f"Gün sonu <span class='mono'>{_fpn(k['gecersiz'])}</span> {'altında' if k['sinyal'] == 'AL' else 'üstünde'} "
                     "kapanırsa analiz geçersiz.")
    satir.append(f"Piyasa durumu (rejim): {_e(k.get('rejim', '—'))}")
    nedenler = [n for n in k.get("nedenler", []) if not n.startswith("bu vade için güvenilir sinyal yok")]
    if k.get("guvenilir", True):
        kanit = k.get("kanit", "")
        etiket_n = "Nedenler"
    else:
        kanit = ("Güvenilir sinyal yok: kuralın 2021–2025 testinde ve son 12 ayda maliyet sonrası kazancı kanıtlanamadı, "
                 "bu yüzden AL/SAT önerilmez (olcum/RAPOR_3.md).")
        etiket_n = f"Kuralın görüşü: {k.get('ham_sinyal', '—')} (bilgi amaçlı)"
    madde = "".join(f"<li>{_e(n)}</li>" for n in nedenler)
    st.markdown(
        f"<div class='ui-kart karar {renk}' lang='tr'><div class='ui-etiket'>{_e(baslik)}</div>"
        f"<div class='baslik buyuk'>{_e(k['sinyal'])}</div>"
        + "".join(f"<div class='metin'>{s}</div>" for s in satir)
        + f"<div class='ui-etiket' style='margin-top:10px'>{_e(etiket_n)}</div><ul class='madde'>{madde}</ul>"
        + f"<div class='kanit'>{_e(kanit)}</div></div>",
        unsafe_allow_html=True)


import anlatim as _anl  # noqa: E402
import plan as _plan  # noqa: E402
import plan_karti as _pk  # noqa: E402


@st.cache_data(ttl=900, show_spinner="Alım-satım planı hesaplanıyor...")
def plan_onbellek(sembol, son_gun, hist):
    try:
        p = _plan.islem_plani(hist, sembol)
    except Exception:
        p = None
    try:
        k = _plan.plan_karnesi(hist)
    except Exception:
        k = None
    return p, k


# ---------------------- TradingView grafiği, etkenler, piyasa yapıcı izi, senaryolar ----------------------
import json as _json  # noqa: E402


import etkenler as _etk  # noqa: E402
import harita as _harita  # noqa: E402
import piyasa_yapici as _py  # noqa: E402
import siralama as _siralama  # noqa: E402
import kanit as _kanit  # noqa: E402
import trader as _trader  # noqa: E402

TV_CDN = "https://cdn.jsdelivr.net/npm/lightweight-charts@4.2.0/dist/lightweight-charts.standalone.production.js"


def cizgi_ele(cizgi, atr, pay=0.25):
    """Sağ eksende üst üste binen etiketleri azaltır: listede önce gelen (daha önemli) çizgiye `pay` ATR'den yakın olan
    etiketli çizgi atılır. Etiketsiz çizgiler (ör. alım bölgesinin alt kenarı) olduğu gibi kalır."""
    kalan = []
    for c in cizgi:
        if c["t"] and any(k["t"] and abs(k["p"] - c["p"]) < pay * atr for k in kalan):
            continue
        kalan.append(c)
    return kalan


def tr_sayi(v, ondalik=2):
    """1234.5 → '1.234,50' (kart ve anlatımla aynı yazım)."""
    return f"{float(v):,.{ondalik}f}".translate(str.maketrans(",.", ".,"))


def olay_etiketi(sira, yer, yerler, en=14, cevir=True):
    """Grafikteki yazılar üst üste binmesin (3 aylık görünüm): aynı tarafta yazıya değecek kadar yakın başka yazı varsa öbür
    tarafa geçer (cevir); orası da doluysa yazısız çizilir (yazı grafiğin altındaki açıklamada durur).
    en: yazının kapladığı mum sayısı; yerler: konmuş yazılar [(mum sırası, taraf, en)]."""
    for y in (yer, "belowBar" if yer == "aboveBar" else "aboveBar")[:2 if cevir else 1]:
        if all(k != y or abs(sira - s) >= (en + e) / 2 for s, k, e in yerler):
            yerler.append((sira, y, en))
            return y, True
    return yer, False


def tv_grafik(d, plan=None, olaylar=None, sembol="", para="", gun=500, yukseklik=470, ta=None, sade=False, ek_cizgi=None,
              yapi_olaylari=None, donusler=None, donus_yazisi=None, bollinger=False):
    """bollinger=True: sade görünümde de Bollinger bantları çizilir.
    donusler: analiz_ekran.donus_noktalari → ana seviyelerin gerçek dönüş günleri, mumun üstünde/altında küçük nokta.
    sade=True: yalnızca SMA20/50/200 ve plan çizgileri (Bollinger, SMA100, trend çizgisi, izler, pivot gizli).
    TradingView Lightweight Charts: mumlar, hacim, Bollinger, 20/50/100/200 günlük ortalamalar, trend çizgileri,
    işlem planı çizgileri, büyük oyuncu izleri; altta MACD ve RSI. Ortalamaların güncel değeri sağ eksende yazar.
    ta: trader.analiz()['grafik'] → yatay bant kutusu, tepe/dip etiketleri (YT/AT/YD/AD), pivot ve POC çizgisi."""
    x = d.tail(max(int(gun), 60))
    t = [i.strftime("%Y-%m-%d") for i in x.index]
    fiyat = float(x["Close"].iloc[-1])
    prec = 4 if fiyat < 1 else 3 if fiyat < 10 else 2
    r_ = lambda v: round(float(v), prec)
    mum = [{"time": t[i], "open": r_(o), "high": r_(h), "low": r_(l), "close": r_(c)}
           for i, (o, h, l, c) in enumerate(zip(x["Open"], x["High"], x["Low"], x["Close"]))]
    hacim = []
    if x["Volume"].sum() > 0:
        hacim = [{"time": t[i], "value": float(v), "color": "rgba(16,185,129,0.25)" if c >= o else "rgba(239,68,68,0.25)"}
                 for i, (v, c, o) in enumerate(zip(x["Volume"], x["Close"], x["Open"]))]
    ort = []
    for kol, renk, kal, ad in (("BBu", "#3B82F6", 1, "Bollinger bantları"), ("BBl", "#3B82F6", 1, ""),
                               ("SMA20", "#E5E7EB", 1, "20g ort."), ("SMA50", "#FACC15", 2, "50g ort."),
                               ("SMA100", "#22C55E", 1.5, "100g ort."), ("SMA200", "#EF4444", 2, "200g ort.")):
        if kol in x and not (sade and kol in (("SMA100",) if bollinger else ("BBu", "BBl", "SMA100"))):
            seri = [{"time": t[i], "value": r_(v)} for i, v in enumerate(x[kol]) if pd.notna(v)]
            if seri:
                ort.append({"d": seri, "c": renk, "w": kal, "ad": ad, "son": True})
    for tc in ([] if sade else (ha.guvenli(lambda: trend_cizgileri(d)) or [])):
        # fiyattan çok uzak çizgi ölçeği sıkıştırır ve bugün için anlamsızdır
        if tc["t0"] >= x.index[0] and abs(tc["y1"] / fiyat - 1) <= 0.12:
            ort.append({"d": [{"time": tc["t0"].strftime("%Y-%m-%d"), "value": r_(tc["y0"])}, {"time": t[-1], "value": r_(tc["y1"])}],
                        "c": "#F9FAFB" if tc["yon"] < 0 else "#A3E635", "w": 1.5, "son": False,
                        "ad": "düşen trend çizgisi" if tc["yon"] < 0 else "yükselen trend çizgisi"})
    cizgi = []
    p = plan or {}
    if p.get("alim_ust") is not None:
        cizgi += [{"p": r_(p["alim_ust"]), "c": "#10B981", "t": p.get("alim_ad", "ALIM"), "s": 0}, {"p": r_(p["alim_alt"]), "c": "#10B981", "t": "", "s": 2},
                  {"p": r_(p["stop"]), "c": "#F87171", "t": "ZARAR KES", "s": 0}]
        if p.get("hedef1") is not None:
            cizgi.append({"p": r_(p["hedef1"]), "c": "#F59E0B", "t": p.get("hedef_ad", "HEDEF 1"), "s": 0})
        if p.get("hedef2") is not None:
            cizgi.append({"p": r_(p["hedef2"]), "c": "#34D399", "t": p.get("hedef2_ad", "HEDEF 2"), "s": 2})
    if p.get("durak_ust") is not None:
        cizgi.append({"p": r_(p["durak_ust"]), "c": "#9CA3AF", "t": "İLK DURAK", "s": 2})
    if p.get("kirilim") and not (p.get("hedef1") and abs(p["kirilim"] - p["hedef1"]) < 0.3 * p.get("atr", 0)):
        cizgi.append({"p": r_(p["kirilim"]), "c": "#F59E0B", "t": "KIRILIM", "s": 2})
    isaret = []
    for tur, tarihler in (olaylar or {}).items():
        T_ = _py.TURLER[tur]
        for tt in tarihler:
            if tt >= x.index[0]:
                isaret.append({"time": tt.strftime("%Y-%m-%d"), "position": "belowBar" if T_["yon"] > 0 else "aboveBar",
                               "color": "#A78BFA" if T_["yon"] > 0 else "#F472B6", "shape": "circle", "text": T_["isaret"]})
    # SARTNAME 2: son 3 BOS/CHoCH olayı varsayılan görünümde (kırılan seviye: pivot gününden kırılım gününe çizgi + etiket).
    # Kaynak: analiz_motoru (verilmişse) ya da piyasa_yapisi; ekran hesap yapmaz, yalnız çizer.
    if yapi_olaylari is None:
        import piyasa_yapisi as _PYS
        yapi_olaylari = ha.guvenli(lambda: _PYS.grafik_olaylari(d, 3)) or []
    _n = lambda z: (pd.Timestamp(z).tz_localize(None) if pd.Timestamp(z).tzinfo else pd.Timestamp(z)).normalize()
    yerler, olay_yazi, gunler = [], [], [_n(i) for i in x.index]
    for e in sorted(yapi_olaylari, key=lambda z: _n(z["tarih"]), reverse=True):   # yeni olay önce: etiketi o alır
        ilk = _n(x.index[0])
        t0, t1 = max(_n(e["pivot_tarih"]), ilk), _n(e["tarih"])
        if t1 < ilk:
            continue
        rk = "#38BDF8" if e["yon"] > 0 else "#FB923C"
        ort.append({"d": [{"time": t0.strftime("%Y-%m-%d"), "value": r_(e["seviye"])},
                          {"time": t1.strftime("%Y-%m-%d"), "value": r_(e["seviye"])}],
                    "c": rk, "w": 2, "ad": "", "son": False, "s": 2})
        yer, yazi = olay_etiketi(sum(g <= t1 for g in gunler), "aboveBar" if e["yon"] > 0 else "belowBar", yerler)
        etk = f"{e['etiket']} {tr_sayi(e['seviye'])}"
        olay_yazi.append(f"{etk} ({t1:%d.%m})")
        isaret.append({"time": t1.strftime("%Y-%m-%d"), "position": yer, "color": rk,
                       "shape": "arrowUp" if e["yon"] > 0 else "arrowDown", "text": etk if yazi else ""})
    for tt, _p, tur, rk in sorted(donusler or [], key=lambda z: z[0], reverse=True):   # ana seviyelerin dönüş günleri
        tt = _n(tt)
        if tt >= _n(x.index[0]):
            yer = "aboveBar" if tur == "tepe" else "belowBar"
            _, yazi = olay_etiketi(sum(g <= tt for g in gunler), yer, yerler, 6, cevir=False)
            isaret.append({"time": tt.strftime("%Y-%m-%d"), "position": yer, "color": "#F87171" if rk == "neg" else "#10B981",
                           "shape": "circle", "size": 0.6, "text": f"{tt:%d.%m}" if yazi else ""})
    tg = ta or {}
    if tg.get("bant"):
        b0, b1, bu, ba = tg["bant"]
        b0 = max(b0, x.index[0])
        if b1 >= b0:
            for p_, ad_ in ((bu, "yatay bant"), (ba, "")):
                ort.append({"d": [{"time": b0.strftime("%Y-%m-%d"), "value": r_(p_)}, {"time": b1.strftime("%Y-%m-%d"), "value": r_(p_)}],
                            "c": "#F59E0B", "w": 2, "ad": ad_, "son": False, "s": 0})
    for tt, pp, et, tur in tg.get("noktalar") or []:
        if tt >= x.index[0]:
            isaret.append({"time": tt.strftime("%Y-%m-%d"), "position": "aboveBar" if tur == "T" else "belowBar",
                           "color": "#34D399" if et in ("YT", "YD") else "#F87171", "shape": "square", "text": et})
    if tg.get("pivot"):
        cizgi.append({"p": r_(tg["pivot"]), "c": "#A5B4FC", "t": "PİVOT", "s": 2})
    if tg.get("poc") and abs(tg["poc"] / fiyat - 1) <= 0.15:
        cizgi.append({"p": r_(tg["poc"]), "c": "#64748B", "t": "POC", "s": 1})
    # işlem planı v2 (PLAN.md 29): seçili vadenin bandı, zarar kes, TP1, TP2 (önce gelen daha önemli)
    renk_ = {"poz": "#10B981", "neg": "#F87171", "turuncu": "#F59E0B"}
    cizgi = [{"p": r_(v), "c": renk_.get(rk, "#A5B4FC"), "t": et, "s": 0 if et else 2, "w": 1}
             for v, et, rk in (ek_cizgi or []) if v is not None] + cizgi
    if donusler is None:          # tek motorun çizgileri elenmez: kartta yazan iptal ve seviyelerin hepsi grafikte durur
        cizgi = cizgi_ele(cizgi, p.get("atr") or 0.005 * fiyat)
    isaret.sort(key=lambda m: m["time"])
    alt_p = {"h": [{"time": t[i], "value": round(float(v), 4), "color": ("rgba(16,185,129,0.65)" if v >= 0 else "rgba(239,68,68,0.65)")}
                   for i, v in enumerate(x["MACDh"]) if pd.notna(v)],
             "m": [{"time": t[i], "value": round(float(v), 4)} for i, v in enumerate(x["MACD"]) if pd.notna(v)],
             "s": [{"time": t[i], "value": round(float(v), 4)} for i, v in enumerate(x["MACDs"]) if pd.notna(v)],
             "r": [{"time": t[i], "value": round(float(v), 2)} for i, v in enumerate(x["RSI"]) if pd.notna(v)]}
    veri = {"mum": mum, "hacim": hacim, "ort": ort, "cizgi": cizgi, "isaret": isaret, "prec": prec, "mm": 10 ** -prec, "alt": alt_p,
            "sade": bool(sade)}
    lejant = " · ".join([f"<span style='color:{o['c']}'>━</span> {o['ad']}" for o in ort if o["ad"]] +
                        ["<span style='color:#38BDF8'>┅</span>/<span style='color:#FB923C'>┅</span> son 3 yapı kırılımı "
                         "(BOS: trend yönünde, CHoCH: trende ters ilk kırılım, (H): haftalık)"
                         + (": " + ", ".join(olay_yazi) if olay_yazi else "")]
                        + (["<span style='color:#F87171'>━ ●</span> direnç, <span style='color:#10B981'>━ ●</span> destek ve fiyatın "
                            "döndüğü günler" + (": " + _e("; ".join(donus_yazisi)) if donus_yazisi else ""),
                            "<span style='color:#F59E0B'>━</span> iptal (zarar kes)"] if donusler is not None else
                           ["<span style='color:#10B981'>━</span> alım bölgesi / harita seviyesi",
                            "<span style='color:#F59E0B'>━</span> kilit direnç", "<span style='color:#F87171'>━</span> iptal (zarar kes)"])
                        + ([] if sade else ["<span style='color:#A78BFA'>●</span>/<span style='color:#F472B6'>●</span> büyük oyuncu izi "
                                            "(T toplama, K kırılım, S silkeleme, D mal boşaltma)"])
                        + (["<span style='color:#34D399'>■</span>/<span style='color:#F87171'>■</span> YT yükselen tepe, YD yükselen dip, "
                            "AT alçalan tepe, AD alçalan dip", "<span style='color:#A5B4FC'>┅</span> pivot (karar seviyesi)",
                            "<span style='color:#64748B'>┄</span> POC (en çok işlem gören fiyat)"] if tg else [])
                        + ["altta: MACD ve RSI (30/70)"])
    sayfa = f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<script src="{TV_CDN}"></script>
<style>
body{{margin:0;background:transparent;font-family:Inter,system-ui,sans-serif;color:#F9FAFB}}
.w{{background:#0F1420;border:1px solid #1F2937;border-radius:12px;overflow:hidden}}
.u{{display:flex;justify-content:space-between;align-items:center;padding:10px 14px 4px;gap:8px;flex-wrap:wrap}}
.s{{font-weight:600;font-size:14px}} .l{{font-family:'JetBrains Mono',monospace;font-variant-numeric:tabular-nums;font-size:12px;color:#9CA3AF;margin-left:10px}}
.b{{background:transparent;border:1px solid #1F2937;color:#9CA3AF;border-radius:8px;padding:3px 10px;font:500 12px Inter,sans-serif;cursor:pointer;margin-left:4px}}
.b.on{{color:#F9FAFB;border-color:#6366F1;background:rgba(99,102,241,.15)}}
#c{{height:{int(yukseklik)}px}} #m{{height:110px;border-top:1px solid #1F2937}} #r{{height:90px;border-top:1px solid #1F2937}}
.n{{padding:6px 14px 10px;font-size:11px;color:#6B7280;line-height:1.6}}
</style></head><body><div class="w">
<div class="u"><div><span class="s">{_e(sembol)} · 1G</span><span class="l" id="leg"></span></div><div id="btn"></div></div>
<div id="c"></div><div id="m"></div><div id="r"></div><div class="n">{lejant}</div></div>
<script>
const D = {_json.dumps(veri)};
const el = document.getElementById('c');
if (!window.LightweightCharts) {{
  el.innerHTML = '<div style="padding:48px;color:#9CA3AF;font-size:13px">Grafik kütüphanesi yüklenemedi (internet bağlantısı gerekir).</div>';
}} else {{
  const LC = LightweightCharts;
  const f = (x) => x.toLocaleString('tr-TR', {{minimumFractionDigits:D.prec, maximumFractionDigits:D.prec}});
  const ch = LC.createChart(el, {{autoSize:true,
    localization:{{priceFormatter:f}},
    layout:{{background:{{type:'solid',color:'#0F1420'}},textColor:'#9CA3AF',fontFamily:'Inter, sans-serif',fontSize:11}},
    grid:{{vertLines:{{color:'rgba(31,41,55,0.3)'}},horzLines:{{color:'rgba(31,41,55,0.55)'}}}},
    rightPriceScale:{{borderColor:'#1F2937',scaleMargins:{{top:0.06,bottom:0.18}}}},
    timeScale:{{borderColor:'#1F2937',rightOffset:8,barSpacing:8}}, crosshair:{{mode:0}}, handleScale:true, handleScroll:true}});
  const s = ch.addCandlestickSeries({{upColor:'#10B981',downColor:'#EF4444',borderVisible:false,wickUpColor:'#10B981',wickDownColor:'#EF4444',
    priceFormat:{{type:'price',precision:D.prec,minMove:D.mm}}}});
  s.setData(D.mum);
  if (D.hacim.length) {{
    const v = ch.addHistogramSeries({{priceFormat:{{type:'volume'}},priceScaleId:'',lastValueVisible:false,priceLineVisible:false}});
    v.priceScale().applyOptions({{scaleMargins:{{top:0.85,bottom:0}}}}); v.setData(D.hacim);
  }}
  for (const m of D.ort) {{ const l = ch.addLineSeries({{color:m.c,lineWidth:m.w,lineStyle:m.s||0,priceLineVisible:false,lastValueVisible:m.son,crosshairMarkerVisible:false,
    ...(D.sade ? {{autoscaleInfoProvider:()=>null}} : {{}}),   // sade grafikte ölçeği ortalamalar değil mumlar belirler
    priceFormat:{{type:'price',precision:D.prec,minMove:D.mm}}}}); l.setData(m.d); }}
  for (const p of D.cizgi) {{ s.createPriceLine({{price:p.p,color:p.c,lineWidth:p.w||(p.t?2:1),lineStyle:p.s,axisLabelVisible:p.t!=='',title:p.t}}); }}
  s.setMarkers(D.isaret);
  const leg = document.getElementById('leg');
  const yaz = (b) => {{ if(!b) return; const k = b.close>=b.open ? '#10B981':'#EF4444';
    leg.innerHTML = 'A '+f(b.open)+'  Y '+f(b.high)+'  D '+f(b.low)+'  <span style="color:'+k+'">K '+f(b.close)+'</span>'; }};
  yaz(D.mum[D.mum.length-1]);
  ch.subscribeCrosshairMove(p => {{ const b = p && p.seriesData ? p.seriesData.get(s) : null; yaz(b || D.mum[D.mum.length-1]); }});
  const n = D.mum.length, aralik = [['1A',22],['3A',66],['6A',130],['1Y',252],['2Y',504]];
  const bt = document.getElementById('btn');
  const ops = () => ({{autoSize:true, layout:{{background:{{type:'solid',color:'#0F1420'}},textColor:'#9CA3AF',fontFamily:'Inter, sans-serif',fontSize:10}},
    grid:{{vertLines:{{color:'rgba(31,41,55,0.3)'}},horzLines:{{color:'rgba(31,41,55,0.45)'}}}}, rightPriceScale:{{borderColor:'#1F2937',minimumWidth:70}},
    timeScale:{{visible:false,rightOffset:8}}, crosshair:{{mode:0}}}});
  ch.priceScale('right').applyOptions({{minimumWidth:70}});
  const cm = LC.createChart(document.getElementById('m'), ops());
  const hh = cm.addHistogramSeries({{priceLineVisible:false,lastValueVisible:false}}); hh.setData(D.alt.h);
  const ml = cm.addLineSeries({{color:'#3B82F6',lineWidth:1.5,priceLineVisible:false}}); ml.setData(D.alt.m);
  const sl = cm.addLineSeries({{color:'#F59E0B',lineWidth:1.2,priceLineVisible:false}}); sl.setData(D.alt.s);
  const cr = LC.createChart(document.getElementById('r'), ops());
  const rl = cr.addLineSeries({{color:'#A78BFA',lineWidth:1.5,priceLineVisible:false}}); rl.setData(D.alt.r);
  rl.createPriceLine({{price:70,color:'#4B5563',lineWidth:1,lineStyle:2,axisLabelVisible:true,title:''}});
  rl.createPriceLine({{price:30,color:'#4B5563',lineWidth:1,lineStyle:2,axisLabelVisible:true,title:''}});
  let kilit = false;
  const esle = (kaynak, hedefler) => kaynak.timeScale().subscribeVisibleLogicalRangeChange(r => {{
    if (kilit || !r) return; kilit = true; hedefler.forEach(h => h.timeScale().setVisibleLogicalRange(r)); kilit = false; }});
  esle(ch, [cm, cr]); esle(cm, [ch, cr]); esle(cr, [ch, cm]);
  const sec = (k, el2) => {{ ch.timeScale().setVisibleLogicalRange({{from:Math.max(n-k,0)-0.5,to:n+8}});
    bt.querySelectorAll('.b').forEach(e=>e.classList.remove('on')); el2.classList.add('on'); }};
  aralik.forEach(([ad,k]) => {{ if (k>n+20) return; const e = document.createElement('button'); e.className='b'; e.textContent=ad;
    e.onclick=()=>sec(k,e); bt.appendChild(e); if (ad==='3A') sec(k,e); }});
}}
</script></body></html>"""
    st.iframe(sayfa, height="content", alt=f"{sembol} fiyat grafiği")


@st.cache_data(ttl=900, show_spinner="Hisseyi etkileyen etkenler hesaplanıyor...")
def etken_onbellek(sembol, son_gun, hist, sanayi, sektor):
    info = {"industry": sanayi, "sector": sektor}
    veri = {}
    for t, _, _ in _etk.adaylar(sembol, info):
        df = ha.guvenli(lambda t=t: benchmark_yukle(t))
        if df is not None and not df.empty:
            veri[t] = df
    return _etk.etken_analizi(sembol, hist, veri, info)


@st.cache_data(ttl=900, show_spinner="Büyük oyuncu izleri taranıyor...")
def py_onbellek(sembol, son_gun, d):
    ist = _py.olay_istatistigi(d)
    return ist, _py.uyarilar(d, ist, sembol.replace(".IS", ""))


@st.cache_data(ttl=900, show_spinner="Trader analizi hazırlanıyor...")
def trader_onbellek(sembol, son_gun, d):
    return _trader.analiz(d, ha.guvenli(lambda: trend_cizgileri(d)))


@st.cache_data(ttl=900, show_spinner="Kurumsal teknik rapor hazırlanıyor...")
def kurumsal_onbellek(sembol, son_gun, d, endeks, _ta, _kanit_satirlari, karne_cumle):
    import kurumsal_rapor as _kr
    if d is None or len(d) < 260:
        return None
    a = ha.guvenli(lambda: analiz_al(sembol, son_gun, d)) if sembol.endswith(".IS") else None
    return _kr.uret(sembol, d, endeks, ta=_ta, kanit_satirlari=_kanit_satirlari, karne_cumle=karne_cumle, analiz=a)


def trader_karti(ta):
    """Trading Central biçimi: görünüm + tercih/pivot/alternatif + onay listesi; altında bölüm bölüm okuma ve
    her olayın geçmiş istatistiği (olcum/trader_testi.py)."""
    if not ta:
        return
    renk = {"poz": UI["poz"], "neg": UI["neg"], "ai": "#A5B4FC"}
    s = ta["senaryo"] or {}
    gr = ta["gorunum_renk"]
    g_etiket = ta["gorunum"].upper() if ta.get("gorunum_gecti") else f"Grafik görünümü (tarif): {ta['gorunum'].lower()}"
    ust = (f"<div class='ta-ust'><span class='ui-etiket' style='margin:0'>Trader analizi</span>"
           f"<span class='rozet {gr}'>{_e(g_etiket)}</span>"
           f"<span style='font-size:.8rem;color:{UI['yazi2']}'>olumlu: {_e(', '.join(ta['olumlu']) or 'yok')} · "
           f"olumsuz: {_e(', '.join(ta['olumsuz']) or 'yok')}</span></div>"
           + (f"<div style='font-size:.78rem;color:{UI['yazi2']};margin:2px 0 6px'>{_e(ta['gorunum_not'])}</div>"
              if ta.get("gorunum_not") and not ta.get("gorunum_gecti") else ""))
    sen = ""
    if s:
        bas = "Tercih." if ta.get("gorunum_gecti") else "Grafiğin okunuşu."
        sen += f"<div class='s'><b style='color:{renk[s['renk']]}'>{bas}</b> {_e(s['metin'])}</div>"
        if s.get("pivot"):
            sen += (f"<div class='s'><b style='color:#A5B4FC'>Pivot (karar seviyesi).</b> <span class='mono'>{_e(_trader._f(s['pivot']))}</span>"
                    " · grafikte kesikli mor çizgi</div>")
        if s.get("alternatif"):
            sen += f"<div class='s'><b style='color:{UI['yazi2']}'>Alternatif.</b> {_e(s['alternatif'])}</div>"
    onay = ""
    if s.get("onay"):
        n_ok = sum(1 for _, ok in s["onay"] if ok)
        onay = (f"<div class='ui-etiket'>Yukarı kırılım onay listesi · {n_ok}/{len(s['onay'])}</div><div class='ta-onay'>"
                + "".join(f"<div><span class='{'ok' if ok else 'yok'}'>{'✓' if ok else '○'}</span>{_e(ad)}</div>" for ad, ok in s["onay"])
                + "</div>")
    bol = ""
    for b in ta["bolumler"]:
        bol += (f"<div class='ta-bol'><div class='b' style='color:{renk[b['renk']]}'>{_e(b['baslik'])}</div>"
                f"<div class='m'>{_e(b['metin'])}</div>" + (f"<div class='k'>{_e(b['kanit'])}</div>" if b.get("kanit") else "") + "</div>")
    st.markdown(f"<div class='ui-kart karar {gr}'>{ust}<div class='ta-grid'><div class='ta-sen'>{sen}</div><div>{onay}</div></div>"
                f"<div class='kanit'>Bu bölüm grafiği bir trader gibi okur ve tarif eder; al/sat kararı üstteki karttan gelir. "
                f"Olayların geçmiş sonuçları olcum/RAPOR_6_TRADER.md'de: çoğu test görmemiş dönemde tutmadı; tutan iki zayıflık "
                f"uyarısı en üstteki kanıt özetinde gösterilir. "
                f"'Günlük kapanış' = günün son fiyatı; gün içinde seviyeyi geçip geri dönmek kırılım sayılmaz.</div></div>",
                unsafe_allow_html=True)
    with st.expander("Trader analizi bölüm bölüm: yapı, bant, formasyon, ortalamalar, momentum, hacim, Fibonacci, haftalık",
                     expanded=bool(ta.get("gorunum_gecti"))):
        st.markdown(f"<div class='ui-kart' style='padding-top:4px'>{bol}</div>", unsafe_allow_html=True)


def senaryo_karti(sen):
    if not sen:
        return
    renk = {"poz": UI["poz"], "neg": UI["neg"], "ai": "#A5B4FC"}
    h = "".join(f"<li><b style='color:{renk[r]}'>{_e(b)}.</b> {_e(m)}</li>" for b, m, r in sen)
    st.markdown(f"<div class='ui-kart'><div class='ui-etiket'>Analist yorumu · seviyeler ve senaryolar</div><ul class='madde'>{h}</ul>"
                f"<div class='kanit'>'Günlük kapanış' = günün son fiyatı. Gün içinde seviyenin üstüne/altına çıkıp geri dönmek kırılım "
                f"sayılmaz.</div></div>", unsafe_allow_html=True)


def _etken_haberleri(et):
    """Hissenin bağlı olduğu ana etkenle (ör. petrol) ilgili son haberler; etkisi hisse açısından işaretlenir."""
    s = (et or {}).get("sektor")
    if not s or s["ticker"] not in _etk.HABER_SORGU:
        return []
    kat = haber_kategorisi(s["ticker"])
    out = []
    for h in google_haber(_etk.HABER_SORGU[s["ticker"]], 6):
        e_, n_ = haber_etkisi(h["baslik"], kat)
        yon = int(np.sign(e_ * s["beta"])) if e_ else 0
        out.append({**h, "etki": yon, "neden": (f"{s['ad']} için: {n_}" if n_ else "")})
    return out


def etken_karti(et, sembol, haber_ak=None):
    if not et or not et.get("satirlar"):
        st.caption("Dış etken verisi alınamadı.")
        return
    renk = {"olumsuz": "neg", "olumlu": "poz", "nötr": "ai"}[et["durum"]]
    satir = []
    for s in et["satirlar"][:3]:
        ok = ""
        if s["d5"] is not None:
            ok = f" <span class='mono {'poz' if s['d5'] >= 0 else 'neg'}'>{_anl.yuzde(s['d5'])}</span> (1 hafta)"
        satir.append(f"<li><b>{_e(s['ad'])}</b>{ok}<br><span style='color:#D1D5DB'>{_e(s['cumle'])}</span>"
                     + (f"<br><span style='color:#9CA3AF;font-size:.8rem'>{_e(s['test_cumle'])}</span>" if s.get("test_cumle") else "")
                     + "</li>")
    st.markdown(f"<div class='ui-kart karar {renk}' lang='tr'><div class='ui-etiket'>Hisseyi etkileyenler · dış etkenler</div>"
                f"<div class='metin'><b>{_e(et['ozet'])}</b></div><ul class='madde'>{''.join(satir)}</ul></div>",
                unsafe_allow_html=True)
    hab = _etken_haberleri(et)
    birlesik = {"haberler": ((haber_ak or {}).get("haberler") or [])[:5] + hab[:4], "ton": (haber_ak or {}).get("ton", 0)}
    birlesik["haberler"].sort(key=lambda h: h["zaman"] or datetime(1970, 1, 1), reverse=True)
    ui_haber_karti(birlesik, 8)


def py_karti(ist, uyarilar, d, kod):
    """Büyük oyuncu (piyasa yapıcı) izi: bugünkü uyarılar + geçmişte her iz türünden sonra ne olduğu."""
    renk = {"olumlu": UI["poz"], "olumsuz": UI["neg"], "bilgi": "#A5B4FC"}
    uy = "".join(f"<li><span style='color:{renk[u['seviye']]}'>●</span> {_e(u['metin'])}</li>" for u in uyarilar) or \
        "<li>Son 3 günde belirgin bir büyük oyuncu izi yok.</li>"
    gecmis = "".join(f"<li><b>{_e(_py.TURLER[k]['ad'])}</b> ({_e(_py.TURLER[k]['isaret'])}): {_e(_py.tur_ozeti(k, v, kod).split(': ', 1)[1])}</li>"
                     for k, v in ist.items() if v["n"])
    st.markdown(f"<div class='ui-kart' lang='tr'><div class='ui-etiket'>Piyasa yapıcı (büyük oyuncu) izi · şu an</div>"
                f"<ul class='madde'>{uy}</ul>"
                f"<div class='ui-etiket' style='margin-top:12px'>Geçmişte bu hissede ne yapılmış? (son ~10 yıl)</div>"
                f"<ul class='madde'>{gecmis or '<li>Belirgin iz bulunamadı.</li>'}</ul>"
                f"<div class='kanit'>Kimin alıp sattığı (aracı kurum dağılımı) ücretsiz veride yok; iz, hacim ve fiyattan tahmin edilir. "
                f"Grafikteki T/K/S/D işaretleri bu olayların tarihleri. 'Herhangi bir günde alsaydın' karşılaştırması izin gerçekten "
                f"fark yaratıp yaratmadığını gösterir.</div></div>", unsafe_allow_html=True)


def _kutu(etiket, deger, alt="", renk=None):
    stil = f" style='color:{renk}'" if renk else ""
    return (f"<div class='plan-kutu'><div class='e'>{_e(etiket)}</div><div class='d'{stil}>{_e(deger)}</div>"
            f"<div class='y'>{_e(alt)}</div></div>")


def plan_karti(p, nk, karne_cumle, para):
    """En üstteki net karar kartı: etiket, tek cümle, dört sayı, plan B, elinde varsa, geçmiş karnesi."""
    kutular = ""
    alt_satir = ""
    if p and p.get("alim_ust") is not None:
        kutular = (("<div class='ui-etiket' style='margin-top:8px'>Koşullu plan · testlerde kanıtlanmadı, öneri değildir</div>"
                    if nk.get("kosullu") else "") + "<div class='plan-izgara'>"
                   + _kutu("Alım bölgesi", f"{fp(p['alim_alt'])} – {fp(p['alim_ust'])}", p.get("durum", ""))
                   + _kutu("Zarar kes", fp(p["stop"]), f"{_anl.yuzde(p['stop_yuzde'])} · altına inerse sat", UI["neg"])
                   + _kutu("Hedef 1", fp(p["hedef1"]), f"{_anl.yuzde(p['hedef1_yuzde'])} · yarısını sat", UI["poz"])
                   + _kutu("Hedef 2", fp(p["hedef2"]), f"{_anl.yuzde(p['hedef2_yuzde'])} · kalanını sat", UI["poz"])
                   + "</div>")
        alt_satir = f"Risk/ödül <b class='mono'>1:{p['risk_odul']:.1f}</b>"
        if p.get("kirilim"):
            alt_satir += (f" · <b>Plan B:</b> <span class='mono'>{fp(p['kirilim'])}</span> üzerinde günlük kapanış olursa al, "
                          f"zarar kes <span class='mono'>{fp(p['kirilim_stop'])}</span>, hedef <span class='mono'>{fp(p['kirilim_hedef'])}</span>")
        if p.get("haftalik_stop"):
            alt_satir += (f"<br><span style='font-size:.82rem;color:{UI['yazi2']}'>Haftalık grafiğe göre geniş zarar kes: "
                          f"<span class='mono'>{fp(p['haftalik_stop'])}</span> ({_anl.yuzde(p['haftalik_stop_yuzde'])}). Testte bu "
                          "geniş stop daha az tetiklendi ama aynı sermaye riskiyle daha az adet alındığı için sonucu iyileştirmedi "
                          "(olcum/RAPOR_10_STOP.md); kullanırsan adedi buna göre azalt.</span>")
    elif p and p.get("kirilim"):
        alt_satir = (f"<b>Kırılım planı:</b> <span class='mono'>{fp(p['kirilim'])}</span> üzerinde günlük kapanış olursa al, "
                     f"zarar kes <span class='mono'>{fp(p['kirilim_stop'])}</span>, hedef <span class='mono'>{fp(p['kirilim_hedef'])}</span>")
    # kanıtsız plan: sayılar kapalı bölümde (Aşama 7 sadeleştirme). Açık kalır yalnızca etiket AL ise (motor ya da kanıtlı plan)
    ayri = bool(kutular) and nk["etiket"] not in ("AL", "LİMİT EMİRLE AL")
    cumle = nk["cumle"].split(" Plan şunu söylüyor:")[0] if ayri else nk["cumle"]
    st.markdown(
        f"<div class='ui-kart karar {nk['renk']}' lang='tr'>"
        f"<div class='ui-etiket'>Grafik planı ve istatistik motoru · testte tutmadı (RAPOR_3, RAPOR_4) · fiyat {fp(p['fiyat']) if p else '—'} {_e(para)}</div>"
        f"<div class='baslik buyuk'>{_e(nk['etiket'])}</div>"
        f"<div class='metin'>{_e(cumle)}</div>" + ("" if ayri else kutular)
        + (f"<div class='metin'>{alt_satir}</div>" if alt_satir and not ayri else "")
        + f"<div class='metin' style='margin-top:6px'><b>{_e(nk['elinde'])}</b></div>"
        + ("" if ayri else f"<div class='kanit'>{_e(karne_cumle)}</div>") + "</div>",
        unsafe_allow_html=True)
    if ayri:
        with st.expander("Plan sayıları: alım bölgesi, zarar kes, hedefler (kural testte tutmadı; öneri değildir)"):
            plan_cumle = nk["cumle"].split(" Plan şunu söylüyor: ", 1)
            st.markdown(f"<div class='ui-kart' lang='tr'>"
                        + (f"<div class='metin'>{_e(plan_cumle[1])}</div>" if len(plan_cumle) > 1 else "")
                        + kutular + (f"<div class='metin'>{alt_satir}</div>" if alt_satir else "")
                        + f"<div class='kanit'>{_e(karne_cumle)}</div></div>", unsafe_allow_html=True)


def portfoy_karti_goster(sembol):
    """Karar sekmesinin en üstü: testte tutan tek alım kuralı, aylık sıralama portföyü (RAPOR_5, RAPOR_19, TESHIS.md)."""
    o = ha.guvenli(lambda: _kanit.portfoy_ozeti(sembol))
    if not o:
        return
    kod = sembol.replace(".IS", "")
    with st.container(border=True):
        with st.container(horizontal=True, vertical_alignment="center"):
            st.markdown(f"**Bu ayın portföyü** · {o['tarih']} kapanışına göre")
            if o["gecti"]:
                st.badge("testte tuttu", icon=":material/verified:", color="green")
            else:
                st.badge("son testte şartı sağlamadı", color="orange")
        with st.container(horizontal=True, gap="small"):
            for i, s in enumerate(o["ilk"]):
                st.badge(f"{i + 1}. {s}", color="green" if s == kod else "gray")
        renk = {"poz": "green", "neg": "red", "ai": "gray"}[o["renk"]]
        st.markdown(f":{renk}[{o['cumle']}]" if o["renk"] != "ai" else o["cumle"])
        sa = ha.guvenli(lambda: _kanit.suren_ay_cumlesi()) if o.get("piyasa") != "ABD" else ""
        if sa:
            st.markdown(f":material/calendar_month: {sa}")
        sg = ha.guvenli(lambda: _kanit.saglamlik_cumlesi()) if o.get("piyasa") != "ABD" and o["sira"] is not None else ""
        if sg:
            st.markdown(f":material/shuffle: {sg}")
        st.caption(f"Kural: her ayın son iş günü kapanışında 31 büyük BIST hissesi beş işarete göre sıralanır (12 aylık momentum, "
                   f"6 aylık endekse göre güç, 200 gün ortalama eğimi, trend gücü, düşük oynaklık); ilk {o['ilk_n']} ertesi gün "
                   f"açılışta eşit ağırlıkla alınır, bir ay tutulur. Sonraki değişim {o['degisim']} kapanışından sonra. "
                   "Test görmemiş dönemde (2024 – 10.12.2025) maliyet sonrası XU100'ün ayda ortalama %1,81 üstünde (RAPOR_5); "
                   "evren bugünün büyük hisseleri olduğu için iyimser olabilir. Neden ana karar bu: TESHIS.md. "
                   "Liste ve ayrıntı: Araçlar → Sıralama. Yatırım tavsiyesi değildir.")


def kanit_seridi_goster(satirlar):
    """Karar sekmesinin en üstü: panelin söylediklerinden hangisi testte tuttu (kanit.py)."""
    if not satirlar:
        return
    renk = {"poz": UI["poz"], "neg": UI["neg"], "ai": "#D1D5DB"}
    h = "".join(f"<div class='ks-sat'><div class='a'>{_e(s['ad'])}</div><div class='d' style='color:{renk[s['renk']]}'>{_e(s['durum'])}</div>"
                f"<div><span class='ks-rozet {s['kanit']}'>{_e(_kanit.KANIT_AD[s['kanit']])}</span></div>"
                f"<div class='n'>{_e(s['not'])}</div></div>" for s in satirlar)
    st.markdown(f"<div class='ui-kart' lang='tr'><div class='ui-etiket'>Kanıt özeti · panelin söylediklerinden hangisi testte tuttu?</div>"
                f"{h}<div class='kanit'>'Testte tuttu' = 2018–2025 verisinde, test görmemiş dönemde de, maliyet sonrası endeksi geçti "
                f"(olcum/RAPOR_*.md). Geçmiş sonuç geleceği garanti etmez.</div></div>", unsafe_allow_html=True)


def adet_kutusu(p, para, kripto, nk=None, karne_iyi=None):
    if not p or p.get("alim_ust") is None:
        return
    if nk and nk["etiket"] not in ("AL", "LİMİT EMİRLE AL"):
        st.caption(f"Net karar '{nk['etiket']}' olduğu için kaç adet alınacağı hesaplanmadı.")
        return
    c1, c2, c3 = st.columns([1, 1, 2])
    sermaye = c1.number_input(f"Sermayen ({para or 'para'})", min_value=1.0, value=100000.0 if para == "TRY" else 10000.0,
                              step=1000.0, key=f"plan_sermaye_{para}")
    risk = c2.number_input("Bir işlemde göze aldığın kayıp (%)", 0.1, 10.0, 1.0, step=0.1, key="plan_risk",
                           help="Zarar kese gelinirse sermayenin en fazla bu kadarı kaybedilsin. Yeni başlayanlar için %1 önerilir.")
    yarim = karne_iyi is False
    a = _anl.adet_hesabi(sermaye, risk / 2 if yarim else risk, p["alim_ust"], p["stop"], kripto)
    if a and a["adet"]:
        c3.markdown(f"<div class='metin' style='padding-top:28px'>Bu planla <b class='mono'>{a['adet']}</b> adet al"
                    + (" (geçmişi zayıf olduğu için yarım pozisyon)" if yarim else "") + " "
                    f"(≈ <span class='mono'>{a['tutar']:,.0f}</span> {_e(para)}). Zarar kese gelinirse kaybın en fazla "
                    f"<span class='mono'>{a['kayip']:,.0f}</span> {_e(para)} olur."
                    + (" Sermaye yetmediği için adet sınırlandı." if a["sinirli"] else "") + "</div>", unsafe_allow_html=True)
    elif a is not None:
        c3.caption("Bu sermaye ve risk ile bir adet bile alınamıyor.")


def teknik_anlatim_goster(maddeler):
    renk = {_anl.OLUMLU: UI["poz"], _anl.OLUMSUZ: UI["neg"], _anl.NOTR: UI["yazi2"]}
    n = _anl.puan_ozeti(maddeler)
    st.markdown(f"<div class='ui-etiket'>Teknik analiz, basit anlatım · {n[_anl.OLUMLU]} olumlu · {n[_anl.OLUMSUZ]} olumsuz · "
                f"{n[_anl.NOTR]} nötr</div>", unsafe_allow_html=True)
    html = "<div class='tm-liste'>"
    for m in maddeler:
        r = renk[m["durum"]]
        html += (f"<div class='tm'><div class='tm-b'><span class='nokta' style='background:{r}'></span>{_e(m['baslik'])}"
                 f"<span class='tm-etiket' style='color:{r}'>{_e(m['durum'])}</span></div>"
                 f"<div class='tm-d mono'>{_e(m['deger'])}</div>"
                 f"<div class='tm-ne'>Ne ölçer? {_e(m['ne'])}</div><div class='tm-y'>{_e(m['yorum'])}</div></div>")
    st.markdown(html + "</div>", unsafe_allow_html=True)


def motor_seridi(mk):
    k, u = mk["kisa"], mk["uzun"]
    st.markdown(f"<div class='metin' style='color:#9CA3AF'>İstatistik motoru (ayrıca test edilen sinyal): kısa vade "
                f"<b>{_e(k['sinyal'])}</b> · uzun vade <b>{_e(u['sinyal'])}</b>"
                + (" · testlerde kazanç kanıtlanamadığı için AL/SAT vermiyor" if not (k.get("guvenilir") or u.get("guvenilir")) else "")
                + "</div>", unsafe_allow_html=True)
    with st.expander("İstatistik motorunun ayrıntısı"):
        c1, c2 = st.columns(2, gap="medium")
        with c1:
            ui_motor_karti(_motor.VADE_AD["kisa"], k)
        with c2:
            ui_motor_karti(_motor.VADE_AD["uzun"], u)


def _on_yukle(isler):
    """Birbirinden bağımsız ağ isteklerini (önbellekli fonksiyonlar) aynı anda başlatır; sonra sayfa aynı çağrıları
    önbellekten okur. Sırayla ~4-6 sn süren bekleme en uzun isteğe iner. Hata yutulur: asıl çağrı yine kendisi dener.
    İş parçacığında Streamlit öğesi çizilmez (spinner kapalı); önbellek aynı anahtar için tek hesap yapar."""
    from concurrent.futures import ThreadPoolExecutor

    def calis(fn, args):
        try:
            from streamlit.runtime.caching.cache_utils import in_cached_function
            in_cached_function.set(True)       # iç içe önbellek gibi davran: bu iş parçacığında spinner çizilmez
        except Exception:
            pass
        try:
            fn(*args)
        except Exception:
            pass

    ex = ThreadPoolExecutor(max_workers=12, thread_name_prefix="on_yukle")
    isler_ = [ex.submit(calis, fn, args) for fn, *args in isler]
    ex.shutdown(wait=False)
    return isler_


def _on_yukle_bekle(isler, sure=25):
    from concurrent.futures import wait
    if isler:
        wait(isler, timeout=sure)


@st.cache_data(ttl=43200, show_spinner=False)
def _is_kolu(sembol):
    """BIST'te Yahoo iş kolu, ABD'de Yahoo sektörü; ikisi de Şirketler sayfasının kayıtlı dosyalarından. Bilinmiyorsa None."""
    k = Path(__file__).resolve().parent / "olcum" / "sonuclar"
    if sembol.endswith(".IS"):
        return _json.loads((k / "temel_sektor.json").read_text(encoding="utf-8"))["kol"].get(sembol)
    return (_json.loads((k / "temel_evren_abd.json").read_text(encoding="utf-8"))["sirket"].get(sembol) or {}).get("sektor")


@st.cache_data(ttl=900, max_entries=60, show_spinner=False)
def fiyat_etkenleri(sembol, gun, _hisse, _endeks):
    """Özet'teki "Fiyatını ne etkiler?" satırları (kurum/etki.py). gun: önbellek anahtarı (son mum)."""
    from kurum import etki
    kol = ha.guvenli(lambda: _is_kolu(sembol))
    oku = lambda t: benchmark_yukle(t)["Close"]
    return etki.hesapla(sembol, kol, _hisse["Close"], None if _endeks is None else _endeks["Close"], oku)


def _teknik_istekleri(sembol):
    """Teknik bölümünün ağ istekleri: aynı önbellekli çağrılar, sayfa başında öbürleriyle birlikte başlatılır (sonuç değişmez, bekleme kısalır)."""
    from kurum.canli import sektor_endeksi
    from kurum.ekran import _saatlik
    kiyas, sk = MOTOR_ENDEKS[sembol.endswith(".IS")], sektor_endeksi(sembol) if sembol.endswith(".IS") else None
    adlar = [sembol, kiyas] + ([sk[0]] if sk else [])
    from kurum import etki
    dis = dict.fromkeys([t for t, _, _ in _etk.adaylar(sembol) if t != kiyas] + etki.kodlar(sembol, ha.guvenli(lambda: _is_kolu(sembol))))
    return [(_saatlik, sembol)] + [(fn, a) for a in adlar for fn in (ham_fiyat, canli_gun)] + [(benchmark_yukle, t) for t in dis]


def karar_verisi(mk, sembol, hist, dtum, vturu, info=None):
    """Plan, trend, dış etken, büyük oyuncu izi ve net karar (motorla uzlaştırılmış). Parçaların hepsi önbellekli."""
    son_gun = f"{hist.index[-1]:%Y-%m-%d}"
    p, karne = plan_onbellek(sembol, son_gun, hist)
    trend, _ = _anl.trend_durumu(dtum)
    karne_cumle, karne_iyi = _anl.karne_yorumu(karne, sembol)
    et = None
    if vturu == "hisse":
        et = ha.guvenli(lambda: etken_onbellek(sembol, son_gun, hist, (info or {}).get("industry", ""), (info or {}).get("sector", "")))
    py_ist, py_uy = (None, [])
    if hist["Volume"].tail(250).sum() > 0 and len(hist) > 300:
        r_ = ha.guvenli(lambda: py_onbellek(sembol, son_gun, dtum))
        if r_:
            py_ist, py_uy = r_
    # Tek gerçek kaynak: üst etiket motor kararını aşamaz; kanıtsız ek modüller kararı değiştirmez (PLAN.md 5.4)
    nk = _anl.motorla_uzlastir(_anl.karari_ayarla(_anl.net_karar(p, karne_iyi, trend), et, py_uy, py_ist), mk, karne_iyi)
    import ozet as _oz
    # alım/satış yerleri grafikte çizili çizgilerden (ortalamalar, Bollinger, tepe/dip, trend çizgisi): grafik_okuma
    ok = ha.guvenli(lambda: _oz.grafik_okuma(dtum, ha.guvenli(lambda: trend_cizgileri(dtum)),
                                             sembol.endswith(".IS") and vturu == "hisse"))
    yp = (ok or {}).get("plan") or ha.guvenli(lambda: _oz.yakin_plan(dtum, sembol.endswith(".IS") and vturu == "hisse")) or {}
    # v3 (PLAN.md 27): Özet ekranı bunu harita olarak gösterir; v1 (ok) canlı karne ve Analiz sekmesi için kalır
    ok3 = ha.guvenli(lambda: v3_onbellek(sembol, son_gun, dtum, sembol.endswith(".IS") and vturu == "hisse"))
    return dict(son_gun=son_gun, p=p, karne=karne, trend=trend, karne_cumle=karne_cumle, karne_iyi=karne_iyi, et=et,
                py_ist=py_ist, py_uy=py_uy, nk=nk, yp=yp, okuma=ok, okuma3=ok3)


@st.cache_data(ttl=900, show_spinner=False)
def v3_onbellek(sembol, son_gun, dtum, bist):
    import ozet as _oz
    return _oz.grafik_okuma_v3(dtum, trend_cizgileri(dtum), bist)


def _not_satiri(n):
    ikon = {"neg": ":red[:material/trending_down:]", "poz": ":green[:material/trending_up:]", "ai": ":gray[:material/info:]"}[n["renk"]]
    return f"{ikon} {n['metin']}"


def flas_haberler(haber_ak, et, n=5):
    """Hisse haberleri + bağlı olduğu etkenin (ör. petrol) haberleri, en yeniden eskiye."""
    hab = list(((haber_ak or {}).get("haberler") or [])[:8]) + (ha.guvenli(lambda: _etken_haberleri(et)) or [])[:4]
    hab.sort(key=lambda h: h["zaman"] or datetime(1970, 1, 1), reverse=True)
    if not hab:
        st.caption("Son günlerde haber alınamadı.")
        return
    satir = []
    for h in hab[:n]:
        ikon = {1: f"<span style='color:{UI['poz']}'>▲</span>", -1: f"<span style='color:{UI['neg']}'>▼</span>"}.get(
            h.get("etki"), "<span style='color:#6B7280'>•</span>")
        zm = (h["zaman"] + timedelta(hours=3)).strftime("%d.%m %H:%M") if h["zaman"] else ""
        bas = (f"<a href='{_e(h['link'])}' target='_blank' style='color:#E5E7EB;text-decoration:none'>{_e(h['baslik'])}</a>"
               if h.get("link") else _e(h["baslik"]))
        satir.append(f"<div style='padding:5px 0;border-bottom:1px solid #1F2937'>{ikon} {bas} "
                     f"<span style='color:#6B7280;font-size:.78rem;white-space:nowrap'>· {_e(h.get('kaynak', ''))} {zm}</span></div>")
    st.markdown("".join(satir), unsafe_allow_html=True)


@st.cache_resource(ttl=1800, show_spinner="BIST 50 verisi hazırlanıyor...")
def _evren_onbellek():
    import analiz_motoru as _am
    ev = _am.evren_yukle()
    son = max((d.index[-1].date() for d in ev.values()), default=None)
    if len(ev) < _am.GUC_MIN_HISSE or son < _ens.beklenen_son_kapanis("XU100.IS"):
        veri = (ha.guvenli(lambda: _tara.veri_getir(_am.bist50() + [_tara.XU])) or ({}, {}))[0]
        yeni = {s: x for s, x in veri.items() if s != _tara.XU and x is not None and len(x) > 60}
        if len(yeni) >= max(_am.GUC_MIN_HISSE, 0.9 * len(ev)):
            ev = yeni
    return ev


def _analiz_evren():
    """BIST 50 fiyatları (güç listesi, sektör, piyasa genişliği): önce akşam görevinin önbelleği; yoksa (sitede hiç yok) ya da
    eskiyse tarayıcıyla aynı toplu indirme. Boş sonuç önbellekte tutulmaz, bir sonraki açılışta yeniden denenir."""
    import analiz_motoru as _am
    ev = _evren_onbellek()
    if len(ev) < _am.GUC_MIN_HISSE:
        _evren_onbellek.clear()
    _am.evren_ayarla(ev)
    return ev


def etken_yazisi(et):
    """Panelde hesaplanan dış etkenin (petrol, kur…) tek cümlesi; hesaplanmadıysa None."""
    return (et or {}).get("ozet") or None


def bist_hisse(sembol, vturu="hisse"):
    return vturu == "hisse" and sembol.endswith(".IS")


@st.cache_data(ttl=900, show_spinner="Analiz motoru çalışıyor...")
def analiz_motoru_onbellek(sembol, son_gun, dtum, haber=None, bilgi=(), etken=None, veri_notu=None):
    """SARTNAME 3: tek motor. Ekran yalnız bu nesneyi okur."""
    import analiz_motoru as _am
    endeks = ha.guvenli(lambda: benchmark_yukle("XU100.IS")) if sembol.endswith(".IS") else None
    if endeks is None or getattr(endeks, "empty", True):
        endeks = _am.onbellek_yukle("XU100.IS")
    ham = dtum[["Open", "High", "Low", "Close", "Volume"]]
    return _am.analiz_et(sembol, ham, endeks, _analiz_evren(), info=dict(bilgi), haber=haber, etken=etken, veri_notu=veri_notu)


def analiz_al(sembol, son_gun, dtum):
    """Bütün ekranların (Özet, Analiz, kurumsal rapor, PDF) tek girişi: aynı girdiler, aynı Analiz nesnesi. Panelde çekilen
    bilanço/temettü tarihi, son haber ve dış etken buradan motora gider; veri bayatsa motor 'VERİ YETERSİZ' der."""
    import analiz_motoru as _am
    b = BAGLAM if BAGLAM.get("sembol") == sembol else {}
    info = b.get("info") or {}
    bilgi = tuple((k, info.get(k)) for k in ("earningsTimestamp", "earningsTimestampStart", "exDividendDate"))
    son, bek = pd.Timestamp(dtum.index[-1]).date(), _ens.beklenen_son_kapanis(sembol)
    notu = (f"son fiyat {son:%d.%m.%Y} tarihli, {bek:%d.%m.%Y} kapanışı bekleniyordu: veri bayat"
            if (bek - son).days > _am.BAYAT_GUN else None)
    return analiz_motoru_onbellek(sembol, son_gun, dtum, b.get("haber_baslik"), bilgi, b.get("etken_yazi"), notu)


def veri_satiri(sembol, dtum):
    """Kaynak, son veri tarihi ve varsa hata nedeni (DUZELTME F4)."""
    from veri import hata_nedeni
    e = ha.guvenli(lambda: benchmark_yukle("XU100.IS"))
    var = e is not None and not getattr(e, "empty", True)
    m = (f"Kaynak: Yahoo Finance · son fiyat: {pd.Timestamp(dtum.index[-1]):%d.%m.%Y} kapanışı · BIST100: "
         + (f"{pd.Timestamp(e.index[-1]):%d.%m.%Y}" if var else f"alınamadı ({hata_nedeni('XU100.IS') or 'neden bilinmiyor'}), "
                                                                    "kayıtlı veri kullanıldı"))
    h = hata_nedeni(sembol)
    return m + (f" · eksik: {h}" if h else "")


def analiz_karti(a, sembol, dtum):
    """Özet ve Analiz sekmelerinin ortak karar kartı. Ekrana basmadan önce çelişki kilidi: kart, Telegram, PDF, grafik ve aynı günün
    BIST 50 listesi (Bugün sayfası) karşılaştırılır; fark varsa karar gösterilmez, neden yazılır ve kaydedilir.
    Dönüş: kart gösterildi mi."""
    import analiz_ekran as _ae
    import motor_liste as _ml
    sorun = _ae.celiski(a) + _ae.liste_celiskisi(a, _ml.bul(ha.guvenli(_ml.oku), sembol))
    if sorun:
        _ae.celiski_kaydet(a, sorun)
        st.error("Veri çelişkisi: ekranlar arasında fark bulundu, bu yüzden karar gösterilmiyor. Neden: "
                 + "; ".join(sorun) + ". " + _ae.TAVSIYE_DEGIL)
        return False
    with st.container(border=True):
        st.markdown(_ae.karar_karti_html(a), unsafe_allow_html=True)
        kn = ha.guvenli(lambda: __import__("vade_ekran").kart_notu(a))   # kart ile kısa vade sekmesi aynı sayfada çelişmesin
        if kn:
            st.caption("⚡ " + kn)
        al = ha.guvenli(lambda: _ae.al_listesi_satiri(sembol, _als.oku()))
        if al:
            st.caption(al)
        st.caption(veri_satiri(sembol, dtum))
    return True


@st.cache_data(ttl=900, show_spinner=False)
def ham_fiyat(sembol):
    """Temettü düzeltmesiz günlük fiyat: yalnız Analist görünümü çizimi için."""
    import yfinance as yf
    return vadeli_duzelt(yf.Ticker(sembol).history(period="5y", auto_adjust=False), sembol)


def analist_gorunumu(a):
    """TradingView'deki analist ekranının aynısı (ham fiyat, Kaufman 21, SMA 20/50/100/200, Bollinger, RSI, MACD). Karar üretmez."""
    import analist_grafik
    return analist_grafik.html(a.sembol.removesuffix(".IS"), ham_fiyat(a.sembol), a.tarih)


def _sermaye_esitle(kaynak, hedef):
    """Aynı sayfadaki iki 'toplam para' kutusu hep aynı sayıyı gösterir; yoksa iki farklı lot çıkardı."""
    st.session_state[hedef] = st.session_state[kaynak]


def yirmi_saniye_karti(a, dtum, sembol):
    """En üstteki kısa anlatım: 4-5 cümle, senaryo oklu grafik, plan kutuları ve kontrol listesi. Yeni seviye ya da karar üretmez."""
    import yirmi_saniye
    anahtar = f"yirmi_sermaye_{sembol}"
    endeks = benchmark_yukle("XU100.IS")
    if endeks is None or getattr(endeks, "empty", True):
        from analiz_motoru import onbellek_yukle
        endeks = onbellek_yukle("XU100.IS")
    h = yirmi_saniye.html(a, dtum, endeks, _analiz_evren(), float(st.session_state.get(anahtar, 100_000)),
                          ham=ha.guvenli(lambda: ham_fiyat(sembol)))
    if not h:
        return False
    st.iframe(h, height="content", alt="20 saniyede analiz: anlatım, senaryolar ve kontrol listesi")
    st.session_state.setdefault(anahtar, 100_000)
    st.number_input("Borsaya ayırdığın toplam para (TL): adet buna göre hesaplanır", min_value=1_000, step=5_000, key=anahtar,
                    on_change=_sermaye_esitle, args=(anahtar, "_para_TL"))
    return True


def kurum_kapsar(sembol, vturu):
    """Yeni motorun Teknik ekranı: hisse, altın, emtia, döviz, endeks ve dolar karşılığı kripto (23.12.2026, kullanıcı isteği: tek motor). Yalnız başka para karşılığı kripto dışarıda kalır."""
    from kurum.pazar import bul
    return vturu in ("hisse", "emtia", "doviz", "endeks") or (vturu == "kripto" and bul(sembol) == "kripto")


def okuma_canli():
    """Gün bitmediyse okuma şu anki fiyatla mı kurulsun? Varsayılan evet (25.12.2026, kullanıcı isteği); ekrandaki "Son kapanış" seçimi eski okumayı verir."""
    from kurum.an_dili import KIP
    return st.session_state.get("okuma_kipi", KIP[0]) != KIP[1]


def canli_gunluk(hist, sembol):
    """Göstergelerin günlük tablosu, bugünün açık mumuyla: yarım günün hacmi Teknik'teki gibi gün sonuna taşınır."""
    from kurum.ekran import _saatlik
    from kurum.veri_motoru import gun_sonu_hacmi
    if not float(hist["Volume"].tail(20).sum()) > 0:
        return hist
    return gun_sonu_hacmi(hist, ha.guvenli(lambda: _saatlik(sembol)), (ha.guvenli(lambda: canli_gun(sembol)) or {}).get("an"), varlik_turu(sembol) == "kripto")[0]


def kurum_nesne(sembol, vturu, hist=None):
    """Teknik'in analiz nesnesi: Araçlar aynı kararı ve planı buradan okur, kendi planını kurmaz."""
    return kurum_teknik(sembol, vturu, hist, ciz=None)


def portfoydeki(sembol):
    """Portföy kaydındaki (adet, ortalama maliyet); yoksa None. "Elinde varsa" kutularını doldurur, bir şey yazmaz."""
    p = a3_portfoy_oku()
    if p is None or p.empty:
        return None
    p = p[(p["sembol"].astype(str).str.upper().map(bist_sembolu) == sembol) & p["adet"].gt(0) & p["maliyet"].gt(0)]
    return (float(p["adet"].sum()), float((p["adet"] * p["maliyet"]).sum() / p["adet"].sum())) if len(p) else None


def kurum_teknik(sembol, vturu, hist=None, ciz=True):
    """KURUM motorunun teknik ekranı (kurum/). Eski motorlardan bağımsızdır, onları değiştirmez. hist: gram altın gibi hesaplanan seriler için."""
    if not kurum_kapsar(sembol, vturu):
        st.info("Bu görünüm hisseleri, altını, gümüşü ve dolar karşılığı kriptoyu kapsıyor.")
        return
    from kurum import ekran
    yaz = st.caption if ciz else (lambda *_: None)          # ciz=False: PDF için yalnız metin, None: yalnız analiz nesnesi
    can = None if sembol in SENTETIK else ha.guvenli(lambda: canli_gun(sembol))
    ham = hist.tail(1260) if sembol in SENTETIK and hist is not None else ha.guvenli(lambda: canli_ekle(ham_fiyat(sembol), can))
    if ham is None and sembol not in SENTETIK:
        ham = ha.guvenli(lambda: ham_fiyat(sembol))        # canlı ekleme hata verirse son tabloyla sür
    if ham is not None and sembol not in SENTETIK:
        for _t, _ in ha.guvenli(lambda: kucuk_bolunmeler(ham, sembol)) or []:
            yaz(f":material/build: {pd.Timestamp(_t):%d.%m.%Y} günündeki sermaye işlemi kaynağa eksik işlenmiş; önceki fiyatlar saatlik veriye bakılarak düzeltildi.")
        _hc = ha.guvenli(lambda: kaynak_duzelt(ham, sembol))
        ham = ham if _hc is None else _hc
    if ham is None or not len(ham):
        st.warning("Teknik analiz için fiyat alınamadı; biraz sonra yeniden dene.")
        return
    if can and sembol not in SENTETIK:
        _var = {pd.Timestamp(t).date() for t in ham_fiyat(sembol).index[-6:]}
        _ek = [pd.Timestamp(t).date() for t in ham.index[-3:] if pd.Timestamp(t).date() not in _var and pd.Timestamp(t).date() < can["gun"]]
        if _ek:
            yaz(f":material/build: {_ek[-1]:%d.%m.%Y} günü Yahoo'nun günlük tablosunda eksik; dakikalık veriden tamamlandı. O günün hacmi %4–11 düşük görünebilir.")
    if sembol in ("BZ=F", "CL=F", "NG=F", "HG=F", "PL=F"):
        yaz(":material/info: Fiyat en yakın vadeli kontratındır. Kontrat aydan aya geçerken fiyat işlem olmadan sıçrayabilir; o günlerin seviyelerine temkinli bak.")
    _vf = ha.guvenli(lambda: vade_farki(ham, can, sembol))
    if _vf and ciz:
        st.warning(f"Üstteki {tr_sayi(_vf[0], 2)} yeni vadenin fiyatı; aşağıdaki karar, plan ve grafik eski vadeye göre ({tr_sayi(_vf[1], 2)}). Aşağıdaki fiyatları üstteki fiyatla kıyaslama. "
                   "Yahoo günlük tabloyu yeni vadeye geçirince kendiliğinden düzelir.", title="Vadeli kontrat değişiyor", icon=":material/sync_alt:")
    if sembol in ("SI=F", "GRAM-GUMUS"):
        yaz(":material/build: Yahoo'nun gümüş günlük tablosu işlem görmeyen kontrattan geliyor; son iki yılın mumları saatlik veriden kuruldu.")
    kiyas = MOTOR_ENDEKS[sembol.endswith(".IS")] if vturu == "hisse" else None
    endeks = ha.guvenli(lambda: canli_ekle(ham_fiyat(kiyas), canli_gun(kiyas))) if kiyas else None
    if endeks is None and kiyas:
        endeks = ha.guvenli(lambda: benchmark_yukle(kiyas))    # endekste temettü düzeltmesi yoktur: aynı seri
    from kurum.canli import sektor_endeksi
    sk = sektor_endeksi(sembol) if bist_hisse(sembol, vturu) else None
    sk = sk and ha.guvenli(lambda: (sk[1], canli_ekle(ham_fiyat(sk[0]), canli_gun(sk[0]))["Close"]))
    kip = dict(oku_canli=okuma_canli(), an_=(can or {}).get("an"), hesap=ha.guvenli(kisisel_hesap))
    if not ciz:
        return (ekran.pdf_metni if ciz is False else ekran.nesne)(sembol, ham, endeks, (ha.guvenli(_analiz_evren) or {}) if bist_hisse(sembol, vturu) else {}, sk, **kip)
    from bilanco.ekran import _fiyatlar as _uzun_gecmis
    ekran.teknik_ekrani(sembol, ham, endeks, (ha.guvenli(_analiz_evren) or {}) if bist_hisse(sembol, vturu) else {},
                        canli=lambda: ha.guvenli(lambda: canli_gun(sembol)), seans=seans_acik(sembol), sektor=sk, **kip, elde=lambda: portfoydeki(sembol), etken=(lambda: fiyat_etkenleri(sembol, f"{ham.index[-1]:%Y-%m-%d}", ham, endeks)) if vturu == "hisse" else None, gecmis=None if sembol in SENTETIK else lambda: ha.guvenli(lambda: _uzun_gecmis(sembol)[0]), ilk5=ha.guvenli(lambda: _dg.gecerli_liste(_bugun(), _siralama.son_siralama_oku(), _siralama_defteri())) if bist_hisse(sembol, vturu) else None, esitle=(_sermaye_esitle, (f"kurum_sermaye_{sembol}", f"yirmi_sermaye_{sembol}")))


def kurum_temel(sembol, vturu, fiyat):
    """KURUM motorunun temel ekranı: şirketin mali durumu, emsalleriyle. AL/SAT üretmez."""
    if vturu != "hisse":
        st.info("Temel analiz şirketin bilançosuna bakar; altın, gümüş, kripto, döviz ve endekslerin bilançosu olmaz. Bunları etkileyenler Özet'te yazıyor.")
        return
    from bilanco import ekran as yeni                        # 26.12.2026, kullanıcı isteği: bilanço, usta listeleri, sektör, enflasyon (bilanco/)
    if yeni.temel_ekrani(sembol, fiyat):
        return
    from kurum import ekran                                  # mali tablo kaynağı yanıt vermezse önceki ekran (kayıtlı Yahoo verisi)
    st.caption(":material/info: Bilanço kaynağı şu an yanıt vermiyor; kayıtlı özet gösteriliyor. Biraz sonra yeniden dene.")
    ekran.temel_ekrani(sembol, fiyat)


def trader_grafigi(a, dtum):
    """Codex-1'den alınan grafik (TradingView Lightweight Charts). Fiyat buranın güncel verisi, karar a.karar; yeni karar üretmez."""
    if not a.sembol.endswith(".IS") or not a.veri.get("yeterli"):
        return None
    import grafik_analizi
    import trader_grafik
    return trader_grafik.html(grafik_analizi.hazirla(a, dtum, benchmark_yukle("XU100.IS"), 42))


def analiz_ilk_bakis(a, dtum, sembol, para):
    """Önce karar kartı (iki karar, kanıt, alım yeri, iptal; telefonda kaydırmadan görünür), yanında grafik; altında ayrıntı
    (anlatım, iki senaryo, 6 şart, merdiven, son BOS/CHoCH), 6 bölümlü Trader koçu ve Kendi planını değerlendir.
    Yalnız Analiz nesnesini okur (analiz_ekran). Ekrana basmadan önce çelişki kilidi çalışır."""
    import analiz_ekran as _ae
    import vade_ekran as _ve
    if not ha.guvenli(lambda: _ae.celiski(a)):           # en üstte analist özeti: kısa vade al/sat, destek/direnç (tutarlı tek kaynak)
        if sembol.endswith(".IS"):                       # 20 saniyelik anlatım: borsa bilmeyen okur yalnız bunu okusa yeter
            ha.guvenli(lambda: yirmi_saniye_karti(a, dtum, sembol))
        yeni = ha.guvenli(lambda: trader_grafigi(a, dtum))
        if yeni:                                         # tek cümle karar, seviyeler ve TradingView kütüphaneli grafik
            st.iframe(yeni, height="content", alt="Etkileşimli günlük hisse grafiği")
        ay = ha.guvenli(lambda: __import__("analist_yorum").html(a, ham_fiyat(sembol))) if sembol.endswith(".IS") else None
        if ay:                                           # otomatik analist anlatımı ve plan tablosu: yalnız yorum
            with st.container(border=True):
                st.markdown(ay, unsafe_allow_html=True)
        with st.expander("Analist görünümü (TradingView gibi: Kaufman 21, 20/50/100/200 günlük ortalamalar)", expanded=False):
            ag = ha.guvenli(lambda: analist_gorunumu(a))
            if ag:
                st.iframe(ag, height=740, alt="Analist görünümü grafiği")
            else:
                st.caption("Ham fiyat alınamadı; biraz sonra yeniden dene.")
        with st.container(border=True):
            st.markdown(_ve.analist_html(a, ha.guvenli(lambda: __import__("analist_grafik").yorum(ham_fiyat(sembol), a.tarih, a.atr))),
                        unsafe_allow_html=True)
    sol, sag = st.columns([2, 3], gap="medium")
    with sol:
        if not analiz_karti(a, sembol, dtum):
            return
    with sag:
        cz, yo = _ae.grafik_cizgileri(a)
        cz = cz + (ha.guvenli(lambda: _ae.tepki_cizgileri(a)) or [])
        tum = st.toggle("Grafikte tüm çizgiler (stop, iptal, eski seviyeler, son 3 yapı kırılımı, dönüş günleri)", False,
                        key=f"tv_tum_{sembol}")
        sade_cz = ha.guvenli(lambda: _ve.grafik_sade(a))
        if tum or not sade_cz:                            # eski görünüm aynen (silinmedi)
            tv_grafik(dtum, {"atr": a.atr}, None, sembol, para, yukseklik=400, sade=True, ek_cizgi=cz, yapi_olaylari=yo,
                      donusler=_ae.donus_noktalari(a), donus_yazisi=_ae.donus_yazisi(a))
        else:                                             # analist gibi sade: 4 etiket + ortalamalar + Bollinger + son yapı kırılımı
            tv_grafik(dtum, {"atr": a.atr}, None, sembol, para, yukseklik=400, sade=True, ek_cizgi=sade_cz, yapi_olaylari=sorted(yo or [], key=lambda e: e["tarih"])[-1:],
                      donusler=[], donus_yazisi=[], bollinger=True)
            st.caption("Stop, hedef ve iptal yorumda (üstteki özet). Hepsini grafikte görmek için anahtarı aç.")
    t_kisa, t_uzun = st.tabs(["⚡ Kısa vade (1-10 gün): senaryolar", "📅 Uzun vade (haftalar-aylar)"])
    with t_kisa:                                          # özet sayfanın en üstünde; burada ayrıntı (silinmedi)
        with st.expander("Ayrıntı: puan dökümü, senaryo ağacı, koç, tepki yerleri", expanded=False):
            st.markdown(_ve.puan_html(a), unsafe_allow_html=True)
            st.markdown(_ve.kisa_html(a, endeks=ha.guvenli(lambda: __import__("analiz_motoru").naif(benchmark_yukle("XU100.IS")))),
                        unsafe_allow_html=True)
    with t_uzun:
        with st.container(border=True):
            st.markdown(_ve.uzun_analist_html(a, dtum), unsafe_allow_html=True)
        with st.expander("Ayrıntı: evre, trend şablonu, haftalık seviyeler", expanded=False):
            st.markdown(_ve.uzun_html(a, dtum), unsafe_allow_html=True)
    st.markdown("#### Anlatım")
    with st.container(border=True):
        st.markdown(_ae.ayrinti_karti_html(a), unsafe_allow_html=True)
    st.markdown("#### Trader koçu")                      # 5 satırlık özet Kısa vade sekmesinde; 6 bölüm burada, silinmedi
    with st.expander("Trader koçu: 6 bölüm (piyasa, güç, yapı, seviyeler, hacim, kurulum)", expanded=True):
        for b in _ae.koc_bolumleri(a):
            with st.container(border=True):
                st.markdown(f"**{b['baslik']}**")
                st.markdown(f"<div style='overflow-wrap:anywhere;color:#D1D5DB;font-size:.9rem'>{_e(b['metin'])}</div>",
                            unsafe_allow_html=True)
    st.markdown("#### Kendi planını değerlendir")
    with st.form("kendi_plan_formu", border=True):
        c1, c2, c3 = st.columns(3)
        g = c1.number_input("Giriş", value=float(a.risk["giris"]), step=float(a.risk["fiyat_adimi"]), format="%.2f")
        z = c2.number_input("Zarar kes", value=float(a.risk["zarar_kes"]), step=float(a.risk["fiyat_adimi"]), format="%.2f")
        h = c3.number_input("Hedef", value=float(a.risk["hedef"] or a.risk["giris"] * 1.1),
                            step=float(a.risk["fiyat_adimi"]), format="%.2f")
        gonder = st.form_submit_button("Değerlendir")
    if gonder:
        r = _ae.kendi_plani(a, g, z, h, bist=sembol.endswith(".IS"))
        for ok, m in r["maddeler"]:
            st.markdown(f"{'✅' if ok else '⚠️'} {m}")
        st.caption("Planın motorun kurallarıyla karşılaştırması. " + _ae.TAVSIYE_DEGIL)


def ozet_ekrani(kv, mk, sembol, dtum, para, vturu, flags, haber_ak):
    """Açılış ekranı (SARTNAME 5): önce tek motorun ilk bakışı ve koçu, kalanı 'Derin analiz' altında."""
    a = None
    if vturu == "hisse" and sembol.endswith(".IS"):
        a = ha.guvenli(lambda: analiz_al(sembol, kv["son_gun"], dtum))
    if a is not None:
        analiz_ilk_bakis(a, dtum, sembol, para)
        st.divider()
        if not st.toggle("Derin analiz (eski motorlar, RSI/MACD, formasyonlar: yalnız bilgi)", False, key="ozet_derin"):
            return
        st.caption("Aşağıdaki bölümler eski motorlardan gelir ve yalnız bilgidir; karar yukarıdaki analizdir.")
        eski_ozellikler_goster(sembol, dtum, para)
        st.markdown("#### Eski karar sekmesi (kanıt şeridi, trader kartı, kurumsal rapor: bilgi)")
        _guvenli(lambda: karar_sekmesi(mk, sembol, BAGLAM.get("hist"), dtum, para, vturu, flags, sembol,
                                       BAGLAM.get("endeks"), BAGLAM.get("info"), haber_ak, kv, grafik=False),
                 "Eski karar sekmesi")
    _ozet_derin(kv, mk, sembol, dtum, para, vturu, flags, haber_ak)


def eski_ozellikler_goster(sembol, dtum, para):
    """SARTNAME 6: geri getirilen eski analizler (Minervini, Wyckoff, VCP, Elder, kademeli plan, stop avı, benzer geçmiş,
    kalite notu, analist konuşması, büyük oyuncu izi, gösterge anlatımı...). Yalnız bilgi: AL/SAT üretmez."""
    import eski_ozellikler as _eo
    an = ha.guvenli(lambda: teknik_analiz(dtum)) or {}
    st.markdown("#### Geri getirilen eski analizler (bilgi, AL/SAT değil)")
    for baslik, metin in _eo.bolumler(dtum, an, sembol, para):
        st.markdown(f"**{baslik}:** {_e(metin)}", unsafe_allow_html=True)


def _ozet_derin(kv, mk, sembol, dtum, para, vturu, flags, haber_ak):
    """Açılış ekranı: grafik, net çıkarım, trendler, bölgeler; altta notlar ve flaş haberler."""
    import ozet as _oz
    kod = sembol.replace(".IS", "")
    p, nk, et = kv["yp"], kv["nk"], kv["et"]
    kisa, uzun = _oz.kisa_trend(dtum), _oz.UZUN_ESLE.get(kv["trend"], "belirsiz")
    b = _oz.bolgeler(p)
    kanitli = []
    if vturu == "hisse":
        ist = ha.guvenli(_trader.istatistik_oku) or {}
        kk = [k for k in _trader.YENI_OLAYLAR if (ist.get(k) or {}).get("kanitli")]
        kanitli = [x for x in (ha.guvenli(lambda: _trader.son_olaylar(dtum, ist, gun=5)) or []) if x["anahtar"] in kk]
    sira = ha.guvenli(lambda: _kanit.portfoy_ozeti(sembol)) if vturu == "hisse" else None
    kritik = [x for s_, x in (flags or []) if s_ == "KRİTİK"]
    notlar = _oz.notlar(kod, et, haber_ak, kanitli, sira, kritik)
    g3 = kv.get("okuma3")
    if g3:   # v3 haritası: Özet'in bölgeleri ve uzun vade etiketi buradan
        p = dict(g3["plan"])
        b = _oz.bolgeler(p)
        uzun = g3["uzun_vade"]
        sn_ = _oz.sert_hareket_notu(g3, kod, bool(et))
        if sn_:   # sert harekette not ve dış etken notları en üstte
            notlar = [sn_] + sorted(notlar, key=lambda n: 0 if "birlikte hareket" in n["metin"] else 1)
    okod = (g3 or kv.get("okuma") or {}).get("kod")
    if okod == "kirilim_asagi" and (g3 or {}).get("kirilim_tur") == "direnc_donusu":   # PLAN.md 42: yalnız metin
        okod = "direnc_donusu"
    c = _oz.cikarim(nk, kisa, uzun, b, notlar, okod)
    pk = ha.guvenli(lambda: _pk.plan_karti(dtum, g=g3)) if g3 else None
    if pk:   # dört durumlu plan kartı (PLAN.md 28): üst kart onun başlığını taşır, çelişki olmaz
        km = _pk.kart_metni(pk, st.session_state.get("hesap_lot"), _json_oku(Path(__file__).with_name("olcum") / "sonuclar"
                                                                            / _pk.SONUC_JSON), sira)
        c = {"baslik": km["baslik"], "metin": km["ana"], "renk": km["renk"]}
        if pk["plan"]:   # grafik kartın sayılarını çizer
            pp = pk["plan"]
            p = dict(p, alim_alt=pp["bolge"][0] if pk["durum"] != 3 else None, alim_ust=pp["bolge"][1] if pk["durum"] != 3 else None,
                     stop=pp["stop"], hedef1=pp["tp1"], hedef2=pp.get("tp2"), kirilim=pp["giris"] if pk["durum"] == 3 else None)
            if pk["durum"] == 3:
                p.update(alim_alt=pp["giris"], alim_ust=pp["giris"])

    ip = ha.guvenli(lambda: islem_plani_onbellek(sembol, kv["son_gun"], dtum, sembol.endswith(".IS") and vturu == "hisse",
                                                  (haber_ak or {}).get("ton", 0) or 0))
    if ip:   # işlem planı motoru v2 (PLAN.md 29): kısa ve uzun vade ayrı kart, analist anlatımı
        ozet_v2_ust(ip, kv, sembol, dtum, para, kisa, uzun, sira)
    else:
        sol, sag = st.columns([3, 2], gap="medium")
        with sol:
            olaylar = {k: v["tarihler"] for k, v in (kv["py_ist"] or {}).items()}
            ta = ha.guvenli(lambda: trader_onbellek(sembol, kv["son_gun"], dtum))
            alim_ad = ({1: "ALIM", 2: "BEKLEME BANDI", 3: "KIRILIM (AL)"}.get(pk["durum"], "GÜÇLÜ DESTEK") if pk
                       else ("GÜÇLÜ DESTEK" if g3 else "ALIM"))
            h_ad = ("TP1", "TP2") if pk and pk["plan"] else ("SATIŞ", "KIRILIRSA HEDEF")
            cz = dict(p, hedef_ad=h_ad[0], hedef2_ad=h_ad[1], alim_ad=alim_ad) if p.get("alim_ust") is not None else {k: p.get(k) for k in ("kirilim", "atr", "durak_ust")}
            ayrinti = st.toggle("Grafikte ayrıntı", False, key="grafik_ayrinti",
                                help="Kapalıyken yalnızca güçlü destek, ilk durak, satış, kırılırsa hedef, zarar kes ve 20/50/200 "
                                     "günlük ortalamalar çizilir. Açınca Bollinger, 100 günlük ortalama, trend çizgileri, izler ve pivot da gelir.")
            tv_grafik(dtum, cz, olaylar if ayrinti else None, sembol, para, ta=(ta or {}).get("grafik") if ayrinti else None,
                      yukseklik=330, sade=not ayrinti)
        with sag:
            renk = {"poz": UI["poz"], "neg": UI["neg"], "turuncu": "#F59E0B"}.get(c["renk"], "#A5B4FC")
            with st.container(border=True):
                st.markdown(f"<div style='font-size:1.7rem;font-weight:700;color:{renk};line-height:1.2'>{_e(c['baslik'])}</div>"
                            f"<div style='color:#D1D5DB;margin-top:6px'>{_e(c['metin'])}</div>", unsafe_allow_html=True)
                with st.container(horizontal=True, gap="small"):
                    for ad, y in (("Kısa vade", kisa), ("Uzun vade", uzun)):
                        st.badge(f"{ad}: {_oz.UZUN_AD.get(y, _oz.YON_AD.get(y, y))}",
                                 icon={"yukarı": ":material/arrow_upward:", "aşağı": ":material/arrow_downward:",
                                       "yukarı ama bozuluyor": ":material/trending_down:"}.get(y, ":material/arrow_forward:"),
                                 color={"yukarı": "green", "aşağı": "red", "yukarı ama bozuluyor": "orange"}.get(y, "gray"))
            if g3:
                hr = _oz.harita_v3(g3, v3_gecti())
            if pk:
                plan_kutusu(km)
            elif g3:
                rk_ = {"poz": UI["poz"], "neg": UI["neg"], "turuncu": "#F59E0B", "gri": "#9CA3AF"}
                with st.container(border=True):
                    for et_, deg_, rk in hr["satirlar"]:
                        st.markdown(f"<div style='display:flex;justify-content:space-between;align-items:baseline;padding:3px 0'>"
                                    f"<span style='color:#9CA3AF'>{_e(et_)}</span><span class='mono' style='font-size:1.1rem;"
                                    f"font-weight:600;color:{rk_[rk]}'>{_e(deg_)}</span></div>", unsafe_allow_html=True)
                    if hr["rr_uyari"]:
                        st.warning(hr["rr_uyari"])
        if g3:
            okuma_karti_v3(g3, hr, plan_var=bool(pk))
        else:
            _okuma_v1_kutusu(kv, b, sag)
    n1, n2 = st.columns([1, 1], gap="medium")
    with n1:
        with st.container(border=True):
            st.markdown("**Notlar**")
            if notlar:
                for n in notlar:
                    st.markdown(_not_satiri(n))
            else:
                st.caption("Şu an öne çıkan bir uyarı yok.")
    with n2:
        with st.container(border=True):
            st.markdown("**Flaş haberler**")
            flas_haberler(haber_ak, et)


@st.cache_data(ttl=900, show_spinner="İşlem planı hesaplanıyor...")
def islem_plani_onbellek(sembol, son_gun, dtum, bist, haber_ton=0):
    """Kısa ve uzun vade kartları + analist anlatımı (islem_plani.py)."""
    import islem_plani as _ip
    tc = ha.guvenli(lambda: trend_cizgileri(dtum))
    har = _ip.ortak_harita(dtum, tc)                      # iki vade ve anlatım tek seviye listesi
    kh = _ip.plan_hesapla(dtum, tc, _ip.KISA, bist=bist, sembol=sembol, harita=har)
    uh = _ip.plan_hesapla(dtum, tc, _ip.UZUN, bist=bist, sembol=sembol, harita=har)
    k, u = _ip.kart(kh, dtum, bist, sembol), _ip.kart(uh, dtum, bist, sembol)
    k_ham = k                                            # VİOP ekranı ham kartı kullanır (açığa satış dahil)
    k = _ip.spot_gorunumu(k, _ens.profil(sembol))       # spot grafikte VİOP açığa satış yönlendirmesi yok (PLAN.md 37)
    u["haftalik_yapi"], u["weinstein"] = _ip.haftalik_yapi(dtum), _ip.weinstein(dtum)
    endeks = ha.guvenli(lambda: benchmark_yukle("XU100.IS" if sembol.endswith(".IS") else "^GSPC"))
    ton = "olumsuz" if haber_ton <= -1.5 else "olumlu" if haber_ton >= 1.5 else "nötr"
    an = _ip.analist_anlatimi(dtum, k, u, kh, uh, _ip.baglam_satiri(endeks, sembol, ton))
    return {"kisa": k, "uzun": u, "anlatim": an, "kisa_ham": k_ham, "harita_k": kh, "harita_u": uh}


VADE_BASLIK = {"kisa": "KISA VADE · 1–5 GÜN", "uzun": "UZUN VADE · HAFTALAR–AYLAR"}


@st.cache_data(ttl=900, show_spinner=False)
def yapi_onbellek(sembol, son_gun, dtum):
    """Yapı motoru okuması (PLAN.md 37B; son kapanmış muma kadar)."""
    import yapi_motoru as _ym
    return _ym.oku(dtum, bist=_ens.tur(sembol) == "bist_spot")


def karar_kutulari(ip, sembol, dtum, ist=None):
    """İki vadenin dört durumlu kararı (karar_dili) + veri zaman satırı. Plan son kapanmış mumla kurulur; kesinleşmemiş
    günün satırı (main'de st.session_state['_canli']) yalnızca senaryo geçerlilik denetimine girer (PLAN.md 37)."""
    import gecerlilik as _gec
    import islem_plani as _ip
    import karar_dili as _kd
    can = st.session_state.get("_canli") or {}
    canli = can.get("satir") if can.get("sembol") == sembol else None
    import yapi_motoru as _ym
    pr = _ens.profil(sembol)
    vd = _ens.veri_durumu(dtum, sembol)
    gun = dtum.index[-1] if len(dtum) else None
    out = {"zaman": _ens.zaman_satiri(dtum, canli, sembol) + f" · {pr.ad}: {pr.seans}"}
    # PLAN.md 39: tek yapı kaynağı (yapı motoru, tamamlanmış haftalar), rejim, piyasa ışığı, kayıp freni
    y = ha.guvenli(lambda: yapi_onbellek(sembol, gun, dtum)) if vd["tamam"] else None
    rj = _kd.rejim_oku(dtum)
    pi = _kd.piyasa_oku(piyasa_kapali()) if pr.tur == "bist_spot" else None
    fr = kayip_freni()
    for v in ("kisa", "uzun"):
        k = ip[v]
        g = _gec.denetle(k, canli, gun)
        out[v] = _kd.karar(k, pr, vd, g, uzun=ip["uzun"] if v == "kisa" else None, yapi=y,
                           olcum=_ip.olcum_cumlesi(v, k["durum"], ist), rejim=rj, piyasa=pi,
                           fren=fr if v == "kisa" else None)
    out["kisa"]["yapi"] = _ym.panel_satiri(y, _json_oku(Path(__file__).with_name("olcum") / "sonuclar" / _ym.SONUC_JSON),
                                           pr.tur)
    if pr.tur == "bist_spot":                              # PLAN.md 40: Bugün ↔ Özet farkı adıyla
        import bugun as _bg
        out["kisa"]["tarama"] = _kd.tarama_notu(ha.guvenli(_bg.ozet_oku), sembol, gun)
    return out


def piyasa_kapali():
    """XU100'ün kapanmış mumları (piyasa ışığı; tarayıcı ve Bugün sayfasıyla aynı ışık). Alınamazsa None."""
    xu = ha.guvenli(lambda: benchmark_yukle("XU100.IS"))
    if xu is None or not len(xu):
        return None
    k, _ = _ens.kapali_mumlar(xu, "XU100.IS")
    return k


def kisisel_hesap():
    """Teknik, Araçlar > Risk ve VİOP'un okuduğu işlem günlüğü özeti: {acik, fren, kapanan, uyari, coz} (risk.gunluk.hesap). Kişisel veri: global önbelleğe girmez,
    oturumda 2 dk tutulur; günlük kaydedilince ya da veriler silinince hemen yenilenir."""
    import time
    from risk import gunluk as _gn
    on = st.session_state.get("_kisisel_hesap")
    if on and time.time() - on[0] < 120:
        return on[1]
    df, uyari = _gn.oku_ekran()
    h = dict(_gn.hesap(df, _ara.coz), uyari=uyari)
    st.session_state["_kisisel_hesap"] = (time.time(), h)
    return h


def kayip_freni():
    """İşlem günlüğünden kayıp freni (risk.gunluk.koruma). Kişisel veri: global önbelleğe girmez, oturumda 2 dk tutulur."""
    import time
    from risk import gunluk as _gn
    on = st.session_state.get("_kayip_freni")
    if on and time.time() - on[0] < 120:
        return on[1]
    df = ha.guvenli(lambda: _gn.oku_ekran()[0])
    fr = _gn.koruma(df)
    st.session_state["_kayip_freni"] = (time.time(), fr)
    return fr


def harita_ust(kd_etiket, alt_etiket=None, ilk5=None, buyuk="1.45rem"):
    """Gösterim önceliği (yeni sinyal değil): testi geçmeyen plan "harita" olarak altta, ana başlık değil.
    ilk5: bugun.ilk5_karti() (yalnız uzun vade); yoksa ana başlık "Harita, işlem önerisi değil"."""
    sar = "overflow-wrap:anywhere;white-space:normal"
    alt = (f"<div style='color:#9CA3AF;font-size:.85rem;{sar}'>Harita okuması (plan testte geçmedi, RAPOR_28): "
           f"<b style='color:#D1D5DB'>{_e(kd_etiket)}</b>"
           + (f" · plan türü: {_e(alt_etiket)}" if alt_etiket else "") + "</div>")
    if ilk5:
        return (f"<div style='font-size:{buyuk};font-weight:700;color:{UI['poz']};line-height:1.2;{sar}'>"
                f"★ {_e(ilk5['baslik'])}</div>"
                f"<div style='color:#D1FAE5;font-size:.85rem;{sar}'>{_e(ilk5['durum'])}</div>"
                f"<div style='color:#FCD34D;font-size:.8rem;margin-bottom:4px;{sar}'>{_e(ilk5['kanit'])}</div>" + alt)
    return (f"<div style='font-size:{buyuk};font-weight:700;color:#A5B4FC;line-height:1.2;{sar}'>"
            f"{_e(_bg.HARITA_BASLIK)}</div>" + alt)


def karar_ozeti(kd, baslik, ilk5=None):
    """Sağ üst kutuda bir vadenin özeti, sabit sırayla (PLAN.md 39, karar_dili.cikti): durum, piyasa ve yapı,
    plan / şartlar, neden işlem yok / kural notu. Kısa vade her zaman "harita" başlığıyla; uzun vade, hisse aylık
    ilk 5'teyse o başlıkla (ilk5: bugun.ilk5_karti), plan altta harita olarak; seviyeler değişmez."""
    import karar_dili as _kd
    rk = {"poz": UI["poz"], "neg": UI["neg"], "turuncu": "#F59E0B"}.get(kd.get("renk"), "#A5B4FC")
    bol = _kd.cikti(kd)
    sar = "overflow-wrap:anywhere;white-space:normal"
    alt_et = kd["alt_etiket"] if kd.get("plan_goster") and kd.get("alt_etiket") else None
    html = f"<div style='color:#9CA3AF;font-size:.78rem;margin-top:4px'>{_e(baslik)}</div>"
    if kd.get("vade") == "kisa" or ilk5:
        html += harita_ust(kd.get("etiket", ""), alt_et, ilk5 if kd.get("vade") != "kisa" else None)
    else:
        html += (f"<div style='font-size:1.45rem;font-weight:700;color:{rk};line-height:1.2;{sar}'>{_e(kd.get('etiket', ''))}"
                 + (f"<span style='color:#9CA3AF;font-size:.8rem;font-weight:400'> · plan türü: {_e(alt_et)}</span>"
                    if alt_et else "") + "</div>")
    renk = {1: "#9CA3AF", 2: "#D1D5DB", 3: "#FCD34D"}
    for i, (b, satirlar) in enumerate(bol[1:], 1):
        html += (f"<div style='color:#6B7280;font-size:.7rem;letter-spacing:.04em;margin-top:5px'>{_e(b.replace('i', 'İ').upper())}</div>"
                 + "".join(f"<div style='color:{renk[i] if not (i == 3 and j > 0) else '#D1D5DB'};font-size:"
                           f"{'.82rem' if i == 1 else '.88rem'};{sar}'>{_e(x)}</div>" for j, x in enumerate(satirlar)))
    if kd.get("plan_goster") and kd.get("olcum"):
        html += f"<div style='color:#9CA3AF;font-size:.75rem;margin-top:3px;{sar}'>{_e(kd['olcum'])}</div>"
    st.markdown(html + "<div style='margin-bottom:6px'></div>", unsafe_allow_html=True)


def ozet_v2_ust(ip, kv, sembol, dtum, para, kisa, uzun, sira):
    """Grafik (seçili vadenin çizgileri) + iki vade durumu; altında yan yana iki kart ve analist anlatımı."""
    import islem_plani as _ip
    import ozet as _oz
    ist = _json_oku(Path(__file__).with_name("olcum") / "sonuclar" / _ip.SONUC_JSON)
    uyari = _ip.kanitli_uyari(ip["kisa"], sira)           # kanıtlı bilgi ölçülmemiş önerinin önünde
    kd = karar_kutulari(ip, sembol, dtum, ist)             # grafik, sağ kutu ve kartlar aynı karardan
    # anlatım ekrandaki kartla aynı şeyi söylesin: karar katmanı planı gizlediyse anlatım da plansız (PLAN.md 43)
    gk = {v: ip[v] if kd[v]["plan_goster"] else dict(ip[v], plan=None) for v in ("kisa", "uzun")}
    an = ha.guvenli(lambda: _ip.analist_anlatimi(dtum, gk["kisa"], gk["uzun"], ip.get("harita_k"), ip.get("harita_u"),
                                                 ip["anlatim"].get("baglam"), sira)) or ip["anlatim"]
    # aylık ilk-5 başlığı: Bugün sayfasıyla aynı liste ve kesin / önizleme kuralı (degisim.gecerli_liste)
    i5k = (ha.guvenli(lambda: _bg.ilk5_karti(sembol, _dg.gecerli_liste(_bugun(), _siralama.son_siralama_oku(),
                                                                       _siralama_defteri())))
           if _ens.tur(sembol) == "bist_spot" else None)
    sol, sag = st.columns([3, 2], gap="medium")
    with sol:
        olaylar = {k: v["tarihler"] for k, v in (kv["py_ist"] or {}).items()}
        ta = ha.guvenli(lambda: trader_onbellek(sembol, kv["son_gun"], dtum))
        with st.container(horizontal=True, gap="small", vertical_alignment="center"):
            vs = st.segmented_control("Grafikte plan", ["Kısa vade", "Uzun vade"], default="Kısa vade", key="grafik_vade",
                                      label_visibility="collapsed") or "Kısa vade"
            ayrinti = st.toggle("Grafikte ayrıntı", False, key="grafik_ayrinti",
                                help="Kapalıyken yalnızca seçili vadenin bandı, zarar kes, TP1, TP2 ve 20/50/200 günlük "
                                     "ortalamalar çizilir. Açınca Bollinger, 100 günlük ortalama, trend çizgileri, izler ve pivot da gelir.")
        kk = ip["kisa"] if vs == "Kısa vade" else ip["uzun"]
        kdv = kd["kisa" if vs == "Kısa vade" else "uzun"]      # grafik çizgileri kutunun gösterdiği plandan (PLAN.md 39)
        tv_grafik(dtum, {"atr": kk["atr"]}, olaylar if ayrinti else None, sembol, para,
                  ta=(ta or {}).get("grafik") if ayrinti else None, yukseklik=330, sade=not ayrinti,
                  ek_cizgi=_ip.grafik_cizgileri(kk if kdv["plan_goster"] else dict(kk, plan=None),
                                                (an.get("seviye") or {}).get("kisa" if vs == "Kısa vade" else "uzun")))
    with sag:
        with st.container(border=True):
            if uyari:
                st.markdown(f":green[:material/verified:] **{_e(uyari)}**")
            st.caption(kd["zaman"])
            for v in ("kisa", "uzun"):
                karar_ozeti(dict(kd[v], vade=v), VADE_BASLIK[v], i5k if v == "uzun" else None)
            with st.container(horizontal=True, gap="small"):
                for ad, y in (("Kısa vade", ip["kisa"]["yon"]), ("Uzun vade", ip["uzun"]["yon"])):
                    st.badge(f"{ad}: {_oz.UZUN_AD.get(y, _oz.YON_AD.get(y, y))}",
                             icon={"yukarı": ":material/arrow_upward:", "aşağı": ":material/arrow_downward:",
                                   "yukarı ama bozuluyor": ":material/trending_down:"}.get(y, ":material/arrow_forward:"),
                             color={"yukarı": "green", "aşağı": "red", "yukarı ama bozuluyor": "orange"}.get(y, "gray"))
            for u_ in ip["kisa"]["uyarilar"]:
                st.markdown(f":orange[:material/warning:] {_e(u_)}")
        st.session_state.setdefault("hesap_lot", 0)
        st.number_input("Sermaye (lot hesabı için)", min_value=0, step=10_000, key="hesap_lot",
                        help="Girersen her kartta lot, zarar keste kayıp ve TP1'de kazanç (masraf dahil, Araçlar → Risk "
                             "ile aynı hesap) yazılır.")
        risk_sec = st.segmented_control("Bir işlemde kasadan en çok", list(OZ_RISK), key="hesap_risk",
                                        default="Varsayılan") or "Varsayılan"
        st.caption("Varsayılan: kısa vade %0,5, uzun vade %1. Üst sınır %1.")
    hesap = st.session_state.get("hesap_lot") or 0
    tur = _ens.tur(sembol)
    kasa = {"bist": tur == "bist_spot", "para": "TL" if para in ("₺", "TL", "TRY") else (para or "").strip(),
          "sembol": sembol if tur == "bist_spot" else None, "kesirli": tur == "kripto", "risk": OZ_RISK[risk_sec]}
    k1, k2 = st.columns(2, gap="medium")
    with k1:
        vade_karti(ip["kisa"], ist, hesap, sira, kd["kisa"], kasa)
    with k2:
        vade_karti(ip["uzun"], ist, hesap, sira, kd["uzun"], kasa, i5k)
    if tur == "bist_spot":                                  # ölçüm yalnız BIST likit-50'de yapıldı (RAPOR_34)
        seviye_bolumu(gk["kisa"], ip.get("harita_k"), kd["kisa"].get("piyasa"))
    el = ip["anlatim"].get("elinde") or _ip.elinde_ortak(ip["kisa"], ip["uzun"])
    elinde_kutusu(([i5k["elinde"]] if i5k else []) + list(el))   # aylık kuralla alan için "Azalt" değil, kuralın çıkışı
    analist_bolumu(an, uyari)


def seviye_bolumu(k, ham, piyasa):
    """PLAN.md 44: dört satır (tepki bölgesi / harita seviyesi, iyi fiyat mı, kırılırsa sıradaki hedef, iptal); her satırda
    ölçülen oran ve sahte seviyenin oranı (RAPOR_34). AL sinyali değildir; karar kutusu bunu okumaz."""
    import seviye_ozeti as _so
    if not ham:
        return
    h = ha.guvenli(lambda: _so.hesapla(k, ham, piyasa))
    if not h:
        return
    with st.container(border=True):
        st.markdown("<div style='color:#9CA3AF;font-size:.8rem'>SEVİYELER · ÖLÇÜMLE (RAPOR_34)</div>",
                    unsafe_allow_html=True)
        rk = {0: "#A5B4FC", 1: UI["poz"] if h["iyi"] else "#9CA3AF", 2: "#F59E0B", 3: UI["neg"]}
        st.markdown("".join(f"<div style='padding:4px 0'><span style='color:{rk[i]};font-weight:600'>{_e(b)}:</span> "
                            f"{_e(v).replace(' · ', '<br>')}<div style='color:#9CA3AF;font-size:.8rem'>{_e(o)}</div></div>"
                            for i, (b, v, o) in enumerate(_so.satirlar(h))), unsafe_allow_html=True)
        st.caption("Bu bölüm al / sat sinyali değildir; seviyelerin ölçümle ne kadar tuttuğunu gösterir. "
                   "Yatırım tavsiyesi değildir.")


def elinde_kutusu(satirlar):
    """'Elinde varsa' tek yerde, amaca göre (iki kart birbiriyle çelişmesin)."""
    with st.container(border=True):
        st.markdown("<div style='color:#9CA3AF;font-size:.78rem'>ELİNDE VARSA (ölçülmedi)</div>"
                    + "".join(f"<div style='color:#E5E7EB;padding:2px 0'><b>{_e(a)}:</b> {_e(b)}</div>" for a, b in satirlar),
                    unsafe_allow_html=True)


OZ_RISK = {"Varsayılan": None, "%0,25": 0.0025, "%0,5": 0.005, "%1": 0.01}


def vade_karti(k, ist, hesap=0, sira=None, kd=None, kasa=None, ilk5=None):
    """Bir vadenin kartı: 4 ana madde + fikrimi değiştirecek şey · elinde varsa · lot. kd: karar_dili.karar() (dört
    durum; plan geçersiz / düşük kalite / veri yetersizse plan satırları gösterilmez). kasa: kasa riski ayarı
    {bist, para, sembol, kesirli, risk (None = vadenin varsayılanı)} (PLAN.md 38). Başlık: kısa vade "harita";
    uzun vade, hisse aylık ilk 5'teyse (ilk5: bugun.ilk5_karti) o bilgi, plan altta harita (yalnız gösterim)."""
    import islem_plani as _ip
    import karar_dili as _kd
    import ozet as _oz
    m, p = k["metin"], k["plan"]
    if kd is not None and not kd["plan_goster"]:
        p = None
    rk = {"poz": UI["poz"], "neg": UI["neg"], "turuncu": "#F59E0B"}.get(_kd.RENK[kd["durum"]] if kd else k["renk"], "#A5B4FC")
    sat = k["durum"] == "aciga_satis"
    satir = [("Durum", m["ozet"]), ("Satış yeri ve şartı" if sat else "Alım yeri ve şartı", m["alim"]),
             ("Hedef", m["hedef"] + (f" · {m['hedef2']}" if m.get("hedef2") else "")), ("Zarar kes / iptal", m["zarar"])]
    if kd is not None:
        dur = (f"{m['ozet']} {kd['neden']}" if kd["durum"] == "teyit" and kd["neden"] and m.get("ozet")
               else kd["neden"] or m["ozet"])            # teyitte planın açıklaması kalır, not eklenir (PLAN.md 39)
        satir = [("Durum", dur), ("Tetikleyici (giriş şartı)", kd["giris"]),
                 ("Zarar kes / geçersizlik", kd["gecersizlik"]), ("Hedefler ve R/Ö", _kd.hedef_satiri(kd))]
    if k.get("olasilik") is not None and p is not None:
        gun = _ip.KISA["tetik"] if k["vade"] == "kisa" else _ip.UZUN["tetik"]
        bant = p.get("bant") or (None, None)
        icinde = bant[1] is not None and k.get("fiyat") is not None and k["fiyat"] <= bant[1]   # PLAN.md 40: "%100" değil
        satir[1] = (satir[1][0], satir[1][1] + (" Fiyat şu an bandın içinde." if icinde else
                                               f" {gun} iş gününde banda gelme olasılığı: %{round(100 * k['olasilik'])} "
                                               "(hissenin son 2 yılı)."))
    ek = [("Fikrimi değiştirecek şey", k["fikir"])]      # elinde varsa: kartların altında tek kutu
    ks = k.get("kirilim_secenek")
    if ks:
        ek.append(("Alt seçenek – KIRILIMDA AL" + (" (yalnız izleme: kart Uzak Dur diyor)" if k["durum"] == "uzak_dur" else ""), _ip.kirilim_secenek_metni(ks).replace("Kırılımda al: ", "")))
    if p and hesap:
        ka = kasa or {}
        r_ = ka.get("risk") or k.get("risk_orani") or _kd.VARSAYILAN_RISK[k["vade"]]
        sari = bool(kd and (kd.get("piyasa") or {}).get("durum") == "sari")     # tarayıcının "yarım boyut"u
        if sari:
            r_ = r_ / 2
        kr = ha.guvenli(lambda: _kd.kasa_riski(p, hesap, r_, bist=ka.get("bist", True), para=ka.get("para", "TL"),
                                               sembol=ka.get("sembol"), kesirli=ka.get("kesirli", False)))
        if kr:
            ek.append(("Lot ve kasa riski", kr["metin"] + (" Piyasa ışığı sarı: risk yarıya indirildi." if sari else "")))
    bilgi = []
    if k.get("tepki"):
        t = k["tepki"]
        bilgi.append(f"Tepki alımı {_oz._f(t['bant'][0])} – {_oz._f(t['bant'][1])}: "
                     + (f"risk/ödül 1 : {_oz._o(t['rr'])} → " + ("zayıf risk/ödül, işlem önerilmez." if t["rr"] < _ip.RR_MIN else "oran yeterli ama kartın alım şartı oluşmadı (Durum satırı), işlem önerilmez.") if t["rr"] is not None
                        else "1–2 ATR içinde hedef yok → işlem önerilmez."))
    if k.get("direnc_listesi"):
        bilgi.append("Dirençler (iki vade aynı liste): " + " · ".join(
            z + ((" " + r if isinstance(r, str) else " kırılan destek, artık direnç") if r else " güçlü" if g else " zayıf ara durak")
            for z, g, r in k["direnc_listesi"][:4]))
    if k["vade"] == "uzun":
        w = {1: "1 (taban)", 2: "2 (yükseliş)", 3: "3 (tepe)", 4: "4 (düşüş)"}.get(k.get("weinstein"), "—")
        bilgi.append(f"Yapı (haftalık): {kd['htf_ad'] if kd and kd.get('htf_ad') else k.get('haftalik_yapi', '—')} · "
                     f"Weinstein evresi {w}")
    ust = []                                             # kanıtlı bilgi en üstte
    uy = _ip.kanitli_uyari(k, sira)
    if uy:
        ust.append(f"<div style='background:#064E3B;color:#D1FAE5;border-radius:6px;padding:6px 8px;margin-bottom:6px;"
                   f"font-weight:600'>✔ {_e(uy)}</div>")
    elif k["vade"] == "uzun" and sira and sira.get("sira") is not None and not ilk5:
        ilk5 = sira["sira"] <= sira.get("ilk_n", 5)
        ust.append(f"<div style='color:#A7F3D0;font-size:.85rem;margin-bottom:4px'>{'★ ' if ilk5 else ''}Aylık güç sırası: "
                   f"{sira['liste_n']} hisse içinde {sira['sira']}. (ilk {sira.get('ilk_n', 5)} alınır; testte tutan tek alım "
                   "kuralı)</div>")
    with st.container(border=True):
        etiket = kd["etiket"] if kd else k["ad"]
        harita = k["vade"] == "kisa" or bool(ilk5)
        st.markdown(f"<div style='color:#9CA3AF;font-size:.78rem'>{VADE_BASLIK[k['vade']]}</div>"
                    + "".join(ust)
                    + ("<div style='margin-bottom:6px'>" + harita_ust(etiket, k["ad"] if kd and kd["plan_goster"] else None,
                                                                      ilk5, buyuk="1.3rem") + "</div>"
                       if harita else
                       f"<div style='font-size:1.3rem;font-weight:700;color:{rk};margin-bottom:6px'>{_e(etiket)}"
                       + (f"<span style='color:#9CA3AF;font-size:.8rem;font-weight:400'> · plan türü: {_e(k['ad'])}</span>"
                          if kd and kd["plan_goster"] else "") + "</div>")
                    + "".join(f"<div style='padding:3px 0'><span style='color:#9CA3AF;font-size:.8rem'>{i}) {_e(a)}</span>"
                              f"<div style='color:#E5E7EB'>{_e(b)}</div></div>" for i, (a, b) in enumerate(satir, 1))
                    + "<div style='border-top:1px solid #1F2937;margin-top:6px;padding-top:6px'>"
                    + "".join(f"<div style='color:#D1D5DB;font-size:.9rem'><b>{_e(a)}:</b> {_e(b)}</div>" for a, b in ek)
                    + "</div>"
                    + "".join(f"<div style='color:#9CA3AF;font-size:.82rem;margin-top:3px'>{_e(b)}</div>" for b in bilgi),
                    unsafe_allow_html=True)
        if kd is not None:
            st.markdown(f"<div style='color:#FCD34D;font-size:.85rem;margin-top:4px'>{_e(kd['kural'])}</div>",
                        unsafe_allow_html=True)
        st.caption(_ip.olcum_cumlesi(k["vade"], k["durum"], ist) + " 13.12.2026 düzeltmeleri (tek seviye listesi, "
                   "dönüş mumu tetiği, kırılan desteğin geri testi) ölçülmedi. Fikrimi değiştirecek şey ve lot ölçülmedi. "
                   "Yatırım tavsiyesi değildir.")


def analist_bolumu(an, uyari=None):
    """YouTube analisti tarzı anlatım: giriş, kısa vadeci ve uzun vadeci için senaryolar, özet, bağlam. uyari: kanıtlı
    kural uyarısı (kısa vadeci bölümünün en üstünde)."""
    with st.container(border=True):
        st.markdown(f"<div style='color:#9CA3AF;font-size:.8rem'>ANALİST ANLATIMI</div>"
                    f"<div style='color:#E5E7EB;margin:4px 0 6px'>{_e(an['giris'])}</div>", unsafe_allow_html=True)
        a1, a2 = st.columns(2, gap="medium")
        for col, ad, v in ((a1, "Kısa vadeci için", "kisa"), (a2, "Uzun vadeci için", "uzun")):
            with col:
                renk = {"Yukarı": UI["poz"], "Aşağı": UI["neg"], "Ben": "#A5B4FC", "Fikir": "#F59E0B"}
                st.markdown(f"**{ad}**")
                if v == "kisa" and uyari:
                    st.markdown(f":green[:material/verified:] {_e(uyari)}")
                st.markdown("".join(f"<div style='padding:3px 0'><span style='color:"
                                    f"{next((r for k_, r in renk.items() if b.startswith(k_) or b.endswith(k_)), '#9CA3AF')};font-weight:600'>"
                                    f"{_e(b)}:</span> {_e(c)}</div>" for b, c in an[v]["senaryolar"])
                            + (f"<div style='color:#D1D5DB;margin-top:6px;font-style:italic'>{_e(an[v]['ozet'])}</div>"
                               if an[v].get("ozet") else ""),
                            unsafe_allow_html=True)
        if an.get("baglam"):
            st.caption(an["baglam"])
        st.caption(an["not"])


def plan_kutusu(km):
    """Plan kartının sayıları, 'fikrimi değiştirecek şey', 'elinde varsa', aylık sıra ve ölçüm bilgisi."""
    with st.container(border=True):
        for et_, deg_ in km["satirlar"]:
            rk = {"Zarar kes": UI["neg"], "TP1": "#F59E0B", "TP2": "#F59E0B"}.get(et_, "#E5E7EB")
            st.markdown(f"<div style='display:flex;justify-content:space-between;align-items:baseline;padding:2px 0'>"
                        f"<span style='color:#9CA3AF'>{_e(et_)}</span><span class='mono' style='font-size:1.05rem;"
                        f"font-weight:600;color:{rk}'>{_e(deg_)}</span></div>", unsafe_allow_html=True)
        st.markdown(f"<div style='margin-top:8px;color:#D1D5DB'><b>Fikrimi değiştirecek şey:</b> {_e(km['fikir'])}</div>"
                    f"<div style='color:#D1D5DB'><b>Elinde varsa:</b> {_e(km['elinde'][0])}. {_e(km['elinde'][1])}</div>"
                    + (f"<div style='color:#D1D5DB'><b>Aylık güç sırası:</b> {_e(km['sira'])}</div>" if km["sira"] else ""),
                    unsafe_allow_html=True)
        st.caption(km["olcum"] + " 'Fikrimi değiştirecek şey', 'Elinde varsa' ve lot ölçülmedi. Yatırım tavsiyesi değildir.")
        st.session_state.setdefault("hesap_lot", 0)
        st.number_input("Hesap büyüklüğü (lot için)", min_value=0, step=10_000,
                        key="hesap_lot", help="Girersen lot, hesabın %1'i riske girecek şekilde hesaplanır: "
                                              "hesap × %1 / (giriş − zarar kes).")


def v3_gecti():
    """RAPOR_26 (PLAN.md 27) sonucu: True ise kart 'alım düşünülebilir' der; yoksa harita."""
    j = _json_oku(Path(__file__).with_name("olcum") / "sonuclar" / "grafik_okuma_v3_istatistik.json") or {}
    return bool(j.get("gecti"))


def okuma_karti_v3(g, hr, plan_var=False):
    """Grafik okuması v3: tek cümle, ortalama durumu, momentum ve hacim, senaryolar."""
    renk = {"Yukarı": UI["poz"], "Kırılım": "#F59E0B", "Aşağı": UI["neg"], "Tepki": "#A5B4FC",
            "Sahte kırılım": "#F59E0B", "Haftalık": "#9CA3AF"}
    sen = "".join(f"<div style='padding:4px 0'><span style='color:{renk.get(e, '#9CA3AF')};font-weight:600;display:inline-block;"
                  f"min-width:110px'>{_e(e)}</span>{_e(m)}</div>" for e, m in g["senaryolar"]
                  if not (plan_var and e in ("Tepki", "Yukarı")))   # alım planı yukarıdaki kartta, tek plan
    with st.container(border=True):
        st.markdown(f"<div style='color:#9CA3AF;font-size:.8rem'>GRAFİK OKUMASI · HARİTA</div>"
                    f"<div style='font-size:1.05rem;font-weight:600;margin:4px 0 8px'>{_e(hr['ne'])}</div>"
                    f"<div style='color:#D1D5DB'>• {_e(g['durum'])}</div>"
                    + (f"<div style='color:#D1D5DB'>• {_e(g['momentum_hacim'])}</div>" if g.get("momentum_hacim") else "")
                    + f"<div style='margin-top:8px'>{sen}</div>", unsafe_allow_html=True)
        import senaryo as _sn
        st.caption("Güçlü destek: birkaç kez dönüş yapılmış ya da birden çok çizginin (ortalama, eski tepe/dip, yuvarlak sayı, "
                   "haftalık seviye) üst üste geldiği yer. 'Günlük kapanış' = günün son fiyatı. "
                   + (_sn.v3_cumlesi(_sn.gecmis_oku(_sn.GECMIS_V3)) or "Bu okuma geçmiş veride ölçülüyor.")
                   + (" Kırılım ve sert mum uyarıları risk notudur: geçmişte sonraki 10 günü ortalamadan kötü yapmadılar "
                      "(RAPOR_26), yani 'düşecek' demek değil, 'şimdi alma, bekle' demek." if g.get("kirilim") or g.get("sert_mum") else "")
                   + " Yatırım tavsiyesi değildir.")


def _okuma_v1_kutusu(kv, b, sag):
    """v3 hesaplanamazsa eski (v1) bölge kutusu ve kartı."""
    import ozet as _oz
    with sag:
        with st.container(border=True):
            alim = f"{_oz._f(b['alim'][0])} – {_oz._f(b['alim'][1])}" if b["alim"] else "—"
            satis = (f"{_oz._f(b['satis'][0])} – {_oz._f(b['satis'][1])}" if b["satis"] and b["satis"][0] != b["satis"][1]
                     else (_oz._f(b["satis"][0]) if b["satis"] else "—"))
            ok_ = kv.get("okuma") or {}
            if ok_.get("alim") or ok_.get("satis"):   # grafik okumasındaki bölgeler (kırılım hedefi değil, ilk engel)
                alim = _oz._bolge_yazi(ok_["alim"]).replace("–", " – ") if ok_.get("alim") else "—"
                satis = _oz._bolge_yazi(ok_["satis"]).replace("–", " – ") if ok_.get("satis") else "—"
            for et_, deg_, rk in (("Alım yeri", alim, UI["poz"]), ("Satış yeri", satis, "#F59E0B"),
                                  ("Zarar kes", _oz._f(b["stop"]), UI["neg"])):
                st.markdown(f"<div style='display:flex;justify-content:space-between;align-items:baseline;padding:3px 0'>"
                            f"<span style='color:#9CA3AF'>{et_}</span><span class='mono' style='font-size:1.15rem;"
                            f"font-weight:600;color:{rk}'>{_e(deg_)}</span></div>", unsafe_allow_html=True)
    okuma_karti(kv.get("okuma"))


def okuma_karti(ok):
    """Grafik okuması: trader gibi 'nerede alınır, nerede satılır' ve üç senaryo."""
    import ozet as _oz
    if not ok:
        return
    renk = {"Yukarı": UI["poz"], "Kırılım": "#F59E0B", "Aşağı": UI["neg"]}
    sen = "".join(f"<div style='padding:4px 0'><span style='color:{renk.get(e, '#9CA3AF')};font-weight:600;display:inline-block;"
                  f"min-width:80px'>{_e(e)}</span>{_e(m)}</div>" for e, m in ok["senaryolar"])
    with st.container(border=True):
        st.markdown(f"<div style='color:#9CA3AF;font-size:.8rem'>GRAFİK OKUMASI</div>"
                    f"<div style='font-size:1.05rem;font-weight:600;margin:4px 0 8px'>{_e(ok['ne_yapmali'])}</div>"
                    f"<div style='color:#D1D5DB'>• {_e(ok['durum'])}</div>"
                    f"<div style='color:#D1D5DB'>• {_e(_oz.momentum_kisa(ok.get('mom_yon'), ok.get('momentum')))}</div>"
                    f"<div style='margin-top:8px'>{sen}</div>", unsafe_allow_html=True)
        st.caption("Alım yeri: fiyatın hemen altındaki ilk sağlam çizgi. Satış yeri: hemen üstündeki ilk engel. "
                   "'Günlük kapanış' = günün son fiyatı; gün içi iğneler sayılmaz.")
        import senaryo as _sn
        kr = (_json_oku(Path(__file__).with_name("olcum") / "sonuclar" / "canli_karne.json") or {}).get("senaryo")
        gm = _sn.gecmis_oku()
        if ok.get("alim_sinyali") and (kr or {}).get("A", {}).get("gecti") is False:
            st.warning("Bu 'alım' okuması canlıda ölçüldü ve tutmadı (PLAN.md 24); yalnızca seviye haritası olarak kullan.")
        elif ok.get("alim_sinyali") and gm and gm.get("gecti") is False:
            st.warning("Bu 'alım' okuması geçmiş veride ölçüldü ve tutmadı (RAPOR_24); çizgileri harita olarak kullan, "
                       "alım için tek başına yeterli sayma.")
        st.caption(_sn.ozet_satiri(gm, kr) + " Ayrıntı: Araçlar → Canlı karne.")


def analiz_ekrani(kv, mk, sembol, dtum, vturu, haber_ak=None):
    """Analiz sekmesi: Özet'teki Analiz nesnesinin aynısı (karar kartı, anlatım, 6 şart, merdiven). Eski koç altta, 'eski motor'
    etiketiyle durur; karar üretmez. Motorun çalışmadığı varlıklarda (ABD, altın, döviz) eski koç gösterilir."""
    a = ha.guvenli(lambda: analiz_al(sembol, kv["son_gun"], dtum)) if bist_hisse(sembol, vturu) else None
    if a is None:
        eski_koc_ekrani(kv, mk, sembol, dtum, vturu, haber_ak)
        return
    import analiz_ekran as _ae
    if analiz_karti(a, sembol, dtum):
        with st.container(border=True):
            st.markdown(_ae.ayrinti_karti_html(a), unsafe_allow_html=True)
    with st.expander("Derin analiz: eski motor (yalnız bilgi, karar değildir)"):
        st.caption("Bu bölüm eski motordan gelir; yukarıdaki kararla farklı görünebilir. Geçerli olan yukarıdaki karardır.")
        eski_koc_ekrani(kv, mk, sembol, dtum, vturu, haber_ak)


def eski_koc_ekrani(kv, mk, sembol, dtum, vturu, haber_ak=None):
    """Trader koçu biçimi: karar, gürültü temizliği, sade görünüm, koşullu plan, iptal/tuzak, araştırma notu."""
    import ozet as _oz
    ta = ha.guvenli(lambda: trader_onbellek(sembol, kv["son_gun"], dtum))
    kisa, uzun = _oz.kisa_trend(dtum), _oz.UZUN_ESLE.get(kv["trend"], "belirsiz")
    sira = ha.guvenli(lambda: _kanit.portfoy_ozeti(sembol)) if vturu == "hisse" else None
    r = _oz.trader_raporu(kv["nk"], kisa, uzun, _oz.bolgeler(kv["yp"]), ta, mk, kv["et"], kv["py_uy"], sira,
                          sembol.replace(".IS", ""))
    renk = {_oz.KARAR_VAR: UI["poz"], _oz.KARAR_ONAY: "#F59E0B", _oz.KARAR_YOK: "#A5B4FC"}[r["karar"]]

    def sade(m):                                           # motorun iç işareti ekrana sade Türkçe çıkar
        return str(m).replace("[EKSIK VERİ] rejim hesaplanamadı.", "Bu varlıkta endeksle kıyas yapılmaz." if vturu != "hisse" else "Piyasa verisi alınamadı.").replace("[EKSIK VERİ] ", "Veri yok: ")

    def satirlar(liste):
        return "".join(f"<div style='padding:4px 0'><span style='color:#9CA3AF;display:inline-block;min-width:150px'>{_e(a)}</span>"
                       f"{_e(sade(m))}</div>" for a, m in liste)

    def madde(liste):
        return "".join(f"<div style='padding:3px 0'>• {_e(sade(m))}</div>" for m in liste)

    with st.container(border=True):
        st.markdown(f"<div style='color:#9CA3AF;font-size:.8rem'>1 · TRADER KARARI</div>"
                    f"<div style='font-size:1.6rem;font-weight:700;color:{renk}'>{_e(r['karar'])}</div>"
                    f"<div style='margin-top:4px'>{_e(r['ozet'])}</div>", unsafe_allow_html=True)
    sol, sag = st.columns(2, gap="medium")
    with sol:
        with st.container(border=True):
            st.markdown("<div style='color:#9CA3AF;font-size:.8rem'>2 · GÜRÜLTÜ TEMİZLİĞİ</div>" + madde(r["gurultu"])
                        + "<div style='color:#9CA3AF;font-size:.8rem;margin-top:10px'>3 · SADE GÖRÜNÜM</div>" + satirlar(r["gorunum"]),
                        unsafe_allow_html=True)
    with sag:
        with st.container(border=True):
            st.markdown("<div style='color:#9CA3AF;font-size:.8rem'>4 · KOŞULLU PLAN</div>" + satirlar(r["plan"])
                        + "<div style='color:#9CA3AF;font-size:.8rem;margin-top:10px'>5 · İPTAL VE TUZAK</div>"
                        + satirlar([("İptal", r["iptal"]), ("Tuzak", r["tuzak"])]), unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown("<div style='color:#9CA3AF;font-size:.8rem'>6 · ARAŞTIRMA NOTU VE BUGÜNÜN KURALI</div>" + madde(r["arastirma"])
                    + f"<div style='margin-top:6px'><b>Bugünün kuralı:</b> {_e(r['kural'])}</div>", unsafe_allow_html=True)
    st.caption("Yatırım tavsiyesi değildir.")


def karar_sekmesi(mk, sembol, hist, dtum, para, vturu, flags, ad_, endeks, info=None, haber_ak=None, kv=None, grafik=True):
    kv = kv or karar_verisi(mk, sembol, hist, dtum, vturu, info)
    son_gun, p = kv["son_gun"], kv["p"]
    trend_ac = _anl.trend_durumu(dtum)[1]
    karne_cumle, karne_iyi, et, py_ist, py_uy, nk = (kv["karne_cumle"], kv["karne_iyi"], kv["et"], kv["py_ist"], kv["py_uy"],
                                                      kv["nk"])
    kod = sembol.replace(".IS", "")
    # 1) kanıt özeti: testte tutanlar en üstte (Aşama 7 sadeleştirme)
    # 0) testte tutan tek alım kuralı: bu ayın sıralama portföyü (TESHIS.md, RAPOR_19)
    if vturu == "hisse":
        portfoy_karti_goster(sembol)
        ks = ha.guvenli(lambda: _kanit.kanit_seridi(sembol, dtum, mk, nk["etiket"] not in ("AL", "LİMİT EMİRLE AL"))) or []
        kanit_seridi_goster([s for s in ks if s["ad"] != "Aylık sıralama"])   # sıralama yukarıdaki kartta
    # 2) net karar (motordan); kanıtsız plan sayıları kapalı bölümde
    plan_karti(p, nk, karne_cumle, para)
    if mk:   # deftere yalnızca hisse planları yazılır
        try:
            st.caption(_defter.plan_karne_satiri(_defter.plan_puanla(hist, sembol)))
        except Exception:
            pass
    adet_kutusu(p, para, vturu == "kripto", nk, karne_iyi)

    # 3) grafik ve grafik okuması (tarif)
    olaylar = {k: v["tarihler"] for k, v in (py_ist or {}).items()}
    ta = ha.guvenli(lambda: trader_onbellek(sembol, son_gun, dtum))
    if grafik:
        tv_grafik(dtum, p, olaylar, sembol, para, ta=(ta or {}).get("grafik"))
    if ta:
        trader_karti(ta)

    sen = []
    if not ta:   # trader analizi üretilemezse eski seviye/senaryo kartı
        hr = ha.guvenli(lambda: _harita.harita(dtum, ha.guvenli(lambda: trend_cizgileri(dtum))))
        sen = _harita.senaryolar(dtum, hr, p, para) if hr else []
    senaryo_karti(sen)
    # 3b) kurumsal teknik rapor (5 başlık): kapalı; okumaların çoğu ölçülmedi
    with st.expander("Kurumsal teknik rapor: rejim, çok ekollü görünüm, senaryolar ve R:R, eksik veri, backtest hipotezi "
                     "(çoğu okuma ölçülmedi; tarif amaçlı)"):
        md = ha.guvenli(lambda: kurumsal_onbellek(sembol, son_gun, dtum, endeks, ta,
                                                  ha.guvenli(lambda: _kanit.kanit_seridi(sembol, dtum, mk)) if vturu == "hisse" else None,
                                                  karne_cumle))
        if md:
            baslik, govde = md.split("\n", 1)
            st.markdown(f"**{baslik.lstrip('# ')}**\n\n" + govde.replace("#### ", "##### "))   # bölüm başlıkları bir kademe küçük
            st.download_button("Raporu indir (.md)", md.encode("utf-8"), file_name=f"kurumsal_{sembol.replace('.', '_')}.md",
                               mime="text/markdown", key=f"kr_indir_{sembol}")
        else:
            st.caption("Kurumsal rapor üretilemedi (en az ~1 yıllık günlük veri gerekir).")
    # 4) ölçülüp tutmayan ek modüller: kapalı
    if vturu == "hisse":
        with st.expander("Büyük oyuncu izi, dış etkenler ve ilgili haberler (yön tahmini olarak testte tutmadı)"):
            sol, sag = st.columns([1, 1], gap="large")
            with sol:
                if py_ist:
                    py_karti(py_ist, py_uy, dtum, kod)
                else:
                    st.caption("Büyük oyuncu izi için yeterli hacim verisi yok.")
            with sag:
                etken_karti(et, sembol, haber_ak)
    else:
        ui_haber_karti(haber_ak, 8)

    eg = None
    if endeks is not None and len(endeks) > 64:
        ec = endeks["Close"].dropna()
        eg = float(ec.iloc[-1] / ec.iloc[-64] - 1)
    maddeler = _anl.teknik_maddeler(dtum, eg, para)
    with st.expander("Göstergeler tek tek, sıfırdan anlatım (RSI, MACD, hacim...) ve analist notu"):
        a1, a2 = st.columns([1, 1], gap="large")
        with a1:
            for paragraf in _anl.analist_notu(ad_, p, nk, karne_cumle, trend_ac, maddeler, mk, flags, para):
                st.markdown(paragraf)
        with a2:
            teknik_anlatim_goster(maddeler)

    if mk:
        motor_seridi(mk)
        if mk.get("celiski"):
            st.caption(mk["celiski"])
        if mk.get("veri_uyarisi"):
            st.caption("Veri uyarısı: " + mk["veri_uyarisi"])
    elif vturu != "hisse":
        st.caption("İstatistik motoru yalnızca hisseler için test edildi; bu varlıkta sadece fiyat planı gösterilir.")
    return p, nk


# ---------------------- DETAY ----------------------
def _acilir(baslik, anahtar):
    """Kapalı açılır bölüm. İçerik sadece açıldığında hesaplanır."""
    return st.expander(baslik, key=anahtar, on_change="rerun")


def _guvenli(fn, ad):
    try:
        fn()
    except Exception as e:
        st.error(f"{ad} üretilemedi: {e}")


def detay_teknik(dtum, hist, sembol, para, vturu, an):
    if an is None:
        st.info("Teknik ayrıntılar için en az ~60 günlük veri gerekir.")
        return
    uyum = (ha.guvenli(lambda: uyumsuzluk_listesi(dtum)) or []) if len(dtum) >= 60 else []
    haf = ha.guvenli(lambda: haftalik_trend(dtum))
    tk = ha.guvenli(lambda: kurum_nesne(sembol, vturu, hist)) if kurum_kapsar(sembol, vturu) else None      # seviyeler tek kaynaktan: Teknik (24.12.2026)
    tk = tk if tk and tk["gecerli"] else None
    from kurum.bicim import bolge as _blg
    svg = [((b_["alt"] if b_["yon"] > 0 else b_["ust"]), f"{'R' if b_['yon'] > 0 else 'D'} {_blg(b_)}", "#EF4444" if b_["yon"] > 0 else "#10B981")
           for q_ in ("direnc", "destek") for b_ in tk["seviyeler"][q_][:3]] if tk else an.get("grafik")
    fig = grafik(dtum, GUN, svg, uyum, an["yapi"]["cizgiler"] if an.get("yapi") else None)
    st.plotly_chart(fig, width="stretch", key="grafik_detay")
    st.caption("Mavi kesikli: bant/kanal. Üçgenler: 20 günlük zirve/dip kırılımı (dolu = hacimli). Kesikli çizgiler: fiyat ile RSI/MACD uyumsuzluğu.")

    st.markdown("**Göstergeler** (her biri tek başına zayıf bir işarettir; karar Özet + Teknik'tedir)")
    isaret = {1: "🟢 Yukarı", 0: "⚪ Nötr", -1: "🔴 Aşağı"}
    st.dataframe(pd.DataFrame([(o[0], isaret[o[1]], KANIT.get(o[0], "Zayıf"), o[2]) for o in an["oylar"]],
                              columns=["Gösterge", "Yön", "Akademik kanıt düzeyi", "Yorum"]), hide_index=True, width="stretch")

    st.markdown("**Günlük ve haftalık trend**")
    if haf:
        isr = {1: "🟢 Yukarı", 0: "⚪ Karışık", -1: "🔴 Aşağı"}
        st.dataframe(pd.DataFrame([("Günlük", isr[haf["gunluk"][0]], haf["gunluk"][1]), ("Haftalık", isr[haf["haftalik"][0]], haf["haftalik"][1])],
                                  columns=["Zaman dilimi", "Trend", "Gerekçe"]), hide_index=True, width="stretch")
        st.caption(haf["uyum"])
    else:
        st.caption("Haftalık trend için en az ~35 haftalık veri gerekir.")

    st.markdown("**Fiyat ile RSI/MACD uyumsuzlukları (son 250 gün)**")
    if uyum:
        st.dataframe(pd.DataFrame([(u["gosterge"], "Pozitif (dip)" if u["yon"] > 0 else "Negatif (tepe)", f"{u['t1']:%d.%m.%Y}", f"{u['t2']:%d.%m.%Y}",
                                    f"{fp(u['p1'])} → {fp(u['p2'])}", f"{u['i1']:.1f} → {u['i2']:.1f}") for u in uyum[-6:]],
                                  columns=["Gösterge", "Tür", "Başlangıç", "Bitiş", "Fiyat", "Gösterge değeri"]), hide_index=True, width="stretch")
    else:
        st.caption("Son 250 günde belirgin bir uyumsuzluk yok.")

    if vturu == "hisse":
        bs = MOTOR_ENDEKS[sembol.endswith(".IS")]
        gor = ha.guvenli(lambda: goreceli_performans(hist, benchmark_yukle(bs)))
        st.markdown(f"**Endekse göre performans** ({sembol} ↔ {bs})")
        if gor:
            st.dataframe(pd.DataFrame([(ad, ha.pct(h_), ha.pct(e_), f"{f_ * 100:+.1f} puan") for ad, h_, e_, f_ in gor["satir"]],
                                      columns=["Dönem", sembol, bs, "Fark"]), hide_index=True, width="stretch")
        else:
            st.caption("Endeks verisi alınamadı.")
    elif vturu == "emtia":
        ui_varlik_baglami(sembol, hist)

    fx = lambda v_, dec=1, suf="": f"{v_:.{dec}f}{suf}" if ha.ok(v_) else "—"
    y = an.get("yapi") or {}
    st.markdown("**Piyasa yapısı** (yatay bant mı, trend kanalı mı?)")
    st.write(y.get("ozet", ha.YOK))
    if tk:
        from kurum import ekran as _ke
        st.markdown("**Destek ve dirençler** (Teknik'teki listenin aynısı)")
        st.dataframe(_ke._seviye_tablosu(tk), hide_index=True, width="stretch")
    else:
        st.markdown("**Seviye kalitesi**")
        satir = []
        for rol, liste in (("Direnç", an["direnc"]), ("Destek", an["destek"])):
            for k in liste:
                q = (an.get("kalite") or {}).get(round(float(k[0]), 6))
                if q:
                    satir.append((rol, fp(k[0]), q["n"], fx(q["rev_atr"]), fx(q["hacim"], 1, "x"), "Evet" if q["polarite"] else "Hayır",
                                  f"{q['puan']}/100 ({q['etiket']})"))
        if satir:
            st.dataframe(pd.DataFrame(satir, columns=["Rol", "Seviye", "Test sayısı", "Ort. reddedilme (ATR)", "Dönüş hacmi (ort.=1x)",
                                                      "Rol değişimi", "Kalite"]), hide_index=True, width="stretch")
        lik = an.get("likidite")
        if lik and lik["med_derinlik"] is not None:
            st.caption(f"Stop avı (likidite süpürmesi): son 250 mumda medyan fitil derinliği {lik['med_derinlik']:.1f} ATR; "
                       f"stop için önerilen tampon {lik['tampon']:.1f} ATR.")
    fm = an.get("formasyonlar") or []
    if fm:
        st.markdown("**Formasyonlar**")
        for f_ in fm:
            st.write(f"{f_['ad']} ({'yükseliş' if f_['yon'] > 0 else 'düşüş' if f_['yon'] < 0 else 'nötr'}): {f_['etiket']} ({f_['puan']}/100). {f_['teyit']}")
    st.caption("Göstergelerin çoğu fiyattan türetildiği için birbirini tekrar eder; 8 'olumlu' işaret 8 bağımsız onay değildir.")


def detay_temel(v, m, info, son, para, sembol, hist, flags, bil, fskor, kapsam, gun_yil):
    info = ha.duzgun_bilgi(info, m)
    _tms = tms29_notu(sembol, para) if tablo_tl(info, para, sembol) else ha.para_notu(info)
    if _tms:
        st.warning(_tms)
    st.markdown(f"**Temel skor:** {fskor}/100 (veri kapsamı %{kapsam})" if fskor is not None else "**Temel skor:** veri doğrulanamadı")
    for s_, x in flags or []:
        {"KRİTİK": st.error, "ORTA": st.warning}.get(s_, st.info)(f"[{s_}] {x}")
    if v:
        tablo, ham = yil_tablosu(v)
        if tablo is not None:
            st.markdown("**Yıllık bilanço ve büyüme** (en yeni yıl solda)")
            st.dataframe(tablo, width="stretch")
            for satir in temel_hikaye(ham, m, info, son):
                st.write("• " + satir)
    sol, sag = st.columns(2)
    with sol:
        st.markdown("**Temel metrikler**" + (f" (son yıllık dönem: {m['donem'] or ha.YOK})" if m else ""))
        if m:
            satir = [("F/K (fiyat/kazanç)", ha.f(m["pe"])), ("İleriye dönük F/K", ha.f(m["fpe"])), ("FD/FAVÖK", ha.f(m["ev_ebitda"])),
                     ("PD/DD (piyasa/defter)", ha.f(m["pb"])), ("Gelir büyümesi", ha.pct(m["rev_g"])), ("Brüt marj", ha.pct(m["gm"])),
                     ("Net marj", ha.pct(m["nm"])), ("Faaliyet nakit akışı", ha.f(m["ocf"], 0)), ("Serbest nakit akışı", ha.f(m["fcf"], 0)),
                     ("Net borç/FAVÖK", ha.f(m["nd_ebitda"], 1, "x")), ("Cari oran", ha.f(m["cur_ratio"]))]
            st.dataframe(pd.DataFrame(satir, columns=["Metrik", "Değer"]), hide_index=True, width="stretch")
            st.caption("Skor bileşenleri: " + ", ".join(f"{a} {p}/{k}" for a, p, k in bil))
        else:
            st.info(f"Temel veri: {ha.YOK}")
    with sag:
        r = hist["Close"].pct_change().dropna().tail(gun_yil)
        egri = (1 + r).cumprod()
        st.markdown("**Risk ölçüleri (son 1 yıl)**")
        satir = [("Yıllık oynaklık", ha.pct(r.std() * np.sqrt(gun_yil))), ("En büyük düşüş", ha.pct((egri / egri.cummax() - 1).min())),
                 ("Günlük VaR %95 (kötü gün)", ha.pct(-r.quantile(0.05))), ("En kötü gün", ha.pct(r.min())), ("En iyi gün", ha.pct(r.max())),
                 ("1 yıllık getiri", ha.pct(egri.iloc[-1] - 1))]
        st.dataframe(pd.DataFrame(satir, columns=["Ölçü", "Değer"]), hide_index=True, width="stretch")
    if v:
        st.markdown("---")
        _guvenli(lambda: degerleme_goster(v, m, info, son, para, sembol), "Değerleme")
        st.markdown("---")
        _guvenli(lambda: a2_goster(hist, v, info, sembol, para, son), "Kalite ve sektör")
    st.markdown("---")
    st.markdown("**Reel ve dolar bazında getiri**")
    _guvenli(lambda: reel_goster(hist, sembol, para), "Reel getiri")
    st.caption("Veriler Yahoo Finance'ten gelir; eksik ya da gecikmeli olabilir. Resmi bilanço için KAP (BIST) veya SEC (ABD).")


def detay_haber(haber_ak, haberler):
    ui_haber_karti(haber_ak, 20)
    if not haberler:
        st.info("Bu sembol için haber gelmedi. BIST hisselerinde bu sık olur; KAP açıklamalarına bak.")
        return
    for h in haberler:
        baslik = f"[{h['baslik']}]({h['link']})" if h["link"] else h["baslik"]
        st.markdown(f"{h['isaret']} **{baslik}**  \n{h['kaynak']} · {h['tarih']}")
    st.caption("İşaretler yalnızca başlıktaki kelimelere bakar (🔴 riskli, 🟢 olumlu, ⚪ nötr); haberin içeriğini okumaz.")


def detay_test(sembol, hist, dtum, gun_yil):
    ayar = _motor.ayar_yukle()
    st.markdown("**Motorun test sonuçları** (eğitimde görmediği veride, maliyet sonrası; ayrıntı: olcum/RAPOR_3.md)")
    if not ayar:
        st.info("motor_ayar.json yok: önce `python -m olcum.motor_egit` çalıştırılmalı.")
    else:
        satir = []
        for hz in ("kisa", "uzun"):
            m_ = ayar.get(hz) or {}
            al, ss = (m_.get("kanit") or {}).get("1") or {}, ((m_.get("son_sinav") or {}).get("al") or {})
            yz = lambda o, a, n=1: f"%{o[a] * 100:+.{n}f}".replace(".", ",") if o.get("n") else "—"
            satir.append((_motor.VADE_AD[hz], al.get("n", 0), yz(al, "isabet", 0).replace("+", ""), yz(al, "beklenen", 2),
                          ss.get("n", 0), yz(ss, "beklenen", 2), "Evet" if m_.get("guvenilir") else "Hayır"))
        st.dataframe(pd.DataFrame(satir, columns=["Vade", "AL sayısı (2021–2025)", "İsabet", "İşlem başı", "AL sayısı (son 12 ay)",
                                                  "İşlem başı (son 12 ay)", "Güvenilir"]), hide_index=True, width="stretch")
        st.caption(f"Model üretimi: {ayar.get('uretim', '—')}. Güvenilir olmayan vadede ekran BEKLE gösterir.")

    st.markdown("**Canlı tahmin defteri (bu sembol)**")
    df = _defter.oku()
    df = df[df["sembol"] == sembol] if df is not None else None
    if df is None or df.empty:
        st.caption("Henüz kayıt yok. Panel her açılışta motorun o günkü kararını tahmin_defteri.csv dosyasına yazar.")
    else:
        st.dataframe(df.iloc[::-1][["veri_gunu", "fiyat", "kisa_sinyal", "kisa_ham", "uzun_sinyal", "uzun_ham"]].rename(columns={
            "veri_gunu": "Gün", "fiyat": "Fiyat", "kisa_sinyal": "Kısa karar", "kisa_ham": "Kısa kural görüşü",
            "uzun_sinyal": "Uzun karar", "uzun_ham": "Uzun kural görüşü"}), hide_index=True, width="stretch")
    p = _defter.puanla(_defter_kapanislar(df, sembol, hist))
    st.caption(f"Tüm semboller · Kısa vade: {_defter.karne_satiri(p, 'kisa')}  Uzun vade: {_defter.karne_satiri(p, 'uzun')}")

    st.markdown("---")
    st.markdown("**Basit stratejilerin geriye dönük testi** (motor değildir; karşılaştırma içindir)")
    dtest = dtum.dropna(subset=["SMA200"])
    if len(dtest) < 400:
        st.caption("Bu test için en az ~2 yıllık veri gerekir.")
    else:
        sonuc, egriler, kes_t = bolunmus_backtest(dtest, MALIYET, gun_yil)
        fig = go.Figure()
        for ad, e_ in egriler.items():
            fig.add_trace(go.Scatter(x=e_.index, y=e_ * 100, name=ad))
        fig.add_vline(x=kes_t, line=dict(dash="dash", color="gray"))
        fig.update_layout(height=360, yaxis_title="100 ile başlayan değer", yaxis_type="log", legend=dict(orientation="h"),
                          margin=dict(l=10, r=10, t=20, b=10))
        st.plotly_chart(fig, width="stretch", key="backtest_egri")
        pz = lambda x: ha.pct(x) if ha.ok(x) else "—"
        st.dataframe(pd.DataFrame([{"Strateji": ad, "Dönem": donem, "Toplam getiri": pz(mt["toplam"]), "En büyük düşüş": pz(mt["mdd"]),
                                    "İşlem sayısı": mt["islem"], "İsabet": "—" if ad.startswith("Al-Tut") else pz(mt["kazanma"])}
                                   for ad, donem, mt in sonuc]), hide_index=True, width="stretch")
        st.caption(f"Sinyal bugün, işlem ertesi gün; her pozisyon değişiminde %{MALIYET * 100:.2f} maliyet. Veri %70 eğitim / %30 test.".replace("0.15", "0,15"))
    st.markdown("---")
    _guvenli(lambda: a1_goster(hist, sembol, MALIYET, gun_yil), "Walk-forward ve Monte Carlo")


def _defter_kapanislar(df_sembol, sembol, hist):
    """Karne için kapanış serileri: bu sembol eldeki veriden, diğerleri önbellekli indirmeden."""
    kap = {sembol: hist["Close"]}
    tum = _defter.oku()
    if tum is not None:
        for s in tum["sembol"].dropna().unique():
            if s not in kap:
                h = ha.guvenli(lambda s=s: yukle_varlik(s)[0])
                if h is not None and len(h):
                    kap[s] = h["Close"]
    return kap


def bist_sembolu(sembol):
    """THYAO → THYAO.IS (bilinen BIST hisseleri için). Diğerleri olduğu gibi."""
    from olcum.evren import BIST as _B
    return sembol + ".IS" if sembol and "." not in sembol and sembol + ".IS" in _B else sembol


def seans_acik(sembol):
    """Son işlem gününün mumu hâlâ kapanmamışsa True: fiyat o zaman kendiliğinden yenilenir."""
    c = ha.guvenli(lambda: canli_gun(sembol))
    return bool(c) and not _ens.son_mum_kesin(c["gun"], sembol)


def fiyat_basligi(sembol, ad, para, son, onceki, gun):
    """Üstteki fiyat. Seans açıkken dakikada bir kendisi yenilenir (yalnız bu satır); fiyatın saati yazılır."""
    @st.fragment(run_every=60 if seans_acik(sembol) else None)
    def ciz():
        c = ha.guvenli(lambda: canli_gun(sembol))
        s, o, g, saat = (c["Close"], c["onceki"], c["gun"], c["saat"]) if c and c["onceki"] and c["gun"] >= gun else (son, onceki, gun, None)
        deg = s / o - 1
        yazi = "bugün" if g == datetime.now().date() else f"son işlem günü {g:%d.%m.%Y}"
        birim = "puan" if sembol in _ens.BIST_ENDEKSLER or sembol.startswith("^") else {"TRY": "TL"}.get(para, para)
        yuz = tr_sayi(abs(deg) * 100)
        sinif, isaret = ("sfr", "") if yuz == "0,00" else ("art", "+") if deg > 0 else ("eks", "−")
        alt = [yazi] + ([f"saat {saat}"] if saat else []) + (["Yahoo, yaklaşık 15 dk gecikmeli"] if saat and sembol.endswith(".IS") else [])
        st.markdown(f"<div class='fb-ad'><b>{_e(sembol.removesuffix('.IS'))}</b>{_e(ad)}</div>"
                    f"<div class='fb-satir'><div class='fb-fiyat'>{tr_sayi(s, 4 if sembol.endswith('=X') or 0 < s < 1 and not sembol.endswith('.IS') else 2)}<span>{_e(birim)}</span></div>"
                    f"<div class='fb-degisim {sinif}'>%{isaret}{yuz}</div></div><div class='fb-alt'>{' · '.join(alt)}</div>", unsafe_allow_html=True)
    ciz()


def _tur_degisti():
    """Başka türe geçince o türün seçenekleri görünür; eski varlığın analizi ekranda kalıp karışıklık yaratmaz."""
    if st.session_state.get("tur_sec"):
        st.session_state["sembol_girdi"] = ""


def _arandi():
    s = _ara.coz(st.session_state.get("sembol_girdi", ""), st.session_state.get("tur_sec") or _ara.HISSE)
    if s:
        st.session_state["tur_sec"] = _ara.turu(s)


def _hizli_secildi(tur):
    s = st.session_state.get(f"hizli_{tur}")
    if s:                                                  # seçili düğmeye yeniden basmak analizi kapatmaz
        st.session_state["sembol_girdi"] = _ara.adi(s)


def arama_cubugu():
    """Sayfanın en üstü: tür düğmeleri, yanında arama kutusu, altında o türün hızlı seçenekleri. Dönüş: (sembol ya da None, tür). Tek kaynak arama kutusudur."""
    metin = st.session_state.get("sembol_girdi", "")
    if st.session_state.get("tur_sec") not in _ara.TURLER:
        st.session_state["tur_sec"] = _ara.turu(_ara.coz(metin) or "")
    tur = st.session_state["tur_sec"]
    sembol = _ara.coz(metin, tur)

    def turler():
        st.segmented_control("Varlık türü", _ara.TURLER, key="tur_sec", required=True, on_change=_tur_degisti, label_visibility="collapsed", width="content")

    def kutu():
        with st.container(key="ara_satir", horizontal=True, wrap=False, vertical_alignment="center", gap="small"):      # telefonda da kutu ile Yenile yan yana
            st.text_input("Ara", placeholder="Ara: THYAO, aselsan, AAPL, bitcoin, gram altın", key="sembol_girdi", on_change=_arandi, icon=":material/search:", label_visibility="collapsed")
            if st.button("Yenile", icon=":material/refresh:", key="yenile", help="Fiyatları yeniden çek"):
                st.cache_data.clear()
    if sembol:
        with st.container(key="ust_satir", horizontal=True, vertical_alignment="center", gap="small"):
            turler()
            kutu()
    else:                                                  # ana sayfa: önce büyük arama kutusu, altında türler (26.12.2026, kullanıcı isteği: sade ana menü)
        with st.container(key="ana_arama", gap="small"):
            st.title("Neyi incelemek istersin?", anchor=False)
            st.markdown("Kodunu ya da adını yaz; analiz hemen açılır.")
            kutu()
            turler()
    liste = [s for _, s in _ara.HIZLI[tur]]
    st.session_state[f"hizli_{tur}"] = sembol if sembol in liste else None
    with st.container(key="hizli_satir"):                 # telefonda tek satır, yana kayar
        st.pills("Hızlı seçim", liste, key=f"hizli_{tur}", format_func=_ara.adi, on_change=_hizli_secildi, args=(tur,), label_visibility="collapsed")
    if metin.strip() and not sembol:
        st.warning(f"'{metin.strip()[:40]}' anlaşılamadı. Kodu ya da adı yaz: THYAO, aselsan, AAPL, bitcoin, gram altın.")
    return sembol, tur


def acilis_ozeti():
    """Henüz bir şey aranmadıysa: piyasa şeridi, borsanın durumu, günün hareketlileri ve öteki sayfalar. Karar hesaplamaz; akşam görevinin dosyalarını ve anlık fiyatları gösterir."""
    from kurum import liste as _kl
    from kurum import yakin as _yakin
    from sayfalar import ana as _ana
    simdi = _aksam.istanbul_simdi()
    g = ha.guvenli(lambda: _bg.gorunum(_bg.ozet_oku(), simdi, _aksam.durum_oku()))
    d = ha.guvenli(_kl.oku)
    serit_yeri = st.container()
    favori_yeri = st.container()
    from kurum import gundem as _gnd
    _s = ha.guvenli(lambda: _gnd.serit(simdi.date()))
    if _s:
        st.markdown(f":material/event: {_s}")
    with st.grid(2, min_column_width=290):                 # dört kutu, iki sıra; telefonda alt alta
        with st.container(border=True, key="acilis_kutu", height="stretch"):
            durum_yeri = st.empty()
            with durum_yeri.container():
                ha.guvenli(lambda: _ana.durum_karti(g, d, _kl.SIRA, f"{_kl.tarih(d):%d.%m.%Y}" if d else ""))
            if st.button("Bugünün listesini aç", icon=":material/arrow_forward:", icon_position="right", key="acilis_bugun", width="stretch"):
                st.switch_page(bugun_sayfa_nesnesi())
        from kurum import destek_donus as _dd, sebep as _sebep
        if _dd.var_mi(d):
            trade_yeri = st.container(border=True, key="an_hareket_alim", gap=None, height="stretch")
            if not _yakin.yeni_gun_var(d, simdi):          # seansta anlık fiyat ister: aşağıda, sayfa göründükten sonra dolar
                with trade_yeri:
                    ha.guvenli(lambda: _ana.trade_firsatlari(d, _bugun_ac, f"{_kl.tarih(d):%d.%m}"))
        if _sebep.var_mi(d):
            with st.container(border=True, key="an_hareket_firsat", gap=None, height="stretch"):
                ha.guvenli(lambda: _ana.firsatlar(d, _bugun_ac, f"{_kl.tarih(d):%d.%m}"))
        yakin_yeri = st.container(border=True, key="an_hareket_yakin", gap=None, height="stretch")
        yeni = _yakin.yeni_gun_var(d, simdi)               # borsa listeden sonra açıldı: kutu anlık fiyat ister, sayfanın geri kalanını bekletmesin
        if not yeni:
            with yakin_yeri:
                ha.guvenli(lambda: _ana.yakinlar(d, _bugun_ac))
        yerler = [st.empty(), st.empty()]
    ha.guvenli(lambda: _ana.kisayollar(sayfa_nesneleri()))
    not_yeri = st.empty()
    st.caption("Yatırım tavsiyesi değildir.")
    with serit_yeri:                                       # ağ isteyen parçalar en son: menü fiyatları beklemeden görünür
        fiyat_var = ha.guvenli(lambda: _ana.serit(canli_gun, lambda l: _on_yukle_bekle(_on_yukle(l), 8), benchmark_yukle))
    if fiyat_var:                                          # endeksin bugünkü hareketi geldi: durum kartı önce onu söyler
        g2 = ha.guvenli(lambda: _bg.canli_gorunum(g, canli_gun("XU100.IS"), simdi))
        if g2 and g2 is not g:
            with durum_yeri.container():
                ha.guvenli(lambda: _ana.durum_karti(g2, d, _kl.SIRA, f"{_kl.tarih(d):%d.%m.%Y}" if d else ""))
    if yeni:
        _on_yukle_bekle(_on_yukle([(canli_gun, k + ".IS") for k in dict.fromkeys(q["kod"] for q in [*_yakin.satirlar(d), *_dd.satirlar(d)])]), 8)
        if _dd.var_mi(d):
            with trade_yeri:
                ha.guvenli(lambda: _ana.trade_firsatlari(d, _bugun_ac, f"{_kl.tarih(d):%d.%m}", canli_gun))
        with yakin_yeri:
            ha.guvenli(lambda: _ana.yakinlar(d, _bugun_ac, canli_gun))
    from sayfalar import favori as _fav
    with favori_yeri:
        _guvenli(lambda: _fav.bolum(_bugun_ac, lambda s: _ana._al(canli_gun, benchmark_yukle, s), _ara.adi, lambda l: _on_yukle_bekle(_on_yukle([(canli_gun, s) for s in l if s not in SENTETIK]), 8)), "Favorilerim")
    if fiyat_var:
        _guvenli(lambda: _ana.hareketli(_bugun_ac, yerler), "Günün hareketlileri")
        not_yeri.caption("Fiyatlar Yahoo Finance'ten, yaklaşık 15 dakika gecikmeli. Çok yükselmek ya da düşmek tek başına alım satım nedeni değildir.")


def main():
    """Açılış sayfası: arama çubuğu ve aranan varlığın analizi (23.12.2026, kullanıcı isteği)."""
    oturum_cubugu()
    aksam_uyarisi_goster()
    # Bugün sayfasından gelen hisse (arama kutusu, uygun hisse ya da ilk-5'e dokunma)
    ac = st.session_state.pop("acilacak_sembol", None)
    if ac:
        st.session_state.update(tur_sec=_ara.turu(_ara.coz(ac) or ""), sembol_girdi=ac, gorunum=st.session_state.pop("acilacak_gorunum", None) or "Özet")
    # BIST 50 tarayıcısındaki "Analizi aç" bu üç widget'ı Session State'ten değiştirir; varsayılanlar burada bir kez.
    # Sayfa değişince widget durumu silinir; arama kutusu son bakılan varlıkla (yoksa boş) gelir.
    for _k, _v in (("sembol_girdi", st.session_state.get("son_sembol", "")), ("gorunum", "Özet")):
        st.session_state.setdefault(_k, _v)
    sembol, tur_sec = arama_cubugu()
    if not sembol:
        acilis_ozeti()
        st.stop()

    iskelet = ui_iskelet()
    vturu = varlik_turu(sembol)
    # Ana veriyi beklemeden başlayabilecek istekler (endeks, Yahoo haberleri, 60 dk veri)
    haber_sembol = SENTETIK.get(sembol, (sembol,))[0]
    on = _on_yukle([(haberleri_yukle, haber_sembol)] + ([(benchmark_yukle, MOTOR_ENDEKS[sembol.endswith(".IS")]),
                                                        (saatlik_yukle, sembol)] + (ha.guvenli(lambda: _teknik_istekleri(sembol)) or []) if vturu == "hisse" else []))
    hist, v = yukle_varlik(sembol)
    if (hist is None or hist.empty) and tur_sec.startswith("Hisse") and "." not in sembol and sembol.isalnum():
        h2, v2 = yukle_varlik(sembol + ".IS")          # bilinmeyen BIST kodu: .IS ile bir kez daha dene
        if h2 is not None and not h2.empty:
            sembol, hist, v = sembol + ".IS", h2, v2
            vturu = varlik_turu(sembol)
    if hist is None or hist.empty:
        iskelet.empty()
        from veri import hata_nedeni
        neden = hata_nedeni(sembol, "fiyat")
        ha.guvenli(lambda: (yukle_varlik.clear(sembol), yukle.clear(sembol)))       # boş sonuç 15 dakika önbellekte kalmasın
        st.error(f"'{sembol}' için veri bulunamadı. " + (f"Neden: {neden}. " if neden else "")
                 + "Yazımı kontrol et (ör. THYAO, aselsan, AAPL, bitcoin, gram altın) ya da biraz sonra yeniden dene. Kaynak: Yahoo Finance.")
        st.stop()
    if bist_hisse(sembol, vturu):                          # kaynağa işlenmemiş bölünme ortalamaları ve seviyeleri bozmasın (CVKMD 03.08.2026)
        _duz = ha.guvenli(lambda: bolunme_duzelt(hist))
        hist = hist if _duz is None else _duz              # düzeltme hata verirse sayfa eski tabloyla sürer
    if vturu == "hisse":                                   # günlük tablo son günü geç ya da boş verirse anlık veriden tamamlanır
        _dolu = ha.guvenli(lambda: canli_ekle(hist, canli_gun(sembol)))
        hist = hist if _dolu is None else _dolu
        _hc = ha.guvenli(lambda: kaynak_duzelt(hist, sembol))     # taşan hacim (SASA) ve yarım işlenmiş sermaye artırımı (CANTE)
        hist = hist if _hc is None else _hc
    st.session_state["son_sembol"] = st.session_state.get("sembol_girdi", "")
    # Şirket bilgisine bağlı olanlar: Google haber sorguları, dış etkenlerin fiyatları, ana etkenin haberleri
    _inf = (v or {}).get("info", {}) or {}
    ek = [(google_haber, q) for q in ha.guvenli(lambda: haber_sorgulari(sembol, _inf)) or []]
    if vturu == "hisse":
        _ad = ha.guvenli(lambda: _etk.adaylar(sembol, {"industry": _inf.get("industry", ""), "sector": _inf.get("sector", "")})) or []
        ek += [(benchmark_yukle, t) for t, _, _ in _ad]
        ek += [(google_haber, _etk.HABER_SORGU[t], 6) for t, y, _ in _ad[:1] if y and t in _etk.HABER_SORGU]
    on += _on_yukle(ek)
    _on_yukle_bekle(on)
    if vturu == "hisse" and st.runtime.exists():            # Temel sekmesi: bilançolar kullanıcı Özet'i okurken arka planda gelir, beklenmez
        from bilanco import ekran as _be
        _on_yukle([(_be.tablo_iste, sembol), (_be._fiyatlar, sembol)])

    # 25.12.2026, kullanıcı isteği: gün bitmediyse yeni motorun okuması şu anki fiyatla kurulur (okuma_canli); son kapanışın kararı yanında durur. Ölçümler, akşam defteri ve
    # yeni motorun kapsamadığı varlıklar SON KAPANMIŞ mumla çalışır (PLAN.md 37, enstruman / gecerlilik).
    hist_canli = hist
    _hk, canli_satir = _ens.kapali_mumlar(hist, sembol)
    if _hk is not None and len(_hk) >= 2:
        hist = _hk
    else:
        canli_satir = None
    st.session_state["_canli"] = {"satir": canli_satir, "sembol": sembol}
    hist_kapali, gun_acik = hist, canli_satir is not None and kurum_kapsar(sembol, vturu)
    if gun_acik and okuma_canli():
        _cg = ha.guvenli(lambda: canli_gunluk(hist_canli, sembol))
        hist = hist_canli if _cg is None else _cg
    kripto = vturu == "kripto"
    gun_yil = 365 if kripto else 252
    KS_AYAR.update(ufuk=10, min_olas=0.25, maks_atr=3.0, usta=False, bist=sembol.endswith(".IS") and vturu == "hisse", sembol=sembol)
    dtum = gostergeler(hist)
    info = (v or {}).get("info", {})
    para = info.get("currency", "")
    son, onceki = float(hist_canli["Close"].iloc[-1]), float(hist_canli["Close"].iloc[-2])   # üstteki fiyat canlı
    fskor, kapsam, m, flags, bil = temel_ozet(v, hist)
    endeks = benchmark_yukle(MOTOR_ENDEKS[sembol.endswith(".IS")]) if vturu == "hisse" else None
    BAGLAM.update(endeks=endeks, endeks_ad="BIST100" if sembol.endswith(".IS") else "S&P 500", info=info, hist=hist, sembol=sembol,
                  ek_neden=[], haber=None)
    yeni_motor = kurum_kapsar(sembol, vturu)               # 23.12.2026, kullanıcı isteği: eski motor ekrandan kaldırıldı; yalnız yeni motorun kapsamadığı varlıkta durur
    mk, mk_hata = None, None
    if vturu == "hisse" and not yeni_motor:                # 24.12.2026: önceki motorun kararı artık arka planda da hesaplanmaz (akşam görevi kendi defterini yazmayı sürdürür)
        try:
            kritik = sum(1 for s_, _ in (flags or []) if s_ == "KRİTİK")
            mk = motor_karari_onbellek(sembol, f"{hist.index[-1]:%Y-%m-%d}", hist, kritik)
        except Exception as e:
            mk_hata = e
    _an = {}

    def an_al():
        """Teknik analiz (ağır): sadece gerektiğinde, bir kez hesaplanır."""
        if "an" not in _an:
            _an["an"] = ha.guvenli(lambda: teknik_analiz(dtum)) if len(dtum) >= 60 else None
        return _an["an"]

    iskelet.empty()
    ad_ = info.get("longName") or sembol if vturu == "hisse" else _ara.adi(sembol)      # hisse dışında Türkçe adı: "Doğalgaz", "Brent petrol"
    with st.container(horizontal=True, vertical_alignment="center", gap="small", key="varlik_ust"):
        with st.container():
            fiyat_basligi(sembol, ad_, para, son, onceki, pd.Timestamp(hist_canli.index[-1]).date())
        from sayfalar import favori as _fav
        ha.guvenli(lambda: _fav.dugme(sembol))
    if gun_acik:
        from kurum.an_dili import KIP
        st.segmented_control("Yorum hangi fiyata göre?", KIP, default=KIP[0], key="okuma_kipi", required=True,
                             help="Gün bitmedi. 'Şu anki fiyat' yorumu, seviyeleri ve planı son gelen fiyatla kurar; kesin karar yine günlük kapanışta oluşur. 'Son kapanış' yalnız kapanmış günlere bakar.")
    if mk_hata:
        st.error(f"Motor kararı üretilemedi: {mk_hata}")
    haber_ak = ha.guvenli(lambda: haber_akisi(sembol, info, haberleri_yukle(SENTETIK.get(sembol, (sembol,))[0])))
    kv = dict(p=None, nk=None, et=ha.guvenli(lambda: etken_onbellek(sembol, f"{hist_kapali.index[-1]:%Y-%m-%d}", hist_kapali, info.get("industry", ""), info.get("sector", ""))) if vturu == "hisse" else None) \
        if yeni_motor else karar_verisi(mk, sembol, hist, dtum, vturu, info)
    BAGLAM.update(haber_baslik=(((haber_ak or {}).get("haberler") or [{}])[0] or {}).get("baslik"), etken_yazi=etken_yazisi(kv["et"]))
    plan_, nk_ = kv["p"], kv["nk"]
    if st.session_state.get("gorunum") == "Teknik":        # 22.12.2026: Teknik, Özet'le aynı sayfada (kullanıcı isteği)
        st.session_state["gorunum"] = "Özet"
    if st.session_state.get("gorunum") in ("Olasılık", "TRADER", *(["Analiz"] if yeni_motor else [])):      # 24.12.2026, kullanıcı onayı: Olasılık ve TRADER sekmeleri kaldırıldı (kendi stoplarını yazıyorlardı)
        st.session_state["gorunum"] = "Özet"
    if not st.session_state.get("gorunum"):                # açılış ekranından gelince sekme seçili görünsün
        st.session_state["gorunum"] = "Özet"
    daha = st.segmented_control("Görünüm", ["Özet", "Temel", *([] if yeni_motor else ["Analiz"]), "Araçlar"], key="gorunum", required=True,
                                format_func=lambda g: "Özet + Teknik" if g == "Özet" else g, label_visibility="collapsed") or "Özet"
    if daha == "Özet":
        if yeni_motor:
            _guvenli(lambda: kurum_teknik(sembol, vturu, hist), "Teknik analiz")
            st.divider()
            st.markdown("##### Flaş haberler")
            _guvenli(lambda: flas_haberler(haber_ak, kv["et"]), "Haberler")
        else:
            ozet_ekrani(kv, mk, sembol, dtum, para, vturu, flags, haber_ak)
    elif daha == "Temel":
        _guvenli(lambda: kurum_temel(sembol, vturu, son), "Temel analiz")
    elif daha == "Analiz":
        analiz_ekrani(kv, mk, sembol, dtum, vturu, haber_ak)
    elif daha == "Araçlar":
        arac = st.pills("Araç", ["Risk", "VİOP", "Teknik ve temel", "Tarayıcı", "Portföy", "Takip", "Sıralama", "Ay sonu", "Canlı karne", "Analist karnesi",      # önce bu hisseye ait olanlar
                                     "Verilerim", "Diğer"],
                                    default=None if "arac_sec" in st.session_state else "Risk", required=True, key="arac_sec", label_visibility="collapsed")
        if arac == "Teknik ve temel":
            e1 = _acilir("Teknik göstergeler", "dt_teknik")
            with e1:
                if e1.open:
                    _guvenli(lambda: detay_teknik(dtum, hist, sembol, para, vturu, an_al()), "Teknik ayrıntılar")
            e2 = _acilir("Temel analiz ve değerleme", "dt_temel")
            with e2:
                if e2.open:
                    _guvenli(lambda: detay_temel(v, m, info, son, para, sembol, hist, flags, bil, fskor, kapsam, gun_yil), "Temel analiz")
            e3 = _acilir("Tüm haberler", "dt_haber")
            with e3:
                if e3.open:
                    _guvenli(lambda: detay_haber(haber_ak, haberleri_yukle(SENTETIK.get(sembol, (sembol,))[0])), "Haberler")
        if arac == "Sıralama":
            _guvenli(siralama_goster, "Sıralama")
        elif arac == "Ay sonu":
            _guvenli(ay_sonu_goster, "Ay sonu")
        elif arac == "Takip":
            _guvenli(takip_goster, "Takip")
        elif arac == "Canlı karne":
            _guvenli(canli_karne_goster, "Canlı karne")
        elif arac == "Analist karnesi":
            import trader_ekran as _tre
            _guvenli(_tre.kayit_ekrani, "Analist karnesi")
        elif arac == "Portföy":
            _guvenli(a3_portfoy_goster, "Portföy")
        elif arac == "Tarayıcı":
            _guvenli(tarayici_goster, "Tarayıcı")
        elif arac == "Risk":
            _guvenli(lambda: risk_goster(dtum, sembol, sembol.endswith(".IS") and vturu == "hisse", kripto), "Risk hesabı")
        elif arac == "VİOP":
            _guvenli(lambda: viop_goster(dtum, sembol, para, hist, mk), "VİOP")
        elif arac == "Verilerim":
            _guvenli(verilerim_goster, "Verilerim")
        elif arac == "Diğer":
            o2 = _acilir("İşlem günlüğü", "dg_gunluk")
            with o2:
                if o2.open:
                    _guvenli(gunluk_goster, "İşlem günlüğü")
            o3 = _acilir("PDF rapor", "dg_pdf")
            with o3:
                if o3.open:
                    _guvenli(lambda: a3_pdf_goster(dict(
                        sembol=sembol, ad=ad_, para=para, dtum=dtum, an_f=an_al, mk=mk, flags=flags, info=info, hist=hist, v=v, m=m,
                        son=son, onceki=onceki, fskor=fskor, kapsam=kapsam, gun=GUN, maliyet=MALIYET, gun_yil=gun_yil,
                        bench=MOTOR_ENDEKS[sembol.endswith(".IS")] if vturu == "hisse" else "", plan=plan_, net=nk_,
                        **({"teknik_f": lambda: kurum_teknik(sembol, vturu, hist, ciz=False)} if yeni_motor else {}))), "PDF")
    if mk and _kayit.mod() == "csv":   # sitede yazılmaz: ziyaretçilerin baktığı hisseler birikmesin (defteri akşam defteri yazar)
        _defter.deftere_yaz(sembol, mk, son, plan=plan_, etiket=(nk_ or {}).get("etiket"))

    st.caption("Bu bir yatırım tavsiyesi değildir. Veriler Yahoo Finance'ten gelir, gecikmeli olabilir.")


if __name__ == "__main__":
    uygulama()
