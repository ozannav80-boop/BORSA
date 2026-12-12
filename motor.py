"""Tek ve tutarlı tahmin motoru (PLAN.md Aşama 3).

Tek giriş noktası:  karar(d, endeks=None, temel=None, d60=None) -> dict

Kısa vade (1–2 gün) ve uzun vade (20 gün) için ayrı ayrı: kural seti ya da lojistik regresyon. Hangisinin
kullanılacağı, eşikler ve model katsayıları olcum/motor_egit.py tarafından walk-forward testle seçilip
motor_ayar.json dosyasına yazılır. Kullanıcı ayarları (kaydırıcılar, usta modu) sonucu DEĞİŞTİREMEZ.

Bu dosyadaki tanımlar (özellikler, kurallar, stop/hedef) hem eğitimde hem canlıda aynen kullanılır.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

import kurulumlar as K
from rejim import AD as REJIM_AD, DUSEN, OYNAK, YATAY, YUKSELEN

AYAR_DOSYA = Path(__file__).with_name("motor_ayar.json")
VADE = {"kisa": 2, "uzun": 20}
VADE_AD = {"kisa": "Kısa vade (1–2 gün)", "uzun": "Uzun vade (yaklaşık 1 ay)"}
MIN_RISK_ODUL = 1.5

OZELLIK = {
    "kisa": ["RSI2", "RSI", "EMA20_UZAK", "ADX", "HACIM_ORAN", "RS20", "EGIM200", "HAF_YON", "ZIRVE52_UZAK", "MOM20",
             "ATR_SIRA", "GETIRI1", "ENDEKS_GETIRI1", "UST200", "R_YUK", "R_DUS", "R_OYN", "E_KOTU", "KUR_AL", "KUR_SAT"],
    "uzun": ["MOM_12_1", "MOM63", "RS63", "RS126", "RS252", "EGIM200", "ZIRVE52_UZAK", "UST200", "DIZILIS", "HAF_YON",
             "ADX", "ATR_SIRA", "R_YUK", "R_DUS", "R_OYN", "E_KOTU", "KUR_KANITLI", "RSI"],
}

# Özelliklerin ekranda okunacak karşılıkları (neden maddeleri için): (yüksekken, düşükken)
OZ_METIN = {
    "RSI2": ("son 2 günde aşırı alım", "son 2 günde aşırı satım"),
    "RSI": ("ivme güçlü (RSI yüksek)", "ivme zayıf (RSI düşük)"),
    "EMA20_UZAK": ("fiyat 20 günlük ortalamanın belirgin üstünde", "fiyat 20 günlük ortalamanın belirgin altında"),
    "ADX": ("trend güçlü (ADX yüksek)", "trend zayıf (ADX düşük)"),
    "HACIM_ORAN": ("hacim ortalamanın üstünde", "hacim ortalamanın altında"),
    "RS20": ("son 1 ayda endeksten güçlü", "son 1 ayda endeksten zayıf"),
    "RS63": ("son 3 ayda endeksten güçlü", "son 3 ayda endeksten zayıf"),
    "RS126": ("son 6 ayda endeksten güçlü", "son 6 ayda endeksten zayıf"),
    "RS252": ("son 1 yılda endeksten güçlü", "son 1 yılda endeksten zayıf"),
    "EGIM200": ("200 günlük ortalama yükseliyor", "200 günlük ortalama düşüyor"),
    "HAF_YON": ("haftalık trend yukarı", "haftalık trend aşağı"),
    "ZIRVE52_UZAK": ("52 haftalık zirveye yakın", "52 haftalık zirveden uzak"),
    "MOM20": ("son 1 ayın getirisi yüksek", "son 1 ayın getirisi düşük"),
    "MOM63": ("son 3 ayın getirisi yüksek", "son 3 ayın getirisi düşük"),
    "MOM_12_1": ("12 aylık momentum güçlü", "12 aylık momentum zayıf"),
    "ATR_SIRA": ("oynaklık yılın yüksek tarafında", "oynaklık düşük"),
    "GETIRI1": ("bugün güçlü yükseldi", "bugün sert düştü"),
    "ENDEKS_GETIRI1": ("endeks bugün yükseldi", "endeks bugün düştü"),
    "UST200": ("fiyat 200 günlük ortalamanın üstünde", "fiyat 200 günlük ortalamanın altında"),
    "DIZILIS": ("50 günlük ortalama 200 günlüğün üstünde", "50 günlük ortalama 200 günlüğün altında"),
    "R_YUK": ("hisse yükselen trend rejiminde", "hisse yükselen trend rejiminde değil"),
    "R_DUS": ("hisse düşen trend rejiminde", "hisse düşen trend rejiminde değil"),
    "R_OYN": ("hisse aşırı oynak", "hisse aşırı oynak değil"),
    "E_KOTU": ("endeks düşüşte ya da aşırı oynak", "endeks sakin/yükselişte"),
    "KUR_AL": ("alış kurulumu var", "alış kurulumu yok"),
    "KUR_SAT": ("satış kurulumu var", "satış kurulumu yok"),
    "KUR_KANITLI": ("kanıtlı bir kurulum görüldü", "kanıtlı kurulum yok"),
}


def ayar_yukle(dosya=AYAR_DOSYA):
    try:
        return json.loads(Path(dosya).read_text(encoding="utf-8"))
    except Exception:
        return None


def kanitli_kurulumlar():
    try:
        p = Path(__file__).parent / "olcum" / "sonuclar" / "kurulum_istatistik.json"
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


# ======================= ÖZELLİKLER =======================
def ozellik_tablosu(x, kanitli=None):
    """ozellikler.hazirla() çıktısına motorun türetilmiş kolonlarını ekler."""
    f = x.copy()
    c = f["Close"]
    f["UST200"] = (c > f["SMA200"]).astype(float).where(f["SMA200"].notna())
    f["DIZILIS"] = (f["SMA50"] > f["SMA200"]).astype(float).where(f["SMA200"].notna())
    r = f["REJIM"]
    for k, v in (("R_YUK", YUKSELEN), ("R_DUS", DUSEN), ("R_YAT", YATAY), ("R_OYN", OYNAK)):
        f[k] = (r == v).astype(float).where(r.notna())
    f["E_KOTU"] = f["ENDEKS_REJIM"].isin([DUSEN, OYNAK]).astype(float)
    tablo = K.tara(f)
    al = sum(df["VAR"].astype(int) for ad, df in tablo.items() if int(df["YON"].iloc[0]) > 0)
    sat = sum(df["VAR"].astype(int) for ad, df in tablo.items() if int(df["YON"].iloc[0]) < 0)
    f["KUR_AL"], f["KUR_SAT"] = al.astype(float), sat.astype(float)
    kl = (kanitli or {}).get("kanitli_uzun", [])
    f["KUR_KANITLI"] = sum(tablo[a]["VAR"].astype(int) for a in kl).astype(float) if kl else 0.0
    f["SAAT"] = f["SAAT_ONAY"].fillna(0.0) if "SAAT_ONAY" in f else 0.0
    return f, tablo


# ======================= KURALLAR (şeffaf alternatif) =======================
def kural(hz, f):
    """+1 AL, -1 SAT, 0 BEKLE. Elle yazılmış ama sabit, test edilmiş kural seti."""
    if hz == "kisa":
        al = (f["UST200"] == 1) & (f["HAF_YON"] > 0) & (f["RSI"] > 50) & (f["ADX"] > 25) & (f["HACIM_ORAN"] > 1) & (f["E_KOTU"] == 0)
        sat = (f["UST200"] == 0) & (f["HAF_YON"] < 0) & (f["RSI"] < 50) & (f["ADX"] > 25)
    else:
        al = (f["UST200"] == 1) & (f["DIZILIS"] == 1) & (f["EGIM200"] > 0) & (f["MOM_12_1"] > 0) & (f["RS126"] > 0) & (f["ZIRVE52_UZAK"] > -0.25)
        sat = (f["UST200"] == 0) & (f["DIZILIS"] == 0) & (f["EGIM200"] < 0) & (f["RS126"] < 0)
    return pd.Series(np.where(al, 1, np.where(sat, -1, 0)), index=f.index)


KURAL_METIN = {
    "kisa": {1: ["fiyat 200 günlük ortalamanın üstünde", "haftalık trend yukarı", "ivme ve trend güçlü, hacim ortalamanın üstünde, endeks uygun"],
             -1: ["fiyat 200 günlük ortalamanın altında", "haftalık trend aşağı", "ivme zayıf ve düşüş trendi güçlü"]},
    "uzun": {1: ["fiyat 200 günlük ortalamanın üstünde ve ortalamalar yukarı dizili", "12 aylık momentum pozitif", "son 6 ayda endeksten güçlü, zirveye yakın"],
             -1: ["fiyat 200 günlük ortalamanın altında ve ortalamalar aşağı dizili", "200 günlük ortalama düşüyor", "son 6 ayda endeksten zayıf"]},
}


# ======================= LOJİSTİK REGRESYON =======================
def matris(f, kolonlar, ort=None, std=None):
    X = f[kolonlar].astype(float).to_numpy()
    if ort is None:
        ort = np.nanmean(X, axis=0)
        std = np.nanstd(X, axis=0)
        std = np.where(std > 0, std, 1.0)
    Z = (X - ort) / std
    Z = np.clip(np.nan_to_num(Z, nan=0.0), -5, 5)
    return Z, ort, std


def lojistik_egit(Z, y, l2=1.0, tur=50):
    """Newton (IRLS) ile L2 cezalı lojistik regresyon. Dönüş: [b0, b1..bk]."""
    n, k = Z.shape
    X = np.hstack([np.ones((n, 1)), Z])
    w = np.zeros(k + 1)
    ceza = np.eye(k + 1) * l2
    ceza[0, 0] = 0
    for _ in range(tur):
        p = 1 / (1 + np.exp(-X @ w))
        g = X.T @ (p - y) + ceza @ w
        H = (X * (p * (1 - p))[:, None]).T @ X + ceza
        adim = np.linalg.solve(H, g)
        w -= adim
        if np.abs(adim).max() < 1e-7:
            break
    return w


def lojistik_tahmin(Z, w):
    return 1 / (1 + np.exp(-(w[0] + Z @ w[1:])))


# ======================= STOP / HEDEF =======================
def stop_hedef(hz, yon, c, a, s1, r1, dip20, tepe20, zirve52=np.nan):
    """ATR ile en yakın destek/direncin birleşimi. Dönüş: (stop, hedef, risk_odul)."""
    if not (np.isfinite(c) and np.isfinite(a) and a > 0):
        return np.nan, np.nan, np.nan
    if hz == "kisa":
        if yon > 0:
            stop = s1 - 0.25 * a if np.isfinite(s1) and c - s1 <= 1.5 * a else c - 1.0 * a
            stop = min(stop, c - 0.5 * a)
            risk = c - stop
            hedef = min(r1 - 0.1 * a, c + 3 * risk) if np.isfinite(r1) and r1 > c else c + 2 * risk
        else:
            stop = r1 + 0.25 * a if np.isfinite(r1) and r1 - c <= 1.5 * a else c + 1.0 * a
            stop = max(stop, c + 0.5 * a)
            risk = stop - c
            hedef = max(s1 + 0.1 * a, c - 3 * risk) if np.isfinite(s1) and s1 < c else c - 2 * risk
    else:
        if yon > 0:
            stop = max(dip20 - 0.5 * a, c - 3 * a) if np.isfinite(dip20) else c - 3 * a
            stop = min(stop, c - 1.0 * a)
            risk = c - stop
            ust = zirve52 if np.isfinite(zirve52) and zirve52 > c + 1.5 * risk else c + 2 * risk
            hedef = min(ust, c + 3 * risk)
        else:
            stop = min(tepe20 + 0.5 * a, c + 3 * a) if np.isfinite(tepe20) else c + 3 * a
            stop = max(stop, c + 1.0 * a)
            risk = stop - c
            hedef = c - 2 * risk
    rr = abs(hedef - c) / risk if risk > 0 else np.nan
    return float(stop), float(hedef), float(rr)


def stop_hedef_serisi(hz, yon, f):
    """Her gün için stop/hedef/RR (eğitim ve ölçüm için)."""
    c, a = f["Close"].to_numpy(float), f["ATR"].to_numpy(float)
    s1 = f["S1"].to_numpy(float) if "S1" in f else np.full(len(f), np.nan)
    r1 = f["R1"].to_numpy(float) if "R1" in f else np.full(len(f), np.nan)
    dip, tepe = f["Low"].rolling(20).min().to_numpy(float), f["High"].rolling(20).max().to_numpy(float)
    z52 = f["High"].rolling(252, min_periods=120).max().to_numpy(float)
    out = np.array([stop_hedef(hz, yon, c[i], a[i], s1[i], r1[i], dip[i], tepe[i], z52[i]) for i in range(len(f))])
    return out[:, 0], out[:, 1], out[:, 2]


# ======================= KARAR =======================
def _yuvarla(x):
    if x is None or not np.isfinite(x):
        return None
    adim = 0.01 if x < 20 else 0.05 if x < 100 else 0.1 if x < 500 else 0.5
    return round(round(x / adim) * adim, 2)


def _nedenler(hz, f_son, model, sinyal):
    if model["tip"] == "kural":
        return KURAL_METIN[hz].get(sinyal, ["belirgin bir yön yok", "kural koşulları sağlanmadı", "işlem için açık bir avantaj görünmüyor"])
    kol = model["kolonlar"]
    Z, _, _ = matris(f_son, kol, np.array(model["ort"]), np.array(model["std"]))
    katki = np.array(model["w"][1:]) * Z[0]
    yonlu = katki * (1 if sinyal >= 0 else -1)
    sira = np.argsort(-yonlu)
    out = []
    for i in sira:
        if len(out) == 3 or yonlu[i] <= 0:
            break
        yuksek = Z[0][i] > 0
        out.append(OZ_METIN.get(kol[i], (kol[i], kol[i]))[0 if yuksek else 1])
    return out or ["göstergeler karışık"]


def _kanit_metni(hz, model, sinyal):
    k = (model.get("kanit") or {}).get(str(sinyal))
    if not k or not k.get("n"):
        return "Bu karar tipi için yeterli geçmiş ölçüm yok."
    vade = "2 gün" if hz == "kisa" else "20 gün"
    if sinyal == 0:
        return f"Test dönemlerinde (2021–2025) motorun BEKLE dediği günlerde {vade} sonraki ortalama getiri {_yz(k['beklenen'], 2, True)}."
    ne = "AL" if sinyal > 0 else "SAT"
    return (f"Motor bu {ne} sinyalini 2021–2025 test dönemlerinde (eğitimde görmediği veride) {k['n']} kez verdi. "
            f"{vade} içinde {_yz(k['isabet'], 0)}'i kârla kapandı. Ortalama kazanç {_yz(k['ort_kazanc'], 1)}, "
            f"ortalama kayıp {_yz(abs(k['ort_kayip']), 1)}, işlem başı ortalama {_yz(k['beklenen'], 2, True)} (maliyet sonrası).")


def _yz(x, nd=1, isaret=False):
    return "%" + (f"{x * 100:+.{nd}f}" if isaret else f"{x * 100:.{nd}f}").replace(".", ",")


def _bos(neden):
    return {"sinyal": "BEKLE", "olasilik": None, "giris": None, "stop": None, "hedef": None, "guven": 0,
            "kanit": neden, "gecersiz": None, "nedenler": [neden], "guvenilir": False, "risk_odul": None}


def _vade_karari(hz, f, ayar, temel):
    m = (ayar or {}).get(hz)
    if not m:
        return _bos("Motor ayarı bulunamadı: önce python -m olcum.motor_egit çalıştırılmalı.")
    son = f.iloc[[-1]]
    s = f.iloc[-1]
    c, a = float(s["Close"]), float(s["ATR"]) if np.isfinite(s["ATR"]) else np.nan
    if m["tip"] == "kural":
        sinyal = int(kural(hz, son).iloc[-1])
        p = m["kural_olasilik"].get(str(sinyal))
    else:
        Z, _, _ = matris(son, m["kolonlar"], np.array(m["ort"]), np.array(m["std"]))
        p = float(lojistik_tahmin(Z, np.array(m["w"]))[0])
        sinyal = 1 if p >= m["esik_al"] else -1 if p <= m["esik_sat"] else 0
    nedenler = _nedenler(hz, son, m, sinyal)
    ham = sinyal
    yon = sinyal if sinyal != 0 else 1
    dip, tepe = float(f["Low"].tail(20).min()), float(f["High"].tail(20).max())
    z52 = float(f["High"].tail(252).max())
    stop, hedef, rr = stop_hedef(hz, yon, c, a, float(s.get("S1", np.nan)), float(s.get("R1", np.nan)), dip, tepe, z52)
    ek = []
    if sinyal != 0 and (not np.isfinite(rr) or rr < MIN_RISK_ODUL):
        ek.append(f"risk/ödül {rr:.1f} (1,5'in altında): yakın seviye hedefi sınırlıyor".replace(".", ","))
        sinyal = 0
    if hz == "kisa" and sinyal > 0 and m.get("saat_kapisi") and s.get("SAAT_ONAY") == -1:
        ek.append("60 dakikalık grafikte gün VWAP altında kapandı (onay yok)")
        sinyal = 0
    if hz == "uzun" and sinyal > 0 and temel and temel.get("kritik", 0) > 0:
        ek.append("temel analizde kritik risk bayrağı var (bu filtre geçmiş veriyle test edilemedi)")
        sinyal = 0
    guvenilir = bool(m.get("guvenilir"))
    if not guvenilir:
        sinyal = 0
        ek = ["bu vade için güvenilir sinyal yok: testlerde maliyet sonrası kazanç kanıtlanamadı"]
        kanit = ("Bu vade için güvenilir sinyal yok. Motorun kuralı 2021–2025 walk-forward testinde ve son 12 aylık son sınavda "
                 "maliyet sonrası kazancı birlikte kanıtlayamadı (ayrıntı: olcum/RAPOR_3.md). Bu yüzden AL/SAT önermiyor.")
    ad = {1: "AL", -1: "SAT", 0: "BEKLE"}[sinyal]
    if p is not None:
        olas = p if sinyal >= 0 else 1 - p
    else:
        olas = None
    guven = int(round(100 * olas)) if olas is not None and sinyal != 0 else 0
    gecersiz = stop if sinyal != 0 else None
    if guvenilir:
        kanit = _kanit_metni(hz, m, sinyal)
    return {"sinyal": ad, "ham_sinyal": {1: "AL", -1: "SAT", 0: "BEKLE"}[ham],
            "olasilik": None if p is None else round(float(p), 3), "giris": _yuvarla(c),
            "stop": _yuvarla(stop) if sinyal != 0 else None, "hedef": _yuvarla(hedef) if sinyal != 0 else None,
            "risk_odul": round(rr, 2) if np.isfinite(rr) else None, "guven": guven,
            "kanit": kanit, "gecersiz": _yuvarla(gecersiz),
            "nedenler": (ek + nedenler)[:3] if ek else nedenler[:3], "guvenilir": guvenilir,
            "model": m["tip"], "seviye_destek": _yuvarla(float(s.get("S1", np.nan))), "seviye_direnc": _yuvarla(float(s.get("R1", np.nan))),
            "rejim": REJIM_AD.get(s.get("REJIM"), "belirsiz")}


SEVIYE_CANLI_GUN = 300


def karar(d, endeks=None, temel=None, d60=None, ayar=None, sembol=""):
    """Tek giriş noktası. d: günlük OHLCV, endeks: endeks OHLCV, temel: {"kritik": int, ...}, d60: 60 dakikalık OHLCV."""
    from ozellikler import hazirla
    from veri import veri_kontrol
    ayar = ayar if ayar is not None else ayar_yukle()
    if d is None or len(d) < 260:
        bos = _bos("En az ~1 yıllık günlük veri gerekli.")
        return {"kisa": bos, "uzun": bos, "celiski": None, "veri_uyarisi": "Veri yetersiz."}
    # Karar yalnızca son günü kullanır; S1/R1'e bakan kurulumlar en çok ~70 gün geriye bakar. Son 300 gün yeter ve
    # bütün geçmişi hesaplamakla aynı sonucu verir (tests/test_hiz.py); panel açılışını ~10 sn hızlandırır.
    x = hazirla(d, endeks, d60, seviye_son=SEVIYE_CANLI_GUN)
    f, _ = ozellik_tablosu(x, kanitli_kurulumlar())
    kisa, uzun = _vade_karari("kisa", f, ayar, temel), _vade_karari("uzun", f, ayar, temel)
    celiski = None
    if {kisa["sinyal"], uzun["sinyal"]} == {"AL", "SAT"}:
        celiski = (f"Kısa vade {kisa['sinyal']}, uzun vade {uzun['sinyal']} diyor: kısa vadeli hareket büyük trendin tersine. "
                   "İşlem yapılacaksa vadeye uygun stop kullanılmalı.")
    elif kisa["sinyal"] != uzun["sinyal"] and "BEKLE" not in (kisa["sinyal"], uzun["sinyal"]):
        celiski = "İki vade farklı yön gösteriyor."
    try:
        uyari = [m for s, m in veri_kontrol(d, sembol) if s in ("KRİTİK", "ORTA")]
    except Exception:
        uyari = []
    return {"kisa": kisa, "uzun": uzun, "celiski": celiski, "veri_uyarisi": " ".join(uyari) or None,
            "tarih": f"{f.index[-1]:%Y-%m-%d}", "ayar_tarihi": (ayar or {}).get("uretim"), "seviyeler": _seviye_listesi(x)}


def _seviye_listesi(x):
    """Grafik için: en güçlü 2 destek ve 2 direnç [(rol, fiyat, kaynak metni)]."""
    try:
        from seviyeler import seviye_metni, seviyeler
        s = seviyeler(x)
        return ([("destek", _yuvarla(m["p"]), seviye_metni(m)) for m in s["destek"]]
                + [("direnç", _yuvarla(m["p"]), seviye_metni(m)) for m in s["direnc"]])
    except Exception:
        return []
