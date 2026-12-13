"""TRADER sekmesi: dört swing kurulumu (K1–K4), piyasa filtresi, sabit işlem yönetimi, güç puanı, analist anlatımı,
sanal / gerçek işlem ve analist çağrısı karnesi. Tanımlar PLAN.md madde 30'dadır (ön kayıt 7c8c292); eşikler aşağıdaki
sabitlerdir ve sonuca bakarak değiştirilmez. Ölçüm: olcum/trader_kurulum_testi.py → olcum/RAPOR_TRADER.md.

Her şey yalnızca t gününe kadarki veriyle hesaplanır: seriler geriye bakan pencerelerle, seviye haritası x.iloc[:t+1] ile.
Gün içi işlem yok. Yatırım tavsiyesi değildir.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

KOK = Path(__file__).resolve().parent
SONUC_JSON = KOK / "olcum" / "sonuclar" / "trader_kurulum_istatistik.json"

HACIM_KAT = 1.2          # hacim teyidi
K2_HACIM_KAT = 1.5       # kırılım günü hacmi
RR_MIN = 2.0
TP2_ATR = 3.0            # TP2 girişten en fazla 3 ATR
K1_GERI_ATR = 1.0
K1_YAKIN_ATR = 0.5
K1_STOP_ATR = 0.5
K2_GUN, K2_DILIM = 15, 5
K2_YUKSEKLIK_ATR = 3.5   # trader.BANT_ATR ile aynı
K2_EGIM = 0.6            # trader.BANT_EGIM ile aynı
K2_STOP_ATR, K2_STOP_MAX = 0.3, 2.0
K3_GERI, K3_DIRENC_GUN, K3_YAKIN_ATR, K3_STOP_ATR = 10, 60, 0.5, 0.7
K4_DESTEK_GUN, K4_SMA200_ATR, K4_STOP_ATR = 60, 1.0, 0.3
SURE = 20                # en fazla 20 işlem günü
MALIYET_TEK = 0.0015     # tek yön
RISK = {"yesil": 0.01, "sari": 0.005, "kirmizi": 0.0}
MAKS_ISLEM = 5
MAKS_POZ_PAY = 0.20      # pozisyon değeri sermayenin en fazla 1/5'i (kaldıraç yok)
PORTFOY_DUR = 0.10       # sermaye tepeden %10 düşerse yeni işlem yok

KOD = ("K1", "K2", "K3", "K4")
AD = {"K1": "Geri çekilmede alım", "K2": "Sıkışmadan kırılım", "K3": "Kırılan direncin testi", "K4": "Sahte kırılım (dönüş)"}
ACIKLAMA = {
    "K1": "Yükselen trendde fiyat güçlü bir desteğe kadar geri geldi ve oradan hacimli yeşil mumla döndü.",
    "K2": "Fiyat en az 15 gün dar bir bantta sıkıştı, salınımlar küçüldü, hacim azaldı; bugün bandın tepesini hacimle geçti.",
    "K3": "Yakın zamanda kırılan bir direnç, fiyat geri gelince destek gibi çalıştı (eski tavan yeni taban oldu).",
    "K4": "Fiyat önemli bir dibin altına sarkıp aynı ya da ertesi gün geri döndü; aşağıda satıcı kalmamış olabilir.",
}
PIYASA = {"yesil": ("Piyasa uygun", "#22C55E"), "sari": ("Dikkat – yarım boyut", "#EAB308"),
          "kirmizi": ("Piyasa kötü – yeni alım yok", "#EF4444")}
ROZET = {"gecti": ("Geçmişte tuttu", "#22C55E"), "gecmedi": ("Geçmişte tutmadı – yalnız harita", "#9CA3AF"),
         "yok": ("Henüz kanıt yok", "#EAB308")}


def _f(x):
    if x is None or not np.isfinite(x):
        return "—"
    return f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") if x < 1000 else f"{x:,.0f}".replace(",", ".")


# ---------------------------------------------------------------- piyasa filtresi
def piyasa_serisi(xu):
    """XU100 günlük: 'yesil' / 'sari' / 'kirmizi' (PLAN.md 30)."""
    c = xu["Close"].astype(float)
    s50, s200 = c.rolling(50).mean(), c.rolling(200).mean()
    yesil = (c > s50) & (s50 > s50.shift(10))
    sari = ~yesil & (c > s200)
    out = pd.Series("kirmizi", index=xu.index)
    out[sari] = "sari"
    out[yesil] = "yesil"
    out[s200.isna()] = None
    return out


def piyasa_isigi(xu):
    if xu is None or len(xu) < 210:
        return {"durum": None, "metin": "Endeks verisi yok", "renk": "#9CA3AF", "risk": 0.0, "aciklama": ""}
    s = piyasa_serisi(xu)
    d = s.iloc[-1]
    c = float(xu["Close"].iloc[-1])
    s50, s200 = float(xu["Close"].rolling(50).mean().iloc[-1]), float(xu["Close"].rolling(200).mean().iloc[-1])
    ac = {"yesil": f"BIST100 {_f(c)}: 50 günlük ortalamanın ({_f(s50)}) üstünde ve ortalama yükseliyor.",
          "sari": f"BIST100 {_f(c)}: 50 günlük ortalamanın altında ya da ortalama düşüyor, ama 200 günlüğün ({_f(s200)}) üstünde. "
                  "İşlem yapılacaksa riskin yarısıyla.",
          "kirmizi": f"BIST100 {_f(c)}: 200 günlük ortalamanın ({_f(s200)}) altında. Kurulumlar gösterilir ama işlem önerilmez."}[d]
    return {"durum": d, "metin": PIYASA[d][0], "renk": PIYASA[d][1], "risk": RISK[d], "aciklama": ac,
            "tarih": xu.index[-1]}


# ---------------------------------------------------------------- seriler (geriye bakan)
def hazirla(x):
    """gostergeler + işlem yönetimi ve kurulum serileri. Her sütun t'de yalnızca ≤ t verisine bağlı."""
    from gostergeler import gostergeler
    d = x if "ATR" in x and "SMA200" in x else gostergeler(x)
    d = d.copy()
    o, h, l, c, v = (d[k].astype(float) for k in ("Open", "High", "Low", "Close", "Volume"))
    a = d["ATR"].astype(float)
    d["SMA10"] = c.rolling(10).mean()
    d["VORT"] = v.shift(1).rolling(20).mean()
    d["V_OK"] = (v >= HACIM_KAT * d["VORT"]) & (v > 0)
    d["TREND"] = (c > d["SMA50"]) & (d["SMA50"] > d["SMA200"]) & (d["SMA200"] > d["SMA200"].shift(20))
    d["H20"] = h.rolling(20).max()
    # K1 ön şartı (destek yakınlığı haritayla kurulumlar_t içinde)
    d["K1_ON"] = d["TREND"] & (d["H20"] - l >= K1_GERI_ATR * a) & (c > o) & (c > h.shift(1)) & d["V_OK"]
    # K2: t−15 … t−1 bandı
    bt, bd = h.shift(1).rolling(K2_GUN).max(), l.shift(1).rolling(K2_GUN).min()
    yuk = bt - bd
    r = [h.shift(1 + K2_DILIM * k).rolling(K2_DILIM).max() - l.shift(1 + K2_DILIM * k).rolling(K2_DILIM).min()
         for k in range(3)]                      # r[0] son dilim (t−5…t−1), r[2] ilk dilim (t−15…t−11)
    vson, vilk = v.shift(1).rolling(K2_DILIM).mean(), v.shift(1 + 2 * K2_DILIM).rolling(K2_DILIM).mean()
    bant_ok = ((yuk <= K2_YUKSEKLIK_ATR * a.shift(1)) & (yuk > 0)
               & ((c.shift(1) - c.shift(K2_GUN)).abs() <= K2_EGIM * yuk) & (r[0] < r[1]) & (r[1] < r[2]) & (vson < vilk))
    d["K2_TEPE"], d["K2_DIP"], d["K2_SONDIP"] = bt, bd, l.shift(1).rolling(K2_DILIM).min()
    d["K2_BANT"] = bant_ok
    d["K2_ON"] = d["TREND"] & bant_ok & (c > bt) & (v >= K2_HACIM_KAT * d["VORT"]) & (v > 0)
    # K3: kırılım günleri (kapanış > önceki 60 günün en yükseği), ilk gün
    dk = h.shift(1).rolling(K3_DIRENC_GUN).max()
    kir = (c > dk).fillna(False)
    d["K3_D"] = dk
    d["K3_ILK"] = kir & ~kir.shift(1, fill_value=False)
    # K4: spring
    s_ayni = l.shift(1).rolling(K4_DESTEK_GUN).min()
    s_ertesi = l.shift(2).rolling(K4_DESTEK_GUN).min()
    ayni = (l < s_ayni) & (c > s_ayni)
    ertesi = (l.shift(1) < s_ertesi) & (c.shift(1) <= s_ertesi) & (c > s_ertesi)
    yakin200 = c >= d["SMA200"] - K4_SMA200_ATR * a
    d["K4_S"] = np.where(ayni, s_ayni, s_ertesi)
    d["K4_IGNE"] = np.where(ayni, l, np.minimum(l, l.shift(1)))
    d["K4_ON"] = (ayni | ertesi) & d["V_OK"] & yakin200
    d["K3_ON"] = d["TREND"] & (c > o)      # kırılım günü kurulumlar_t içinde aranır
    return d


def _k3_kirilim(d, t):
    """t−10 … t−1 arasındaki en yakın ilk kırılım günü k ve seviyesi D. Yoksa None."""
    ilk = d["K3_ILK"].to_numpy()
    for k in range(t - 1, max(t - K3_GERI, 0) - 1, -1):
        if ilk[k]:
            return k, float(d["K3_D"].iloc[k])
    return None


# ---------------------------------------------------------------- seviye haritası
def harita(d, t=None):
    """Panelin seviye haritası (islem_plani.seviye_haritasi, UZUN), yalnızca t'ye kadarki veriyle."""
    import islem_plani as P
    from seviyeler import trend_cizgileri
    x = d if t is None else d.iloc[:t + 1]
    try:
        tc = trend_cizgileri(x)
    except Exception:
        tc = None
    des, dir_, a, c = P.seviye_haritasi(x, tc, P.UZUN)
    return {"destekler": des, "direncler": dir_, "atr": a, "fiyat": c}


def _tp2(hr, tp1, giris, a):
    for m in hr["direncler"]:
        if m["guclu"] and m["alt"] > tp1:
            return float(m["alt"]) if m["alt"] <= giris + TP2_ATR * a else None
    return None


def _rr(giris, stop, tp1):
    return (tp1 - giris) / (giris - stop) if giris > stop else np.nan


def kurulumlar_t(d, t, hr=None):
    """t günü tetiklenen kurulumlar: [{kod, ad, t, tarih, giris, stop, tp1, tp2, rr, atr, seviye, not}].
    d = hazirla(x). R/Ö < 2 olan kurulum dönmez."""
    out = []
    on = {k: bool(d[f"{k}_ON"].iloc[t]) for k in KOD}
    if not any(on.values()):
        return out
    c, h, l = (float(d[k].iloc[t]) for k in ("Close", "High", "Low"))
    a = float(d["ATR"].iloc[t])
    if not (a > 0 and np.isfinite(c)):
        return out
    hr = hr or harita(d, t)

    def ekle(kod, stop, tp1, seviye, notu, tp2=None):
        rr = _rr(c, stop, tp1)
        if not (np.isfinite(rr) and rr >= RR_MIN - 1e-9):
            return
        out.append({"kod": kod, "ad": AD[kod], "t": t, "tarih": d.index[t], "giris": c, "stop": float(stop),
                    "tp1": float(tp1), "tp2": tp2 if tp2 is not None else _tp2(hr, tp1, c, a), "rr": float(rr),
                    "atr": a, "seviye": seviye, "not": notu})

    if on["K1"]:
        for m in hr["destekler"]:
            if m["guclu"] and m["alt"] <= c and m["alt"] - K1_YAKIN_ATR * a <= l <= m["ust"] + K1_YAKIN_ATR * a:
                ekle("K1", m["alt"] - K1_STOP_ATR * a, float(d["H20"].iloc[t]), (float(m["alt"]), float(m["ust"])),
                     ", ".join(m["kaynak"][:3]))
                break
    if on["K2"]:
        sd = float(d["K2_SONDIP"].iloc[t]) - K2_STOP_ATR * a
        stop = max(sd, c - K2_STOP_MAX * a)
        ekle("K2", stop, c + 2 * (c - stop), (float(d["K2_DIP"].iloc[t]), float(d["K2_TEPE"].iloc[t])),
             f"{K2_GUN} günlük bant")
    if on["K3"]:
        kk = _k3_kirilim(d, t)
        if kk:
            k, D = kk
            if l <= D + K3_YAKIN_ATR * a and c > D:
                tp1 = float(d["High"].iloc[k:t].max())
                ekle("K3", D - K3_STOP_ATR * a, tp1, (D, D), f"{d.index[k]:%d.%m.%Y} kırılımı")
    if on["K4"]:
        S, igne = float(d["K4_S"].iloc[t]), float(d["K4_IGNE"].iloc[t])
        g = [m for m in hr["direncler"] if m["guclu"]]
        if g:
            ekle("K4", igne - K4_STOP_ATR * a, float(g[0]["alt"]), (S, S), "60 günün dibi")
    return out


# ---------------------------------------------------------------- güç puanı
def haftalik_uyum(d, t):
    """(haftalık kapanış > 10 haftalık ort., ortalama 4 hafta öncesinden yüksek); yalnızca t'ye kadar."""
    import ozet as O
    w = O.haftalik(d.iloc[:t + 1])["Close"]
    if len(w) < 15:
        return False, False
    m = w.rolling(10).mean()
    return bool(w.iloc[-1] > m.iloc[-1]), bool(m.iloc[-1] > m.iloc[-5])


def guc_puani(k, d, sira=None, xu=None):
    """0–100 (PLAN.md 30). Dönüş: (puan, {parça: puan})."""
    t = k["t"]
    p = {}
    p["Aylık güç sırası"] = 30 if sira is not None and sira <= 5 else 15 if sira is not None and sira <= 10 else 0
    w1, w2 = haftalik_uyum(d, t)
    p["Haftalık trend"] = 10 * w1 + 10 * w2
    vo = float(d["VORT"].iloc[t])
    oran = float(d["Volume"].iloc[t]) / vo if vo > 0 else 0
    p["Hacim"] = 20 * float(np.clip(oran - 1, 0, 1))
    rs = 0.0
    if xu is not None and t >= 63:
        tarih = d.index[t]
        xc = xu["Close"][xu.index <= tarih]
        if len(xc) > 63:
            rs = (float(d["Close"].iloc[t]) / float(d["Close"].iloc[t - 63]) - 1) - (float(xc.iloc[-1]) / float(xc.iloc[-64]) - 1)
    p["Endekse göre güç"] = 15 * float(np.clip(rs / 0.10, 0, 1))
    p["Risk/ödül"] = 15 * float(np.clip((k["rr"] - 2) / 2, 0, 1))
    return round(sum(p.values())), {a: round(b) for a, b in p.items()}


# ---------------------------------------------------------------- işlem yönetimi (ölçüm ve sanal işlem ortak)
def islem_yonet(d, t, stop, tp1, tp2=None, sure=SURE, son=None):
    """t günü sinyal → t+1 açılış giriş; PLAN.md 30 yönetimi. d = hazirla(x).
    son: verinin bittiği konum (varsayılan len(d)−1); süre dolmadan veri biterse durum 'acik'.
    Dönüş: {durum: 'acilmadi'|'acik'|'kapandi', giris, giris_tarih, cikis_tarih, gun, getiri (maliyet sonrası), brut, R,
            sonuc ('stop'|'basabas'|'tp2'|'ort10'|'sure'|...), tp1_alindi, stop_simdi}."""
    o, h, l, c = (d[k].to_numpy(float) for k in ("Open", "High", "Low", "Close"))
    s10 = d["SMA10"].to_numpy(float) if "SMA10" in d else pd.Series(c).rolling(10).mean().to_numpy()
    N = len(c) if son is None else son + 1
    if t + 1 >= N:
        return {"durum": "bekliyor"}
    g = o[t + 1]
    if not (np.isfinite(g) and g > 0) or g <= stop or g >= tp1:
        return {"durum": "acilmadi", "giris": g, "giris_tarih": d.index[t + 1],
                "neden": "açılış zarar kesin altında" if g <= stop else "açılış ilk hedefin üstünde"}
    parca = []          # (pay, fiyat, gün konumu, neden)
    kalan, st, tp1_ok = 1.0, stop, False
    sonuc = None
    for j in range(t + 1, min(t + sure, N - 1) + 1):
        acilis = j > t + 1           # giriş günü açılışında stop kontrolü yok (giriş zaten açılışta)
        if not tp1_ok:
            if acilis and o[j] <= st:
                parca.append((kalan, o[j], j, "stop")); kalan = 0; sonuc = "stop"; break
            if l[j] <= st:
                parca.append((kalan, st, j, "stop")); kalan = 0; sonuc = "stop"; break
            if h[j] >= tp1:
                parca.append((0.5, o[j] if acilis and o[j] >= tp1 else tp1, j, "tp1")); kalan = 0.5; tp1_ok = True; st = g
                if l[j] <= g:        # TP1 günü girişe de inildiyse kalan yarı girişten (temkinli)
                    parca.append((0.5, g, j, "basabas")); kalan = 0; sonuc = "basabas"; break
            if tp1_ok and tp2 is not None and h[j] >= tp2:
                parca.append((0.5, max(tp2, o[j]) if acilis and o[j] >= tp2 else tp2, j, "tp2")); kalan = 0; sonuc = "tp2"; break
            if tp1_ok and c[j] < s10[j]:
                parca.append((0.5, c[j], j, "ort10")); kalan = 0; sonuc = "ort10"; break
            continue
        if o[j] <= st:
            parca.append((0.5, o[j], j, "basabas")); kalan = 0; sonuc = "basabas"; break
        if l[j] <= st:
            parca.append((0.5, st, j, "basabas")); kalan = 0; sonuc = "basabas"; break
        if tp2 is not None and o[j] >= tp2:
            parca.append((0.5, o[j], j, "tp2")); kalan = 0; sonuc = "tp2"; break
        if tp2 is not None and h[j] >= tp2:
            parca.append((0.5, tp2, j, "tp2")); kalan = 0; sonuc = "tp2"; break
        if c[j] < s10[j]:
            parca.append((0.5, c[j], j, "ort10")); kalan = 0; sonuc = "ort10"; break
    if kalan > 0:
        if t + sure <= N - 1:
            parca.append((kalan, c[t + sure], t + sure, "sure")); kalan = 0
            sonuc = "sure" if not tp1_ok else "tp1+sure"
        else:
            j = N - 1
            ac = sum(p * (f / g - 1) for p, f, _, _ in parca) + kalan * (c[j] / g - 1)
            return {"durum": "acik", "giris": g, "giris_tarih": d.index[t + 1], "gun": j - t, "tp1_alindi": tp1_ok,
                    "stop_simdi": st, "kalan": kalan, "acik_getiri": ac - 2 * MALIYET_TEK, "son_fiyat": c[j],
                    "parcalar": parca}
    brut = sum(p * (f / g - 1) for p, f, _, _ in parca)
    net = brut - 2 * MALIYET_TEK
    jmax = max(j for _, _, j, _ in parca)
    if sonuc == "basabas" and tp1_ok:
        sonuc = "tp1+basabas"
    elif sonuc in ("ort10", "tp2") and tp1_ok:
        sonuc = "tp1+" + sonuc
    risk = (g - stop) / g
    return {"durum": "kapandi", "giris": g, "giris_tarih": d.index[t + 1], "cikis_tarih": d.index[jmax], "gun": jmax - t,
            "getiri": net, "brut": brut, "R": net / risk if risk > 0 else np.nan, "sonuc": sonuc, "tp1_alindi": tp1_ok,
            "parcalar": parca, "t_cikis": jmax}


def lot_hesapla(giris, stop, sermaye, risk_orani):
    """Lot = risk tutarı / (giriş − zarar kes); pozisyon değeri sermayenin 1/5'ini geçmez. Dönüş: (lot, not)."""
    if not (sermaye and sermaye > 0 and giris > stop > 0 and risk_orani > 0):
        return 0, ""
    ham = int(sermaye * risk_orani // (giris - stop))
    tavan = int(sermaye * MAKS_POZ_PAY // giris)
    if ham > tavan:
        return tavan, f"risk formülü {ham} lot diyor; pozisyon sermayenin beşte birini geçmesin diye {tavan}"
    return ham, ""


# ---------------------------------------------------------------- yarın izle (ölçülmedi)
def yarin_izle(d, hr=None):
    """Son gün itibarıyla kuruluma bir adım kalanlar: [{kod, ad, cumle, tetik, rr}]. Ölçülmedi."""
    t = len(d) - 1
    c, h, l, o = (float(d[k].iloc[t]) for k in ("Close", "High", "Low", "Open"))
    a = float(d["ATR"].iloc[t])
    if not (a > 0):
        return []
    trend = bool(d["TREND"].iloc[t])
    out = []
    hr_ = {}

    def H():
        if "h" not in hr_:
            hr_["h"] = hr or harita(d, t)
        return hr_["h"]

    vo = float(d["Volume"].iloc[-20:].mean())
    if trend and float(d["H20"].iloc[t]) - l >= K1_GERI_ATR * a and not bool(d["K1_ON"].iloc[t]):
        for m in H()["destekler"]:
            if m["guclu"] and m["alt"] <= c and m["alt"] - K1_YAKIN_ATR * a <= l <= m["ust"] + K1_YAKIN_ATR * a:
                stop, tp1 = m["alt"] - K1_STOP_ATR * a, float(d["H20"].iloc[t])
                rr = _rr(max(h, c), stop, tp1)
                if rr >= RR_MIN:
                    out.append({"kod": "K1", "ad": AD["K1"], "tetik": h, "rr": rr,
                                "cumle": f"{_f(h)} üstünde yeşil ve hacimli kapanış olursa K1 tetiklenir "
                                         f"(destek {_f(m['alt'])}–{_f(m['ust'])}, zarar kes {_f(stop)}, hedef {_f(tp1)})."})
                break
    if trend and t >= K2_GUN + 1:
        hh, ll, vv, cc = (d[k].to_numpy(float)[t - K2_GUN + 1:t + 1] for k in ("High", "Low", "Volume", "Close"))
        tepe, dip = hh.max(), ll.min()
        r = [hh[K2_DILIM * k:K2_DILIM * (k + 1)].max() - ll[K2_DILIM * k:K2_DILIM * (k + 1)].min() for k in range(3)]
        if (0 < tepe - dip <= K2_YUKSEKLIK_ATR * a and abs(cc[-1] - cc[0]) <= K2_EGIM * (tepe - dip)
                and r[2] < r[1] < r[0] and vv[-K2_DILIM:].mean() < vv[:K2_DILIM].mean() and c <= tepe):
            stop = max(ll[-K2_DILIM:].min() - K2_STOP_ATR * a, tepe - K2_STOP_MAX * a)
            out.append({"kod": "K2", "ad": AD["K2"], "tetik": tepe, "rr": 2.0,
                        "cumle": f"{_f(tepe)} üstünde hacimli kapanış olursa (hacim ortalamanın 1,5 katı) K2 tetiklenir "
                                 f"(bant {_f(dip)}–{_f(tepe)}, zarar kes ≈ {_f(stop)})."})
    if trend:
        ilk = d["K3_ILK"].to_numpy()
        for k in range(t, max(t - K3_GERI + 1, 0) - 1, -1):
            if ilk[k]:
                D = float(d["K3_D"].iloc[k])
                if c > D + K3_YAKIN_ATR * a and c - D <= 2.5 * a:
                    tp1 = float(d["High"].iloc[k:t + 1].max())
                    rr = _rr(D + K3_YAKIN_ATR * a, D - K3_STOP_ATR * a, tp1)
                    if rr >= RR_MIN:
                        out.append({"kod": "K3", "ad": AD["K3"], "tetik": D, "rr": rr,
                                    "cumle": f"Fiyat {_f(D + K3_YAKIN_ATR * a)} altına geri çekilip {_f(D)} üstünde yeşil "
                                             f"kapanış olursa K3 tetiklenir (kırılan direnç {_f(D)}, hedef {_f(tp1)})."})
                break
    if t >= K4_DESTEK_GUN and c >= float(d["SMA200"].iloc[t]) - K4_SMA200_ATR * a:
        S = float(d["Low"].iloc[t - K4_DESTEK_GUN + 1:t + 1].min())
        if 0 <= c - S <= 0.5 * a and not bool(d["K4_ON"].iloc[t]):
            out.append({"kod": "K4", "ad": AD["K4"], "tetik": S, "rr": np.nan,
                        "cumle": f"Gün içinde {_f(S)} altına sarkıp {_f(S)} üstünde hacimli kapanış olursa K4 tetiklenir "
                                 f"(60 günün dibi {_f(S)})."})
    return out


# ---------------------------------------------------------------- kanıt
def kanit_oku(dosya=SONUC_JSON):
    try:
        return json.loads(Path(dosya).read_text(encoding="utf-8"))
    except Exception:
        return None


def rozet(kod, ist=None):
    """'gecti' / 'gecmedi' / 'yok' ve (etiket, renk, açıklama)."""
    ist = ist if ist is not None else kanit_oku()
    if not ist or kod not in ist.get("karar", {}):
        return "yok", ROZET["yok"], "Geçmiş veride henüz ölçülmedi."
    k = ist["karar"][kod]
    a = ist.get("ana", {}).get(kod, {})
    dg, ss = a.get("dogrulama", {}), a.get("son_sinav", {})

    def y(v):
        return "—" if v is None else f"%{v * 100:+.2f}".replace(".", ",").replace("-", "−")
    ek = (f"Endekse göre işlem başı: doğrulama {y(dg.get('fazla'))} ({dg.get('n', 0)} işlem), son 12 ay "
          f"{y(ss.get('fazla'))} ({ss.get('n', 0)} işlem).")
    if k == "yok" and all((z.get("fazla") or 0) < 0 for z in (dg, ss) if z.get("n")):
        ek += " Az sayıdaki işlem de endeksin gerisinde kaldı."
    return k, ROZET[k], ek


# ---------------------------------------------------------------- analist anlatımı (ölçülmedi)
def _sonraki_direnc(hr, uzeri):
    for m in hr["direncler"]:
        if m["guclu"] and m["alt"] > uzeri * 1.002:
            return float(m["alt"])
    return None


def anlatim(k, d, hr=None, piyasa=None):
    """YouTube tarzı 5–8 kısa cümle: trend, seviye, ana senaryo, yönetim, iptal, alternatif. Sayılar kurulumdan."""
    t = k["t"]
    hr = hr or harita(d, t)
    c = float(d["Close"].iloc[t])
    s50, s200 = float(d["SMA50"].iloc[t]), float(d["SMA200"].iloc[t])
    L = []
    if c > s50 > s200:
        L.append(f"Trend yukarı: fiyat 50 günlük ({_f(s50)}) ve 200 günlük ({_f(s200)}) ortalamanın üstünde.")
    elif c > s200:
        L.append(f"Trend kararsız: fiyat 200 günlük ortalamanın ({_f(s200)}) üstünde ama 50 günlük ({_f(s50)}) zayıf.")
    else:
        L.append(f"Uzun trend aşağı: fiyat 200 günlük ortalamanın ({_f(s200)}) altında; bu yüzden dönüş kurulumu daha riskli.")
    s1, s2 = k["seviye"]
    if k["kod"] == "K1":
        L.append(f"{_f(s1)}–{_f(s2)} güçlü destek ({k['not']}). Fiyat bu bölgeye çekildi ve yeşil, hacimli mumla döndü.")
    elif k["kod"] == "K2":
        L.append(f"{_f(s1)}–{_f(s2)} arasında {K2_GUN} gündür sıkışıyordu; bugün {_f(s2)} hacimle yukarı geçildi.")
    elif k["kod"] == "K3":
        L.append(f"{_f(s1)} eskiden direnç; {k['not']} sonrası fiyat geri gelip üstünde tuttu, yani artık destek.")
    else:
        L.append(f"{_f(s1)} 60 günün dibi. Fiyat altına sarktı ama geri döndü (sahte kırılım), hacim yüksek.")
    hedef = f"hedef önce {_f(k['tp1'])}" + (f", sonra {_f(k['tp2'])}" if k.get("tp2") else "")
    L.append(f"Ana senaryo: {_f(k['giris'])} civarından alım, {hedef}.")
    L.append(f"Fiyat {_f(k['tp1'])} seviyesine gelirse yarısı satılır, kalanın zarar kesi giriş fiyatına çekilir; kalan yarı "
             "10 günlük ortalamanın altında kapanışta ya da ikinci hedefte satılır.")
    L.append(f"İptal: fiyat {_f(k['stop'])} altına inerse senaryo bozulur, zarar kes {_f(k['stop'])}. "
             f"En geç {SURE} iş gününde işlem kapanır.")
    ust = k.get("tp2") or k["tp1"]
    yeni = _sonraki_direnc(hr, ust)
    if yeni:
        L.append(f"Alternatif: {_f(ust)} üstünde hacimli kapanış gelirse yeni hedef {_f(yeni)}.")
    else:
        L.append(f"Alternatif: {_f(ust)} üstünde hacimli kapanış gelirse fiyat yakın direnç görmüyor; kalan yarı "
                 "10 günlük ortalamayla takip edilir.")
    if piyasa and piyasa.get("durum") == "kirmizi":
        L.append("Piyasa (BIST100) 200 günlük ortalamanın altında: bu kurulumda bile yeni alım önerilmez.")
    elif piyasa and piyasa.get("durum") == "sari":
        L.append("Piyasa temkinli: işlem yapılacaksa normal riskin yarısıyla.")
    return L


def kart_satiri(k, lot=None):
    """'Giriş … · Zarar kes … · TP1 … · TP2 … · R/Ö 1:… · Lot …'"""
    p = [f"Giriş {_f(k['giris'])}", f"Zarar kes {_f(k['stop'])}", f"TP1 {_f(k['tp1'])}",
         f"TP2 {_f(k['tp2'])}" if k.get("tp2") else "TP2 yok (10 günlük ort. ile takip)",
         f"R/Ö 1:{k['rr']:.1f}".replace(".", ",")]
    if lot is not None:
        p.append(f"Lot {lot:,}".replace(",", "."))
    return " · ".join(p)


def baslik_etiketi(k, piyasa_durum):
    """Kartın büyük etiketi. Geçmeyen ya da kanıtsız kurulum hiçbir zaman 'ŞİMDİ AL' olmaz."""
    if piyasa_durum == "kirmizi":
        return "İŞLEM ÖNERİLMEZ (piyasa kötü)", "#EF4444"
    if k.get("rozet") == "gecti":
        return "ŞİMDİ AL", "#22C55E"
    return "Kurulum var – yalnız harita", "#9CA3AF"


def sanal_islem_durumu(kayit, d):
    """Sanal işlem kaydı (sinyal_tarih, stop, tp1, tp2) → güncel durum; islem_yonet ile (ölçümle aynı kural)."""
    try:
        t = int(d.index.get_indexer([pd.Timestamp(kayit["sinyal_tarih"])])[0])
    except Exception:
        return {"durum": "veri yok"}
    if t < 0:
        return {"durum": "veri yok"}
    tp2 = kayit.get("tp2")
    tp2 = float(tp2) if tp2 not in (None, "") and np.isfinite(float(tp2)) else None
    return islem_yonet(d, t, float(kayit["stop"]), float(kayit["tp1"]), tp2)


# ---------------------------------------------------------------- tarama (panel)
def tara(veriler, xu=None, sira=None, ist=None):
    """veriler: {sembol: OHLCV}. Dönüş: {tetik: [...], izle: [...], piyasa: {...}}. Son gün itibarıyla."""
    piy = piyasa_isigi(xu)
    tetik, izle = [], []
    for s, x in veriler.items():
        try:
            if x is None or len(x) < 260:
                continue
            d = hazirla(x)
            t = len(d) - 1
            hr = None
            ks = kurulumlar_t(d, t)
            if ks:
                hr = harita(d, t)
            sr = (sira or {}).get(s)
            for k in ks:
                p, parca = guc_puani(k, d, sr, xu)
                r = rozet(k["kod"], ist)
                tetik.append({**k, "sembol": s, "puan": p, "puan_parca": parca, "sira": sr, "rozet": r[0],
                              "rozet_etiket": r[1][0], "rozet_renk": r[1][1], "rozet_ek": r[2]})
            for z in yarin_izle(d, hr):
                izle.append({**z, "sembol": s, "fiyat": float(d["Close"].iloc[t]), "sira": sr})
        except Exception:
            continue
    tetik.sort(key=lambda z: -z["puan"])
    izle.sort(key=lambda z: (z["sira"] or 99))
    return {"tetik": tetik, "izle": izle, "piyasa": piy}


# ---------------------------------------------------------------- karneler
def karne(islemler, xu=None):
    """islemler: DataFrame (giris_tarih, cikis_tarih, getiri, R[, sembol]). Kapanmış işlemler.
    Dönüş: {n, kazanma, ort_R, toplam, en_buyuk_dusus, xu_fark, az}."""
    if islemler is None or len(islemler) == 0:
        return {"n": 0, "az": True}
    g = islemler.sort_values("cikis_tarih")
    r = g["getiri"].astype(float).to_numpy()
    egri = np.cumprod(1 + r / MAKS_ISLEM)          # her işlem sermayenin beşte biri (basit, gösterim)
    dd = float((egri / np.maximum.accumulate(np.concatenate([[1.0], egri]))[1:] - 1).min())
    xu_f = None
    if xu is not None and len(xu):
        xc = xu["Close"]
        xo = xu["Open"] if "Open" in xu else xc          # ölçümle aynı: giriş günü açılışından çıkış günü kapanışına
        f = []
        for _, z in g.iterrows():
            a, b = xo[xo.index >= pd.Timestamp(z["giris_tarih"])], xc[xc.index <= pd.Timestamp(z["cikis_tarih"])]
            if len(a) and len(b):
                f.append(float(z["getiri"]) - (float(b.iloc[-1]) / float(a.iloc[0]) - 1))
        xu_f = float(np.mean(f)) if f else None
    R = g["R"].astype(float) if "R" in g else pd.Series(dtype=float)
    return {"n": int(len(r)), "kazanma": float((r > 0).mean()), "ort_R": float(R.mean()) if R.notna().any() else None,
            "ort": float(r.mean()), "toplam": float(egri[-1] - 1), "en_buyuk_dusus": dd, "xu_fark": xu_f,
            "az": len(r) < 30}


def cagri_takip(cagri, x, xu=None, bekleme=10, sure=60):
    """Analist çağrısı: tarih, giris, stop, hedef1[, hedef2]. Tarihten sonraki ilk `bekleme` iş gününde fiyat girişe
    değerse (düşük ≤ giriş ≤ yüksek ya da açılış girişin altında) girilir; sonra önce hedef1 mi zarar kes mi (aynı gün
    zarar kes), en fazla `sure` gün. Dönüş: {durum, giris_tarih, cikis_tarih, gun, getiri, R, sonuc, xu_fark}."""
    try:
        tarih = pd.Timestamp(cagri["tarih"])
        gi, st, h1 = float(cagri["giris"]), float(cagri["stop"]), float(cagri["hedef1"])
    except Exception:
        return {"durum": "hatalı kayıt"}
    if not (h1 > gi > st > 0):
        return {"durum": "hatalı kayıt"}
    x = x[x.index > tarih]
    if not len(x):
        return {"durum": "bekliyor"}
    o, h, l, c = (x[k].to_numpy(float) for k in ("Open", "High", "Low", "Close"))
    gir = None
    for j in range(min(bekleme, len(x))):
        if l[j] <= gi <= h[j] or o[j] < gi:
            gir = (j, min(gi, o[j]) if o[j] < gi else gi)
            break
    if gir is None:
        return {"durum": "giriş gelmedi" if len(x) >= bekleme else "bekliyor"}
    j0, g = gir
    son, sonuc, cik = None, None, None
    for j in range(j0, min(j0 + sure, len(x))):
        if l[j] <= st:
            son, sonuc, cik = j, "zarar kes", min(st, o[j]) if j > j0 else st
            break
        if h[j] >= h1 and j >= j0:
            son, sonuc, cik = j, "hedef", max(h1, o[j]) if j > j0 else h1
            break
    if son is None:
        if j0 + sure <= len(x):
            son, sonuc, cik = j0 + sure - 1, "süre doldu", c[j0 + sure - 1]
        else:
            return {"durum": "açık", "giris_tarih": x.index[j0], "son_fiyat": c[-1], "acik_getiri": c[-1] / g - 1}
    get = cik / g - 1 - 2 * MALIYET_TEK
    xf = None
    if xu is not None and len(xu):
        xc = xu["Close"]
        xo = xu["Open"] if "Open" in xu else xc
        a, b = xo[xo.index >= x.index[j0]], xc[xc.index <= x.index[son]]
        if len(a) and len(b):
            xf = get - (float(b.iloc[-1]) / float(a.iloc[0]) - 1)
    return {"durum": "kapandı", "giris_tarih": x.index[j0], "cikis_tarih": x.index[son], "gun": son - j0 + 1,
            "getiri": get, "R": get / ((g - st) / g), "sonuc": sonuc, "xu_fark": xf}
