"""Kaybolan özelliklerin geri getirilmesi (SARTNAME 6). Kaynak: eski/yatirim_paneli_asama3.py (b4bcc54'te panelden
kaldırılmıştı). Fonksiyonlar OTOMATİK olarak, değiştirilmeden kopyalandı (olcum dışı, yalnız bilgi).

Hiçbiri karar üretmez: panel bunları yalnız "Derin analiz" altında, "bilgi, AL/SAT değil" notuyla gösterir; karar
analiz_motoru'ndadır. Yatırım tavsiyesi değildir.
"""
# flake8: noqa
import math
import re
from decimal import Decimal as Dc

import numpy as np
import pandas as pd

from gostergeler import _tr, adx, atr, gostergeler, macd, obv, rsi, stoch
import html as _html

import hisse_analiz as ha


KANIT = {"Uzun vadeli trend": "Güçlü", "ADX (trend gücü)": "Orta", "Kısa vadeli trend": "Orta", "Kırılım": "Orta",
         "RSI": "Zayıf-orta", "MACD": "Zayıf-orta", "Hacim (OBV)": "Zayıf-orta", "RSI uyumsuzluğu": "Zayıf-orta",
         "MACD uyumsuzluğu": "Zayıf-orta", "Stokastik": "Zayıf", "Bollinger": "Zayıf (yön için)", "Fibonacci": "Zayıf",
         "Mum formasyonu": "Zayıf"}


KANIT_AGIRLIK = {"Güçlü": 3.0, "Orta": 2.0, "Zayıf-orta": 1.0, "Zayıf": 0.5, "Zayıf (yön için)": 0.5}


BIST_ADIM = ((20, 0.01), (50, 0.02), (100, 0.05), (250, 0.10), (500, 0.25), (1000, 0.50), (2500, 1.00))


def etiket(p):
    return "GÜÇLÜ" if p >= 75 else "OLUMLU" if p >= 55 else "NÖTR" if p >= 40 else "ZAYIF"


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


def otomatik_yorum_grafik(d, an, plan, haf, k_stop, k_hedef):
    # Plan verilmeden de çalışır (eskiden TypeError): ADX doğrudan veriden; giriş/stop/hedef satırları yalnız plan varsa yazılır
    _adx = plan["adx"] if plan else float(adx(d)[0].iloc[-1])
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
         f"- Trend gücü: ADX {_adx:.0f} ({adx_yorum(_adx)}); RSI {s['RSI']:.0f}."]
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
        h1 = an["direnc"][1][0] if len(an["direnc"]) > 1 else plan["hedef"] if plan else None
        L.append(f"- 🟢 **Yükseliş:** Günlük kapanış {fp(kr)} üstüne atarsa (hacim 20 günlük ortalamanın 1.5 katını aşarsa teyit güçlenir)"
                 + (f" ilk durak {fp(h1)}." if h1 is not None else " üstte başka yakın direnç görünmüyor."))
    elif not plan:
        L.append("- 🟢 **Yükseliş:** Üstte yakın direnç yok.")
    else:
        L.append(f"- 🟢 **Yükseliş:** Üstte yakın direnç yok; trend sürerse izleyen stop {fp(plan['izleyen'])} seviyesi takip edilebilir.")
    if ks:
        d1 = an["destek"][1][0] if len(an["destek"]) > 1 else plan["stop"] if plan else None
        L.append(f"- 🔴 **Düşüş:** Günlük kapanış {fp(ks)} altına inerse "
                 + (f"ilk durak {fp(d1)}." if d1 is not None else "altta başka yakın destek görünmüyor."))
    elif not plan:
        L.append("- 🔴 **Düşüş:** Altta yakın destek yok.")
    else:
        L.append(f"- 🔴 **Düşüş:** Altta yakın destek yok; ATR bazlı ilk referans {fp(plan['stop'])}.")
    if ks and kr:
        L.append(f"- ⚪ **Yatay:** Fiyat {fp(ks)} – {fp(kr)} bandında kalırsa yatay seyir sürer"
                 + (" (ADX de yatay piyasaya işaret ediyor)" if _adx < 20 else "")
                 + "; bu bant içinde trend sinyalleri sık yanıltır, kırılım yönü beklenir.")
    L.append("\n**Geçersiz kılma seviyesi**")
    yuk_gecersiz = fp(ks - 0.5 * a) if ks else fp(plan["stop"] if plan else fiyat - 2 * a)
    asg_gecersiz = fp(kr + 0.5 * a) if kr else fp(fiyat + (k_stop or 2) * a)
    if egilim == "yukarı":
        L.append(f"- Yükseliş görüşü, günlük kapanış **{yuk_gecersiz}** altına inerse geçersiz sayılır.")
    elif egilim == "aşağı":
        L.append(f"- Düşüş görüşü, günlük kapanış **{asg_gecersiz}** üstüne çıkarsa geçersiz sayılır.")
    else:
        L.append(f"- Net bir eğilim yok. Yukarı görüş {yuk_gecersiz} altında, aşağı görüş {asg_gecersiz} üstünde geçersiz olur.")
    if plan:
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


def ks_kaynak_metni(z, n=3):
    k = z["kaynaklar"][:n]
    return ", ".join(k) + (f" (+{len(z['kaynaklar']) - n})" if len(z["kaynaklar"]) > n else "")


def kanit_dengesi(oylar):
    """Kanıt ağırlıklı denge: −100 (tamamen aşağı) ile +100 (tamamen yukarı) arası."""
    top = pay = 0.0
    for ad, yon, _ in oylar:
        w = KANIT_AGIRLIK.get(KANIT.get(ad, "Zayıf"), 0.5)
        top += w
        pay += w * yon
    return (pay / top * 100) if top else 0.0


def _e(x):
    return _html.escape(str(x))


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


def elder_impulse(d):
    e13 = d["Close"].ewm(span=13, adjust=False).mean()
    h = d["MACDh"]
    if len(d) < 3 or pd.isna(h.iloc[-1]) or pd.isna(h.iloc[-2]):
        return None
    eu, hu = e13.iloc[-1] > e13.iloc[-2], h.iloc[-1] > h.iloc[-2]
    renk = "YEŞİL" if (eu and hu) else "KIRMIZI" if (not eu and not hu) else "MAVİ"
    return {"renk": renk, "ema13": float(e13.iloc[-1])}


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


# ---------------------------------------------------------------- SARTNAME 6: panel için tek giriş (yalnız bilgi)
OZELLIK_BASLIK = ["Minervini trend şablonu", "Wyckoff evresi", "VCP (oynaklık daralması)", "Elder impulse", "Weinstein evresi",
                  "Kademeli plan", "Kendi planını değerlendir (eski kurallar)", "Stop avı / likidite", "Benzer geçmiş",
                  "Kalite notu", "Analist konuşması", "Büyük oyuncu izi", "Gösterge anlatımı", "Çaba / sonuç",
                  "TD sayımı", "Ortalama düğümü"]
_KARAR_SOZ = re.compile(r"\b(AL|SAT|ALIM SİNYALİ|SATIŞ SİNYALİ|AL sinyali|SAT sinyali)\b")


def _bilgi(x):
    """AL/SAT kelimeleri karar gibi okunmasın: 'gözlem' etiketiyle değiştirilir."""
    return _KARAR_SOZ.sub("(gözlem)", re.sub(r"<[^>]+>", "", str(x)))


def _ozet(v):
    if v is None:
        return "Şu an tespit yok."
    if isinstance(v, str):
        return v
    if isinstance(v, dict):
        for k in ("metin", "ozet", "ad", "ud"):
            if isinstance(v.get(k), str):
                ek = [f"{kk}: {vv}" for kk, vv in v.items() if kk not in (k,) and isinstance(vv, (int, float, str))
                      and not isinstance(vv, bool)][:4]
                return v[k] + (" (" + "; ".join(ek) + ")" if ek else "")
        if "maddeler" in v:
            return " · ".join(("✓ " if ok else "✗ ") + m for ok, m in v["maddeler"])
        return "; ".join(f"{k}: {_ozet(x) if isinstance(x, (dict, list)) else x}" for k, x in list(v.items())[:6])
    if isinstance(v, (list, tuple)):
        if not v:
            return "Şu an tespit yok."
        return " · ".join(_ozet(x) if isinstance(x, (dict, list, tuple)) else str(x) for x in v[:6])
    return str(v)


def bolumler(d, an, sembol="", para=""):
    """[(başlık, metin)] — her biri ayrı denenir; hata veren 'hesaplanamadı' yazar, gizlenmez."""
    a = float(d["ATR"].iloc[-1])
    out = []

    def ekle(baslik, f):
        try:
            out.append((baslik, _bilgi(_ozet(f()))))
        except Exception as e:  # özellik gizlenmez
            out.append((baslik, f"Hesaplanamadı ({type(e).__name__})."))
    ns = ha.guvenli(lambda: net_seviyeler(d, an)) or {}
    haf = ha.guvenli(lambda: haftalik_trend(d))
    ekle("Minervini trend şablonu", lambda: minervini_listesi(d))
    ekle("Wyckoff evresi", lambda: wyckoff(d, yatay_bant(d, a)))
    ekle("VCP (oynaklık daralması)", lambda: vcp(d))
    ekle("Elder impulse", lambda: elder_impulse(d))
    ekle("Weinstein evresi", lambda: weinstein_evresi(d))
    ekle("Kademeli plan", lambda: kademeli_plan(d, an, ns))
    ekle("Kendi planını değerlendir (eski kurallar)",
         lambda: plan_degerlendir(an, float(d["Close"].iloc[-1]), float(d["Close"].iloc[-1]) - 1.5 * a,
                                  float(d["Close"].iloc[-1]) + 3 * a))
    ekle("Stop avı / likidite", lambda: likidite_analizi(d, a))
    ekle("Benzer geçmiş", lambda: benzer_gecmis(d))
    ekle("Kalite notu", lambda: ["Teknik uyum puanıdır, kazanma olasılığı değildir."] + [f"{fp(k[0])}: {kalite_notu(an, k[0], k[1])}" for k in (an.get("destek") or [])[:2]
                                  + (an.get("direnc") or [])[:2] if len(k) >= 2 and not isinstance(k[1], dict)])
    ekle("Analist konuşması", lambda: analist_konusma(d, an, ns, ana_trend_oku(d, haf), kisa_vade_oku(d), sembol, para))
    ekle("Büyük oyuncu izi", lambda: buyuk_oyuncu_izi(d))
    ekle("Gösterge anlatımı", lambda: otomatik_yorum_grafik(d, an, None, haf, None, None))
    ekle("Çaba / sonuç", lambda: caba_sonuc(d))
    ekle("TD sayımı", lambda: td_kurulum(d))
    ekle("Ortalama düğümü", lambda: ma_dugumu(d))
    return out
