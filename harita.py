"""Seviye haritası ve senaryolar: bir analistin grafikte yaptığı gibi.

Grafikteki önemli çizgiler toplanır:
  hareketli ortalamalar (20, 50, 100, 200 gün), Bollinger bantları, yatay destek/dirençler (seviyeler.py),
  trend çizgileri, son 1 yılın zirvesi/dibi.
Birbirine çok yakın çizgiler (0,3 ATR) tek seviyede birleşir: birden çok çizginin üst üste geldiği yer daha güçlüdür.
Sonra sade dille senaryo yazılır: "X üstünde kapanış gelirse Y'ye yol açılır, Z altına inerse W görülebilir."

Bu modül hesap yapan tek kaynak değildir; işlem planının sayıları (alım bölgesi, zarar kes, hedef) plan.py'den
gelir ve geçmiş karnesi oradadır. Harita, o planın etrafındaki tabloyu anlatır.
"""
import math

import seviyeler as _sev

ORT_AD = {"SMA20": "20 günlük ortalama", "SMA50": "50 günlük ortalama", "SMA100": "100 günlük ortalama",
          "SMA200": "200 günlük ortalama", "BBu": "Bollinger üst bandı", "BBl": "Bollinger alt bandı"}
ORT_GUC = {"SMA20": 1, "SMA50": 2, "SMA100": 2, "SMA200": 3, "BBu": 1, "BBl": 1}


def _f(x):
    return f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _son(d, k):
    try:
        v = float(d[k].iloc[-1])
        return v if math.isfinite(v) else None
    except Exception:
        return None


def adaylar(d, trend=None):
    """[{p, ad, guc, tur}] — fiyatın etrafındaki tüm çizgiler."""
    out = []
    for k, ad in ORT_AD.items():
        v = _son(d, k)
        if v:
            out.append({"p": v, "ad": ad, "guc": ORT_GUC[k], "tur": "bant" if k.startswith("BB") else "ortalama"})
    try:
        s = _sev.seviyeler(d)
        for rol, liste in (("destek", s["destek"]), ("direnç", s["direnc"])):
            for m in liste:
                out.append({"p": float(m["p"]), "ad": f"yatay {rol}", "kaynak": _sev.seviye_metni(m), "guc": 2 + min(m["guc"] / 5, 3),
                            "tur": "yatay"})
    except Exception:
        pass
    for tc in trend or []:
        if not tc.get("kirildi"):
            out.append({"p": float(tc["bugun"]), "ad": "düşen trend çizgisi" if tc["yon"] < 0 else "yükselen trend çizgisi",
                        "guc": 2 + min(tc.get("temas", 2), 4) / 2, "tur": "trend"})
    if len(d) >= 250:
        out.append({"p": float(d["High"].tail(252).max()), "ad": "son 1 yılın zirvesi", "guc": 2, "tur": "zirve"})
        out.append({"p": float(d["Low"].tail(252).min()), "ad": "son 1 yılın dibi", "guc": 2, "tur": "dip"})
    return [x for x in out if x["p"] > 0]


def harita(d, trend=None, ek=None):
    """{'fiyat', 'atr', 'ust': [...], 'alt': [...]}; her seviye {p, adlar, guc}. Yakındakiler birleşir.
    ek: başka modüllerin seviyeleri ([{p, ad, guc}], ör. trader.py bant/yapı/POC)."""
    c, a = _son(d, "Close"), _son(d, "ATR")
    if c is None:
        return None
    a = a or c * 0.02
    ham = sorted(adaylar(d, trend) + [x for x in (ek or []) if x.get("p") and x["p"] > 0], key=lambda x: x["p"])
    kume = []
    for x in ham:
        if kume and abs(x["p"] - kume[-1]["_son"]) <= 0.3 * a:
            k = kume[-1]
            k["_p"].append((x["p"], x["guc"]))
            k["adlar"].append(x["ad"])
            k["guc"] += x["guc"]
            k["_son"] = x["p"]
        else:
            kume.append({"_p": [(x["p"], x["guc"])], "adlar": [x["ad"]], "guc": x["guc"], "_son": x["p"]})
    sev = []
    for k in kume:
        w = sum(g for _, g in k["_p"])
        p = sum(p * g for p, g in k["_p"]) / w
        sev.append({"p": p, "adlar": k["adlar"], "guc": round(k["guc"], 1), "uzaklik": p / c - 1})
    ust = [s for s in sev if c + 0.15 * a < s["p"] <= c + 8 * a]
    alt = [s for s in sev if c - 8 * a <= s["p"] < c - 0.15 * a][::-1]
    yakin = [s for s in sev if abs(s["p"] - c) <= 0.15 * a]
    return {"fiyat": c, "atr": a, "ust": ust[:5], "alt": alt[:5], "uzerinde": yakin}


def _ad(s):
    adlar = list(dict.fromkeys(s["adlar"]))
    return adlar[0] if len(adlar) == 1 else " + ".join(adlar[:3])


def _zincir(liste):
    return " ve ardından ".join(f"{_f(s['p'])} ({_ad(s)})" for s in liste)


def bant_sikismasi(d, bakis=125):
    """Bollinger bant genişliği son ~6 ayın en dar %15'indeyse True."""
    if "BBu" not in d or len(d) < bakis + 20:
        return False
    g = (d["BBu"] - d["BBl"]) / d["SMA20"]
    g = g.dropna().tail(bakis)
    return len(g) > 20 and float(g.iloc[-1]) <= float(g.quantile(0.15))


def senaryolar(d, hr, plan=None, para=""):
    """Analistin anlattığı gibi kısa maddeler: [(başlık, metin, renk)] renk: 'poz' | 'neg' | 'ai'."""
    if not hr:
        return []
    c = hr["fiyat"]
    out = []
    # Şu an nerede?
    konum = []
    for k in ("SMA20", "SMA50", "SMA200"):
        v = _son(d, k)
        if v:
            konum.append(f"{ORT_AD[k]} ({_f(v)}) {'üstünde' if c > v else 'altında'}")
    ust1 = hr["ust"][0] if hr["ust"] else None
    alt1 = hr["alt"][0] if hr["alt"] else None
    sim = f"Fiyat {_f(c)}. " + ("; ".join(konum) + "." if konum else "")
    if hr["uzerinde"]:
        sim += f" Şu an tam {_ad(hr['uzerinde'][0])} üzerinde: burası karar yeri."
    out.append(("Şu an", sim, "ai"))

    # Yukarı senaryo
    if ust1:
        hed = [s for s in hr["ust"][1:3]]
        m = f"{_f(ust1['p'])} ({_ad(ust1)}) ilk engel."
        if hed:
            m += f" Bunun üstünde günlük kapanış gelirse {_zincir(hed)} hedeflenir."
        else:
            m += " Üstünde kapanış gelirse yakın bir engel kalmıyor."
        out.append(("Yukarı senaryo", m, "poz"))
    # Aşağı senaryo
    if alt1:
        hed = [s for s in hr["alt"][1:3]]
        m = f"{_f(alt1['p'])} ({_ad(alt1)}) ilk destek."
        if hed:
            m += f" Bunun altında günlük kapanış gelirse {_zincir(hed)} görülebilir."
        else:
            m += " Altında kapanış gelirse yakın bir destek kalmıyor; düşüş hızlanabilir."
        out.append(("Aşağı senaryo", m, "neg"))
    # Giriş yerleri
    giris = []
    if plan and plan.get("alim_ust") is not None:
        giris.append(f"Geri çekilmede {_f(plan['alim_alt'])}–{_f(plan['alim_ust'])} bölgesi (zarar kes {_f(plan['stop'])})")
    if plan and plan.get("kirilim"):
        giris.append(f"{_f(plan['kirilim'])} üzerinde günlük kapanış sonrası (zarar kes {_f(plan['kirilim_stop'])})")
    if giris:
        out.append(("Girilecek yerler", " · ".join(f"{i + 1}) {g}" for i, g in enumerate(giris)) + ".", "poz"))
    # Bant sıkışması
    if bant_sikismasi(d):
        out.append(("Dikkat", "Bollinger bantları son 6 ayın en dar seviyesine yakın: fiyat sıkıştı, sert bir hareket yakın olabilir. "
                              "Yönünü bantın hangi tarafının kırıldığı belirler.", "ai"))
    return out
