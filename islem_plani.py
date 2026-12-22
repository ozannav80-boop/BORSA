"""İşlem planı motoru v2 (PLAN.md madde 29): kısa vade (1–5 gün) ve uzun vade (haftalar–aylar) için AYRI plan ve
YouTube analisti tarzında senaryolu anlatım.

ozet.grafik_okuma() (v1, canlı karne ölçüyor) ve motor.karar() değişmez; bu modül ayrıdır. Yalnızca son kapanışa kadarki
günlük (ve haftalığa çevrilmiş) veri kullanılır. Bütün eşikler aşağıda sabit; ön kayıttan sonra sonuca bakılarak
değiştirilmez. Yatırım tavsiyesi değildir.
"""
import numpy as np
import pandas as pd

import ozet as O
from seviyeler import _pivotlar

# ---------------------------------------------------------------- sabitler
KUME_ATR = 0.25          # bu kadar yakın adaylar tek bölge (grafikteki etiket eleme eşiğiyle aynı)
GENIS_ATR = 0.6          # bir bölge en fazla bu kadar geniş
GUCLU_TEMAS = 3          # güçlü: ≥ 3 temas (tepe/dip) ...
GUCLU_KAYNAK = 2         # ... ya da ≥ 2 farklı kaynak türü
PIVOT_N, PIVOT_BAKIS = 3, 250
MINI_N, MINI_BAKIS = 2, 10
HAFTA_N, HAFTA_BAKIS = 3, 156
AY_BAKIS = 21
POC_KUTU_ATR = 0.5
BB_EGIM_GUN = 5
SERT_ORAN, SERT_GOVDE_ATR, SERT_UC, HACIM_KAT, DURULMA_ARALIK, SERT_BAKIS = 0.03, 1.5, 0.25, 1.2, 0.7, 5
KIRILIM_GUN = 3
BANT_ATR = 0.3
RR_MIN = 2.0
KIRILIM_YAKIN_ATR = 0.5
OLASILIK_BAKIS = 500

KISA = dict(ad="kisa", asagi=4.0, yukari=4.0, stop_pay=0.3, stop_min=0.5, stop_max=1.2, tp_pay=0.1, tp_min=1.0,
            tp_max=2.0, tp2_max=3.0, sure=5, tetik=5, risk=0.005, mini_ara=0.5)
UZUN = dict(ad="uzun", asagi=6.0, yukari=8.0, stop_pay=0.5, stop_min=1.5, stop_max=2.5, tp_pay=0.2, tp_min=1.5,
            tp_max=None, sure=40, tetik=10, risk=0.01, mini_ara=1.0, rr_asagi=3.0)
# v2.1 (13.12.2026, RAPOR_28'den sonra; ölçülmedi): iki vade ve anlatım TEK seviye haritasını kullanır (kısa vadenin ek
# kaynakları dahil, arama aralığı uzun vadeninki). Kısa vadede plan yalnızca 4 ATR içindeki desteklerden seçilir.
ORTAK = dict(ad="ortak", asagi=6.0, yukari=8.0, kisa_ek=True)
SURUM = "v2.2"   # v2.2 (17.12.2026, PLAN.md 42): kırılımda destek / dirençten dönüş ayrımı (yalnız metin ve tür alanı)

# VİOP'ta pay vadeli sözleşmesi olan hisseler (elle girildi; BIST30 ağırlıklı; liste değişirse güncelle)
VIOP = {s + ".IS" for s in (
    "AKBNK ALARK ARCLK ASELS ASTOR BIMAS DOAS EKGYO ENKAI EREGL FROTO GARAN GUBRF HALKB HEKTS ISCTR KCHOL KONTR "
    "KOZAA KOZAL KRDMD MGROS OYAKC PETKM PGSUS SAHOL SASA SISE SOKM TAVHL TCELL THYAO TOASO TTKOM TUPRS VAKBN VESTL "
    "YKBNK AEFES AGHOL BRSAN CCOLA CIMSA DOHOL ENJSA GESAN HEKTS ISMEN KCAER MAVI OTKAR SMRTG TKFEN TSKB ULKER "
    "TTRAK EUPWR").split()}

TUR_AD = {"pivot": "tepe/dip", "SMA20": "20 günlük ort.", "SMA50": "50 günlük ort.", "SMA100": "100 günlük ort.",
          "SMA200": "200 günlük ort.", "BBl": "Bollinger alt bandı", "BBu": "Bollinger üst bandı", "trend": "trend çizgisi",
          "yuvarlak": "yuvarlak sayı", "haftalik": "haftalık tepe/dip", "poc": "en çok işlem gören fiyat",
          "rol": "kırılan destek, artık direnç", "onceki_gun": "önceki gün", "gunluk_pivot": "günlük pivot", "ay": "son 1 ay"}

DURUM_AD = {"simdi_al": "ŞİMDİ ALINABİLİR", "bekleme_emri": "ŞU OLURSA AL", "kirilimda_al": "KIRILIMDA AL",
            "uzak_dur": "UZAK DUR", "aciga_satis": "AÇIĞA SATIŞ FIRSATI"}
DURUM_RENK = {"simdi_al": "poz", "bekleme_emri": "ai", "kirilimda_al": "turuncu", "uzak_dur": "neg", "aciga_satis": "neg"}

EMTIA_NOT = {**{k: "Brent petrol" for k in ("TUPRS.IS", "PETKM.IS", "AYGAZ.IS")},
             **{k: "petrol (yakıt maliyeti)" for k in ("THYAO.IS", "PGSUS.IS", "TAVHL.IS")},
             **{k: "faiz ve TCMB kararları" for k in ("AKBNK.IS", "GARAN.IS", "ISCTR.IS", "YKBNK.IS", "HALKB.IS",
                                                       "VAKBN.IS", "TSKB.IS")},
             **{k: "çelik fiyatı" for k in ("EREGL.IS", "KRDMD.IS", "ISDMR.IS")},
             **{k: "altın fiyatı" for k in ("KOZAL.IS", "KOZAA.IS")}}


def _son(d, k, i=-1):
    try:
        v = float(d[k].iloc[i])
    except (KeyError, IndexError):
        return np.nan
    return v if np.isfinite(v) else np.nan


def _atr(d):
    a = _son(d, "ATR")
    return a if a > 0 else float((d["High"] - d["Low"]).tail(14).mean())


# ---------------------------------------------------------------- seviyeler
def seviye_adaylari(d, trend, prm, kirik=None):
    """Aday seviyeler: [(fiyat, ad, tür, rol, anahtar)]. rol: 'tepe' / 'dip' / None; anahtar temas sayımında aynı
    tepe/dibin iki kez sayılmasını önler."""
    c, a = float(d["Close"].iloc[-1]), _atr(d)
    alt_s, ust_s = c - prm["asagi"] * a, c + prm["yukari"] * a
    ad = []
    x = d.tail(PIVOT_BAKIS)
    h, l = x["High"].to_numpy(float), x["Low"].to_numpy(float)
    ph, pl = _pivotlar(h, l, PIVOT_N)
    ad += [(h[i], f"{x.index[i]:%d.%m.%Y} tepesi", "pivot", "tepe", ("t", x.index[i])) for i in ph]
    ad += [(l[i], f"{x.index[i]:%d.%m.%Y} dibi", "pivot", "dip", ("d", x.index[i])) for i in pl]
    for k in ("SMA20", "SMA50", "SMA100", "SMA200"):
        v = _son(d, k)
        if v == v:
            ad.append((v, TUR_AD[k], k, None, None))
    bu, bl, s20, s20e = _son(d, "BBu"), _son(d, "BBl"), _son(d, "SMA20"), _son(d, "SMA20", -1 - BB_EGIM_GUN)
    if bl == bl and bu == bu and bl <= c <= bu and s20e == s20e:      # Bollinger yalnızca doğru rolde
        if s20 >= s20e:
            ad.append((bl, TUR_AD["BBl"], "BBl", None, None))          # yükselen/yatay ortada alt bant destek
        if s20 <= s20e:
            ad.append((bu, TUR_AD["BBu"], "BBu", None, None))          # düşen/yatay ortada üst bant direnç
    for tc in trend or []:
        if not tc.get("kirildi") and np.isfinite(tc.get("bugun", np.nan)):
            ad.append((float(tc["bugun"]), "düşen trend çizgisi" if tc.get("yon", -1) < 0 else "yükselen trend çizgisi",
                       "trend", None, None))
    st = O.yuvarlak_adim(c)
    if st:
        for k in range(int(np.floor(alt_s / st)), int(np.ceil(ust_s / st)) + 1):
            if k > 0:
                ad.append((k * st, f"yuvarlak sayı {O._f(k * st)}", "yuvarlak", None, None))
    w = O.haftalik(d.tail(HAFTA_BAKIS * 5 + 15)).tail(HAFTA_BAKIS)
    if len(w) >= 2 * HAFTA_N + 1:
        wh, wl = w["High"].to_numpy(float), w["Low"].to_numpy(float)
        wph, wpl = _pivotlar(wh, wl, HAFTA_N)
        ad += [(wh[i], f"haftalık tepe ({w.index[i]:%d.%m.%Y})", "haftalik", None, None) for i in wph]
        ad += [(wl[i], f"haftalık dip ({w.index[i]:%d.%m.%Y})", "haftalik", None, None) for i in wpl]
    poc = hacim_poc(x, a)
    if poc is not None:
        ad.append((poc, "en çok işlem gören fiyat", "poc", None, None))
    for kr in ([kirik] if kirik and not isinstance(kirik[0], (tuple, list)) else (kirik or [])):
        rad = "dönülen direnç" if len(kr) > 2 and kr[2] == "direnc_donusu" else "kırılan destek"   # PLAN.md 42
        ad += [(kr[0], f"{rad} (alt)", "rol", None, None), (kr[1], f"{rad} (üst)", "rol", None, None)]
    if prm.get("kisa_ek", prm["ad"] == "kisa"):
        H, L, C = (float(d[k].iloc[-1]) for k in ("High", "Low", "Close"))
        P = (H + L + C) / 3
        ad += [(H, "önceki günün yükseği", "onceki_gun", None, None), (L, "önceki günün düşüğü", "onceki_gun", None, None),
               (P, "günlük pivot P", "gunluk_pivot", None, None), (2 * P - L, "günlük pivot R1", "gunluk_pivot", None, None),
               (2 * P - H, "günlük pivot S1", "gunluk_pivot", None, None)]
        m = d.tail(MINI_BAKIS + MINI_N)
        mh, ml = m["High"].to_numpy(float), m["Low"].to_numpy(float)
        mph, mpl = _pivotlar(mh, ml, MINI_N)
        ad += [(mh[i], f"{m.index[i]:%d.%m} kısa tepe", "pivot", "tepe", ("t", m.index[i])) for i in mph]
        ad += [(ml[i], f"{m.index[i]:%d.%m} kısa dip", "pivot", "dip", ("d", m.index[i])) for i in mpl]
        ay = d.tail(AY_BAKIS)
        ad += [(float(ay["High"].max()), "son 1 ayın tepesi", "ay", None, None),
               (float(ay["Low"].min()), "son 1 ayın dibi", "ay", None, None)]
    return [z for z in ad if np.isfinite(z[0]) and alt_s <= z[0] <= ust_s]


def hacim_poc(x, a):
    """Son 250 günün hacmi tipik fiyata göre 0,5 ATR'lik kutulara: en çok hacmin olduğu kutunun ortası."""
    if "Volume" not in x or not (a > 0):
        return None
    v = x["Volume"].to_numpy(float)
    tp = ((x["High"] + x["Low"] + x["Close"]) / 3).to_numpy(float)
    m = np.isfinite(v) & np.isfinite(tp) & (v > 0)
    if m.sum() < 20:
        return None
    kutu = POC_KUTU_ATR * a
    lo = float(tp[m].min())
    hv = np.bincount(((tp[m] - lo) // kutu).astype(int), weights=v[m])
    return lo + (int(np.argmax(hv)) + 0.5) * kutu


def bolgeler(adaylar, a):
    """Yakın adayları tek bölgeye toplar. Bölge: {alt, ust, kaynak[], tur{}, temas, dipler[], tepeler[], guclu}."""
    kume = []
    for p, ad, tur, rol, key in sorted(adaylar, key=lambda z: z[0]):
        if kume and p - kume[-1]["ust"] <= KUME_ATR * a and p - kume[-1]["alt"] <= GENIS_ATR * a:
            m = kume[-1]
            m["ust"] = p
        else:
            m = {"alt": p, "ust": p, "kaynak": [], "tur": set(), "anahtar": set(), "dipler": [], "tepeler": [], "hdipler": []}
            kume.append(m)
        if ad not in m["kaynak"]:
            m["kaynak"].append(ad)
        m["tur"].add(tur)
        if tur == "haftalik" and ad.startswith("haftalık dip"):
            m["hdipler"].append(p)
        if rol and key not in m["anahtar"]:
            m["anahtar"].add(key)
            (m["dipler"] if rol == "dip" else m["tepeler"]).append(p)
    for m in kume:
        m["temas"] = len(m["anahtar"])
        m["guclu"] = m["temas"] >= GUCLU_TEMAS or len(m["tur"]) >= GUCLU_KAYNAK or "rol" in m["tur"]
    return kume


def seviye_haritasi(d, trend, prm, kirik=None):
    """Dönüş: (destekler yakından uzağa (fiyatı içeren bölge başta), dirençler yakından uzağa, atr, fiyat)."""
    a, c = _atr(d), float(d["Close"].iloc[-1])
    kume = bolgeler(seviye_adaylari(d, trend, prm, kirik), a)
    ici = [m for m in kume if m["alt"] <= c <= m["ust"]]
    des = ici + sorted([m for m in kume if m["ust"] < c], key=lambda m: -m["ust"])
    dir_ = sorted([m for m in kume if m["alt"] > c], key=lambda m: m["alt"])
    return des, dir_, a, c


def ilk_guclu_destek(d, trend, prm):
    """O günün haritasında fiyatın altındaki (ya da fiyatı içeren) ilk güçlü bölge: (alt, ust) ya da None."""
    des = seviye_haritasi(d, trend, prm)[0]
    g = [m for m in des if m["guclu"]]
    return (g[0]["alt"], g[0]["ust"]) if g else None


def kirilim(d, onceki):
    """onceki: {k: ilk_guclu_destek(t−k)} (k = 1..3). Son 3 günde, bir önceki günün ilk güçlü desteğinin alt kenarı
    altında günlük kapanış olduysa ve o günden bugüne kapanış bölgenin üst kenarını geçmediyse (alt, ust, kaç gün önce)."""
    c = d["Close"].to_numpy(float)
    for k in range(KIRILIM_GUN):
        z = (onceki or {}).get(k + 1)
        if not z or len(c) < k + 2:
            continue
        alt, ust = z
        if c[-1 - k] < alt and c[-2 - k] >= alt and c[len(c) - 1 - k:].max() <= ust:
            return alt, ust, k
    return None


kirilim_turu = O.kirilim_turu      # PLAN.md 42: "destek" / "direnc_donusu" (tek kaynak: ozet.kirilim_turu)


def donus_bolgesi(m):
    """Bölge, dirençten dönüşle listeye girmiş 'rol' bölgesi mi (PLAN.md 42; metin için)."""
    return "rol" in m.get("tur", ()) and any(str(a).startswith("dönülen direnç") for a in m.get("kaynak", []))


def onceki_destekler(d, prm, trend_f=None):
    """Panel için: t−1, t−2, t−3 günlerinin ilk güçlü desteği (o günlerin verisiyle)."""
    from seviyeler import trend_cizgileri
    trend_f = trend_f or trend_cizgileri
    out = {}
    for k in range(1, KIRILIM_GUN + 1):
        x = d.iloc[:-k]
        if len(x) < 60:
            continue
        try:
            tc = trend_f(x)
        except Exception:
            tc = None
        out[k] = ilk_guclu_destek(x, tc, prm)
    return out


def ortak_harita(d, trend, onceki_k=None, onceki_u=None):
    """v2.1: iki vadenin ve anlatımın kullandığı TEK seviye listesi. Kırılım her vade için kendi önceki günlerinin ilk
    güçlü desteğiyle bulunur (vade kuralı değişmez); kırılan bölge(ler) listeye 'kırılan destek, artık direnç' olarak
    girer. Dönüş: {destekler, direncler, atr, fiyat, kirilim: {kisa, uzun}}."""
    if onceki_k is None:
        onceki_k = onceki_destekler(d, KISA)
    if onceki_u is None:
        onceki_u = onceki_destekler(d, UZUN)
    kir = {"kisa": kirilim(d, onceki_k), "uzun": kirilim(d, onceki_u)}
    tur = {v: kirilim_turu(d, z) for v, z in kir.items()}            # PLAN.md 42: karar aynı, metin ayrı
    kr = []
    for v, z in kir.items():
        if z and tuple(z[:2]) not in [x[:2] for x in kr]:
            kr.append((z[0], z[1], tur[v]))
    des, dir_, a, c = seviye_haritasi(d, trend, ORTAK, kirik=kr)
    if kr:   # kırılan bölge fiyatın üstündeyse yalnızca direnç
        des = [m for m in des if not ("rol" in m["tur"] and m["alt"] > c)]
    return {"destekler": des, "direncler": dir_, "atr": a, "fiyat": c, "kirilim": kir, "kirilim_tur": tur}


def donus_mumu(d, i=-1, yon=1):
    """i. günde dönüş mumu: üç şarttan en az ikisi. yon +1 (alım): yeşil mum, alt iğne ≥ %40, hacim ≥ 1,2 × önceki 20 gün;
    yon −1 (satış): kırmızı mum, üst iğne ≥ %40, aynı hacim şartı."""
    i = i % len(d)
    o, h, l, c = (float(d[k].iloc[i]) for k in ("Open", "High", "Low", "Close"))
    boy = h - l
    n = 0
    n += (c > o) if yon > 0 else (c < o)
    if boy > 0:
        n += ((min(o, c) - l) / boy >= 0.4) if yon > 0 else ((h - max(o, c)) / boy >= 0.4)
    if "Volume" in d and i >= 20:
        v = d["Volume"].astype(float).to_numpy()
        ort = np.nanmean(v[i - 20:i])
        n += bool(ort > 0 and v[i] >= HACIM_KAT * ort)
    return n >= 2


DONUS_ALIM = "dönüş mumu: yeşil mum, uzun alt iğne, yüksek hacimden en az ikisi"
DONUS_SATIS = "dönüş mumu: kırmızı mum, uzun üst iğne, yüksek hacimden en az ikisi"


# ---------------------------------------------------------------- sert hareket, yön
def sert_gun(d, i=-1):
    """i. gün sert hareket mi: −1 (sert satış), +1 (sert alış), 0."""
    n = len(d)
    i = i % n
    if i < 21:
        return 0
    o, h, l, c = (float(d[k].iloc[i]) for k in ("Open", "High", "Low", "Close"))
    c0 = float(d["Close"].iloc[i - 1])
    a = float(d["ATR"].iloc[i]) if "ATR" in d and np.isfinite(d["ATR"].iloc[i]) else np.nan
    r = c / c0 - 1 if c0 > 0 else 0.0
    v = d["Volume"].astype(float).to_numpy() if "Volume" in d else None
    ort = np.nanmean(v[i - 20:i]) if v is not None else np.nan
    hacim = bool(v is not None and ort > 0 and v[i] >= HACIM_KAT * ort)
    boy = h - l
    if r <= -SERT_ORAN or (c < o and a > 0 and o - c >= SERT_GOVDE_ATR * a and boy > 0 and (c - l) / boy <= SERT_UC and hacim):
        return -1
    if r >= SERT_ORAN or (c > o and a > 0 and c - o >= SERT_GOVDE_ATR * a and boy > 0 and (h - c) / boy <= SERT_UC and hacim):
        return 1
    return 0


def sert_durum(d):
    """Son 5 günün en yeni sert günü ve durulup durulmadığı: {yon, gun_once, duruldu} ya da None.
    Durulma: sert günden sonra en az bir gün yeni dip (sert satışta) / yeni tepe (sert alışta) yok ya da gün aralığı
    sert günün %70'inden küçük."""
    n = len(d)
    for k in range(min(SERT_BAKIS, n - 22)):
        y = sert_gun(d, n - 1 - k)
        if y:
            s = n - 1 - k
            h, l = d["High"].to_numpy(float), d["Low"].to_numpy(float)
            ar = h - l
            dur = False
            for j in range(s + 1, n):
                yeni = (l[j] < l[s:j].min()) if y < 0 else (h[j] > h[s:j].max())
                if not yeni or ar[j] < DURULMA_ARALIK * ar[s]:
                    dur = True
                    break
            return {"yon": y, "gun_once": k, "duruldu": dur}
    return None


def kisa_yon(d):
    """Kısa vade yönü: fiyatın 5/10/20 günlük ortalamalara göre konumu + son 3 günün tepe/dip yapısı (önceki 3 güne göre)."""
    c = d["Close"].astype(float)
    if len(d) < 25:
        return "yatay", "veri kısa"
    son = float(c.iloc[-1])
    ort = {n: float(c.tail(n).mean()) for n in (5, 10, 20)}
    ust = sum(son > v for v in ort.values())
    h, l = d["High"].to_numpy(float), d["Low"].to_numpy(float)
    yuk = h[-3:].max() > h[-6:-3].max() and l[-3:].min() > l[-6:-3].min()
    alc = h[-3:].max() < h[-6:-3].max() and l[-3:].min() < l[-6:-3].min()
    yapi = "yükselen tepe ve dipler" if yuk else "alçalan tepe ve dipler" if alc else "karışık yapı"
    if ust >= 2 and not alc:
        return "yukarı", f"fiyat kısa ortalamaların {ust}/3'ünün üstünde, {yapi}"
    if ust <= 1 and not yuk:
        return "aşağı", f"fiyat kısa ortalamaların {3 - ust}/3'ünün altında, {yapi}"
    return "yatay", f"kısa ortalamalar karışık, {yapi}"


def uzun_yon(d):
    """'yukarı' / 'yukarı ama bozuluyor' / 'yatay' / 'aşağı' (SMA50/200 ve eğimleri)."""
    c, s20, s50, s100, s200 = (_son(d, k) for k in ("Close", "SMA20", "SMA50", "SMA100", "SMA200"))
    s50e, s200e = _son(d, "SMA50", -11), _son(d, "SMA200", -21)
    if not s200 == s200:
        return "yatay"
    if c >= s200:
        if (s20 < s50 < s100) or (s50e == s50e and s50 < s50e):
            return "yukarı ama bozuluyor"
        if s50 > s200 and (not s200e == s200e or s200 >= s200e):
            return "yukarı"
        return "yatay"
    if s50 < s200 or (s200e == s200e and s200 < s200e):
        return "aşağı"
    return "yatay"


def haftalik_yapi(d):
    """Haftalık son iki tepe ve dibe göre: 'yükselen tepe-dip', 'alçalan tepe-dip' ya da 'karışık'."""
    w = O.haftalik(d.tail(HAFTA_BAKIS * 5 + 15)).tail(HAFTA_BAKIS)
    if len(w) < 12:
        return "belirsiz"
    ph, pl = _pivotlar(w["High"].to_numpy(float), w["Low"].to_numpy(float), 2)
    if len(ph) < 2 or len(pl) < 2:
        return "belirsiz"
    th, tl = w["High"].to_numpy(float)[ph[-2:]], w["Low"].to_numpy(float)[pl[-2:]]
    if th[1] > th[0] and tl[1] > tl[0]:
        return "yükselen tepe-dip"
    if th[1] < th[0] and tl[1] < tl[0]:
        return "alçalan tepe-dip"
    return "karışık"


def weinstein(d):
    """Weinstein evresi (30 haftalık ≈ 150 günlük ortalama ve 20 günlük eğimi): 1 taban, 2 yükseliş, 3 tepe, 4 düşüş.
    Evreyi önce ortalamanın eğimi belirler: yükselen ortalama → 2 (fiyat ortalamanın hemen altına sarksa da; bu bir
    geri çekilmedir, taban değil), düşen → 4. Ortalama yataysa (20 günde ±%1) önceki 100 günde nereden geldiğine bakılır:
    yükselişten geldiyse 3 (tepe), düşüşten geldiyse 1 (taban).
    Eski hata (13.12.2026 düzeltildi): yükselen ortalamanın altındaki fiyat '1 (taban)' sayılıyordu (TUPRS 11.12.2026)."""
    c = d["Close"].astype(float)
    if len(c) < 175:
        return None
    m = c.rolling(150).mean()
    ms, me = float(m.iloc[-1]), float(m.iloc[-21])
    eg = ms / me - 1
    if eg > 0.01:
        return 2
    if eg < -0.01:
        return 4
    mo = float(m.iloc[-101]) if len(m) > 250 and np.isfinite(m.iloc[-101]) else me
    return 3 if ms >= mo else 1


# ---------------------------------------------------------------- planlar
def _mini(d, prm, yon, alt, ust):
    """Son 10 günün en son kısa (n=2) dibi / tepesi, [alt, ust] aralığında; yoksa None."""
    m = d.tail(MINI_BAKIS + MINI_N)
    ph, pl = _pivotlar(m["High"].to_numpy(float), m["Low"].to_numpy(float), MINI_N)
    if yon > 0:
        v = [float(m["Low"].iloc[i]) for i in pl if alt <= m["Low"].iloc[i] <= ust]
    else:
        v = [float(m["High"].iloc[i]) for i in ph if alt <= m["High"].iloc[i] <= ust]
    return v[-1] if v else None             # en son kısa dip / tepe


def _uzun_dip(m, a, dipler):
    """Uzun vade: güçlü desteğin içindeki ya da 1 ATR altındaki en alçak dip (günlük ya da haftalık); yoksa alt kenar."""
    lo = [p for p in dipler if m["alt"] - a <= p <= m["ust"]]
    return min(lo) if lo else m["alt"]


def alim_bandi(m, c, a):
    """Güçlü destek ile destek + 0,3 ATR. Fiyat bölgenin içindeyse bölgenin alt kenarından başlar."""
    alt = m["ust"] if m["ust"] <= c else m["alt"]
    return alt, alt + BANT_ATR * a


def _hedefler(dir_, giris, a, prm, yon=1):
    """TP1 = önündeki ilk güçlü engelin pay kadar gerisi, girişten en az tp_min ATR (kısa vadede en fazla tp_max);
    TP2 = sonraki güçlü engel. yon −1: açığa satış (destekler, aşağı)."""
    gl = [m for m in dir_ if m["guclu"]]
    tp1 = tp2 = None
    z1 = None
    for m in gl:
        t = (m["alt"] - prm["tp_pay"] * a) if yon > 0 else (m["ust"] + prm["tp_pay"] * a)
        mes = (t - giris) * yon
        if mes < prm["tp_min"] * a:
            continue
        if prm["tp_max"] and mes > prm["tp_max"] * a:
            break
        tp1, z1 = t, m
        break
    if z1 is not None:
        for m in gl[gl.index(z1) + 1:]:
            t = (m["alt"] - prm["tp_pay"] * a) if yon > 0 else (m["ust"] + prm["tp_pay"] * a)
            if (t - tp1) * yon > 0:
                tp2 = t
                break
        if tp2 is not None and prm.get("tp2_max") and (tp2 - giris) * yon > prm["tp2_max"] * a + 1e-9:
            tp2 = None                      # kısa vadede TP2 girişten en fazla 3 ATR
    return tp1, tp2, z1


def _rr(giris, stop, tp, yon=1):
    if tp is None or stop is None:
        return None
    risk = (giris - stop) * yon
    return round((tp - giris) * yon / risk, 2) if risk > 0 else None


def alim_adayi(d, m, dir_all, c, a, prm, dipler=()):
    """Bir güçlü destek için bekleme/şimdi al planı: {bant, giris, stop, tp1, tp2, rr, bolge} ya da None (stop çok uzak)."""
    b_alt, b_ust = alim_bandi(m, c, a)
    giris = min(b_ust, c)
    if prm["ad"] == "kisa":
        dip = _mini(d, prm, 1, b_alt - prm["mini_ara"] * a, giris)
        stop = (dip if dip is not None else b_alt) - prm["stop_pay"] * a
    else:
        stop = _uzun_dip(m, a, dipler) - prm["stop_pay"] * a
    stop = min(stop, giris - prm["stop_min"] * a)
    if giris - stop > prm["stop_max"] * a + 1e-9:
        return {"bant": (b_alt, b_ust), "giris": giris, "stop": stop, "tp1": None, "tp2": None, "rr": None, "bolge": m,
                "red": "stop çok uzak"}
    yuk = sorted([z for z in dir_all if z["alt"] > giris], key=lambda z: z["alt"])
    tp1, tp2, z1 = _hedefler(yuk, giris, a, prm)
    return {"bant": (b_alt, b_ust), "giris": giris, "stop": stop, "tp1": tp1, "tp2": tp2, "rr": _rr(giris, stop, tp1),
            "bolge": m, "hedef_bolge": z1, "red": None if tp1 is not None else "hedef yok"}


def kirilim_adayi(dir_, des_all, c, a, prm, yakin=True):
    """Fiyat ilk güçlü dirence ≤ 0,5 ATR: Z = bölgenin üst kenarı; Z üstünde hacimli kapanışta al. yakin=False: uzaklık
    şartı yok (uzun vadedeki 'kırılımda al' alt seçeneği, öncelikli yukarı senaryoyla aynı direnç)."""
    g = [m for m in dir_ if m["guclu"]]
    if not g or (yakin and g[0]["alt"] - c > KIRILIM_YAKIN_ATR * a):
        return None
    r = g[0]
    z = r["ust"]
    stop = min(r["alt"] - prm["stop_pay"] * a, z - prm["stop_min"] * a)
    if z - stop > prm["stop_max"] * a + 1e-9:
        return None
    tp1, tp2, z1 = _hedefler([m for m in dir_ if m["alt"] > z], z, a, prm)
    return {"bant": (r["alt"], z), "giris": z, "stop": stop, "tp1": tp1, "tp2": tp2, "rr": _rr(z, stop, tp1), "bolge": r}


def satis_adayi(d, dir_, des, c, a, prm):
    """Açığa satış (ayna). v2.1: önce KIRILAN DESTEĞİN GERİ TESTİ aranır (rol değişimiyle direnç olan bölge); R/Ö ≥ 2
    vermezse bir alttaki güçlü direnç, sonra onun altındaki... Hiçbiri vermezse ilk denenen (gösterim için) döner.
    Kırılan destek yoksa güçlü dirençler yakından uzağa."""
    g = [m for m in dir_ if m["guclu"] and m["alt"] - c <= prm["yukari"] * a]
    if not g:
        return None
    rol = [m for m in g if "rol" in m["tur"]]
    sira = ([rol[0]] + sorted([m for m in g if m["alt"] < rol[0]["alt"]], key=lambda m: -m["alt"])) if rol else g
    tum = des + dir_
    ilk = None
    for r in sira:
        x = _satis_bandi(d, r, tum, c, a, prm)
        if x is None:
            continue
        x["geri_test"] = "rol" in r["tur"]
        x["geri_test_ad"] = "dönülen direncin yeniden testi" if donus_bolgesi(r) else "kırılan desteğin geri testi"
        ilk = ilk or x
        if x["rr"] is not None and x["rr"] >= RR_MIN:
            return x
    return ilk


def _satis_bandi(d, r, tum, c, a, prm):
    """Bir direnç bölgesi için satış bandı: bölgenin alt kenarı − 0,3 ATR ile alt kenar; stop son kısa tepenin (yoksa
    bant üstünün) 0,3 ATR üstü, girişe 0,5–1,2 ATR; TP1 aşağıdaki ilk güçlü desteğin 0,1 ATR üstü (1–2 ATR)."""
    b_ust = r["alt"]
    b_alt = max(b_ust - BANT_ATR * a, c)
    giris = b_alt
    tep = _mini(d, prm, -1, giris, b_ust + prm["mini_ara"] * a)
    stop = (tep if tep is not None else b_ust) + prm["stop_pay"] * a
    stop = max(stop, giris + prm["stop_min"] * a)
    if stop - giris > prm["stop_max"] * a + 1e-9:
        return None
    asg = sorted([m for m in tum if m["ust"] < giris], key=lambda m: -m["ust"])
    tp1, tp2, z1 = _hedefler(asg, giris, a, prm, yon=-1)
    return {"bant": (b_alt, b_ust), "giris": giris, "stop": stop, "tp1": tp1, "tp2": tp2,
            "rr": _rr(giris, stop, tp1, -1), "bolge": r}


def onay_mumu(d):
    """Bantta dönüş mumu: üç şarttan en az ikisi (yeşil mum, alt iğne ≥ %40, hacim ≥ 1,2 × ortalama)."""
    return O.onay_v2(d)


def plan_hesapla(d, trend, prm, onceki=None, bist=True, sembol="", harita=None):
    """Bir vade için plan (ham sayılar, yuvarlanmamış). onceki: bu vadenin {k: ilk_guclu_destek(t−k)} (None →
    hesaplanır). harita: ortak_harita() (iki vade aynı listeyi kullansın diye bir kez hesaplanıp verilir)."""
    if harita is None:
        harita = ortak_harita(d, trend, **({"onceki_k": onceki} if prm["ad"] == "kisa" else {"onceki_u": onceki}))
    kir = harita["kirilim"][prm["ad"]]
    ktur = (harita.get("kirilim_tur") or {}).get(prm["ad"]) or kirilim_turu(d, kir)
    des, dir_, a, c = harita["destekler"], harita["direncler"], harita["atr"], harita["fiyat"]
    sert = sert_durum(d)
    lo = float(d["Low"].iloc[-1])
    yon = kisa_yon(d) if prm["ad"] == "kisa" else (uzun_yon(d), "")
    asagi_trend = prm["ad"] == "uzun" and yon[0] == "aşağı" and c < _son(d, "SMA20") and c < _son(d, "SMA50")
    guclu_des = [m for m in des if m["guclu"] and m["ust"] >= c - prm["asagi"] * a]
    tum = des + dir_
    dipler = [p for m in tum for p in m["dipler"] + m["hdipler"]]
    adaylar = [alim_adayi(d, m, tum, c, a, prm, dipler) for m in guclu_des]
    sonuc = {"vade": prm["ad"], "yon": yon[0], "yon_neden": yon[1], "kirilim": kir, "kirilim_tur": ktur, "sert": sert,
             "atr": a, "fiyat": c,
             "destekler": des, "direncler": dir_, "adaylar": adaylar, "durum": "uzak_dur", "plan": None, "neden": "",
             "tekrar_bak": None, "aciga": None, "tepki": adaylar[0] if adaylar else None, "kirilim_secenek": None}
    sert_alim_yasak = bool(sert and sert["yon"] < 0 and not sert["duruldu"])
    alim_serbest = not kir
    onay, gerekce = onay_mumu(d)
    p = None
    # 1 ŞİMDİ ALINABİLİR
    if alim_serbest and not sert_alim_yasak and adaylar:
        x = adaylar[0]
        bantta = x["tp1"] is not None and lo <= x["bant"][1] and c >= x["bant"][0] and c <= x["bant"][1] + 0.1 * a
        rr_esik = prm.get("rr_asagi", RR_MIN) if asagi_trend else RR_MIN
        hacimli = "hacim yüksek" in gerekce and "yeşil mum" in gerekce
        tarihi = x["bolge"]["temas"] >= GUCLU_TEMAS or "haftalik" in x["bolge"]["tur"]
        if bantta and onay and x["rr"] is not None and x["rr"] >= rr_esik and (not asagi_trend or (hacimli and tarihi)):
            p, sonuc["durum"] = dict(x, onay=gerekce), "simdi_al"
    # 3 KIRILIMDA AL, 2 ŞU OLURSA AL (düşüş trendinde erken alım yok)
    if p is None and alim_serbest and not asagi_trend and not (prm["ad"] == "kisa" and yon[0] == "aşağı"):
        k = kirilim_adayi(dir_, des, c, a, prm)
        if k and k["rr"] is not None and k["rr"] >= RR_MIN and not (sert and sert["yon"] < 0 and not sert["duruldu"]):
            p, sonuc["durum"] = k, "kirilimda_al"
        else:
            for x in adaylar:
                if x["rr"] is not None and x["rr"] >= RR_MIN:
                    p, sonuc["durum"] = x, "bekleme_emri"
                    break
    # açığa satış (yalnızca kısa vade, VİOP'ta sözleşmesi olan hissede, düşüş yönünde ya da kırılımda)
    if prm["ad"] == "kisa":
        s = satis_adayi(d, dir_, des, c, a, prm)
        sonuc["aciga"] = s
        sert_satis_yasak = bool(sert and sert["yon"] > 0 and not sert["duruldu"])
        if (p is None and sembol in VIOP and (yon[0] == "aşağı" or kir) and s and s["rr"] is not None
                and s["rr"] >= RR_MIN and not sert_satis_yasak):
            p, sonuc["durum"] = s, "aciga_satis"
    sonuc["plan"] = p
    if prm["ad"] == "uzun" and sonuc["durum"] != "kirilimda_al":     # öncelikli yukarı senaryonun alım karşılığı
        sonuc["kirilim_secenek"] = kirilim_adayi(dir_, des, c, a, prm, yakin=False)
    if p is None:
        if kir:
            sonuc["neden"] = (f"Dirençten dönüş: {O._f(kir[1])} üstünde günlük kapanış olmadıkça alım yok."
                              if ktur == "direnc_donusu" else f"Destek kırıldı: {O._f(kir[1])} geri alınmadıkça alım yok.")
            sonuc["tekrar_bak"] = kir[1]
        elif asagi_trend:
            sonuc["neden"] = "Düşüş trendi ve fiyat 20 ile 50 günlük ortalamanın altında: erken alım yok."
            sonuc["tekrar_bak"] = _son(d, "SMA50")
        elif prm["ad"] == "kisa" and yon[0] == "aşağı":
            sonuc["neden"] = "Kısa vadede yön aşağı: dönüş görülmeden alım yok."
            ilk = next((m for m in dir_ if m["guclu"]), None)
            sonuc["tekrar_bak"] = ilk["ust"] if ilk else None
        else:
            en = max((x for x in adaylar if x["rr"] is not None), key=lambda x: x["rr"], default=None)
            from plan import fiyat_adimi
            gd = [m for m in dir_ if m["guclu"]][:2]
            ad_ = fiyat_adimi(c, bist)
            yol = " ve ".join(_bz(m, ad_) + ((" (dönülen direnç)" if donus_bolgesi(m) else " (kırılan destek)")
                                             if "rol" in m["tur"] else "") for m in gd)
            sonuc["neden"] = ("Zayıf risk/ödül – işlem önerilmez" + (f" (en iyi bant 1 : {O._o(en['rr'])})" if en else "")
                              + "." + (f" Hedef yolunda güçlü dirençler var: {yol}." if gd and en else ""))
            ilk = next((m for m in dir_ if m["guclu"]), None)
            sonuc["tekrar_bak"] = ilk["ust"] if ilk else None
        if sert_alim_yasak and not kir:
            sonuc["neden"] += " Sert satış günü: durulma görülmeden ters yönde işlem yazılmaz."
    sonuc["onay"] = (onay, gerekce)
    return sonuc


# ---------------------------------------------------------------- ekran için (yuvarlama, metin)
def _yuv(x, adim):
    return None if x is None or not np.isfinite(x) else O._yuvarla(float(x), adim)


def _bz(m, adim):
    if m is None:
        return "—"
    a, b = _yuv(m["alt"], adim), _yuv(m["ust"], adim)
    return O._f(a) if abs(b - a) < 1e-9 else f"{O._f(a)}–{O._f(b)}"


def _kaynak(m, n=2):
    t = [("dönülen direnç" if k == "rol" and donus_bolgesi(m) else TUR_AD.get(k, k))
         for k in sorted(m["tur"], key=lambda k: (k == "pivot", k))]
    return ", ".join(t[:n])


def kart(sonuc, d, bist=True, sembol="", hesap=None, olasilik=True):
    """Ham planı karta çevirir: fiyatlar fiyat adımına yuvarlı. Dönüş: {durum, ad, renk, plan, ozet, alim, hedef,
    zarar, fikir, elinde, lot, olasilik, ilk_direnc, ara_duraklar, uyarilar, ...}."""
    from plan import fiyat_adimi
    prm = KISA if sonuc["vade"] == "kisa" else UZUN
    c, a = sonuc["fiyat"], sonuc["atr"]
    adim = fiyat_adimi(c, bist)
    y = lambda v: _yuv(v, adim)
    f = O._f
    p = sonuc["plan"]
    du = sonuc["durum"]
    pl = None
    if p:
        pl = {"bant": (y(p["bant"][0]), y(p["bant"][1])), "giris": y(p["giris"]), "stop": y(p["stop"]), "tp1": y(p["tp1"]),
              "tp2": y(p["tp2"]), "bolge": _bz(p["bolge"], adim)}
        pl["rr"] = _rr(pl["giris"], pl["stop"], pl["tp1"], -1 if du == "aciga_satis" else 1) or p["rr"]
    k = {"vade": sonuc["vade"], "durum": du, "ad": DURUM_AD[du], "renk": DURUM_RENK[du], "plan": pl, "yon": sonuc["yon"],
         "fiyat": c, "atr": a, "adim": adim, "kirilim": sonuc["kirilim"], "kirilim_tur": sonuc.get("kirilim_tur"),
         "sert": sonuc["sert"], "neden": sonuc["neden"],
         "tekrar_bak": y(sonuc["tekrar_bak"]) if sonuc["tekrar_bak"] is not None else None}
    # seviye listeleri
    guc_dir = [m for m in sonuc["direncler"] if m["guclu"]]
    # v2.1: "ilk direnç" her yerde (iki kart, anlatım) ortak listenin ilk GÜÇLÜ direnci; zayıflar "ara durak"
    k["ilk_direnc"] = _bz(guc_dir[0], adim) if guc_dir else None
    k["ilk_direnc_bolge"] = guc_dir[0] if guc_dir else None
    k["ilk_guclu_direnc"] = k["ilk_direnc"]
    # üçüncü alan: rol bölgesinin adı (PLAN.md 42) ya da False
    k["direnc_listesi"] = [(_bz(m, adim), m["guclu"], ("dönülen direnç" if donus_bolgesi(m) else "kırılan destek, artık direnç")
                            if "rol" in m["tur"] else False) for m in sonuc["direncler"][:5]]
    bant_alt = p["bant"][0] if p and du != "aciga_satis" else None
    ilk_guc = next((m for m in sonuc["destekler"] if m["guclu"]), None)
    sinir = bant_alt if bant_alt is not None else (ilk_guc["ust"] if ilk_guc else -np.inf)
    k["ara_duraklar"] = [_bz(m, adim) for m in sonuc["destekler"] if not m["guclu"] and m["alt"] > sinir]
    k["ara_durak_bolge"] = [m for m in sonuc["destekler"] if not m["guclu"] and m["alt"] > sinir]
    # tepki alımı (kısa): en yakın güçlü destekten alım, gösterilmese de neden önerilmediği yazılır
    tp = sonuc.get("tepki")
    k["tepki"] = None
    if sonuc["vade"] == "kisa" and tp and du != "simdi_al" and du != "bekleme_emri":
        rr = _rr(y(tp["giris"]), y(tp["stop"]), y(tp["tp1"])) if tp["tp1"] is not None else None
        k["tepki"] = {"bant": (y(tp["bant"][0]), y(tp["bant"][1])), "stop": y(tp["stop"]), "tp1": y(tp["tp1"]), "rr": rr,
                      "bolge": _bz(tp["bolge"], adim)}
    ac = sonuc.get("aciga")
    k["aciga"] = None
    if ac and sonuc["vade"] == "kisa":
        k["aciga"] = {"bant": (y(ac["bant"][0]), y(ac["bant"][1])), "giris": y(ac["giris"]), "stop": y(ac["stop"]),
                      "tp1": y(ac["tp1"]), "tp2": y(ac["tp2"]), "rr": _rr(y(ac["giris"]), y(ac["stop"]), y(ac["tp1"]), -1),
                      "viop": sembol in VIOP, "geri_test": ac.get("geri_test", False)}
    if pl is not None and du == "aciga_satis":
        pl["geri_test"] = p.get("geri_test", False)
        pl["geri_test_ad"] = p.get("geri_test_ad")
    ks = sonuc.get("kirilim_secenek")
    k["kirilim_secenek"] = None
    if ks:
        g_, s_, t_ = y(ks["giris"]), y(ks["stop"]), y(ks["tp1"])
        rr_ = _rr(g_, s_, t_) if t_ is not None else None
        # girişle hedef arasındaki güçlü direnç gizlenmez (BTC 21.12.2026: giriş 46.439, hedef 54.535 yazıyordu; 47.168–47.420 güçlü direnç arada kalıyordu)
        ar = next((m for m in guc_dir if t_ is not None and m["alt"] > g_ and m["ust"] < t_), None)
        k["kirilim_secenek"] = {"arada": _bz(ar, adim) if ar else None, "giris": g_, "stop": s_, "tp1": t_, "tp2": y(ks["tp2"]), "rr": rr_,
                                "yeterli": rr_ is not None and rr_ >= RR_MIN}
    # olasılık, lot
    k["olasilik"] = None
    if du == "bekleme_emri" and olasilik and a > 0:
        import plan_karti as PK
        k["olasilik"] = PK.banda_gelme_olasiligi(d, max(c - p["bant"][1], 0) / a, gun=prm["tetik"])
    k["risk_orani"] = prm["risk"]
    k["lot"] = lot(pl["giris"], pl["stop"], hesap, prm["risk"]) if pl and hesap else None
    k["metin"] = kart_metni(k, sonuc)
    k["elinde"] = elinde_varsa(sonuc, y)
    k["elinde_seviye"] = y(ilk_guc["alt"]) if ilk_guc else None
    k["fikir"] = fikir(k)
    k["gun_degisim"] = float(d["Close"].iloc[-1] / d["Close"].iloc[-2] - 1) if len(d) > 1 else 0.0
    k["uyarilar"] = []
    if abs(k["gun_degisim"]) >= SERT_ORAN:
        em = EMTIA_NOT.get(sembol)
        k["uyarilar"].append(f"Sert hareket ({O._y(k['gun_degisim'])}): haberleri" + (f" ve {em} fiyatını" if em else "")
                             + " kontrol et.")
    return k


def satis_nedeni(k):
    """PLAN.md 39: satış tarafına düşen kısa vade kartının nedeni GERÇEK eğilimden yazılır. Kart destek kırılınca da satış
    tarafına düşer; eğilim 'yatay' iken 'yön aşağı' yazmak aynı kutuda çelişki olurdu."""
    yon = k.get("yon") or "—"
    if yon == "aşağı":
        return "Kısa vadeli eğilim aşağı: alım şartı yok."
    if k.get("kirilim"):
        ne = "Dirençten dönüş" if k.get("kirilim_tur") == "direnc_donusu" else "Destek kırıldı"
        return f"{ne} (kısa vadeli eğilim {yon}): satış tarafı ağır basıyor, alım şartı yok."
    return f"Kısa vadeli eğilim {yon}, satış tarafı ağır basıyor: alım şartı yok."


def spot_gorunumu(k, profil=None):
    """PLAN.md 37 (1. adım): açığa satışın yolu olmayan enstrümanda (spot hisse, ABD, emtia...) kısa vade kartı
    "AÇIĞA SATIŞ FIRSATI" yerine UZAK DUR gösterir; VİOP yönlendirmesi spot grafiğe girmez. Hesap ve ölçüm (canlı defter,
    tarayıcı) ham durumu kullanmaya devam eder; bu yalnızca ekran kartıdır (tarayıcı da açığa satışı UZAK DUR sayar).
    profil: enstruman.Profil (aciga_satis == "serbest" ise kart değişmez). Dönüş: yeni kart (girdi değişmez)."""
    if k.get("durum") != "aciga_satis" or (profil is not None and profil.aciga_satis == "serbest"):
        return k
    k = dict(k)
    ilk = k.get("ilk_direnc_bolge")
    k.update(durum="uzak_dur", ad=DURUM_AD["uzak_dur"], renk=DURUM_RENK["uzak_dur"], plan=None, lot=None,
             tekrar_bak=k_y(ilk["ust"], k) if ilk else None,
             neden=satis_nedeni(k)
                   + (" Açığa satış senaryosu yalnızca Araçlar → VİOP ekranında değerlendirilir."
                      if profil is None or profil.aciga_satis == "viop" else ""))
    k["metin"] = kart_metni(k, None)
    k["fikir"] = fikir(k)
    return k


def lot(giris, stop, hesap, risk):
    """LOT = (sermaye × risk%) / |giriş − stop|, aşağı yuvarlanır."""
    if not hesap or giris is None or stop is None or giris == stop:
        return 0
    return int(np.floor(hesap * risk / abs(giris - stop)))


def kart_metni(k, sonuc):
    """4 ana madde: durum özeti, alım yeri ve şartı, satış (hedef) yeri + R/Ö, zarar kes / iptal."""
    f, p, du = O._f, k["plan"], k["durum"]
    uz = k["vade"] == "uzun"
    yon_ad = {"yukarı": "yukarı", "aşağı": "aşağı", "yatay": "yatay", "yukarı ama bozuluyor": "yukarı ama bozuluyor"}[k["yon"]]
    kir = k["kirilim"]
    donus = bool(kir) and k.get("kirilim_tur") == "direnc_donusu"       # PLAN.md 42
    on = ((f"Dirençten dönüş (fiyat {f(k_y(kir[0], k))}–{f(k_y(kir[1], k))} bölgesinin üstünde tutunamadı); " if donus else
           f"Destek kırıldı ({f(k_y(kir[0], k))}–{f(k_y(kir[1], k))}); ") if kir else "")
    if du == "simdi_al":
        ozet = f"Yön {yon_ad}. Fiyat güçlü destekteki alım bandında ve dönüş mumu geldi; risk/ödül yeterli."
        alim = f"Alım bandı {f(p['bant'][0])} – {f(p['bant'][1])}: şimdi alınabilir (ertesi gün açılış)."
    elif du == "bekleme_emri":
        ozet = (f"Yön {yon_ad}. Fiyat alım bandının üstünde; kovalamak yerine banda gelmesini bekliyoruz.")
        alim = (f"{f(p['bant'][0])} – {f(p['bant'][1])} bandına iner, dönüş mumu yapar ve günlük kapanış "
                f"{f(p['bant'][1])} üstünde olursa al" + (" (emir 10 iş günü geçerli; " if uz else " (emir 5 iş günü geçerli; ")
                + DONUS_ALIM + ").")
    elif du == "kirilimda_al":
        ozet = f"Yön {yon_ad}. Fiyat güçlü dirence çok yakın; geçerse yol açılıyor."
        alim = f"{f(p['giris'])} üstünde hacimli (ortalamanın ≥ 1,2 katı) günlük kapanış gelirse al; gelmezse işlem yok."
    elif du == "aciga_satis":
        ozet = (f"{on}kısa vadeli eğilim aşağı; yukarı tepkiler satış fırsatı olarak okunuyor." if yon_ad == "aşağı" else
                f"{on}kısa vadeli eğilim {yon_ad}; " + ("dirençten döndüğü" if donus else "destek kırıldığı")
                + " için yukarı tepkiler satış fırsatı olarak okunuyor.")
        alim = (f"VİOP'ta açığa satış: {f(p['bant'][0])} – {f(p['bant'][1])} bandına tepki gelir"
                + (f" ({p.get('geri_test_ad') or 'kırılan desteğin geri testi'})" if p.get("geri_test") else "")
                + f", dönüş mumu yapar ve günlük kapanış {f(p['bant'][0])} altında olursa sat ({DONUS_SATIS}).")
    else:
        ozet = (on if kir else "") + (k["neden"] if not kir else
                                      k["neden"].replace("Destek kırıldı: ", "").replace("Dirençten dönüş: ", ""))
        alim = "Şu an alım yeri yok." + (f" Tekrar bakılacak yer: {f(k['tekrar_bak'])} üstünde günlük kapanış."
                                          if k["tekrar_bak"] else "")
    if p:
        hedef = f"TP1 {f(p['tp1'])} · risk/ödül 1 : {O._o(p['rr'])}"
        hedef2 = f"TP2 {f(p['tp2'])}" if p.get("tp2") else None
        zarar = (f"Zarar kes {f(p['stop'])}" + (" (altında HAFTALIK kapanışta plan iptal)" if uz else
                                                 (" (üstünde günlük kapanışta çık)" if du == "aciga_satis" else
                                                  " (5 iş gününde TP1 gelmezse çık)")))
    else:
        hedef, hedef2 = "—", None
        zarar = "İşlem yok, zarar kes yok."
    return {"ozet": ozet, "alim": alim, "hedef": hedef, "hedef2": hedef2, "zarar": zarar}


def k_y(v, k):
    return O._yuvarla(float(v), k["adim"])


def fikir(k):
    f, p, du = O._f, k["plan"], k["durum"]
    if du == "simdi_al":
        return f"{f(p['stop'])} altında günlük kapanış gelirse fikrim değişir."
    if du == "bekleme_emri":
        return f"Banda gelmeden {f(p['stop'])} altına sarkarsa (kapanış) plan iptal."
    if du == "kirilimda_al":
        return f"Kırılımdan sonra {f(p['bant'][0])} altına geri kapanış gelirse sahte kırılımdır."
    if du == "aciga_satis":
        return f"{f(p['stop'])} üstünde günlük kapanış gelirse düşüş fikri bozulur."
    return (f"{f(k['tekrar_bak'])} üstünde günlük kapanış gelirse yeniden bakarım." if k["tekrar_bak"]
            else "Yeni bir dip ve tutunma oluşursa yeniden bakarım.")


def elinde_varsa(sonuc, y):
    """Elinde olan için tut / azalt / sat ve seviye (ölçülmedi)."""
    f = O._f
    des = [m for m in sonuc["destekler"] if m["guclu"]]
    alt = y(des[0]["alt"]) if des else None
    uz = sonuc["vade"] == "uzun"
    kap = "haftalık" if uz else "günlük"
    if uz and sonuc["yon"] == "aşağı":
        return ("Sat", "Düşüş trendinde yükselişleri satış fırsatı say" + (f"; {f(alt)} altında {kap} kapanışta kalanını sat." if alt else "."))
    if sonuc["kirilim"] or (sonuc["vade"] == "kisa" and sonuc["yon"] == "aşağı"):
        ilk = next((m for m in sonuc["direncler"] if m["guclu"]), None)
        return ("Azalt", (f"{f(y(ilk['alt']))} civarına tepkide bir kısmını sat; " if ilk else "Bir kısmını sat; ")
                + (f"{f(alt)} altında {kap} kapanışta kalanını sat." if alt else "altta güçlü destek yok."))
    if uz and sonuc["yon"] == "yukarı ama bozuluyor":
        return ("Tut", f"Sıkı izle: {f(alt)} altında haftalık kapanışta sat." if alt else "Sıkı izle.")
    return ("Tut", f"{f(alt)} altında {kap} kapanışta çık." if alt else "Altta net destek yok, sıkı izle.")


AMAC = {"kisa": "1–5 günlük işlem için aldıysan", "uzun": "Uzun vadeli tutuyorsan"}


def elinde_ortak(kisa, uzun):
    """v2.1: 'Elinde varsa' TEK yerde, amaca göre iki satır (iki kart birbiriyle çelişmesin diye) + uzun vadede zarar
    kes ile elindekinin çıkış seviyesi farklıysa nedeni. Dönüş: [(başlık, metin)] (ölçülmedi)."""
    f = O._f
    out = [(AMAC[v], f"{k['elinde'][0]}. {k['elinde'][1]}") for v, k in (("kisa", kisa), ("uzun", uzun))]
    p, sv = uzun.get("plan"), uzun.get("elinde_seviye")
    if p and uzun["durum"] != "aciga_satis" and sv is not None and abs(p["stop"] - sv) > 1e-9:
        out.append(("Neden iki ayrı seviye", (
            f"{f(p['stop'])} yalnızca {f(p['bant'][0])} – {f(p['bant'][1])} bandından YENİ alanın zarar kesidir (destekteki "
            f"son dibin altına pay bırakır, sahte kırılımda erken çıkarmaz); {f(sv)} ise daha yukarıdan elinde tutanın "
            f"çıkışıdır: güçlü destek bölgesinin altına haftalık kapanış, yukarı trendin bozulduğunu gösterir."
            if p["stop"] < sv else
            f"Yeni alımın zarar kesi {f(p['stop'])}, elinde tutanın çıkışı {f(sv)} (güçlü destek bölgesinin altı); yeni "
            f"alım daha sıkı tutuldu çünkü giriş desteğin üstünde.")))
    return out


def kanitli_uyari(k, sira):
    """v2.1: kanıtlı bilgi ölçülmemiş önerinin önünde. Aylık güç sırası ilk N'deyken kısa vadede açığa satış öneriliyorsa
    kartın en üstüne uyarı. sira: {sira, ilk_n, liste_n} ya da None."""
    if not sira or sira.get("sira") is None or k.get("durum") != "aciga_satis":
        return None
    n = sira.get("ilk_n", 5)
    if sira["sira"] > n:
        return None
    return (f"Hisse aylık güç listesinde ilk {n}'te ({sira.get('liste_n', '—')} hisse içinde {sira['sira']}.); kanıtlı "
            "kural tutmayı söylüyor, açığa satış bu kurala ters ve ölçülmedi.")


def kisa_vade_plani(d, trend=None, bist=True, sembol="", onceki=None, hesap=None, olasilik=True, harita=None):
    """Kısa vade (1–5 gün) kararı ve kartı."""
    s = plan_hesapla(d, trend, KISA, onceki=onceki, bist=bist, sembol=sembol, harita=harita)
    return kart(s, d, bist, sembol, hesap, olasilik)


def uzun_vade_plani(d, trend=None, bist=True, sembol="", onceki=None, hesap=None, olasilik=True, harita=None):
    """Uzun vade (haftalar–aylar) kararı ve kartı."""
    s = plan_hesapla(d, trend, UZUN, onceki=onceki, bist=bist, sembol=sembol, harita=harita)
    k = kart(s, d, bist, sembol, hesap, olasilik)
    k["haftalik_yapi"] = haftalik_yapi(d)
    k["weinstein"] = weinstein(d)
    return k


# ---------------------------------------------------------------- analist anlatımı
YON_CUMLE = {"yukarı": "yukarı", "aşağı": "aşağı", "yatay": "yatay", "yukarı ama bozuluyor": "yukarı ama bozuluyor"}


def mum_cumlesi(d):
    """Bugünkü mum, ortalamalar, RSI, MACD: 3–4 cümle."""
    f = O._f
    o, h, l, c = (float(d[k].iloc[-1]) for k in ("Open", "High", "Low", "Close"))
    c0 = float(d["Close"].iloc[-2])
    a = _atr(d)
    gov = abs(c - o) / a if a > 0 else 0
    renk = "yeşil" if c > o else "kırmızı" if c < o else "kararsız (doji)"
    boyut = "büyük" if gov >= 1 else "orta boy" if gov >= 0.5 else "küçük"
    yer = (c - l) / (h - l) if h > l else 0.5
    yer_s = "günün tepesine yakın" if yer >= 0.75 else "günün dibine yakın" if yer <= 0.25 else "gün ortasında"
    v = d["Volume"].astype(float) if "Volume" in d else None
    hk = v.iloc[-1] / v.iloc[-21:-1].mean() if v is not None and len(v) > 21 and v.iloc[-21:-1].mean() > 0 else None
    hs = f", hacim ortalamanın {O._o(hk)} katı" if hk is not None else ""
    s1 = f"Bugün {boyut} gövdeli {renk} bir mum var ({O._y(c / c0 - 1)}); kapanış {yer_s}{hs}."
    ust, alt_ = [], []
    for k in ("SMA20", "SMA50", "SMA100", "SMA200"):
        v_ = _son(d, k)
        if v_ == v_:
            (ust if c >= v_ else alt_).append((k[3:], f(v_)))

    def _ort(L, yer):
        if not L:
            return ""
        adlar = " ve ".join([", ".join(a for a, _ in L[:-1]), L[-1][0]] if len(L) > 1 else [L[0][0]])
        return (f"{adlar} günlük ortalama" + ("ların" if len(L) > 1 else "nın") + f" {yer} ("
                + " / ".join(v for _, v in L) + ")")
    s2 = "Fiyat " + "; ".join(x for x in (_ort(ust, "üstünde"), _ort(alt_, "altında")) if x) + "."
    r, r5 = _son(d, "RSI"), _son(d, "RSI", -6)
    mh, mh1 = _son(d, "MACDh"), _son(d, "MACDh", -2)
    s3 = ""
    if r == r:
        ry = "yükseliyor" if r5 == r5 and r > r5 + 1 else "düşüyor" if r5 == r5 and r < r5 - 1 else "yatay"
        s3 = f"Güç göstergesi (RSI) {r:.0f} ve {ry}"
        if mh == mh and mh1 == mh1:
            s3 += (", MACD sinyalin " + ("üstünde" if mh > 0 else "altında") + " ve ivme "
                   + ("artıyor" if mh > mh1 else "azalıyor"))
        s3 += "."
    mom = O.momentum(d)[0]
    s4 = {"alıcı": "Şu an alıcılar önde.", "satıcı": "Şu an satıcılar önde.", "kararsız": "Alıcı ile satıcı dengede."}[mom]
    return " ".join(x for x in (s1, s2, s3, s4) if x)


def _sonraki(liste, sinir, yon, adim):
    """Sınırın ötesindeki ilk bölge (yon −1: altında, +1: üstünde)."""
    for m in liste:
        if (yon < 0 and m["ust"] < sinir) or (yon > 0 and m["alt"] > sinir):
            return m
    return None


# ---------------------------------------------------------------- anlatım (PLAN.md 43: YouTube analisti akışı)
TEPKI_JSON = "seviye_tepki.json"          # RAPOR_34: hangi seviye türü sahte seviyeden iyi tepki verdi
SEVIYE_AD = {"kilit": "kilit direnç", "tepki": "tepki bölgesi", "harita": "harita seviyesi", "iptal": "iptal"}
ETIKET = {"tepki bölgesi": "TEPKİ BÖLGESİ", "harita seviyesi": "HARİTA SEVİYESİ"}
DURUM_TIPI = ("direnc_reddi", "kirilim", "dusus", "sikisma", "geri_cekilme", "yukselis", "yatay")


def tepki_gecen(ist=None):
    """RAPOR_34'te iki dönemde de şartı geçen seviye grupları (set). Dosya yoksa ya da hiçbiri geçmediyse boş."""
    if ist is None:
        try:
            import json
            from pathlib import Path
            ist = json.loads((Path(__file__).with_name("olcum") / "sonuclar" / TEPKI_JSON).read_text(encoding="utf-8"))
        except Exception:
            ist = {}
    return set(ist.get("gecen") or [])


def destek_adi(m, gecen=None):
    """Bir destek bölgesinin ekrandaki adı: yalnız testi geçen tür "tepki bölgesi", diğerleri "harita seviyesi"."""
    gecen = tepki_gecen() if gecen is None else gecen
    if m is None or not gecen:
        return SEVIYE_AD["harita"]
    tur = set(m.get("tur") or ())
    ok = ("tumu" in gecen or bool(tur & gecen) or ("guclu" in gecen and m.get("guclu"))
          or ("zayif" in gecen and not m.get("guclu")))
    return SEVIYE_AD["tepki"] if ok else SEVIYE_AD["harita"]


def durum_tipi(k, d=None):
    """Anlatımın cümle tipi (yeni hesap yok: kart alanları ve trader.sikisma). Sıra önemli: önce kırılım türü."""
    if k.get("kirilim"):
        return "direnc_reddi" if k.get("kirilim_tur") == "direnc_donusu" else "kirilim"
    if k.get("yon") == "aşağı":
        return "dusus"
    if d is not None:
        try:
            import trader as T
            s = T.sikisma(d)
            if s.get("yuzdelik") is not None and s["yuzdelik"] <= T.SIKISMA_YUZDELIK:
                return "sikisma"
        except Exception:
            pass
    if k.get("plan") and k.get("durum") in ("simdi_al", "bekleme_emri"):
        return "geri_cekilme"
    return "yukselis" if str(k.get("yon", "")).startswith("yukarı") else "yatay"


def anlatim_seviyeleri(k, des, dir_, gecen=None):
    """Anlatım ve grafik için TEK kaynak (kartla aynı yuvarlı sayılar). Dönüş: {kilit, kilit_bolge, destek, destek_bolge,
    destek_ad, iptal, iptal_yon, yukari: (şart, hedef, sonraki), asagi: (şart, hedef, sonraki), kap, plan}.
    Plan yoksa (ya da karar katmanı gizlediyse k['plan'] None) kilit = kartın 'tekrar bakılacak yer'i, iptal = kilit."""
    adim = k["adim"]
    y = lambda v: None if v is None else O._yuvarla(float(v), adim)
    p, du, c = k.get("plan"), k["durum"], k["fiyat"]
    uz = k["vade"] == "uzun"
    gdes = [m for m in des if m["guclu"]]
    gdir = [m for m in dir_ if m["guclu"]]
    alim = bool(p) and du in ("simdi_al", "bekleme_emri", "kirilimda_al")
    out = {"plan": alim, "kap": "haftalık" if (uz and alim) else "günlük"}
    # kilit direnç
    if alim and du == "kirilimda_al":
        kil, kb = p["giris"], None
    elif not alim and k.get("tekrar_bak") is not None:
        kil, kb = k["tekrar_bak"], None
    else:
        kb = gdir[0] if gdir else None
        kil = y(kb["ust"]) if kb else None
    if kb is None and kil is not None:
        kb = next((m for m in gdir if y(m["alt"]) <= kil <= y(m["ust"]) + 1e-9), None)
    out["kilit"], out["kilit_bolge"] = kil, kb
    # yukarı senaryo: şart, hedef, sonraki hedef
    if alim:
        h1 = p["tp1"]
        h2 = p.get("tp2")
        if h2 is None and h1 is not None:
            m2 = next((m for m in gdir if y(m["alt"]) > h1), None)
            h2 = _bz(m2, adim) if m2 else None
        sart = (f"{O._f(p['giris'])} üstünde hacimli günlük kapanış" if du == "kirilimda_al" else
                f"fiyat {O._f(p['bant'][0])} – {O._f(p['bant'][1])} bandında tutunup {O._f(p['bant'][1])} üstünde günlük kapanış")
        out["yukari"] = (sart, O._f(h1) if h1 is not None else None, h2 if isinstance(h2, str) or h2 is None else O._f(h2))
    else:
        ust = [m for m in gdir if kil is not None and y(m["alt"]) > kil]
        out["yukari"] = ((f"{O._f(kil)} üstünde günlük kapanış" if kil is not None else None),
                         _bz(ust[0], adim) if ust else None, _bz(ust[1], adim) if len(ust) > 1 else None)
    # destek (tepki bölgesi / harita seviyesi) ve aşağı senaryo
    if alim and du != "kirilimda_al":
        sb = next((m for m in des if y(m["alt"]) <= p["bant"][1] and y(m["ust"]) >= p["bant"][0]), None)
        out["destek"] = f"{O._f(p['bant'][0])} – {O._f(p['bant'][1])}"
        sinir = p["stop"]
    else:
        sb = gdes[0] if gdes else None
        out["destek"] = _bz(sb, adim) if sb else None
        sinir = y(sb["alt"]) if sb else None
    out["destek_bolge"], out["destek_ad"] = sb, destek_adi(sb, gecen)
    c_ = y(c)
    if alim and du != "kirilimda_al":                       # planlı kartta destek = alım bandı (grafikte ALIM BANDI)
        out["destek_ad"] = "alım bandı"
        out["icinde"] = bool(p["bant"][0] <= c_ <= p["bant"][1])
    else:
        out["icinde"] = bool(sb is not None and y(sb["alt"]) <= c_ <= y(sb["ust"]))
    alt = [m for m in gdes if sinir is not None and y(m["ust"]) < sinir]
    out["asagi"] = ((f"{O._f(sinir)} altında {out['kap']} kapanış" if sinir is not None else None),
                    _bz(alt[0], adim) if alt else None, _bz(alt[1], adim) if len(alt) > 1 else None)
    # iptal
    if alim:
        out["iptal"], out["iptal_yon"] = p["stop"], -1          # altında kapanış
    else:
        out["iptal"], out["iptal_yon"] = kil, 1                 # bekleme fikri: üstünde kapanış
    return out


def _senaryo_cumlesi(ad, s):
    """Şart, hedef ve sonraki hedef tek cümlede (başlık ekranda ayrı yazılır)."""
    sart, h1, h2 = s
    if not sart:
        m = "yakında net bir şart seviyesi yok."
    elif not h1:
        m = f"{sart} olursa ilk hedef olacak güçlü bir seviye yakında yok."
    else:
        m = f"{sart} olursa ilk hedef {h1}" + (f", sonraki hedef {h2}." if h2 else ", sonraki hedef yakında yok.")
    return m[:1].upper() + m[1:]


def senaryolar(k, sonuc_des, sonuc_dir, tip=None, gecen=None):
    """Bir vade için dört cümle, sabit sırayla: yukarı senaryo, aşağı senaryo, ben neyi beklerim, fikir nerede iptal.
    Sayılar kartla aynı (anlatim_seviyeleri). Dönüş: [(başlık, cümle)]. Al / sat önerisi yazılmaz."""
    sv = anlatim_seviyeleri(k, sonuc_des, sonuc_dir, gecen)
    tip = tip or durum_tipi(k)
    f, p, du = O._f, k.get("plan"), k["durum"]
    kil, kap = sv["kilit"], sv["kap"]
    kil_t = f"{f(kil)} (kilit direnç)" if kil is not None else "kilit direnç"
    S = [("Yukarı senaryo", _senaryo_cumlesi("Yukarı senaryo", sv["yukari"])),
         ("Aşağı senaryo", _senaryo_cumlesi("Aşağı senaryo", sv["asagi"]))]
    if sv["plan"] and du == "kirilimda_al":
        bek = f"Ben {f(p['giris'])} üstünde hacimli bir kapanış görmeden işlem düşünmem."
    elif sv["plan"]:
        bek = (f"Ben fiyatın {f(p['bant'][0])} – {f(p['bant'][1])} bandında tutunduğunu (alıcıların geri geldiğini gösteren "
               "bir dönüş mumu) görmeden işlem düşünmem.")
    elif tip == "direnc_reddi":
        bek = f"Ben {kil_t} üstünde günlük kapanış görmeden yeni işlem düşünmem; o zamana kadar beklerim."
    elif tip == "kirilim":
        bek = f"Ben kırılan bölge geri alınmadan, yani {kil_t} üstünde günlük kapanış olmadan beklerim."
    elif tip == "dusus":
        bek = f"Düşüş eğiliminde ben dip tahmin etmem; {kil_t} üstünde günlük kapanış görmeden beklerim."
    elif tip == "sikisma":
        asg = sv["asagi"][0].split(" altında")[0] if sv["asagi"][0] else None
        bek = ("Sıkışmada ben yönü tahmin etmem; " + (f"{f(kil)} üstü" if kil is not None else "yukarı") + " ya da "
               + (f"{asg} altı" if asg else "aşağı") + " kapanışla hangi tarafın kazandığını beklerim.")
    else:
        if sv["destek"] and sv.get("icinde"):
            ek = f" ya da fiyatın {sv['destek']} bölgesinde tutunduğunu gösteren bir dönüş mumu"
        else:
            ek = f" ya da {sv['destek']} bölgesine bir geri çekilme" if sv["destek"] else ""
        bek = f"Ben şu an işlem yapmayıp {kil_t} üstünde günlük kapanış{ek} beklerim."
    S.append(("Ben neyi beklerim", bek))
    if sv["plan"]:
        ipt = f"Fikir {f(sv['iptal'])} altında {kap} kapanışla iptal olur (zarar kes)."
    elif sv["iptal"] is not None:
        ipt = f"Bu bekleme fikri {f(sv['iptal'])} üstünde günlük kapanışla iptal olur; o zaman tabloya yeniden bakarım."
    else:
        ipt = "Belirgin bir iptal seviyesi yok; yeni seviye oluşana kadar beklerim."
    S.append(("Fikir nerede iptal", ipt))
    return S


def _ne_oldu(k, tip, sv):
    """'Ne oldu' cümlesi (tek cümle). Kırılım kaç gün önce olduysa o gün anılır; son günün değişimi 'neredeyiz'de."""
    f = O._f
    kr = k.get("kirilim")
    kz = f"{f(k_y(kr[0], k))}–{f(k_y(kr[1], k))}" if kr else None
    ne = ({0: "bugün", 1: "dün"}.get(kr[2], f"{kr[2]} gün önce") if kr and len(kr) > 2 else "son günlerde")
    if tip == "direnc_reddi":
        m = (f"{ne} fiyat {kz} bölgesine çıktı ama orada tutunamayıp geri düştü: buna dirençten dönüş denir, yani "
             "satıcılar bu bölgede ağır bastı.")
    elif tip == "kirilim":
        m = (f"{ne} fiyat {kz} desteğinin altında kapandı (günün son fiyatı bölgenin altında kaldı); kırılan destek "
             "artık direnç gibi çalışabilir.")
    elif tip == "dusus":
        m = "hisse kısa vadede düşüş eğiliminde, fiyat kısa vadeli ortalamaların çoğunun altında."
    elif tip == "sikisma":
        m = ("fiyat son haftalarda dar bir aralıkta sıkıştı (oynaklık son 6 ayın en düşük diliminde); sıkışma genelde sert "
             "bir hareketle biter ama yönünü önceden söylemez.")
    elif tip == "geri_cekilme":
        m = f"yukarı eğilimdeki hisse geri çekildi ve {sv['destek']} bandına yaklaştı."
    elif tip == "yukselis":
        m = "hisse kısa vadede yukarı eğilimde, fiyat kısa vadeli ortalamaların üstünde."
    else:
        m = "hisse belirgin bir yön çizmiyor, fiyat kısa vadeli ortalamaların etrafında gidip geliyor."
    return m[:1].upper() + m[1:]


def _neredeyiz(k, sv):
    """'Şu an neredeyiz' cümlesi: son günün değişimi, fiyat, kilit direnç ve destek bölgesi (fiyat içindeyse 'içinde')."""
    f = O._f
    c = k_y(k["fiyat"], k)
    g = k.get("gun_degisim")
    bas = (f"Son gün {O._y(abs(g))} {'yükselişle' if g > 0 else 'düşüşle'} fiyat şu an {f(c)}"
           if g is not None and abs(g) >= 0.005
           else f"Fiyat şu an {f(c)}")
    par = []
    if sv["kilit"] is not None:
        par.append(f"üstte {f(sv['kilit'])} kilit direnç var")
    if sv["destek"]:
        ad_in = {"alım bandı": "alım bandının"}.get(sv["destek_ad"], sv["destek_ad"] + "nin")   # seviyesi+nin, bölgesi+nin
        par.append(f"fiyat {sv['destek']} {ad_in} içinde" if sv.get("icinde")
                   else f"altta {sv['destek']} {sv['destek_ad']} var")
    if not par:
        return bas + "; yakında güçlü bir seviye yok."
    return bas + ": " + ", ".join(par) + "."


def analist_anlatimi(d, kisa, uzun, kisa_ham=None, uzun_ham=None, baglam=None, sira=None, gecen=None):
    """YouTube analisti akışı, en çok 10 cümle (PLAN.md 43): ne oldu, şu an neredeyiz (ortak), sonra her vade için
    yukarı senaryo, aşağı senaryo, ben neyi beklerim, fikir nerede iptal. kisa/uzun: kartlar (karar katmanı planı
    gizlediyse plan=None verilir ki anlatım ekrandaki kartla aynı şeyi söylesin); *_ham: plan_hesapla sonuçları (seviye
    listeleri; None ise karttaki bölgelerden). Yeni hesap yapılmaz: aynı sayılar. Al / sat önerisi yazılmaz."""
    gecen = tepki_gecen() if gecen is None else gecen
    tip = durum_tipi(kisa, d)
    lst = {}
    for ad, k, ham in (("kisa", kisa, kisa_ham), ("uzun", uzun, uzun_ham)):
        lst[ad] = (ham["destekler"], ham["direncler"]) if ham else (k.get("_des", []), k.get("_dir", []))
    sv_k = anlatim_seviyeleri(kisa, *lst["kisa"], gecen)
    out = {"giris": _ne_oldu(kisa, tip, sv_k) + " " + _neredeyiz(kisa, sv_k), "tip": tip, "seviye": {}}
    for ad, k in (("kisa", kisa), ("uzun", uzun)):
        # uzun vadenin tipi kendi kartından; sıkışma yalnız girişte de anıldıysa (iki bölüm aynı hikâyeyi anlatsın)
        S = senaryolar(k, *lst[ad], tip=tip if ad == "kisa" else durum_tipi(k, d if tip == "sikisma" else None),
                       gecen=gecen)
        out[ad] = {"senaryolar": S, "ozet": ""}
        out["seviye"][ad] = anlatim_seviyeleri(k, *lst[ad], gecen)
    out["kisa"]["uyari"] = kanitli_uyari(kisa, sira)
    out["elinde"] = elinde_ortak(kisa, uzun)
    out["baglam"] = baglam or ""
    out["not"] = "Senaryolar tahmin değil, kartlardaki seviyelerin haritası. Yatırım tavsiyesi değildir."
    out["cumleler"] = cumleler(out)
    return out


_SAYI = __import__("re").compile(r"(?<![%\d.,])\d{1,3}(?:\.\d{3})*,\d{2}(?!\d)")
_AL_SOZ = __import__("re").compile(r"\b(al|alın|alınabilir|alırım|alalım|satın al|açığa sat)\b", __import__("re").I)


def anlatim_celiskileri(an, kisa, uzun, kisa_ham=None, uzun_ham=None):
    """Anlatım kartla çelişiyor mu? kisa/uzun: ekranda gösterilen kartlar (plan gizlendiyse plan=None). Dönüş: sorun
    listesi (boşsa çelişki yok). Denetlenen: en çok 10 cümle; her sayı kartta ya da ortak seviye listesinde var;
    planda iptal = zarar kes, hedef = TP1 (TP2); plansızda şart ve iptal = 'tekrar bakılacak yer'; al / açığa sat
    önerisi yok; kırılım türüyle ters cümle yok; "tepki bölgesi" yalnız testi geçen türde."""
    f = O._f
    sor = []
    cs = cumleler(an)
    if len(cs) > 10:
        sor.append(f"{len(cs)} cümle (en çok 10).")
    izin = set()
    for k, ham in ((kisa, kisa_ham), (uzun, uzun_ham)):
        y = lambda v, k=k: O._yuvarla(float(v), k["adim"])
        izin.add(f(k_y(k["fiyat"], k)))
        p = k.get("plan") or {}
        for v in [p.get("giris"), p.get("stop"), p.get("tp1"), p.get("tp2"), *(p.get("bant") or ()), k.get("tekrar_bak")]:
            if v is not None:
                izin.add(f(v))
        des, dir_ = (ham["destekler"], ham["direncler"]) if ham else (k.get("_des", []), k.get("_dir", []))
        for m in list(des) + list(dir_):
            izin.update({f(y(m["alt"])), f(y(m["ust"]))})
        if k.get("kirilim"):
            izin.update({f(k_y(k["kirilim"][0], k)), f(k_y(k["kirilim"][1], k))})
    for c in cs:
        for x in _SAYI.findall(c):
            if x not in izin:
                sor.append(f"Kartta olmayan sayı {x}: {c}")
        if _AL_SOZ.search(c):
            sor.append(f"Al / açığa sat önerisi: {c}")
    for v, k in (("kisa", kisa), ("uzun", uzun)):
        S = dict(an[v]["senaryolar"])
        p = k.get("plan")
        if p and k["durum"] in ("simdi_al", "bekleme_emri", "kirilimda_al"):
            if f(p["stop"]) not in S["Fikir nerede iptal"]:
                sor.append(f"{v}: iptal kartın zarar kesi ({f(p['stop'])}) değil.")
            if p.get("tp1") is not None and f(p["tp1"]) not in S["Yukarı senaryo"]:
                sor.append(f"{v}: yukarı hedef kartın TP1'i ({f(p['tp1'])}) değil.")
            if p.get("tp2") is not None and f(p["tp2"]) not in S["Yukarı senaryo"]:
                sor.append(f"{v}: sonraki hedef kartın TP2'si ({f(p['tp2'])}) değil.")
        elif not p and k.get("tekrar_bak") is not None and k["durum"] != "aciga_satis":
            for b in ("Yukarı senaryo", "Fikir nerede iptal"):
                if f(k["tekrar_bak"]) not in S[b]:
                    sor.append(f"{v}: {b.lower()} kartın tekrar bakılacak yeri ({f(k['tekrar_bak'])}) değil.")
        if k["durum"] != "aciga_satis" and "açığa" in " ".join(S.values()).lower():
            sor.append(f"{v}: spot kartta açığa satış anlatılıyor.")
    tum = " ".join(cs).lower()
    if kisa.get("kirilim_tur") == "direnc_donusu" and "desteğini kapanışla aşağı kırdı" in tum:
        sor.append("Kart dirençten dönüş diyor, anlatım destek kırıldı diyor.")
    if kisa.get("kirilim") and kisa.get("kirilim_tur") != "direnc_donusu" and "dirençten dönüş" in tum:
        sor.append("Kart destek kırıldı diyor, anlatım dirençten dönüş diyor.")
    if "tepki bölgesi" in tum and not tepki_gecen():
        sor.append("Testi geçmeyen seviye 'tepki bölgesi' diye anılıyor.")
    return sor


def cumleler(an):
    """Anlatımın cümleleri, okunma sırasıyla (test ve sayım için): giriş, kısa vade, uzun vade."""
    import re
    metin = [an["giris"]] + [t for v in ("kisa", "uzun") for _, t in an[v]["senaryolar"]]
    out = []
    for m in metin:
        out += [x.strip() for x in re.split(r"(?<=[.!?])\s+(?=[A-ZÇĞİÖŞÜ])", m) if x.strip()]
    return out


def kirilim_secenek_metni(ks):
    """Uzun vade 'KIRILIMDA AL' alt seçeneğinin tek cümlesi."""
    f = O._f
    if ks["tp1"] is None:
        return f"Kırılımda al: {f(ks['giris'])} üstünde hacimli kapanış → giriş {f(ks['giris'])}, zarar kes {f(ks['stop'])}; hedef yok → kırılım alımı için R/Ö yetersiz."
    return (f"Kırılımda al: {f(ks['giris'])} üstünde hacimli (≥ 1,2 × ortalama) günlük kapanış → giriş {f(ks['giris'])}, "
            f"zarar kes {f(ks['stop'])}, TP1 {f(ks['tp1'])}, risk/ödül 1 : {O._o(ks['rr'])}"
            + (" → kırılım alımı için R/Ö yetersiz." if not ks["yeterli"] else "")
            + (f"{' ' if not ks['yeterli'] else '. '}Arada {ks['arada']} güçlü direnci var; orası geçilmeden bu oran kâğıt üstünde kalır." if ks.get("arada") else "." if ks["yeterli"] else ""))


def ozet_cumlesi(k):
    f, p, du = O._f, k["plan"], k["durum"]
    if du == "simdi_al":
        b = f"Ben {f(p['bant'][0])} – {f(p['bant'][1])} bandından alımın çalışmasını, {f(p['tp1'])} hedefini bekliyorum."
    elif du == "bekleme_emri":
        b = f"Ben önce {f(p['bant'][0])} – {f(p['bant'][1])} bandına bir iniş ve orada tutunma bekliyorum; alım ancak orada."
    elif du == "kirilimda_al":
        b = f"Ben {f(p['giris'])} üstünde hacimli bir kapanış görmeden alım düşünmüyorum."
    elif du == "aciga_satis":
        b = (f"Ben {f(p['bant'][0])} – {f(p['bant'][1])} bölgesine bir tepki ve oradan dönüş bekliyorum; alım yok.")
    else:
        b = "Ben şu an işlem yapmayıp beklemeyi tercih ediyorum: " + k["neden"].rstrip(".") + "."
    el = k["elinde"]
    return b + f" {AMAC[k['vade']]}: {el[0].lower()} – {el[1][:1].lower() + el[1][1:]}"


def baglam_satiri(endeks=None, sembol="", haber_ton=None):
    """Endeks (XU100 / S&P 500) durumu, ilgili emtia, son haber tonu: tek satır."""
    par = []
    if endeks is not None and len(endeks) > 60:
        e = endeks["Close"].astype(float)
        s50 = float(e.tail(50).mean())
        d5 = float(e.iloc[-1] / e.iloc[-6] - 1)
        ad = "BIST 100" if sembol.endswith(".IS") or not sembol else "S&P 500"
        par.append(f"{ad} 5 günde {O._y(d5)}, 50 günlük ortalamanın {'üstünde' if e.iloc[-1] >= s50 else 'altında'}")
    em = EMTIA_NOT.get(sembol)
    if em:
        par.append(f"ilgili etken: {em}")
    if haber_ton:
        par.append(f"son haber tonu: {haber_ton}")
    return ("Bağlam: " + "; ".join(par) + ".") if par else ""


def grafik_cizgileri(k, sv=None):
    """Seçili vadenin grafikte varsayılan çizgileri: [(fiyat, etiket, renk anahtarı)]. Adlar anlatımla aynı (PLAN.md 43):
    KİLİT DİRENÇ, TEPKİ BÖLGESİ / HARİTA SEVİYESİ, İPTAL; planda ayrıca bant, TP1, TP2. sv: anlatim_seviyeleri() (yoksa
    yalnız kart alanları)."""
    p = k["plan"]
    sat = k["durum"] == "aciga_satis"
    out = []
    if p:
        out = [(p["bant"][0], "SATIŞ BANDI" if sat else "ALIM BANDI", "neg" if sat else "poz"),
               (p["bant"][1], "", "neg" if sat else "poz"),
               (p["stop"], "İPTAL", "neg"), (p["tp1"], "TP1", "turuncu" if not sat else "poz")]
        if p.get("tp2"):
            out.append((p["tp2"], "TP2", "turuncu" if not sat else "poz"))
    elif k.get("tekrar_bak"):
        out.append((k["tekrar_bak"], "KİLİT DİRENÇ · İPTAL", "turuncu"))
    if sv and not sat:
        var = {round(f_, 6) for f_, _, _ in out}
        if sv.get("kilit") is not None and round(sv["kilit"], 6) not in var:
            out.append((sv["kilit"], "KİLİT DİRENÇ", "turuncu"))
        b = sv.get("destek_bolge")
        if b is not None and not (p and sv.get("plan")):
            alt = O._yuvarla(float(b["alt"]), k["adim"])
            if round(alt, 6) not in var:
                out.append((alt, ETIKET[sv["destek_ad"]], "poz"))
    return out


# ---------------------------------------------------------------- ölçüm satırı (RAPOR_28)
SONUC_JSON = "islem_plani_istatistik.json"
_DON = ("gelistirme", "dogrulama", "son_sinav")


def olcum_cumlesi(vade, durum, ist):
    """Kartın altındaki 'geçmiş veride ölçüldü' satırı. ist: sonuclar/islem_plani_istatistik.json (yoksa None)."""
    if not ist or vade not in (ist.get("gecti") or {}):
        return ("Kısa vade planları geçmiş veride ölçülmedi / deneysel." if vade == "kisa"
                else "Uzun vade planları geçmiş veride henüz ölçülmedi / deneysel.")
    if durum == "uzak_dur":
        g = ist["gecti"][vade]
        tut = [DURUM_AD[k] for k, v in g.items() if v]
        return ("Uzak dur bir işlem planı değil. Bu vadede geçmiş veride tutan plan türü: " + ", ".join(tut).lower() + "."
                if tut else "Uzak dur bir işlem planı değil. Bu vadenin plan türleri geçmiş veride ölçüldü, hiçbiri tutmadı (RAPOR_28).")
    z = [ist[vade][d][durum] for d in _DON]
    fz = " / ".join("—" if x.get("fazla") is None else O._y(x["fazla"], 2).replace("%", "%+" if x["fazla"] > 0 else "%") for x in z)
    n = sum(x.get("n", 0) for x in z)
    if ist["gecti"][vade].get(durum):
        return f"Geçmiş veride ölçüldü: tuttu ({n} işlem, endekse göre işlem başı {fz}; RAPOR_28)."
    return f"Geçmiş veride ölçüldü, tutmadı – yalnızca harita ({n} işlem, endekse göre işlem başı {fz}; RAPOR_28)."
