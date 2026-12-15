"""Veri katmanı: yfinance ile fiyat yükleme, önbellek ve veri kontrolü.

Panel (yatirim_paneli.py) bu fonksiyonları aynı isimlerle içe aktarır. Önbellek süreleri ve
dönüş biçimleri Aşama 0 öncesiyle aynıdır.

Not: Portföydeki ve BIST 50 tarayıcısındaki toplu indirmeler (a3_fiyat_gecmisi, tarayici.veri_indir), haber ve şirket
bilgisi çekimleri şimdilik panelde duruyor.
"""
from datetime import datetime, timedelta, timezone

import pandas as pd
import streamlit as st
import yfinance as yf

import hisse_analiz as ha

SENTETIK = {"GRAM-ALTIN": ("GC=F", "Gram Altın (TL, hesaplanan)"), "GRAM-GUMUS": ("SI=F", "Gram Gümüş (TL, hesaplanan)")}
ONS_GRAM = 31.1035


# ======================= YÜKLEME =======================
def fiyatsiz_satirlari_at(h):
    """Yahoo bazen son günü fiyatsız (NaN) ama hacimli döndürür; o satırlar atılır."""
    if h is None or "Close" not in getattr(h, "columns", []):
        return h
    return h[h["Close"].notna()]


@st.cache_data(ttl=900, show_spinner="Veri çekiliyor...")
def yukle(sembol):
    from concurrent.futures import ThreadPoolExecutor

    def _hist():
        try:
            return fiyatsiz_satirlari_at(yf.Ticker(sembol).history(period="max", auto_adjust=True))  # bölünme/temettüye göre düzeltilmiş
        except Exception:
            return None

    def _v():
        try:
            return ha.veri_topla(sembol)
        except (SystemExit, Exception):
            return None

    with ThreadPoolExecutor(max_workers=2) as ex:      # tam geçmiş ve şirket bilgisi aynı anda
        fh, fv = ex.submit(_hist), ex.submit(_v)
        return fh.result(), fv.result()


@st.cache_data(ttl=900, show_spinner="Endeks verisi çekiliyor...")
def benchmark_yukle(sembol):
    try:
        return fiyatsiz_satirlari_at(yf.Ticker(sembol).history(period="max", auto_adjust=True))
    except Exception:
        return None


@st.cache_data(ttl=900, show_spinner=False)
def saatlik_yukle(sembol):
    """Son günlerin 60 dakikalık verisi (motorun 60 dk onayı için)."""
    try:
        return yf.Ticker(sembol).history(period="5d", interval="60m", auto_adjust=True)
    except Exception:
        return None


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
