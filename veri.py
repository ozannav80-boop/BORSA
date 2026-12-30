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


# ======================= HATA NEDENİ =======================
HATA = {}                        # {(ne, sembol): neden}. Fonksiyonlar yine None döndürür; neden buradan ekrana yazılır.


def _neden(ex):
    m = f"{type(ex).__name__} {ex}".lower()
    if "ratelimit" in m or "too many" in m or "429" in m:
        return "Yahoo geçici olarak çok istek dedi"
    if any(k in m for k in ("connection", "timeout", "resolve", "network", "curl", "bağlantı")):
        return "internet bağlantısı kurulamadı"
    return f"beklenmeyen hata ({type(ex).__name__})"


def _hata(ne, sembol, ex=None):
    """ex None ise 'başarılı ama boş' demektir."""
    HATA[(ne, sembol)] = _neden(ex) if ex is not None else "Yahoo bu sembol için veri döndürmedi"


def hata_nedeni(sembol, ne=None):
    """Son yüklemede oluşan hata(lar)ın sade metni; yoksa None."""
    m = [f"{n}: {v}" for (n, s), v in HATA.items() if s == sembol and (ne is None or n == ne)]
    return "; ".join(m) or None


def _gecmis(ne, sembol, **k):
    """Yahoo geçmişi; hata ya da boş sonuçta None ve HATA kaydı, başarıda kayıt silinir."""
    try:
        h = fiyatsiz_satirlari_at(yf.Ticker(sembol).history(auto_adjust=True, **k))   # bölünme/temettüye göre düzeltilmiş
    except Exception as ex:
        _hata(ne, sembol, ex)
        return None
    if h is None or h.empty:
        _hata(ne, sembol)
    else:
        HATA.pop((ne, sembol), None)
    return h


# ======================= YÜKLEME =======================
def fiyatsiz_satirlari_at(h):
    """Yahoo bazen son günü fiyatsız (NaN) ama hacimli döndürür; o satırlar atılır."""
    if h is None or "Close" not in getattr(h, "columns", []):
        return h
    return h[h["Close"].notna()]


INCE_HACIM, INCE_PAY = 5_000, 0.10     # günlük tablonun hacmi bu kadar düşükse saatlikle karşılaştırılır; saatlik hacmin onda birinden azsa tablo ölü kontrattandır


@st.cache_data(ttl=3600, max_entries=20, show_spinner=False)
def _saatlik_vadeli(sembol):
    h = fiyatsiz_satirlari_at(yf.Ticker(sembol).history(period="730d", interval="60m", auto_adjust=False))
    if h is None or not len(h):
        raise ValueError("saatlik veri boş")
    return h


def vadeli_kur(gunluk, saatlik):
    """Vadeli kontratın günlük mumlarını saatlikten kurar. Yahoo'nun günlük tablosu gümüş, platin ve bakırda vadesi biten, neredeyse işlem görmeyen kontrattan gelir
    (gümüş 25.11.2026: tablo 40,05'te düz çizgi, gerçek gün 38,42–41,68). Seans 18:00'de (New York) ertesi güne döner; kapanış uzlaşma saatindeki (13:00) fiyattır.
    Günlük tablo sağlamsa (altın, petrol, doğalgaz) ya da gün saatlikte yoksa satıra dokunulmaz; son satır canlı güne ait olabilir, o da aynen kalır."""
    if gunluk is None or saatlik is None or len(gunluk) < 30 or not len(saatlik):
        return gunluk
    s = saatlik.copy()
    ix = pd.DatetimeIndex(s.index)
    s.index = (ix.tz_localize("UTC") if ix.tz is None else ix).tz_convert("America/New_York").tz_localize(None)
    gx = pd.DatetimeIndex(gunluk.index)
    g = (gx.tz_localize(None) if gx.tz is not None else gx).normalize()
    yer = g.searchsorted((s.index + pd.Timedelta(hours=6)).normalize())                     # tatil seansı bir sonraki işlem gününe eklenir
    s, yer = s[yer < len(g)], yer[yer < len(g)]
    t = s.groupby(yer).agg({"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"})
    u = s[s.index.hour == 13]
    uz = u["Close"].groupby(yer[s.index.hour == 13]).last()
    t["Close"] = uz.reindex(t.index).fillna(t["Close"])
    t = t[(t.index > (t.index[0] if len(t) else 0)) & (t.index < len(g) - 1)]                # ilk gün yarım olabilir
    ort = gunluk["Volume"].iloc[t.index].tail(250).median()
    if len(t) < 30 or not t["Volume"].tail(250).median() > 0 or ort >= INCE_PAY * t["Volume"].tail(250).median():
        return gunluk
    x = gunluk.copy()
    x["Volume"] = x["Volume"].astype(float)
    for k in ("Open", "High", "Low", "Close", "Volume"):
        x.iloc[t.index, x.columns.get_loc(k)] = t[k].to_numpy(float)
    if "Adj Close" in x.columns:
        x.iloc[t.index, x.columns.get_loc("Adj Close")] = t["Close"].to_numpy(float)
    return x


def vadeli_duzelt(h, sembol):
    """Yalnız günlük hacmi şüpheli derecede düşük vadeli kontratlarda ağa çıkar; ötekilerde tablo aynen döner."""
    if h is None or not len(h) or not str(sembol).endswith("=F") or float(h["Volume"].tail(250).median()) >= INCE_HACIM:
        return h
    try:
        return vadeli_kur(h, _saatlik_vadeli(sembol))
    except Exception as ex:
        _hata("saatlik vadeli", sembol, ex)
        return h


@st.cache_data(ttl=900, show_spinner="Veri çekiliyor...")
def yukle(sembol):
    from concurrent.futures import ThreadPoolExecutor

    def _hist():
        return vadeli_duzelt(_gecmis("fiyat", sembol, period="max"), sembol)

    def _v():
        try:
            r = ha.veri_topla(sembol)
        except (SystemExit, Exception) as ex:
            _hata("şirket bilgisi", sembol, ex if not isinstance(ex, SystemExit) else None)
            return None
        HATA.pop(("şirket bilgisi", sembol), None)
        return r

    with ThreadPoolExecutor(max_workers=2) as ex:      # tam geçmiş ve şirket bilgisi aynı anda
        fh, fv = ex.submit(_hist), ex.submit(_v)
        return fh.result(), fv.result()


@st.cache_data(ttl=900, show_spinner="Endeks verisi çekiliyor...")
def benchmark_yukle(sembol):
    return vadeli_duzelt(_gecmis("endeks", sembol, period="max"), sembol)


@st.cache_data(ttl=900, show_spinner=False)
def saatlik_yukle(sembol):
    """Son günlerin 60 dakikalık verisi (motorun 60 dk onayı için)."""
    return _gecmis("60 dakikalık veri", sembol, period="5d", interval="60m")


@st.cache_data(ttl=43200, max_entries=400, show_spinner=False)
def _onceki_gun(sembol, gun):
    """onceki_gun'ün ağ kısmı. Geçmiş gün değişmez, uzun saklanır; veri gelmezse hata verir ki boş sonuç saklanmasın."""
    t, g = yf.Ticker(sembol), pd.Timestamp(gun)
    h = fiyatsiz_satirlari_at(t.history(start=str((g - pd.Timedelta(days=7)).date()), end=str(g.date()), interval="1m", auto_adjust=False))
    if h is None or not len(h):
        raise ValueError("dakikalık veri boş")
    gunler = sorted(set(h.index.date))
    x, d = h[h.index.date == gunler[-1]], gunler[-1]
    t.history(start=str(d), end=str(d + pd.Timedelta(days=1)), interval="1m", auto_adjust=False)
    return dict(gun=d, Open=float(x["Open"].iloc[0]), High=float(x["High"].max()), Low=float(x["Low"].min()), Close=float(x["Close"].iloc[-1]), Volume=float(x["Volume"].sum()),
                onceki=float((t.history_metadata or {}).get("chartPreviousClose") or 0) or None, gunler=gunler)


def onceki_gun(sembol, gun):
    """gun'den önceki son işlem gününün mumu, dakikalık veriden: {gun, Open, High, Low, Close, Volume, onceki, gunler} ya da None.
    Yahoo bir günü günlük tablodan saatlerce eksik bırakabiliyor (22.12.2026'da 21.12 yoktu). Açılış, en yüksek, en düşük günlük mumla aynıdır; hacim kapanış
    seansı olmadığı için %4-11 eksiktir. Close dakikanın son fiyatıdır: resmî kapanış canli_gun'un 'onceki' alanındadır."""
    try:
        return _onceki_gun(sembol, gun)
    except Exception as ex:
        _hata("önceki gün", sembol, ex)
        return None


@st.cache_data(ttl=43200, max_entries=60, show_spinner=False)
def _endeks_oncekisi(sembol, gun):
    """BIST endeksinin gun'den önceki kapanışı, günlük tablodan. Yahoo'nun chartPreviousClose alanı BIST endekslerinde bir gün geriden gelebiliyor (30.12.2026: 29.12'nin 11.475,90'ı yerine 28.12'nin 11.043,30'u;
    site %+0,36 yerine %+4,29 yazdı). Tabloda son işlem günü eksikse o günün dakikalık son fiyatı. Veri gelmezse hata verir ki boş sonuç saklanmasın."""
    import numpy as np
    g = pd.Timestamp(gun).date()
    k = yf.Ticker(sembol).history(start=str(g - pd.Timedelta(days=20)), end=str(g + pd.Timedelta(days=1)), auto_adjust=False)["Close"].dropna()
    k = k[[pd.Timestamp(t).date() < g for t in k.index]]
    if not len(k):
        raise ValueError("günlük kapanış boş")
    son = pd.Timestamp(k.index[-1]).date()
    if np.busday_count(son, g) > 1:                                             # arada tatil mi var, tabloda gün mü eksik?
        d = onceki_gun(sembol, str(g))
        if d and d["gun"] > son:
            return float(d["Close"])
    return float(k.iloc[-1])


def _onceki_kapanis(sembol, gun, yahoo):
    """Önceki kapanış: BIST endeksinde günlük tablodan, ötekilerde Yahoo'nun yazdığı. Tablo gelmezse yine Yahoo'nunki."""
    from enstruman import BIST_ENDEKSLER
    v = float(yahoo or 0) or None
    if sembol not in BIST_ENDEKSLER:
        return v
    try:
        return _endeks_oncekisi(sembol, str(gun)) or v
    except Exception as ex:
        _hata("endeksin önceki kapanışı", sembol, ex)
        return v


@st.cache_data(ttl=55, show_spinner=False)
def canli_gun(sembol):
    """Son işlem gününün anlık hali: 1 dakikalık mumlar + Yahoo'nun son fiyatı. Günlük tablo o günü geç ya da boş verse de çalışır.
    {gun, Open, High, Low, Close, Volume, saat, onceki, an} ya da None. an: fiyatın tam zamanı. Kriptoda dakikalık hacim toplamı şişkindir, kaynağın son 24 saat hacmi kullanılır. BIST için Yahoo yaklaşık 15 dakika gecikmelidir."""
    try:
        t = yf.Ticker(sembol)
        h = fiyatsiz_satirlari_at(t.history(period="1d", interval="1m", auto_adjust=False))
        m = t.history_metadata or {}
        z = m["regularMarketTime"]
        z = z if isinstance(z, pd.Timestamp) else pd.Timestamp(z, unit="s", tz="UTC")
        if h is None or not len(h) or h.index[-1].date() != z.tz_convert(h.index.tz).date():      # açılıştan önce "bugün" boş gelir; son işlem gününün kendi dakikaları istenir (yoksa sayfa bir gün geriye düşer)
            g = z.tz_convert(m.get("exchangeTimezoneName") or "Europe/Istanbul").date()
            h = fiyatsiz_satirlari_at(t.history(start=str(g), end=str(g + pd.Timedelta(days=1)), interval="1m", auto_adjust=False))
            m = {**m, "chartPreviousClose": (t.history_metadata or {}).get("chartPreviousClose")}
        z = z.tz_convert(h.index.tz) if len(h) and h.index.tz is not None else z
        son = float(m["regularMarketPrice"])
        if not len(h) and son > 0:                                              # açılıştan sonraki ilk dakikalar: saat bugüne döndü, mum henüz yok; son tamamlanmış gün verilir
            d, kap = onceki_gun(sembol, str(z.date())), _onceki_kapanis(sembol, z.date(), m.get("chartPreviousClose"))
            return d and kap and dict(gun=d["gun"], Open=d["Open"], High=max(d["High"], kap), Low=min(d["Low"], kap), Close=kap, Volume=d["Volume"], saat="kapanış", onceki=_onceki_kapanis(sembol, d["gun"], d["onceki"]), sembol=sembol) or None
        if not len(h) or h.index[-1].date() != z.date() or not son > 0:
            return None
        return dict(gun=z.date(), Open=float(h["Open"].iloc[0]), High=max(float(h["High"].max()), float(m.get("regularMarketDayHigh") or 0), son),
                    Low=min(float(h["Low"].min()), float(m.get("regularMarketDayLow") or 1e18), son), Close=son,
                    Volume=float((m.get("regularMarketVolume") if str(sembol).endswith(("-USD", "-USDT")) else None) or max(h["Volume"].sum(), m.get("regularMarketVolume") or 0)), an=z, saat=f"{z.tz_convert('Europe/Istanbul'):%H:%M}", sembol=sembol, onceki=_onceki_kapanis(sembol, z.date(), m.get("chartPreviousClose") or m.get("previousClose")))      # previousClose sabah erkenden yeni güne döner; chartPreviousClose istenen günden önceki kapanıştır
    except Exception as ex:
        _hata("anlık fiyat", sembol, ex)
        return None


def bolunme_duzelt(h):
    """BIST: kaynağa işlenmemiş bedelsiz/bölünme (tek günde kalıcı %35+ değişim; günlük sınır %10) varsa önceki fiyatlar orana göre ölçeklenir.
    Kural ölçüm verisiyle aynıdır (olcum/veri_duzelt.py). Sıçrama yoksa tablo olduğu gibi döner."""
    if h is None or len(h) < 2:
        return h
    from olcum.veri_duzelt import buyuk_sicramalar
    kalici = [(t, oran) for t, _, k, oran in buyuk_sicramalar(h.dropna(subset=["Close"])) if k]
    if not kalici:
        return h
    x = h.copy()
    for t, oran in kalici:
        o = x.index < t
        x.loc[o, ["Open", "High", "Low", "Close"]] *= oran
        x["Volume"] = x["Volume"].astype(float)
        x.loc[o, "Volume"] /= oran
    return x


def _arayi_doldur(h, c):
    """Anlık günle tablodaki bir önceki gün arasında kayıp işlem günü varsa dakikalık veriden ekler. Emin olunamıyorsa tabloya dokunmaz."""
    import numpy as np
    if not c.get("sembol") or not c.get("onceki"):
        return h
    esas = h["Close"].dropna()
    once = [pd.Timestamp(t) for t in esas.index[-4:] if pd.Timestamp(t).date() < c["gun"]]
    if not once or np.busday_count(once[-1].date(), c["gun"]) <= 1:
        return h
    d = onceki_gun(c["sembol"], str(c["gun"]))
    p = once[-1].date()
    if not d or d["gun"] <= p or any(p < g < d["gun"] for g in d["gunler"]) or not d["onceki"] or abs(float(esas[once[-1]]) / d["onceki"] - 1) > 0.01:
        return h                                                  # tatil, birden çok kayıp gün ya da farklı fiyat ölçeği
    x, t, kap = h.copy(), pd.Timestamp(d["gun"], tz=once[-1].tz), float(c["onceki"])
    if t not in x.index:
        x.loc[t] = {k: 0.0 for k in x.columns}
    for k, v in dict(Open=d["Open"], High=max(d["High"], kap), Low=min(d["Low"], kap), Close=kap, Volume=d["Volume"]).items():
        x.loc[t, k] = v
    if "Adj Close" in x.columns:
        x.loc[t, "Adj Close"] = kap
    return x.sort_index()


def vade_farki(h, c, sembol):
    """Vadeli kontrat değişirken Yahoo'nun anlık fiyatı yeni vadeye geçer, günlük tablo birkaç gün eski vadede kalır (27.12.2026: Brent 87,94 / 90,80; doğalgaz 3,126 / 3,444).
    Aynı günün iki fiyatı %1'den çok ayrıysa (yeni vade, eski vade); yoksa None."""
    if not str(sembol).endswith("=F") or h is None or not c:
        return None
    k = h["Close"].dropna()
    if not len(k):
        return None
    son = pd.Timestamp(k.index[-1]).date()
    yeni = c["Close"] if c["gun"] == son else c["onceki"] if c["gun"] > son else None      # yeni gün başladıysa önceki kapanışlar kıyaslanır
    return (float(c["Close"]), float(k.iloc[-1])) if yeni and abs(yeni / float(k.iloc[-1]) - 1) > .01 else None


def canli_ekle(h, c):
    """Günlük tabloya anlık günü ekler ya da o günün satırını tazeler. Arada eksik gün, bölünme ya da başka bir uyumsuzluk varsa dokunmaz."""
    if h is None or not len(h) or not c:
        return h
    h = _arayi_doldur(h, c)
    son = pd.Timestamp(h.index[-1])
    if c["gun"] < son.date():
        return h
    yeni = c["gun"] > son.date()
    esas = h["Close"].dropna()
    esas = esas if yeni else esas[[pd.Timestamp(t).date() < c["gun"] for t in esas.index[-3:]] if len(esas) <= 3 else [True] * (len(esas) - 3) + [pd.Timestamp(t).date() < c["gun"] for t in esas.index[-3:]]]
    if not len(esas) or not c["onceki"] or abs(float(esas.iloc[-1]) / c["onceki"] - 1) > 0.01:
        return h                                                  # önceki kapanış tutmuyor: gün eksik ya da fiyat ölçeği değişmiş
    t = pd.Timestamp(c["gun"], tz=son.tz) if yeni else h.index[-1]
    x = h.copy()
    if yeni:
        x.loc[t] = {k: 0.0 for k in x.columns}
    for k in ("Open", "High", "Low", "Close", "Volume"):
        x.loc[t, k] = c[k]
    if "Adj Close" in x.columns:
        x.loc[t, "Adj Close"] = c["Close"]
    return x


HACIM_TASMA = 2 ** 30                                      # Yahoo'nun BIST günlük hacmi bu sayıda taşıp sıfırdan başlıyor (22.12.2026: SASA'da 250 günün 219'u)
SAATLIK_PAY = 0.82                                         # sağlam günlerde saatlik mumların toplamı günlük hacmin ortanca bu kadarı (kapanış seansı saatlikte yok)


@st.cache_data(ttl=3600, max_entries=60, show_spinner=False)
def _saatlik_gun(sembol):
    """{'hacim': {'YYYY-AA-GG': toplam}, 'kapanis': {...: son fiyat}}, saatlik mumlardan son 730 gün. Veri gelmezse hata verir ki boş sonuç saklanmasın."""
    h = yf.Ticker(sembol).history(period="730d", interval="60m", auto_adjust=False)
    if h is None or not len(h):
        raise ValueError("saatlik veri boş")
    g = h.groupby([str(t)[:10] for t in h.index])
    return dict(hacim=g["Volume"].sum().to_dict(), kapanis=g["Close"].last().to_dict())


def _saatlik_hacim(sembol):
    return _saatlik_gun(sembol)["hacim"]


def _kucuk_aday(h):
    """Günlük %10 sınırını aşan ama %35'in altında kalan (bolunme_duzelt'e takılmayan) günler: [(tarih, önceki tarih, oran)]."""
    c = h["Close"].dropna().tail(480)
    r = c / c.shift(1)
    return [(t, c.index[i - 1], float(v)) for i, (t, v) in enumerate(r.items()) if i and (.65 <= v < .895 or 1.105 < v <= 1.5)]


def kucuk_bolunmeler(h, sembol):
    """Yarım işlenmiş sermaye artırımı: günlük tabloda sınırı aşan sıçrama var, aynı gün saatlik veride yok (CANTE 26.01.2026: %−15,9 / %+0,5). [(tarih, çarpan)].
    Sıçrama iki kaynakta da varsa (BUCIM 10.12.2026, temettü günleri) gerçek sayılır ve dokunulmaz."""
    if h is None or not len(h) or not str(sembol).endswith(".IS") or sembol.startswith("XU"):
        return []
    aday = _kucuk_aday(h)
    if not aday:
        return []
    try:
        k = _saatlik_gun(sembol)["kapanis"]
    except Exception as ex:
        _hata("saatlik kapanış", sembol, ex)
        return []
    out = []
    for t, p, v in aday:
        a, b = k.get(str(t)[:10]), k.get(str(p)[:10])
        if a and b and .895 <= a / b <= 1.105 and not .9 <= v / (a / b) <= 1.12:
            out.append((t, v / (a / b)))
    return out


def kaynak_duzelt(h, sembol):
    """BIST günlük tablosunun iki kaynak hatası: yarım işlenmiş sermaye artırımı ve taşan hacim. Hata yoksa tablo aynen döner."""
    for t, carpan in kucuk_bolunmeler(h, sembol):
        h = h.copy()
        once = h.index < t
        h.loc[once, [k for k in ("Open", "High", "Low", "Close", "Adj Close") if k in h.columns]] *= carpan
        h["Volume"] = h["Volume"].astype(float)
        h.loc[once, "Volume"] /= carpan
    return hacim_duzelt(h, sembol)


def hacim_tasma(gunluk, saatlik):
    """Taşmış günlük hacmin gerçeği: günlük + n x 2^30. n, saatlik toplamın olağan payına (0,82) en yakın düşen tam sayı. Taşma yoksa günlük aynen döner."""
    if not saatlik or saatlik <= gunluk * 1.02:
        return gunluk
    n0 = int(-(-(saatlik - gunluk) // HACIM_TASMA))
    return min((gunluk + n * HACIM_TASMA for n in range(max(n0, 1), n0 + 3)), key=lambda v: abs(saatlik / v - SAATLIK_PAY))


def hacim_duzelt(h, sembol):
    """BIST: günde 1 milyar lotu aşan hisselerde (SASA, CANTE, HEKTS, ISCTR) taşmış günlük hacmi düzeltir. Ötekilerde ağa çıkmaz, tablo aynen döner."""
    if h is None or not len(h) or not str(sembol).endswith(".IS") or not float(h["Volume"].tail(250).max()) > .6 * HACIM_TASMA:
        return h
    try:
        k = _saatlik_hacim(sembol)
    except Exception as ex:
        _hata("saatlik hacim", sembol, ex)
        return h
    son = [str(t)[:10] for t in h.index[-260:]]
    yeni = [hacim_tasma(float(v), float(k.get(g, 0) or 0)) for g, v in zip(son, h["Volume"].iloc[-260:])]
    x = h.copy()
    x["Volume"] = x["Volume"].astype(float)
    x.iloc[-len(yeni):, x.columns.get_loc("Volume")] = yeni
    return x


def bosluk_var(h, simdi=None):
    """BIST günlük tablosunun sonunda kayıp işlem günü olabilir mi? (iki satır arasında ya da son satırla bugün arasında tam bir iş günü yok). Tatilde de True döner; doldurma o zaman bir şey bulmaz."""
    import numpy as np
    if h is None or not len(h):
        return False
    simdi = simdi or pd.Timestamp.now(tz="Europe/Istanbul")
    g = [pd.Timestamp(t).date() for t in h["Close"].dropna().index[-2:]]
    return bool(g) and (np.busday_count(g[-1], simdi.date()) > (0 if simdi.hour >= 19 and simdi.weekday() < 5 else 1) or (len(g) == 2 and np.busday_count(g[0], g[1]) > 1))


def bosluk_doldur(tablolar, simdi=None):
    """{sembol: günlük tablo} -> aynı sözlük; sonunda boşluk olan BIST tabloları anlık ve dakikalık veriden tamamlanır, taşmış hacimler düzeltilir; ötekiler aynen kalır."""
    from concurrent.futures import ThreadPoolExecutor
    eksik = [s for s, h in tablolar.items() if s.endswith(".IS") and bosluk_var(h, simdi)]
    tasan = [s for s, h in tablolar.items() if s.endswith(".IS") and h is not None and len(h) and s != "XU100.IS" and (float(h["Volume"].tail(250).max()) > .6 * HACIM_TASMA or _kucuk_aday(h))]
    if not eksik and not tasan:
        return tablolar

    def al(s):
        try:
            h = canli_ekle(tablolar[s], canli_gun(s)) if s in eksik else tablolar[s]
            return s, kaynak_duzelt(h, s) if s in tasan else h
        except Exception:
            return s, tablolar[s]
    with ThreadPoolExecutor(12) as p:
        return {**tablolar, **dict(p.map(al, sorted({*eksik, *tasan})))}


def varlik_turu(sembol):
    """Eski beş türlü ayrım; ayrıntılı tür (BIST spot / VİOP / ABD / emtia ...) için enstruman.tur()."""
    import enstruman
    return enstruman.varlik_turu(sembol)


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
            ons = vadeli_duzelt(yf.Ticker(ana).history(period="max", auto_adjust=True), ana)
            kur = yf.Ticker("USDTRY=X").history(period="max", auto_adjust=True)
            hist = sentetik_gram(ons, kur)
        except Exception as ex:
            _hata("fiyat", sembol, ex)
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
