"""Kurumsal teknik analiz raporu (5 başlık): yönetici özeti ve rejim, çok ekollü görünüm, senaryolar ve R:R,
eksik veri ve araştırma aksiyonları, öğrenme notu / backtest hipotezi.

Tek giriş: uret(sembol, d, endeks=None, ta=None, kanit_satirlari=None, karne_cumle=None) → markdown metni.
  d: gostergeler() çıktısı (günlük, en az ~1 yıl); endeks: endeksin OHLCV tablosu; ta: trader.analiz(d) sonucu.

Kurallar (PLAN.md): veride olmayan hiçbir seviye yazılmaz; her senaryonun tetikleyicisi, hedefi ve iptal koşulu vardır;
testte tutmayan okumalar 'tarif' olarak etiketlenir. Eşit tepe/dip kabulü, FVG dolması ve geri test girişi RAPOR_13'te,
çapalı VWAP RAPOR_14'te, hacim profili, birikim/dağıtım, OBV, Keltner sıkışması ve rejim girişleri RAPOR_15'te ölçüldü: '[ARAŞTIRMA GEREKLİ]' bölümü test edilecek hipotezleri listeler.
Yatırım tavsiyesi değildir.
"""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from seviyeler import _pivotlar

HIPOTEZ_DOSYA = Path(__file__).resolve().parent / "olcum" / "sonuclar" / "hipotez_istatistik.json"
HIPOTEZ2_DOSYA = Path(__file__).resolve().parent / "olcum" / "sonuclar" / "hipotez2_istatistik.json"
VWAP_DOSYA = Path(__file__).resolve().parent / "olcum" / "sonuclar" / "vwap_istatistik.json"
OKUMA_DOSYA = Path(__file__).resolve().parent / "olcum" / "sonuclar" / "okumalar_istatistik.json"


def _hipotez_durumu(dosya=None):
    """olcum/hipotez_testi.py (H1, H2) ve olcum/hipotez2_testi.py (H3–H5) çıktıları birleşik (yoksa None:
    hipotezler 'ölçülecek' diye yazılır)."""
    out = {}
    for f in ([dosya] if dosya else [HIPOTEZ_DOSYA, HIPOTEZ2_DOSYA, VWAP_DOSYA, OKUMA_DOSYA]):
        try:
            out.update(json.loads(Path(f).read_text(encoding="utf-8")))
        except Exception:
            pass
    return out or None


def _uc(z, k):
    """Üç dönemin endekse göre 10 günlük fazla getirisi: 'geliştirmede …, doğrulamada …, son 12 ayda …'."""
    return (f"geliştirmede {_y(z['gelistirme'][k]['fazla'], 2)}, doğrulamada {_y(z['dogrulama'][k]['fazla'], 2)}, "
            f"son 12 ayda {_y(z['son_sinav'][k]['fazla'], 2)}")


def _r(x):
    return "—" if x is None or not np.isfinite(x) else f"{x:+.2f}".replace(".", ",").replace("-", "−")


def _f(x, nd=2):
    if x is None or not np.isfinite(x):
        return "—"
    return f"{x:,.{nd}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _y(x, nd=1, isaret=True):
    if x is None or not np.isfinite(x):
        return "—"
    s = f"{abs(x) * 100:.{nd}f}".replace(".", ",")
    return (("+" if x >= 0 else "−") if isaret else "") + "%" + s


def _tarih(t):
    return f"{pd.Timestamp(t):%d.%m.%Y}"


# ---------------------------------------------------------------- ölçümler
def olcumler(d, endeks=None):
    """Raporun kullandığı bütün sayılar (yalnızca d'nin son gününe kadarki veriyle)."""
    d = d.dropna(subset=["Close"])
    c, h, l, o, v = (d[k] for k in ("Close", "High", "Low", "Open", "Volume"))
    s = d.iloc[-1]
    a = float(s["ATR"])
    m = {"tarih": d.index[-1], "kapanis": float(s["Close"]), "acilis": float(s["Open"]), "yuksek": float(s["High"]),
         "dusuk": float(s["Low"]), "onceki": float(c.iloc[-2]), "atr": a, "atr_y": a / float(s["Close"])}
    m["atr_medyan"] = float((d["ATR"] / c).tail(250).median())
    hacim_ort = d["HACIM_ORT"].shift(1).iloc[-1] if "HACIM_ORT" in d else np.nan
    m["hacim_kat"] = float(v.iloc[-1] / hacim_ort) if hacim_ort and hacim_ort > 0 else None
    for k in ("RSI", "ADX", "PDI", "MDI", "STK", "STD", "MACD", "MACDs", "MACDh", "SMA20", "SMA50", "SMA100", "SMA200", "BBu", "BBl"):
        m[k] = float(s[k]) if k in s and np.isfinite(s[k]) else None
    m["adx_5"] = float(d["ADX"].iloc[-6]) if len(d) > 6 else None
    m["macdh_3"] = [float(x) for x in d["MACDh"].iloc[-4:-1]]
    tp = (h + l + c) / 3
    md = tp.rolling(20).apply(lambda x: np.mean(np.abs(x - x.mean())), raw=True)
    m["cci"] = float(((tp - tp.rolling(20).mean()) / (0.015 * md)).iloc[-1])
    bw = (d["BBu"] - d["BBl"]) / d["SMA20"]
    yz = bw.rolling(120).rank(pct=True)
    m["bb_yuzdelik"], m["bb_yuzdelik_5"] = float(yz.iloc[-1]), float(yz.iloc[-6])
    e20 = c.ewm(span=20, adjust=False).mean()
    kcu, kcl = e20 + 1.5 * d["ATR"], e20 - 1.5 * d["ATR"]
    sq = (d["BBu"] < kcu) & (d["BBl"] > kcl)
    m["squeeze"], m["squeeze_10"] = bool(sq.iloc[-1]), int(sq.tail(10).sum())
    m["kc"] = (float(kcu.iloc[-1]), float(kcl.iloc[-1]))
    y = d.tail(252)
    m["tepe52"], m["tepe52_t"] = float(y["High"].max()), y["High"].idxmax()
    m["dip52"], m["dip52_t"] = float(y["Low"].min()), y["Low"].idxmin()

    def avwap(bas):
        z = d.loc[bas:]
        return float((tp.loc[bas:] * z["Volume"]).sum() / z["Volume"].sum()) if z["Volume"].sum() > 0 else None

    m["avwap_tepe"], m["avwap_dip"] = avwap(m["tepe52_t"]), avwap(m["dip52_t"])
    vs = v.rolling(20).sum()
    m["vwap20"] = float(((tp * v).rolling(20).sum() / vs).iloc[-1]) if vs.iloc[-1] > 0 else None
    aralik = m["tepe52"] - m["dip52"]
    m["konum"] = (m["kapanis"] - m["dip52"]) / aralik if aralik > 0 else None    # 0 = dip, 1 = tepe (premium > 0,5)
    m["getiri"] = {n: float(c.iloc[-1] / c.iloc[-1 - n] - 1) for n in (20, 63, 126) if len(c) > n}
    m["likidite"] = likidite(d, a)
    m["fvg"] = fvg_listesi(d)
    m["endeks"] = endeks_baglami(c, endeks) if endeks is not None and len(endeks) > 260 else None
    return m


def likidite(d, a, bakis=250, tol=0.25):
    """Swing tepe/diplerden likidite havuzları. Eşit tepe/dip (aradaki fark < tol × ATR) daha güçlü havuz sayılır.
    Son gün havuzu aştıysa: kapanış öteye = 'kabul', geri dönüş = 'süpürme'."""
    x = d.tail(bakis)
    hi, lo = x["High"].to_numpy(float), x["Low"].to_numpy(float)
    ph, pl = _pivotlar(hi, lo)
    c = float(x["Close"].iloc[-1])
    sh, sl = float(x["High"].iloc[-1]), float(x["Low"].iloc[-1])

    def havuz(idx, fiy, yukari):
        out = []
        for i in idx:
            p = fiy[i]
            ayni = [j for j in idx if abs(fiy[j] - p) <= tol * a]
            out.append({"p": float(p), "tarih": x.index[i], "esit": len(ayni) >= 2})
        out.sort(key=lambda z: z["p"])
        tek = []
        for z in out:
            if tek and abs(z["p"] - tek[-1]["p"]) <= tol * a:
                tek[-1]["esit"] = True
                tek[-1]["p"] = max(tek[-1]["p"], z["p"]) if yukari else min(tek[-1]["p"], z["p"])
            else:
                tek.append(dict(z))
        return tek

    tepeler, dipler = havuz(ph, hi, True), havuz(pl, lo, False)
    ust = [z for z in tepeler if z["p"] > c]
    alt = sorted([z for z in dipler if z["p"] < c], key=lambda z: -z["p"])
    son_gun = []
    for z in tepeler:
        if sh > z["p"] and float(x["High"].iloc[-2]) <= z["p"]:
            son_gun.append({**z, "yon": "tepe", "sonuc": "kabul" if c > z["p"] else "süpürme"})
    for z in dipler:
        if sl < z["p"] and float(x["Low"].iloc[-2]) >= z["p"]:
            son_gun.append({**z, "yon": "dip", "sonuc": "kabul" if c < z["p"] else "süpürme"})
    return {"ust": ust[:3], "alt": alt[:3], "son_gun": son_gun}


def fvg_listesi(d, gun=60):
    """3 mumluk boşluklar (FVG). Durum: açık / kısmen / dolmuş (sonraki fiyatlara göre)."""
    hi, lo = d["High"].to_numpy(float), d["Low"].to_numpy(float)
    N = len(d)
    out = []
    for i in range(max(2, N - gun), N):
        if lo[i] > hi[i - 2]:
            alt, ust, yon = hi[i - 2], lo[i], "boğa"
            sonra = lo[i + 1:]
            dur = "dolmuş" if len(sonra) and sonra.min() <= alt else ("kısmen" if len(sonra) and sonra.min() < ust else "açık")
        elif hi[i] < lo[i - 2]:
            alt, ust, yon = hi[i], lo[i - 2], "ayı"
            sonra = hi[i + 1:]
            dur = "dolmuş" if len(sonra) and sonra.max() >= ust else ("kısmen" if len(sonra) and sonra.max() > alt else "açık")
        else:
            continue
        out.append({"yon": yon, "tarih": d.index[i - 1], "alt": float(alt), "ust": float(ust), "durum": dur})
    return [z for z in out if z["durum"] != "dolmuş"]


def endeks_baglami(c, endeks):
    from gostergeler import gostergeler
    from ozellikler import normalize
    e = gostergeler(normalize(endeks))
    s = e.iloc[-1]
    ec = e["Close"]
    idx = pd.DatetimeIndex(c.index)
    cc = pd.Series(c.to_numpy(float), index=(idx.tz_localize(None) if idx.tz is not None else idx).normalize())
    ei = ec.reindex(cc.index).ffill()
    r, re = np.log(cc).diff(), np.log(ei).diff()
    z = {"kapanis": float(s["Close"]), "sma50": float(s["SMA50"]), "sma200": float(s["SMA200"]), "rsi": float(s["RSI"]),
         "adx": float(s["ADX"]), "getiri": {n: float(ec.iloc[-1] / ec.iloc[-1 - n] - 1) for n in (20, 63)},
         "korelasyon60": float(r.tail(60).corr(re.tail(60))), "beta250": float(r.tail(250).cov(re.tail(250)) / re.tail(250).var())}
    z["rejim"] = ("düşüş" if z["kapanis"] < z["sma200"] and z["kapanis"] < z["sma50"]
                  else "yükseliş" if z["kapanis"] > z["sma200"] and z["kapanis"] > z["sma50"] else "karışık")
    return z


def rejim(m):
    """Trend / sıkışma / genişlemeye geçiş / yüksek volatilite / yatay-geçiş (kural tabanlı; trend girişleri RAPOR_15'te
    ölçüldü, tutmadı: etiket tarif olarak kalır)."""
    if m["atr_medyan"] and m["atr_y"] > 1.5 * m["atr_medyan"]:
        return "Yüksek volatilite", "ATR fiyatın %{} (1 yıllık medyanın 1,5 katından fazla): haber kaynaklı ya da kaotik hareket.".format(
            _f(m["atr_y"] * 100, 1))
    if m["bb_yuzdelik_5"] <= 0.2 and m["bb_yuzdelik"] >= m["bb_yuzdelik_5"] + 0.1:
        return "Sıkışmadan genişlemeye geçiş", (f"Bollinger genişliğinin son 120 gündeki yüzdeliği 5 gün önce %{m['bb_yuzdelik_5'] * 100:.0f} "
                                                f"(çok dar), bugün %{m['bb_yuzdelik'] * 100:.0f}: bantlar açılıyor.")
    if m["bb_yuzdelik"] <= 0.2 or m["squeeze"]:
        return "Sıkışma", f"Bollinger genişliğinin son 120 gündeki yüzdeliği %{m['bb_yuzdelik'] * 100:.0f} (çok dar)" + (
            "; Bollinger bantları Keltner kanalının içinde (squeeze)." if m["squeeze"] else ".")
    if m["ADX"] and m["ADX"] >= 25:
        yon = "yukarı" if (m["PDI"] or 0) > (m["MDI"] or 0) else "aşağı"
        return f"Trend ({yon})", f"ADX {_f(m['ADX'], 1)} (≥ 25), {'+DI' if yon == 'yukarı' else '−DI'} baskın."
    return "Yatay / geçiş", f"ADX {_f(m['ADX'], 1)} (< 25): yerleşik trend yok; trend göstergelerinin sahte sinyal riski yüksek."


# ---------------------------------------------------------------- senaryolar
def _seviye(lst, kosul):
    return [s for s in lst if kosul(s["p"])]


def senaryolar(m, ta):
    """Trader analizinin tetik/hedeflerinden yukarı ve aşağı senaryo; geri test ve kovalama için R:R."""
    sen = (ta or {}).get("senaryo") or {}
    hr = (ta or {}).get("harita") or {}
    c, a = m["kapanis"], m["atr"]
    ust, alt = hr.get("ust") or [], hr.get("alt") or []
    ty, tal = sen.get("tetik_yukari"), sen.get("tetik_asagi")
    # Bant yeni yukarı kırıldıysa kırılan üst sınır (tal) geri test seviyesidir; değilse yukarı senaryo ty üstü kapanıştır.
    kirildi = (((ta or {}).get("parcalar") or {}).get("bant") or {}).get("durum") == "yukarı kırıldı" and bool(tal) and tal < c
    ref = c if kirildi else (ty if ty and ty > c else c)          # hedefler bu seviyenin üstünden sayılır

    def topla(adaylar, ust_mu, sinir):
        out = []
        for p_ in sorted(adaylar, reverse=not ust_mu):
            if (p_ > sinir if ust_mu else p_ < sinir) and all(abs(p_ - x) > 0.3 * a for x in out):
                out.append(p_)
        return out[:3]

    hy = topla(list(sen.get("hedef_yukari") or []) + [s["p"] for s in ust] + [z["p"] for z in m["likidite"]["ust"]],
               True, ref + 0.5 * a)                     # yarım ATR'den yakın seviye hedef sayılmaz
    ha = topla(list(sen.get("hedef_asagi") or []) + [s["p"] for s in alt] + [z["p"] for z in m["likidite"]["alt"]],
               False, (tal or c) - 0.5 * a)
    rr = []
    if kirildi:
        giris_ana, ad_ana = tal, "Geri test"
        alt_destek = _seviye(alt, lambda p: p < tal - 0.3 * a)
        stop = (alt_destek[0]["p"] - 0.25 * a) if alt_destek else tal - a
        iptal = alt_destek[0]["p"] if alt_destek else tal - a
    elif ty and ty > c:
        giris_ana, ad_ana = ty, "Kırılım onayı"
        stop = ty - a
        iptal = ty - a
    else:
        giris_ana, ad_ana, stop, iptal = None, None, c - a, c - a

    def satir(ad, giris):
        risk = giris - stop
        if risk <= 0:
            return
        rr.append({"ad": ad, "giris": giris, "stop": stop, "risk": risk, "risk_atr": risk / a,
                   "hedefler": [(h_, (h_ - giris) / risk) for h_ in hy if h_ > giris][:2]})

    if giris_ana:
        satir(ad_ana, giris_ana)
    if kirildi:
        satir("Bugünden kovalama", c)
    return {"tercih": sen.get("tercih"), "pivot": sen.get("pivot"), "tetik_yukari": ty, "tetik_asagi": tal, "kirildi": kirildi,
            "hedef_yukari": hy, "hedef_asagi": ha, "stop": stop, "rr": rr, "iptal_yukari": iptal}


# ---------------------------------------------------------------- metin
def _sinyal_listeleri(m, ta):
    uy, ce = [], []
    p = (ta or {}).get("parcalar") or {}
    b = p.get("bant") or {}
    if b.get("durum") == "yukarı kırıldı":
        (uy if (m["hacim_kat"] or 0) >= 1.5 else ce).append(
            f"Yatay bant yukarı kırıldı (hacim {_f(m['hacim_kat'], 1)}×" + (")" if (m["hacim_kat"] or 0) >= 1.5 else "; hacim onayı yok)"))
    elif b.get("durum") == "aşağı kırıldı":
        ce.append("Yatay bant aşağı kırıldı")
    c = m["kapanis"]
    ort = [k for k in ("SMA20", "SMA50", "SMA200") if m[k]]
    ust_ort = [k for k in ort if c > m[k]]
    (uy if len(ust_ort) == len(ort) else ce if not ust_ort else ce).append(
        "Fiyat " + ("bütün ortalamaların üstünde" if len(ust_ort) == len(ort) else
                    "bütün ortalamaların altında" if not ust_ort else f"yalnızca {', '.join(ust_ort)} üstünde"))
    if m["SMA50"] and m["SMA200"]:
        (uy if m["SMA50"] > m["SMA200"] else ce).append("50g " + (">" if m["SMA50"] > m["SMA200"] else "<") + " 200g (uzun dizilim)")
    if m["ADX"] is not None:
        (uy if m["ADX"] >= 25 else ce).append(f"ADX {_f(m['ADX'], 1)}" + (" ≥ 25: trend gücü var" if m["ADX"] >= 25 else " < 25: trend gücü yok"))
    if m["MACDh"] is not None:
        (uy if m["MACDh"] > 0 else ce).append(f"MACD histogramı {'pozitif' if m['MACDh'] > 0 else 'negatif'} ({_f(m['MACDh'])})")
    if m["RSI"] is not None:
        if m["RSI"] > 70:
            ce.append(f"RSI {_f(m['RSI'], 0)}: aşırı alım bölgesi (trendde satış sinyali sayılmaz)")
        elif m["RSI"] >= 50:
            uy.append(f"RSI {_f(m['RSI'], 0)}: 50 üstü")
        else:
            ce.append(f"RSI {_f(m['RSI'], 0)}: 50 altı")
    if m["BBu"] and c > m["BBu"]:
        ce.append("Kapanış Bollinger üst bandının dışında: kısa vadeli gerilme")
    if m["konum"] is not None:
        (ce if m["konum"] > 0.5 else uy).append(
            f"52 haftalık aralığın %{m['konum'] * 100:.0f} konumunda ({'premium' if m['konum'] > 0.5 else 'discount'} bölge)")
    e = m["endeks"]
    if e:
        rs = m["getiri"].get(63, np.nan) - e["getiri"][63]
        (uy if rs > 0 else ce).append(f"Endekse göre 63 günlük göreli güç {_y(rs, 1).replace('%', '')} puan")
        (ce if e["rejim"] == "düşüş" else uy if e["rejim"] == "yükseliş" else ce).append(
            f"Endeks rejimi: {e['rejim']} (beta {_f(e['beta250'])})")
    return uy, ce


def uret(sembol, d, endeks=None, ta=None, kanit_satirlari=None, karne_cumle=None, analiz=None):
    """5 başlıklı kurumsal teknik rapor (markdown). Hata vermez; hesaplanamayan kısım '[EKSIK VERİ]' olarak yazılır.
    analiz: analiz_motoru.Analiz verilirse raporun başına tek motorun kararı (SARTNAME 3) eklenir; karar yalnız oradadır,
    aşağıdaki 5 başlık bilgi amaçlıdır."""
    if analiz is not None:
        import analiz_ekran as _ae
        govde = uret(sembol, d, endeks, ta, kanit_satirlari, karne_cumle)
        bas, kalan = govde.split("\n", 1)
        return (bas + "\n\n#### 0. Analiz motoru (karar yalnız burada)\n\n```\n" + _ae.pdf_bolumu(analiz) + "\n```\n"
                + "\nAşağıdaki bölümler eski okumalardır; bilgi amaçlıdır.\n" + kalan)
    if ta is None:
        import trader
        ta = trader.analiz(d)
    m = olcumler(d, endeks)
    rj, rj_not = rejim(m)
    sc = senaryolar(m, ta)
    uy, ce = _sinyal_listeleri(m, ta)
    p = (ta or {}).get("parcalar") or {}
    bist = sembol.endswith(".IS")
    c, a = m["kapanis"], m["atr"]
    kanitli = [k for k in (kanit_satirlari or []) if k.get("kanit") == "tuttu"]
    L = []
    piyasa = ("BIST" if bist else "Kripto" if sembol.endswith(("-USD", "-EUR", "-TRY", "-USDT")) else "FX" if sembol.endswith("=X")
              else "Emtia" if sembol.endswith("=F") or sembol.startswith("GRAM-") else "Endeks" if sembol.startswith("^") else "ABD")
    L.append(f"### Kurumsal teknik rapor · {sembol} · Günlük (1D) · {piyasa}")
    L.append(f"Veri: {_tarih(m['tarih'])} kapanışı. Rakamların tamamı bu veriden hesaplandı. **Yatırım tavsiyesi değildir.**")
    L.append("")
    # 1
    L.append("#### 1. Yönetici özeti ve piyasa rejimi")
    gun = (c / m["onceki"] - 1)
    L.append(f"* Son gün: kapanış **{_f(c)}** ({_y(gun)}), açılış {_f(m['acilis'])}, aralık {_f(m['dusuk'])} – {_f(m['yuksek'])}, "
             f"hacim 20 günlük ortalamanın **{_f(m['hacim_kat'], 1)}×**." + (" Kapanış günün yükseğinde." if m["yuksek"] - c <= 0.05 * a else ""))
    import trader as _T
    L.append(f"* **Rejim: {rj}.** {rj_not}" + (_T.okuma_notu("r1_trend_yukari") if rj == "Trend (yukarı)" else
                                               _T.okuma_notu("r2_trend_asagi") if rj == "Trend (aşağı)" else ""))
    if m["endeks"]:
        e = m["endeks"]
        L.append(f"* Endeks: rejim **{e['rejim']}** (63 gün {_y(e['getiri'][63])}; hisse {_y(m['getiri'].get(63))}); "
                 f"60 gün korelasyon {_f(e['korelasyon60'])}, beta {_f(e['beta250'])}.")
    if sc["tercih"]:
        yon = {"yukarı": "hafif yukarı", "aşağı": "hafif aşağı", "bekle": "nötr"}.get(sc["tercih"], sc["tercih"])
        L.append(f"* Grafik eğilimi (tarif, **testte tutmadı**): {yon}" + (f"; karar seviyesi {_f(sc['pivot'])}." if sc["pivot"] else "."))
    for k in kanitli:
        L.append(f"* Testte tutan: {k['ad']}: {k['durum']}")
    L.append("")
    # 2
    L.append("#### 2. Çok ekollü teknik görünüm")
    L.append("**Yapı ve fiyat hareketi**")
    for b in (ta or {}).get("bolumler") or []:
        if b["baslik"] in ("Piyasa yapısı", "Yatay bant", "Formasyon", "Son mumlar", "Son günlerin olayları"):
            L.append(f"* {b['baslik']}: {b['metin']}" + (f" _{b['kanit']}_" if b.get("kanit") else ""))
    L.append("**Likidite ve kurumsal iz (SMC/ICT, Wyckoff/VSA; bu projede ölçülmedi)**")
    lq = m["likidite"]
    for z in lq["son_gun"]:
        L.append(f"* Son gün {_f(z['p'])} {'tepe' if z['yon'] == 'tepe' else 'dip'} likiditesi alındı → **{z['sonuc']}** "
                 + ("(öteye kapanış: kırılım kabul gördü)" if z["sonuc"] == "kabul" else "(geri döndü: stop avı / tuzak adayı)"))
    if lq["ust"]:
        L.append("* Yukarı likidite havuzları: " + ", ".join(f"{_f(z['p'])}{' (eşit tepeler)' if z['esit'] else ''}" for z in lq["ust"]))
    if lq["alt"]:
        L.append("* Aşağı likidite havuzları: " + ", ".join(f"{_f(z['p'])}{' (eşit dipler)' if z['esit'] else ''}" for z in lq["alt"]))
    acik = sorted(m["fvg"], key=lambda z: abs((z["alt"] + z["ust"]) / 2 - c))[:4]
    if acik:
        L.append("* Açık/kısmen dolmuş FVG'ler (son 60 gün): " + "; ".join(
            f"{z['yon']} {_f(z['alt'])} – {_f(z['ust'])} ({_tarih(z['tarih'])}, {z['durum']})" for z in acik))
    if m["konum"] is not None:
        orta = (m["tepe52"] + m["dip52"]) / 2
        L.append(f"* Premium/discount: 52 haftalık {_f(m['dip52'])} – {_f(m['tepe52'])} aralığının orta noktası {_f(orta)}; fiyat "
                 f"%{m['konum'] * 100:.0f} konumunda (**{'premium' if m['konum'] > 0.5 else 'discount'}**).")
    L.append(f"* Anchored VWAP: 52h zirveden ({_tarih(m['tepe52_t'])}) {_f(m['avwap_tepe'])}, 52h dipten ({_tarih(m['dip52_t'])}) "
             f"{_f(m['avwap_dip'])}; 20 günlük VWAP {_f(m['vwap20'])}.")
    if m["hacim_kat"] is not None:
        gv = abs(c - m["acilis"]) / a
        L.append(f"* Çaba/sonuç (VSA): hacim {_f(m['hacim_kat'], 1)}×, gövde {_f(gv, 1)} ATR → "
                 + ("uyumlu (çaba sonuç verdi)." if (m["hacim_kat"] >= 1.3) == (gv >= 1) else
                    "uyumsuz (yüksek hacme küçük gövde: karşı taraf emiyor olabilir)." if m["hacim_kat"] >= 1.3 else
                    "düşük hacimle büyük gövde: katılım zayıf."))
    for b in (ta or {}).get("bolumler") or []:
        if b["baslik"] == "Hacim ve maliyet bölgeleri":
            L.append(f"* Hacim profili: {b['metin']}")
    L.append("**Momentum, trend ve volatilite**")
    L.append(f"* RSI {_f(m['RSI'], 1)} · MACD {_f(m['MACD'])} / sinyal {_f(m['MACDs'])} / histogram {_f(m['MACDh'])} "
             f"(önceki 3 gün {', '.join(_f(x) for x in m['macdh_3'])}) · ADX {_f(m['ADX'], 1)} (5 gün önce {_f(m['adx_5'], 1)}), "
             f"+DI {_f(m['PDI'], 1)}, −DI {_f(m['MDI'], 1)} · Stokastik %K/%D {_f(m['STK'], 1)}/{_f(m['STD'], 1)} · CCI(20) {_f(m['cci'], 1)}.")
    L.append(f"* ATR(14) {_f(a)} (fiyatın %{_f(m['atr_y'] * 100)}; 1 yıllık medyan %{_f(m['atr_medyan'] * 100)}) · Bollinger "
             f"{_f(m['BBl'])} – {_f(m['BBu'])} (genişlik yüzdeliği %{m['bb_yuzdelik'] * 100:.0f}) · Keltner {_f(m['kc'][1])} – {_f(m['kc'][0])}"
             f" · squeeze {'var' if m['squeeze'] else 'yok'} (son 10 günde {m['squeeze_10']} gün)."
             + (" Squeeze'in bitişi (kapanış EMA20'nin üstünde ya da altında) " + (
                 "ölçüldü, yön tahmini olarak tutmadı (RAPOR_15)." if not ((hd_ := _hipotez_durumu() or {}).get(
                     "k1_keltner_yukari", {}).get("gecti") or hd_.get("k2_keltner_asagi", {}).get("gecti"))
                 else "ölçüldü; ayrıntı RAPOR_15.") if m["squeeze_10"] and _hipotez_durumu() and "k1_keltner_yukari" in _hipotez_durumu()
                else ""))
    L.append(f"* Ortalamalar: 20g {_f(m['SMA20'])} · 50g {_f(m['SMA50'])} · 100g {_f(m['SMA100'])} · 200g {_f(m['SMA200'])}.")
    L.append("**Dalga, Fibonacci ve harmonik**")
    fib = p.get("fibonacci")
    L.append(f"* Fibonacci: {fib['metin']}" if fib else "* Fibonacci: [EKSIK VERİ] belirgin bir salınım bulunamadı.")
    L.append("* Elliott dalga sayımı ve harmonik kalıplar: mekanik tanımı ve ölçümü yok; sayım uydurulmaz (bkz. bölüm 4).")
    L.append("**Uyuşan ve çelişen sinyaller**")
    L.append("* Destekleyen: " + ("; ".join(uy) if uy else "—"))
    L.append("* Çelişen / zayıflatan: " + ("; ".join(ce) if ce else "—"))
    L.append("")
    # 3
    L.append("#### 3. Kritik bölgeler ve senaryolar")
    if sc["tetik_yukari"] or sc["tetik_asagi"]:
        L.append("**Yukarı senaryo**")
        if sc["kirildi"]:
            L.append(f"* Tetikleyici: (a) {_f(sc['tetik_asagi'])} seviyesine (kırılan üst sınır) düşük hacimli geri çekilme ve üstünde "
                     f"günlük kapanış, ya da (b) {_f(m['yuksek'])} üstünde, hacmi ≥ 1,5× olan günlük kapanış ve MACD histogramının pozitife dönmesi.")
        elif sc["tetik_yukari"] and sc["tetik_yukari"] > c:
            L.append(f"* Tetikleyici: {_f(sc['tetik_yukari'])} üstünde günlük kapanış, hacim ≥ 1,5×; tercihen ardından bu seviyede tutunan geri test.")
        else:
            L.append("* Tetikleyici: yakında veride tetik seviyesi yok.")
        L.append("* Hedefler: " + (", ".join(_f(x) for x in sc["hedef_yukari"]) if sc["hedef_yukari"] else "yakında veride seviye yok"))
        L.append(f"* İptal: {_f(sc['iptal_yukari'])} altında günlük kapanış.")
        L.append("**Aşağı senaryo**")
        if sc["tetik_asagi"]:
            L.append(f"* Tetikleyici: {_f(sc['tetik_asagi'])} altında günlük kapanış"
                     + (" (kırılım sonrası banda dönüş: sistemin kanıtlı 'başarısız yukarı kırılım' uyarısının koşuluna yakın)."
                        if sc["kirildi"] else "."))
        L.append("* Hedefler: " + (", ".join(_f(x) for x in sc["hedef_asagi"]) if sc["hedef_asagi"] else "yakında veride seviye yok"))
        L.append("* İptal: " + (f"yeniden {_f(max(c, m['yuksek']))} üstünde günlük kapanış." if sc["kirildi"] or not sc["tetik_asagi"]
                                else f"kırılımdan sonra yeniden {_f(sc['tetik_asagi'])} üstünde günlük kapanış (sahte kırılım)."))
    else:
        L.append("* [EKSIK VERİ] Seviye haritası üretilemedi; senaryo yazılmadı.")
    if sc["rr"]:
        L.append("**Risk/ödül (ATR ve yapı bazlı, alım yönü)**")
        L.append("| Kurulum | Giriş | Stop | Risk | H1 / R:R | H2 / R:R |")
        L.append("|---|---|---|---|---|---|")
        for r in sc["rr"]:
            hs = [f"{_f(h_)} / {_f(rr_, 1)}" for h_, rr_ in r["hedefler"]] + ["—", "—"]
            L.append(f"| {r['ad']} | {_f(r['giris'])} | {_f(r['stop'])} | {_f(r['risk'])} ({_f(r['risk_atr'], 1)} ATR) | {hs[0]} | {hs[1]} |")
        L.append(f"* Günlük ortalama hareket ≈ {_f(a)}. Stop 1 ATR'den yakınsa normal gürültüyle tetiklenme olasılığı yüksektir. "
                 "Pozisyon büyüklüğü risk tutarına göre hesaplanmalı.")
    if karne_cumle:
        L.append(f"* Sistemin plan karnesi: {karne_cumle}")
    L.append("")
    # 4
    L.append("#### 4. Eksik veriler ve araştırma aksiyonları")
    L.append("**[EKSIK VERİ]**")
    L.append("* Gün içi veri (15 dk/1 saat): seans VWAP'i, gün içi FVG ve likidite süpürmeleri hesaplanamadı.")
    if bist:
        L.append("* Aracı kurum dağılımı (AKD), takas, yabancı payı, açığa satış ve VİOP açık pozisyonu sistemde yok.")
        L.append("* BIST piyasa genişliği (yükselen/düşen, ortalama üstü hisse oranı) sistemde yok.")
    else:
        L.append("* Opsiyon akışı, açık pozisyon, kısa pozisyon oranı ve piyasa genişliği sistemde yok.")
    L.append("* Bilanço ve temettü takvimi resmi kaynaktan (KAP/SEC) doğrulanmadı.")
    if endeks is None:
        L.append("* Endeks verisi alınamadı: göreli güç ve beta hesaplanmadı.")
    L.append("**[ARAŞTIRMA GEREKLİ]** (olcum/ altyapısıyla, geliştirme 2018–2023 / doğrulama 2024+, maliyet sonrası ve endekse göre)")
    hip, olculen = [], []
    hd = _hipotez_durumu()
    if "genişleme" in rj or "Sıkışma" in rj:
        if hd and "h1" in hd:
            z = hd["h1"]
            olculen.append("Sıkışma sonrası gün yükseğinde, hacimli kırılım (H1): " + ("testte tuttu." if z["gecti"] else
                           f"ölçüldü, tutmadı. 10 günde endekse göre geliştirmede {_y(z['gelistirme']['10']['fazla'])}, doğrulamada "
                           f"{_y(z['dogrulama']['10']['fazla'])}, son 12 ayda {_y(z['son_sinav']['10']['fazla'])}; banda geri dönüşü "
                           "azaltıyor ama getiriyi tutarlı biçimde artırmıyor (olcum/RAPOR_11_HIPOTEZ.md)."))
        else:
            hip.append("Sıkışma (BB yüzdeliği ≤ %15) sonrası, gün yükseğine yakın kapanışlı ve hacmi ≥ 1,5× kırılım: mevcut bant "
                       "kırılımı olayından daha seçici mi; ilk 5 günde banda dönüş oranı düşüyor mu?")
    if m["endeks"] and m["endeks"]["rejim"] == "düşüş" and m["getiri"].get(63, 0) > m["endeks"]["getiri"][63]:
        if hd and "h2" in hd:
            z = hd["h2"]
            olculen.append("Düşen endekste göreli güç ≥ +25 puan (H2): " + ("testte tuttu." if z["gecti"] else
                           f"ölçüldü, tutmadı. 20 günde endekse göre geliştirmede {_y(z['gelistirme']['20']['fazla'])}, doğrulamada "
                           f"{_y(z['dogrulama']['20']['fazla'])}, son 12 ayda {_y(z['son_sinav']['20']['fazla'])} "
                           "(olcum/RAPOR_11_HIPOTEZ.md). Göreli güç tek başına devam sinyali sayılmaz."))
        else:
            hip.append("Endeks 200 günlük ortalamanın altındayken 63 günlük göreli gücü ≥ +25 puan olan hisselerin 20 günlük fazla getirisi.")
    if lq["son_gun"]:
        olculen.append("Likidite süpürmesi (son tepe/dip ötesine iğne, geri kapanış): ölçüldü, tutmadı (olcum/RAPOR_6_TRADER.md).")
        if hd and "h3" in hd:
            z = hd["h3"]
            olculen.append("Eşit tepe/dip likiditesinde 'kabul' (H3): ölçüldü, tutmadı. Eşit tepenin üstünde kapanıştan sonra 10 günde "
                           f"endekse göre {_uc(z, 'tepe_esit')}; yani yukarı devam beklentisi tutmadı. Eşit dibin altında kapanış "
                           f"uyarı olarak da tutmadı (son 12 ayda {_y(z['son_sinav']['dip_esit']['fazla'])}). (olcum/RAPOR_13_HIPOTEZ2.md)")
        else:
            hip.append("Eşit tepe/dip likiditesi aşıldığında 'kabul' (öteye kapanış) sonrası 10 günlük getiri.")
    if acik:
        if hd and "h4" in hd:
            z = hd["h4"]
            d_ = z["dogrulama"]
            olculen.append(
                "FVG dolması (H4, ≥ 0,25 ATR boşluklar): boğa FVG'lerin doğrulamada %{:.0f}'i 10, %{:.0f}'i 20 gün içinde doldu. "
                "Boğa FVG dolduktan sonra 'destek' beklentisi tutmadı (10 günde endekse göre {}). ".format(
                    (d_["dolma_boga"]["10"] or 0) * 100, (d_["dolma_boga"]["20"] or 0) * 100, _uc(z, "fvg_boga"))
                + ("Ayı FVG dolması (fiyatın yukarıdaki boşluğa geri çıkması) sonrası zayıflık önceden yazılan şartı geçti, ama "
                   f"etki küçük ({_uc(z, 'fvg_ayi')}; ilk iki dönemde aralık sıfırı içeriyor): tek başına sinyal sayılmaz."
                   if z.get("gecti_ayi") else "Ayı FVG dolması sonrası zayıflık da tutmadı.") + " (olcum/RAPOR_13_HIPOTEZ2.md)")
        else:
            hip.append("Açık FVG'lerin kaç gün içinde dolduğu ve dolduktan sonraki 10 günlük getiri (41 hisse, günlük).")
    if hd and "v1_dip_alti" in hd:
        g1, g2 = hd["v1_dip_alti"].get("gecti"), hd["v2_tepe_ustu"].get("gecti")
        olculen.append("Çapalı VWAP (son 120 günün dibinden/tepesinden, RAPOR_14): " + (
            "en az bir okuması testte tuttu; ayrıntı hacim satırında." if g1 or g2 else
            "ölçüldü, yön tahmini olarak tutmadı; rakamlar hacim satırında. Seviye olarak tarif edilir."))
    if hd and "o2_obv_neg" in hd:
        adlar = {"p1_deger_ustu": "değer alanının üstüne çıkış", "p2_deger_alti": "değer alanının altına iniş",
                 "b1_birikim": "birikim", "b2_dagitim": "dağıtım", "o1_obv_poz": "pozitif OBV uyumsuzluğu",
                 "o2_obv_neg": "negatif OBV uyumsuzluğu", "k1_keltner_yukari": "Keltner sıkışmasının yukarı bitişi",
                 "k2_keltner_asagi": "Keltner sıkışmasının aşağı bitişi", "r1_trend_yukari": "yukarı trend rejimine giriş",
                 "r2_trend_asagi": "aşağı trend rejimine giriş"}
        gec = [k for k in adlar if hd.get(k, {}).get("gecti")]
        olculen.append("Hacim profili, birikim/dağıtım, OBV, Keltner sıkışması ve rejim (RAPOR_15): "
                       + ", ".join(adlar[k] for k in adlar if k not in gec) + " ölçüldü, yön tahmini olarak tutmadı"
                       + ("; " + ", ".join(adlar[k] for k in gec) + " şartı geçti"
                          + (" ama etkisi küçük (tek başına sinyal sayılmaz)" if all(hd[k].get("zayif") for k in gec) else "")
                          if gec else "") + ". Bu okumalar tarif olarak kalır.")
    hip.append("Wyckoff fazı ve Elliott sayımı: mekanik tanım serbest parametre çok olduğu için veriye uydurmadan yazılamıyor; "
               "bu projede ölçülemez kabul edildi, rapor sayım yapmaz.")
    for i, x in enumerate(hip, 1):
        L.append(f"{i}. {x}")
    if olculen:
        L.append("**Ölçülmüş olanlar**")
        L += [f"* {x}" for x in olculen]
    L.append("")
    # 5
    L.append("#### 5. Öğrenme notu / backtest hipotezi")
    b = p.get("bant") or {}
    if sc["kirildi"] and len(sc["rr"]) == 2 and sc["rr"][0]["hedefler"] and sc["rr"][1]["hedefler"]:
        L.append(f"* Gözlem: kırılım gününde kovalamak R:R'yi {_f(sc['rr'][1]['hedefler'][0][1], 1)}'e indiriyor; kırılan seviyede geri "
                 f"test {_f(sc['rr'][0]['hedefler'][0][1], 1)} veriyor. Başarısız kırılım ise sistemin kanıtlı zayıflık uyarısı.")
        L.append("* Öğrenilen: kırılım sonrası tutunan geri test (yukarı) üç dönemde ölçüldü ve tutmadı (olcum/RAPOR_6_TRADER.md); "
                 "geri testin değeri sinyal gücünde değil, yalnızca daha yakın stop ile R:R'de. Tutan taraf aşağı yönlüdür: "
                 "kırılım sonrası banda dönüş ve aşağı geri test, sistemin kanıtlı zayıflık uyarılarıdır.")
        h5 = (_hipotez_durumu() or {}).get("h5")
        if h5:
            L.append("* Ölçüldü (H5, olcum/RAPOR_13_HIPOTEZ2.md): geri test limit emri işlem başı R'de kovalamayı "
                     + ("geçti." if h5["gecti"] else
                        f"geçmedi (geliştirme {_r(h5['gelistirme']['geri_R'])} / {_r(h5['gelistirme']['kov_R'])}, doğrulama "
                        f"{_r(h5['dogrulama']['geri_R'])} / {_r(h5['dogrulama']['kov_R'])}, son 12 ay {_r(h5['son_sinav']['geri_R'])} / "
                        f"{_r(h5['son_sinav']['kov_R'])} R; geri test / kovalama). Aynı kırılımda ikisi de işlem açtığında geri test "
                        f"biraz daha iyi (doğrulamada {_r(h5['dogrulama']['ayni_fark'])} R), ama limit dolmayan kırılımlar (%"
                        f"{(1 - (h5['dogrulama']['dolma'] or 0)) * 100:.0f}) en güçlüleri: beklemek onları kaçırıyor. "
                        "R:R tablosundaki geri test avantajı bu yüzden kâğıt üstündedir."))
        else:
            L.append("* Hipotez: geri test girişinin R:R avantajı gerçek mi? Geri test tetiklendiğinde stop (destek − 0,25 ATR) ve ilk "
                     "hedefle simülasyon; kırılım günü girişle aynı olaylarda karşılaştırma. Geçme kuralı: üç dönemde de işlem başı "
                     "R ortalaması kovalamadan yüksek, en az 100 / 30 / 10 olay.")
    else:
        rt = (_hipotez_durumu() or {}).get("_rejim_tarifi", {}).get(rj)
        if rt:
            L.append(f"* Gözlem: rejim '{rj}'. Bu rejimde geçirilen günlerin 10 gün sonrası endekse göre ortalama "
                     + " / ".join(_y(rt[dn]["fazla"]) if rt[dn]["fazla"] is not None else "—"
                                  for dn in ("gelistirme", "dogrulama", "son_sinav"))
                     + " (geliştirme / doğrulama / son 12 ay; RAPOR_15, tarif: ön kayıtlı şart değil, güven aralığı yok).")
        else:
            L.append(f"* Gözlem: rejim '{rj}'. Bu rejimde trend göstergelerinin sinyalleri ayrıca ölçülmeli.")
        ro = _T.rejim_ozeti()
        if ro:
            L.append("* Ölçüldü: kanıtlı uyarılar ve aylık sıralama rejime göre farklı mı? " + " ".join(
                v for v in (ro.get("uyari"), ro.get("siralama")) if v))
        else:
            L.append(f"* Hipotez: '{rj}' rejimindeki günlerde sistemin kanıtlı uyarıları ve aylık sıralama sinyali diğer "
                     "rejimlerden farklı sonuç veriyor mu? (rejime göre bölünmüş ölçüm)")
    L.append("")
    L.append("_Not: Bu rapor kural tabanlıdır; sıkışma kırılımı, göreli güç, likidite süpürmesi ve kabulü, FVG dolması, geri "
             "test girişi, çapalı VWAP, hacim profili, birikim/dağıtım, OBV, Keltner sıkışması ve rejim girişleri ölçüldü ve tek "
             "başına tutmadı (yalnızca negatif OBV uyumsuzluğu zayıf geçti). "
             "Testte tutan sinyaller yalnızca kanıt özetindekilerdir. Yatırım tavsiyesi değildir._")
    # Markdown: alt başlık, tablo ve tablodan sonraki liste önceki bloktan boş satırla ayrılmalı (yoksa listeye yapışır)
    out = []
    for i, x in enumerate(L):
        onceki = out[-1] if out else ""
        if onceki and ((x.startswith("**") and not onceki.startswith("**")) or (x.startswith("| ") and not onceki.startswith("|"))
                       or (not x.startswith("|") and onceki.startswith("|"))):
            out.append("")
        out.append(x)
    return "\n".join(out)
