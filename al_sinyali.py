"""AL sinyali listesi (AL_SINYALI_PLAN.md ön kaydı). Streamlit'ten bağımsız; canlı tarama ve ölçüm AYNI fonksiyonları kullanır.

Beş kurulum (A1–A5). Etiket elle verilmez: olcum/sonuclar/al_sinyali.json'daki ölçüm sonucundan gelir
(AL - ONAYLI / AL - DENEME / ALMA / İZLE). Sinyal t kapanışında, emir yalnız t+1 için. Yatırım tavsiyesi değildir.
"""
import csv
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

from gostergeler import atr, ema, gercek_aralik, rsi
from olcum.maliyet import KOMISYON, alis_fiyati, fiyat_adimi, satis_fiyati

KOK = Path(__file__).resolve().parent
OLCUM = KOK / "olcum" / "sonuclar" / "al_sinyali.json"
LISTE = KOK / "olcum" / "sonuclar" / "al_listesi.json"
DEFTER = KOK / "al_sinyali_defteri.csv"
KOD = ("A1", "A2", "A3", "A4", "A5")
AD = {"A1": "Geri çekilme", "A2": "Sıkışmadan kırılım", "A3": "Aşırı satımdan dönüş",
      "A4": "Zirveye yakın güç (5 gün)", "A5": "Zirveye yakın güç (20 gün)"}
NEDEN = {"A1": "Yükselen hisse 20 günlük ortalamasına geri çekildi; dünün tepesi aşılırsa alım.",
         "A2": "Hisse 10 gün dar bir aralıkta bekledi ve bugün yüksek hacimle üstüne çıktı.",
         "A3": "Uzun vadede yükselen hisse üç günde sert düştü; kısa bir tepki beklenir.",
         "A4": "Hisse son bir yılın zirvesine çok yakın ve hacmi belirgin arttı.",
         "A5": "Hisse son bir yılın zirvesine çok yakın ve hacmi belirgin arttı."}
SURE = {"A1": 10, "A2": 10, "A3": 5, "A4": 5, "A5": 20}
NOTR_KOD = {"A1", "A3"}
MIN_GUN, MIN_TUTAR, N_MIN = 250, 50e6, 30
ONAYLI, DENEME, ALMA, IZLE = "AL - ONAYLI", "AL - DENEME", "ALMA", "İZLE"
TAVSIYE = "Yatırım tavsiyesi değildir."


# ---------------------------------------------------------------- seriler (hepsi geriye bakan)
def piyasa_rejimi(xu):
    c = xu["Close"].astype(float)
    s50, s200 = c.rolling(50).mean(), c.rolling(200).mean()
    p = (c > s200).astype(int) + (s50 > s50.shift(10)).astype(int)
    out = p.map({2: "pozitif", 1: "notr", 0: "negatif"}).astype(object)
    out[s200.isna()] = None
    return out


def hazirla(d, xu):
    x = d[["Open", "High", "Low", "Close", "Volume"]].astype(float).copy()
    o, h, l, c, v = (x[k] for k in ("Open", "High", "Low", "Close", "Volume"))
    x["ATR"] = atr(x, 14)
    tr = gercek_aralik(x)
    x["ATR10"], x["ATR50"] = tr.rolling(10).mean(), tr.rolling(50).mean()
    for n in (5, 50, 200):
        x[f"SMA{n}"] = c.rolling(n).mean()
    x["EMA10"], x["EMA20"], x["RSI2"] = ema(c, 10), ema(c, 20), rsi(c, 2)
    x["VORT"] = v.shift(1).rolling(20).mean()
    x["ZIRVE"] = h.rolling(252, min_periods=MIN_GUN).max()
    x["TUTAR"] = (c * v).rolling(20).median()
    r = c.pct_change()
    ec = xu["Close"].astype(float).reindex(x.index, method="ffill")
    x["RS63"] = c.pct_change(63) - ec.pct_change(63)
    x["REJIM"] = piyasa_rejimi(xu).reindex(x.index, method="ffill")
    x["TEMEL"] = ((x["ATR"] / c <= 0.06) & ((r.abs() >= 0.095).rolling(10).sum() < 2)
                  & (np.arange(len(x)) >= MIN_GUN - 1) & (v > 0) & (x["ATR"] > 0))
    x["BANT_UST"], x["BANT_ALT"] = h.shift(1).rolling(10).max(), l.shift(1).rolling(10).min()
    x["DIP10"], x["DIP10_ONCE"] = l.rolling(10).min(), l.shift(1).rolling(10).min()
    return x


def goreli_esik(paket, uyeler=None):
    """{sembol: bool dizi} — RS63 o günkü evrenin en iyi %30'unda mı. uyeler: {sembol: bool Series} (geçmiş üyelik)."""
    t = pd.DataFrame({s: (x["RS63"].where(uyeler[s]) if uyeler else x["RS63"]) for s, x in paket.items()})
    y = t.rank(axis=1, pct=True)
    return {s: (y[s].reindex(x.index) >= 0.70) for s, x in paket.items()}


def kosullar(x, guclu):
    """{kod: bool Series}; A1'in tepe/stop şartı plan() içinde."""
    c, a = x["Close"], x["ATR"]
    tp = c.shift(3).rolling(6).max()                                   # t−8 … t−3
    gs = guclu.fillna(False).astype(bool) & (c >= 0.75 * x["ZIRVE"])
    k = {
        "A1": ((c > x["SMA50"]) & (x["SMA50"] > x["SMA200"]) & (x["SMA50"] > x["SMA50"].shift(10)) & (tp - c >= 1.5 * a)
               & ((c - x["EMA20"]).abs() <= 0.5 * a) & ((x["High"] - x["EMA20"]).abs() <= 0.5 * a) & gs),
        "A2": (((x["BANT_UST"] - x["BANT_ALT"]) / c.shift(1) <= 0.08) & ((x["ATR10"] / x["ATR50"]).shift(1) <= 0.75)
               & (x["BANT_UST"] >= 0.90 * x["ZIRVE"]) & (c > x["BANT_UST"]) & (x["Volume"] >= 1.5 * x["VORT"])
               & (c.pct_change() < 0.07) & gs),
        "A3": (c > x["SMA200"]) & (x["RSI2"] < 10) & (c.shift(3) - c >= 2 * a),
        "A4": (c >= 0.95 * x["ZIRVE"]) & (x["Volume"] > 1.5 * x["VORT"]),
    }
    k["A5"] = k["A4"]
    for kod in KOD:
        izin = (x["REJIM"] == "pozitif") | ((x["REJIM"] == "notr") & (kod in NOTR_KOD))
        k[kod] = k[kod].fillna(False).astype(bool) & x["TEMEL"].fillna(False).astype(bool) & izin
    return k


def plan(x, t, kod):
    """t günü emri: {alt, ust, tetik, stop, hedef1, hedef2} ya da None (stop çok uzak vb.). Fiyatlar veri ölçeğinde."""
    c, a = float(x["Close"].iloc[t]), float(x["ATR"].iloc[t])
    if kod == "A1":
        p = x["Close"].iloc[t - 8:t - 2].to_numpy(float)
        j = t - 8 + int(len(p) - 1 - np.argmax(p[::-1]))
        if not x["Volume"].iloc[j + 1:t + 1].mean() < x["VORT"].iloc[t]:
            return None
        alt = float(x["High"].iloc[t])
        stop = float(x["Low"].iloc[j + 1:t + 1].min()) - 0.25 * a
        if not 0 < alt - stop <= 1.5 * a:
            return None
        return dict(alt=alt, ust=alt + 0.25 * a, tetik=True, stop=stop, hedef1=alt + 2 * (alt - stop),
                    hedef2=alt + 3 * (alt - stop))
    if kod == "A2":
        alt = float(x["BANT_UST"].iloc[t])
        ust = alt + 0.5 * a
        g = min(max(c, alt), ust)
        stop = max(float(x["BANT_ALT"].iloc[t]), g - 1.5 * a)
        return dict(alt=alt, ust=ust, tetik=False, stop=stop, hedef1=g + 2 * (g - stop), hedef2=None)
    if kod == "A3":
        g = c - 0.25 * a
        return dict(alt=c - 0.5 * a, ust=g, tetik=False, stop=g - 1.5 * a, hedef1=g + 2.25 * a, hedef2=None)
    stop = float(x["DIP10"].iloc[t]) - 0.5 * a
    return dict(alt=c - 0.5 * a, ust=c, tetik=False, stop=stop, hedef1=None, hedef2=None) if stop < c else None


# ---------------------------------------------------------------- işlem (ölçüm ve canlı defter ortak)
def giris(x, t, kod, p):
    """t+1 dolum fiyatı ya da None."""
    o, h, l = (float(x[k].iloc[t + 1]) for k in ("Open", "High", "Low"))
    if not (np.isfinite(o) and o > 0) or o <= p["stop"]:
        return None
    if kod in ("A4", "A5"):
        return o
    if p["tetik"]:
        if o > p["ust"]:
            return None
        return o if o >= p["alt"] else (p["alt"] if h >= p["alt"] else None)
    if o <= p["ust"]:
        return o
    return p["ust"] if l <= p["ust"] else None


def islem(x, t, kod, p, carpan=None):
    """Dönüş: {durum: bekliyor|acilmadi|kapandi, t_cikis, gun, net, R, sebep, giris}. Zarar kes her zaman önce."""
    n, sure = len(x), SURE[kod]
    if t + 1 >= n:
        return {"durum": "bekliyor"}
    g = giris(x, t, kod, p)
    if g is None:
        return {"durum": "acilmadi"}
    o, h, l, c = (x[k].to_numpy(float) for k in ("Open", "High", "Low", "Close"))
    st = max(p["stop"], g - 1.5 * float(x["ATR"].iloc[t])) if kod == "A2" else (
        g - 1.5 * float(x["ATR"].iloc[t]) if kod == "A3" else p["stop"])
    R = g - st
    if R <= 0:
        return {"durum": "acilmadi"}
    h1 = {"A1": g + 2 * R, "A2": g + 2 * R, "A3": g + 1.5 * R}.get(kod)
    h2 = g + 3 * R if kod == "A1" else None
    parca, kalan, simdi, bir_r, sebep = [], 1.0, st, False, None
    ilk = t + 1
    gun_ici = g != o[ilk]        # emir gün içinde dolduysa o günün yükseği dolumdan önce olabilir: hedef sayılmaz
    for j in range(ilk, min(t + sure, n - 1) + 1):
        if j > ilk and o[j] <= simdi:
            parca.append((kalan, o[j], j)); kalan, sebep = 0, "stop"; break
        if l[j] <= simdi:
            parca.append((kalan, simdi, j)); kalan, sebep = 0, "stop"; break
        hedef_var = not (j == ilk and gun_ici)
        bir_r = bir_r or (hedef_var and h[j] >= g + R)
        if hedef_var and h1 is not None and kalan == 1.0 and h[j] >= h1:
            f = o[j] if j > ilk and o[j] >= h1 else h1
            if kod == "A3":
                parca.append((1.0, f, j)); kalan, sebep = 0, "hedef"; break
            parca.append((0.5, f, j)); kalan, simdi = 0.5, g
            if l[j] <= g:                # aynı gün girişe de inildi: kalan yarı girişten (temkinli)
                parca.append((0.5, g, j)); kalan, sebep = 0, "basabas"; break
        if h2 is not None and kalan == 0.5 and h[j] >= h2:
            parca.append((0.5, o[j] if j > ilk and o[j] >= h2 else h2, j)); kalan, sebep = 0, "hedef2"; break
        kural = ((kod == "A1" and (c[j] < x["SMA50"].iloc[j] or (j == t + 5 and not bir_r)))
                 or (kod == "A2" and ((j <= t + 3 and c[j] < p["alt"]) or (kalan == 0.5 and c[j] < x["EMA10"].iloc[j])))
                 or (kod == "A3" and c[j] > x["SMA5"].iloc[j])
                 or (kod == "A5" and c[j] < x["DIP10_ONCE"].iloc[j]))
        if kural:
            parca.append((kalan, c[j], j)); kalan, sebep = 0, "kural"; break
    if kalan > 0:
        if t + sure > n - 1:
            return {"durum": "bekliyor", "giris": g}
        parca.append((kalan, c[t + sure], t + sure)); sebep = "sure"
    car = np.ones(n) if carpan is None else np.asarray(carpan, float)
    al = float(alis_fiyati(g, car[ilk])) * (1 + KOMISYON)
    sat = sum(w * float(satis_fiyati(f, car[j])) * (1 - KOMISYON) for w, f, j in parca)
    jc = parca[-1][2]
    net = sat / al - 1
    return {"durum": "kapandi", "t_cikis": jc, "gun": jc - t, "net": net, "R": net / (R / g), "sebep": sebep, "giris": g}


# ---------------------------------------------------------------- etiket
def etiket(o, canli=None):
    """o: {'birlikte': {n, net, fazla}, 'gecti': bool}; canli: {n, net, fazla}."""
    b = (o or {}).get("birlikte") or {}
    if (b.get("n") or 0) < N_MIN:
        return IZLE
    if not (b["net"] > 0 and b["fazla"] > 0):
        return ALMA
    k = canli or {}
    if o.get("gecti") and (k.get("n") or 0) >= N_MIN and k["net"] > 0 and k["fazla"] > 0:
        return ONAYLI
    return DENEME


def olcum_oku(dosya=None):
    try:
        return json.loads(Path(dosya or OLCUM).read_text(encoding="utf-8"))
    except Exception:
        return {}


# ---------------------------------------------------------------- canlı tarama
def _yuvarla(f):
    a = fiyat_adimi(f)
    return round(round(f / a) * a, 2)


def tara(veri, xu, olcum=None, canli=None, motor=None):
    """Son kapanmış gün için liste. veri: {sembol: OHLCV}. Dönüş: JSON'a yazılabilir sözlük (yalnız piyasa verisi)."""
    olcum = olcum if olcum is not None else olcum_oku()
    ku = olcum.get("kurulum", {})
    et = {k: etiket(ku.get(k), (canli or {}).get(k)) for k in KOD}
    xu = xu[xu["Close"].notna()]
    gun = max(x.index[-1] for x in veri.values())
    paket = {s: hazirla(x, xu) for s, x in veri.items() if len(x) >= MIN_GUN and x.index[-1] == gun}
    guclu = goreli_esik(paket)
    c = xu["Close"].astype(float)
    rejim = piyasa_rejimi(xu[xu.index <= gun]).iloc[-1]
    out = {"veri_gunu": f"{gun:%Y-%m-%d}", "rejim": rejim if isinstance(rejim, str) else None, "endeks": round(float(c.iloc[-1]), 2),
           "sma200": round(float(c.rolling(200).mean().iloc[-1]), 2), "n_hisse": len(paket), "sinyal": [], "yakin": []}
    if xu.index[-1] < gun:                     # endeks bayatsa piyasa bilinmiyor: AL üretilmez
        out["rejim"] = None
    for s, x in paket.items():
        t = len(x) - 1
        if not x["TUTAR"].iloc[t] >= MIN_TUTAR:
            continue
        ks = kosullar(x, guclu[s])
        son, a = float(x["Close"].iloc[t]), float(x["ATR"].iloc[t])
        for kod in KOD:
            if out["rejim"] is None or not ks[kod].iloc[t]:
                continue
            p = plan(x, t, kod)
            if p is None:
                continue
            z = {"sembol": s, "kod": kod, "etiket": et[kod], "kapanis": _yuvarla(son), "stop": _yuvarla(p["stop"]),
                 "alt": _yuvarla(p["alt"]), "ust": _yuvarla(p["ust"]),
                 "hedef": None if p["hedef1"] is None else _yuvarla(p["hedef1"]),
                 "cikis": _yuvarla(float(x["DIP10"].iloc[t])) if kod == "A5" else None,
                 "son_gun": f"{gun + pd.offsets.BDay(SURE[kod]):%Y-%m-%d}", "motor": None}
            if motor and et[kod] in (ONAYLI, DENEME):
                try:
                    z["motor"] = motor(s)
                except Exception:
                    z["motor"] = None
            out["sinyal"].append(z)
        esik = 0.95 * float(x["ZIRVE"].iloc[t])
        oran = float(x["Volume"].iloc[t] / x["VORT"].iloc[t]) if x["VORT"].iloc[t] > 0 else 0.0
        if np.isfinite(esik) and not ks["A5"].iloc[t]:
            out["yakin"].append({"sembol": s, "kapanis": _yuvarla(son), "fiyat": _yuvarla(esik), "fiyat_tamam": son >= esik,
                                 "uzaklik": round(max(esik / son - 1, 0), 4), "hacim": round(oran, 2), "hacim_tamam": oran > 1.5,
                                 "oynak": not bool(x["TEMEL"].iloc[t])})
    sira = {ONAYLI: 0, DENEME: 1, IZLE: 2, ALMA: 3}
    out["sinyal"].sort(key=lambda z: (sira[z["etiket"]], z["sembol"], z["kod"]))
    out["yakin"] = sorted((z for z in out["yakin"] if not z["oynak"]), key=lambda z: (z["uzaklik"], -z["hacim"]))[:5]
    return out


ALAN = {"veri_gunu", "rejim", "endeks", "sma200", "n_hisse", "sinyal", "yakin", "yazildi", "canli"}
SINYAL_ALAN = {"sembol", "kod", "etiket", "kapanis", "stop", "alt", "ust", "hedef", "cikis", "son_gun", "motor"}
YAKIN_ALAN = {"sembol", "kapanis", "fiyat", "fiyat_tamam", "uzaklik", "hacim", "hacim_tamam", "oynak"}
MOTOR_DURUM = {"ŞARTLAR TAMAM", "BEKLE", "UZAK DUR", "VERİ YOK", "VERİ YETERSİZ", None}


def denetle(d, izin=None):
    """Siteye giden dosyada yalnız beklenen alanlar mı var? Sorun listesi (boşsa temiz)."""
    if not isinstance(d, dict):
        return ["sözlük değil"]
    if izin is None:
        izin = set(json.loads((KOK / "bist50.json").read_text(encoding="utf-8"))["semboller"])
    sorun = [f"beklenmeyen alan {sorted(set(d) - ALAN)}"] if set(d) - ALAN else []
    for ad, alan in (("sinyal", SINYAL_ALAN), ("yakin", YAKIN_ALAN)):
        for z in d.get(ad) or []:
            if not isinstance(z, dict) or set(z) - alan:
                sorun.append(f"{ad}: beklenmeyen alan")
            elif z.get("sembol") not in izin:
                sorun.append(f"{ad}: listede olmayan sembol")
            elif ad == "sinyal" and (z.get("kod") not in KOD or z.get("etiket") not in (ONAYLI, DENEME, ALMA, IZLE)
                                     or z.get("motor") not in MOTOR_DURUM):
                sorun.append("sinyal: bilinmeyen kod, etiket ya da durum")
    for k, v in (d.get("canli") or {}).items():
        if k not in KOD or set(v) - {"n", "net", "fazla"}:
            sorun.append("canli: beklenmeyen alan")
    return sorun


def yaz(d, dosya=None):
    s = denetle(d)
    if s:
        raise ValueError("AL listesi denetimi: " + "; ".join(s))
    dosya = Path(dosya or LISTE)
    g = dosya.with_suffix(".tmp")
    g.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(g, dosya)


def oku(dosya=None):
    try:
        d = json.loads(Path(dosya or LISTE).read_text(encoding="utf-8"))
        return d if not denetle(d) else None
    except Exception:
        return None


# ---------------------------------------------------------------- canlı defter (yalnız satır eklenir)
KOLON = ["veri_gunu", "sembol", "kod", "etiket", "kapanis", "alt", "ust", "stop", "hedef", "yazildi"]


def deftere_yaz(d, dosya=None):
    dosya = Path(dosya or DEFTER)
    var = set()
    if dosya.exists():
        with open(dosya, encoding="utf-8-sig", newline="") as f:
            var = {(r["veri_gunu"], r["sembol"], r["kod"]) for r in csv.DictReader(f)}
    yeni = [z for z in d["sinyal"] if (d["veri_gunu"], z["sembol"], z["kod"]) not in var]
    if yeni:
        bas = not dosya.exists()
        with open(dosya, "a", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, KOLON, extrasaction="ignore")
            if bas:
                w.writeheader()
            for z in yeni:
                w.writerow({**z, "veri_gunu": d["veri_gunu"], "yazildi": d.get("yazildi")})
    return len(yeni)


def canli_karne(veri, xu, dosya=None):
    """Defterdeki sinyallerin sonucu, ölçümle aynı işlem kuralı ve maliyetle: {kod: {n, net, fazla}}."""
    dosya = Path(dosya or DEFTER)
    if not dosya.exists():
        return {}
    with open(dosya, encoding="utf-8-sig", newline="") as f:
        satir = sorted(csv.DictReader(f), key=lambda r: r["veri_gunu"])
    paket, serbest, top = {}, {}, {}
    for r in satir:
        s, kod, gun = r["sembol"], r["kod"], pd.Timestamp(r["veri_gunu"])
        if s not in veri or serbest.get((s, kod), pd.Timestamp(0)) >= gun:
            continue
        x = paket.setdefault(s, hazirla(veri[s], xu))
        if gun not in x.index:
            continue
        t = x.index.get_loc(gun)
        p = plan(x, t, kod)
        z = islem(x, t, kod, p) if p else {"durum": "acilmadi"}
        if z["durum"] == "bekliyor":
            serbest[(s, kod)] = x.index[-1]
        if z["durum"] != "kapandi":
            continue
        a, b = x.index[t + 1], x.index[z["t_cikis"]]
        serbest[(s, kod)] = b
        if a not in xu.index or b not in xu.index:
            continue
        top.setdefault(kod, []).append((z["net"], z["net"] - (float(xu["Close"][b]) / float(xu["Open"][a]) - 1)))
    return {k: {"n": len(v), "net": float(np.mean([i for i, _ in v])), "fazla": float(np.mean([j for _, j in v]))}
            for k, v in top.items()}


def aksam_calis(veri, xu, simdi, yazdir=print):
    """Akşam görevi adımı: puanla, tara, deftere ekle, siteye giden listeyi yaz."""
    def motor(s):
        import analiz_motoru as AM
        a = AM.analiz_et(s, veri[s], xu, veri, benzer=False)
        return None if a is None else a.karar["giris"]
    kr = canli_karne(veri, xu)
    d = tara(veri, xu, canli=kr, motor=motor)
    d.update(yazildi=f"{simdi:%Y-%m-%d %H:%M}", canli=kr)
    n = deftere_yaz(d)
    yaz(d)
    al = [z["sembol"].replace(".IS", "") for z in d["sinyal"] if z["etiket"] in (ONAYLI, DENEME)]
    yazdir(f"AL listesi: {', '.join(al) if al else 'bugün AL yok'} · deftere {n} satır.")
    return d


# ---------------------------------------------------------------- ekran metinleri
def _tl(x):
    return f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _yz(x, nd=1, isaret=False):
    return "%" + (f"{x * 100:+.{nd}f}" if isaret else f"{x * 100:.{nd}f}").replace(".", ",").replace("-", "−")


def _gun(s):
    return f"{pd.Timestamp(s):%d.%m.%Y}"


def gecmis_cumlesi(o):
    b = (o or {}).get("birlikte") or {}
    if not b.get("n"):
        return "Geçmiş ölçümü yok."
    m = (f"2018–2024'te benzer {b['n']} işlem: {_yz(b['isabet'], 0)} kazandı, ortalama kazanç {_yz(b['ort_kazanc'], 1, True)}, "
         f"ortalama kayıp {_yz(b['ort_kayip'], 1, True)}, endekse göre işlem başı {_yz(b['fazla'], 2, True)}.")
    h = b.get("en_iyi10_haric")
    if b["fazla"] > 0 and h is not None and h <= 0:
        m += " Dikkat: en iyi 10 işlem çıkarılınca bu avantaj kalmıyor."
    return m


def gorunum(d, olcum, beklenen=None):
    """Bugün sayfası için hazır cümleler. beklenen: olması gereken son veri günü (bugun.beklenen_veri_gunu)."""
    g = {"tarih": None, "uyari": None, "al": [], "yok": None, "neden": "", "yakin": [], "diger": []}
    if not d:
        g.update(yok="AL listesi henüz yok.", neden="Akşam görevi her iş günü 19:00'dan sonra yazar.")
        return g
    ku = (olcum or {}).get("kurulum", {})
    g["tarih"] = _gun(d["veri_gunu"])
    eski = beklenen is not None and pd.Timestamp(d["veri_gunu"]) < pd.Timestamp(beklenen)
    if eski:
        g["uyari"] = (f"Liste eski: {g['tarih']} kapanışına ait, {_gun(beklenen)} bekleniyordu (tatil olabilir). "
                      "Buradaki fiyatlarla işlem yapma.")
    for z in d["sinyal"]:
        ad, kisa = AD[z["kod"]], z["sembol"].replace(".IS", "")
        if z["etiket"] not in (ONAYLI, DENEME) or eski:
            ne = {ALMA: "geçmiş testte maliyet sonrası kazandırmadı ya da endeksin gerisinde kaldı", IZLE: "yeterli geçmiş örnek yok"}
            g["diger"].append(f"**{kisa}** · {ad}: {z['etiket'] if not eski else 'liste eski'}"
                              + (f", {ne[z['etiket']]}." if z["etiket"] in ne else "."))
            continue
        onay = z["etiket"] == ONAYLI
        kayip = z["kapanis"] and (1 - z["stop"] / z["kapanis"])
        if z["kod"] in ("A4", "A5"):
            al = f"**Al:** ertesi iş günü açılışında (son kapanış {_tl(z['kapanis'])} TL)"
        else:
            al = f"**Al:** {_tl(z['alt'])} – {_tl(z['ust'])} TL, yalnız ertesi iş günü"
        sat = (f"**Hedef:** {_tl(z['hedef'])} TL" if z["hedef"] else
               f"**Hedef:** sabit hedef yok; yükseldikçe tut. Kapanış son 10 günün dibinin altına inerse sat (bugün {_tl(z['cikis'])} TL)"
               if z["cikis"] else "**Hedef:** sabit hedef yok, süre dolunca sat")
        g["al"].append({
            "kod": kisa, "etiket": z["etiket"], "renk": "green" if onay else "orange",
            "durum": f"{ad}. {NEDEN[z['kod']]} " + ("**Testi ve canlı denemeyi geçti.**" if onay else
                                                   "**Henüz kanıtlanmadı:** önce kâğıt üzerinde izle; alacaksan normal riskinin yarısıyla."),
            "plan": f"{al}  \n**Zarar kes:** {_tl(z['stop'])} TL (kapanıştan {_yz(kayip)} aşağıda)  \n{sat}  \n"
                    f"**En geç çıkış:** {_gun(z['son_gun'])} (tatillere göre kayabilir)",
            "gecmis": gecmis_cumlesi(ku.get(z["kod"])),
            "motor": (f"Hisse ekranındaki kısa vade kararı: {z['motor']}. O karar destek ve dirence bakar, bu liste zirveye yakınlığa "
                      "ve hacme bakar; ikisi farklı olabilir.") if z.get("motor") else None})
    if not g["al"]:
        g["yok"] = "Bugün AL sinyali yok."
        e, s2 = _tl(d["endeks"]), _tl(d["sma200"])
        g["neden"] = {"negatif": f"Piyasa zayıf: BIST100 {e}, 200 günlük ortalamasının ({s2}) altında ve 50 günlük ortalaması "
                                 "düşüyor. Bu durumda hiçbir hisseye AL verilmez.",
                      "notr": f"Piyasa kararsız (BIST100 {e}, 200 günlük ortalama {s2}). AL için endeks bu ortalamanın üstünde, 50 "
                              "günlük ortalama da yükseliyor olmalı.",
                      "pozitif": "Piyasa uygun ama bugün hiçbir hissede şartların hepsi birlikte oluşmadı.",
                      None: "Endeks verisi eksik olduğu için AL üretilmedi."}[d["rejim"]]
    for z in d["yakin"]:
        ek = [] if z["fiyat_tamam"] else [f"{_tl(z['fiyat'])} TL üstünde kapanış ({_yz(z['uzaklik'])} yukarıda)"]
        if not z["hacim_tamam"]:
            ek.append(f"hacim 20 günlük ortalamanın 1,5 katını geçmeli (bugün {z['hacim']:.1f} kat)".replace(".", ","))
        if d["rejim"] != "pozitif":
            ek.append("piyasa düzelmeli")
        g["yakin"].append(f"**{z['sembol'].replace('.IS', '')}** ({_tl(z['kapanis'])} TL): " + "; ".join(ek) + ".")
    return g
