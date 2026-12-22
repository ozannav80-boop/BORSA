"""Yapı motoru (PLAN.md 37B): üst zaman dilimi (haftalık) yapısı + günlük yapı kırılımı (BOS / CHoCH) + kırılımı başlatan
talep bölgesine ilk dönüş + mum teyidi + dinamik hacim; zarar kes yapısal (bölge altı) ve ATR ile sınırlı; TP1/TP2 üstteki
teyitli tepeler (arz). Yalnız ALIM (uzun).

Bütün eşikler aşağıda sabit ve PLAN.md 37B'de ölçümden önce yazıldı; sonuca bakılarak değiştirilmez. Canlı panel ve
geçmiş ölçüm (olcum/yapi_testi.py) AYNI fonksiyonu (seriler) kullanır. Her gün t yalnız t'ye kadarki veriyle hesaplanır:
günlük tepe/dip i+3. günde, haftalık tepe/dip i+2. haftada bilinir; t'nin haftası haftalık yapıya girmez.
MA / RSI / MACD şartta yoktur. Streamlit'siz. Yatırım tavsiyesi değildir.
"""
import numpy as np
import pandas as pd

import piyasa_yapisi as _PY
from seviyeler import _pivotlar

GUN_N = 3              # günlük swing: sağında ve solunda 3 mum
HAFTA_N = 2            # haftalık swing: sağında ve solunda 2 hafta
KIRILIM_BAKIS = 20     # kırılım t−20 … t−1 içinde
BOLGE_BAKIS = 15       # talep bölgesi: [b−15, b] içindeki en düşük gün
BOLGE_MIN, BOLGE_MAX = 0.25, 1.0     # bölge genişliği ATR cinsinden
HACIM_KAT, HACIM_GUN = 1.2, 20
LIKIDITE_ESIK, LIKIDITE_GUN = 20_000_000.0, 20
STOP_PAY, STOP_MIN, STOP_MAX = 0.25, 0.5, 2.5   # ATR
TP_PAY, TP_BAKIS = 0.5, 250
RR_MIN = 2.0
SURE = 10              # ölçümde en uzun tutma (iş günü)

YAPI_AD = {"yukselis": "yükselen tepe ve dipler", "dusus": "alçalan tepe ve dipler", "yatay": "yatay / kararsız",
           None: "okunamadı (veri az)"}


def _yapi(tepeler, dipler):
    """Son iki tepe ve dip: ikisi de yükseliyorsa 'yukselis', ikisi de düşüyorsa 'dusus', değilse 'yatay'."""
    if len(tepeler) < 2 or len(dipler) < 2:
        return None
    yT, yD = tepeler[-1] > tepeler[-2], dipler[-1] > dipler[-2]
    dT, dD = tepeler[-1] < tepeler[-2], dipler[-1] < dipler[-2]
    if yT and yD:
        return "yukselis"
    if dT and dD:
        return "dusus"
    return "yatay"


def haftalik_yapi_serisi(d):
    """Her gün için TAMAMLANMIŞ önceki haftalara göre haftalık yapı (Series: yukselis / dusus / yatay / None)."""
    idx = pd.DatetimeIndex(d.index)
    if idx.tz is not None:
        idx = idx.tz_localize(None)
    hafta = idx.to_period("W-FRI")
    w = pd.DataFrame({"h": d["High"].to_numpy(float), "l": d["Low"].to_numpy(float), "hafta": hafta}).groupby(
        "hafta", sort=True).agg(h=("h", "max"), l=("l", "min"))
    hh, ll = w["h"].to_numpy(float), w["l"].to_numpy(float)
    ph, pl = _pivotlar(hh, ll, HAFTA_N)
    teyit = {}
    for i in ph:
        teyit.setdefault(i + HAFTA_N, []).append(("T", hh[i]))
    for i in pl:
        teyit.setdefault(i + HAFTA_N, []).append(("D", ll[i]))
    T, D_, durum = [], [], []
    for k in range(len(w)):
        for tur, p in teyit.get(k, []):
            (T if tur == "T" else D_).append(p)
        durum.append(_yapi(T, D_))
    pos = {p: k for k, p in enumerate(w.index)}
    out = [durum[pos[p] - 1] if pos[p] >= 1 else None for p in hafta]
    return pd.Series(out, index=d.index, dtype=object)


def _yuvarla_fn(bist):
    if not bist:
        return lambda x: x
    from plan import _yuvarla, fiyat_adimi
    return lambda x: _yuvarla(float(x), fiyat_adimi(float(x), True))


def seriler(d, bist=True, fiyat_carpani=None):
    """Günlük forward geçiş. d: OHLCV (+ isteğe bağlı ATR). fiyat_carpani: likidite için gerçek fiyat çarpanı dizisi
    (ölçümde düzeltilmiş veri; None → 1). Dönüş: DataFrame (d ile aynı indeks) — htf, gunluk, kir_b, kir_tur, z_alt,
    z_ust, dokunus (ilk dönüş günü mü), mum, hacim_ok, likidite_ok, stop, tp1, tp2, rr, supurme, sinyal, sinyal_htfsiz, neden."""
    n = len(d)
    o, h, l, c = (d[k].to_numpy(float) for k in ("Open", "High", "Low", "Close"))
    v = d["Volume"].to_numpy(float) if "Volume" in d else np.zeros(n)
    if "ATR" in d:
        a = d["ATR"].to_numpy(float)
    else:
        from gostergeler import atr
        a = atr(d).to_numpy(float)
    car = np.ones(n) if fiyat_carpani is None else np.asarray(fiyat_carpani, float)
    yuv = _yuvarla_fn(bist)
    htf = haftalik_yapi_serisi(d).to_numpy(object) if n else np.array([], object)
    ph, pl = _pivotlar(h, l, GUN_N)
    teyit = {}
    for i in ph:
        teyit.setdefault(i + GUN_N, []).append(("T", i))
    for i in pl:
        teyit.setdefault(i + GUN_N, []).append(("D", i))
    # hacim ortalaması (t hariç önceki 20 gün) ve likidite (t dahil 20 günlük medyan tutar)
    vs = pd.Series(v)
    hort = vs.shift(1).rolling(HACIM_GUN, min_periods=HACIM_GUN).mean().to_numpy(float)
    tutar = pd.Series(c * car * v).rolling(LIKIDITE_GUN, min_periods=LIKIDITE_GUN).median().to_numpy(float)
    cols = {k: np.full(n, np.nan) for k in ("kir_b", "z_alt", "z_ust", "stop", "tp1", "tp2", "rr", "kir_seviye")}
    bcols = {k: np.zeros(n, bool) for k in ("dokunus", "mum", "hacim_ok", "likidite_ok", "supurme", "sinyal",
                                            "sinyal_htfsiz", "bolge_bekliyor")}
    kir_tur = np.full(n, None, object)
    gunluk = np.full(n, None, object)
    neden = np.full(n, None, object)
    Ti, Di = [], []           # teyitli günlük tepe / dip indeksleri
    kir = None                # {b, tur, z_alt, z_ust, dokundu, seviye}
    for t in range(n):
        for tur, i in teyit.get(t, []):
            (Ti if tur == "T" else Di).append(i)
        gy = _yapi([h[i] for i in Ti[-2:]], [l[i] for i in Di[-2:]])
        gunluk[t] = gy
        at = a[t]
        if not (np.isfinite(at) and at > 0 and np.isfinite(c[t])):
            neden[t] = "veri"
            continue
        # yapı kırılımı (b = t): o gün bilinen son teyitli tepenin üstünde ilk kapanış
        if Ti and t >= 1:
            sv = h[Ti[-1]]
            if c[t] > sv and c[t - 1] <= sv:
                z = max(0, t - BOLGE_BAKIS) + int(np.argmin(l[max(0, t - BOLGE_BAKIS):t + 1]))
                za = l[z]
                zu = max(o[z], c[z])
                zu = min(max(zu, za + BOLGE_MIN * at), za + BOLGE_MAX * at)
                kir = {"b": t, "tur": _PY.kirilim_turu(gy, +1), "z_alt": za, "z_ust": zu, "dokundu": False,
                       "seviye": sv}
        if kir is None or not (0 < t - kir["b"] <= KIRILIM_BAKIS):
            if kir is not None and t == kir["b"]:
                cols["kir_b"][t], kir_tur[t] = kir["b"], kir["tur"]
                cols["z_alt"][t], cols["z_ust"][t], cols["kir_seviye"][t] = kir["z_alt"], kir["z_ust"], kir["seviye"]
                bcols["bolge_bekliyor"][t] = True
                neden[t] = "bolge_bekleniyor"
                continue
            neden[t] = "kirilim_yok"
            continue
        cols["kir_b"][t], kir_tur[t] = kir["b"], kir["tur"]
        za, zu = kir["z_alt"], kir["z_ust"]
        cols["z_alt"][t], cols["z_ust"][t], cols["kir_seviye"][t] = za, zu, kir["seviye"]
        if kir["dokundu"]:
            neden[t] = "bolge_kullanildi"
            continue
        temas = l[t] <= zu
        if not temas:
            bcols["bolge_bekliyor"][t] = True
            neden[t] = "bolge_bekleniyor"
            continue
        kir["dokundu"] = True             # ilk dönüş bu gün (sinyal olsun olmasın)
        if not c[t] > za:
            neden[t] = "bolge_kirildi"
            continue
        bcols["dokunus"][t] = True
        rng = h[t] - l[t]
        bcols["mum"][t] = bool(c[t] > o[t] and rng > 0 and c[t] >= l[t] + 0.5 * rng)
        bcols["hacim_ok"][t] = bool(np.isfinite(hort[t]) and hort[t] > 0 and v[t] >= HACIM_KAT * hort[t])
        bcols["likidite_ok"][t] = bool(np.isfinite(tutar[t]) and tutar[t] >= LIKIDITE_ESIK)
        dip_bolgede = [i for i in Di if za <= l[i] <= zu]
        if dip_bolgede:
            dp = l[dip_bolgede[-1]]
            bcols["supurme"][t] = bool(l[t] < dp and c[t] > dp)
        S = za - STOP_PAY * at
        if c[t] - S < STOP_MIN * at:
            S = c[t] - STOP_MIN * at
        if c[t] - S > STOP_MAX * at:
            neden[t] = "stop_uzak"
            continue
        ust = sorted({h[i] for i in Ti if i >= t - TP_BAKIS and h[i] > c[t] + TP_PAY * at})
        if not ust:
            neden[t] = "hedef_yok"
            continue
        tp1 = ust[0]
        tp2 = next((x for x in ust if x > tp1 + TP_PAY * at), np.nan)
        S, tp1 = yuv(S), yuv(tp1)
        tp2 = yuv(tp2) if np.isfinite(tp2) else np.nan
        risk = c[t] - S
        rr = (tp1 - c[t]) / risk if risk > 0 else np.nan
        cols["stop"][t], cols["tp1"][t], cols["tp2"][t], cols["rr"][t] = S, tp1, tp2, rr
        temel = (bcols["mum"][t] and bcols["hacim_ok"][t] and bcols["likidite_ok"][t] and np.isfinite(rr)
                 and rr >= RR_MIN)
        bcols["sinyal_htfsiz"][t] = bool(temel)
        bcols["sinyal"][t] = bool(temel and htf[t] == "yukselis")
        neden[t] = ("sinyal" if bcols["sinyal"][t] else "htf" if temel else "mum" if not bcols["mum"][t]
                    else "hacim" if not bcols["hacim_ok"][t] else "likidite" if not bcols["likidite_ok"][t] else "rr")
    out = pd.DataFrame({**cols, **bcols}, index=d.index)
    out["kir_tur"], out["gunluk"], out["htf"], out["neden"] = kir_tur, gunluk, htf, neden
    return out


def arz_bolgesi(d):
    """Son günün arz bölgesi (PLAN.md 38; harita, ÖLÇÜLMEDİ; seriler() ve sinyali değiştirmez). Talep bölgesinin simetriği:
    son KIRILIM_BAKIS gün içinde kapanış o gün bilinen son teyitli günlük dibin altına ilk kez inerse (düşüş kırılımı),
    [b−15, b] içindeki en yüksek tepenin günü z: bölge = [max(Open_z, Close_z), High_z], genişlik 0,25–1 ATR.
    Fiyat bölgenin üstünde kapanmışsa (bozulmuş) None. Dönüş: {alt, ust, tur ('BOS' | 'CHoCH'), seviye, gun_once} | None."""
    n = len(d)
    if n < 2 * GUN_N + 2:
        return None
    o, h, l, c = (d[k].to_numpy(float) for k in ("Open", "High", "Low", "Close"))
    if "ATR" in d:
        a = d["ATR"].to_numpy(float)
    else:
        from gostergeler import atr
        a = atr(d).to_numpy(float)
    ph, pl = _pivotlar(h, l, GUN_N)
    teyit = {}
    for i in ph:
        teyit.setdefault(i + GUN_N, []).append(("T", i))
    for i in pl:
        teyit.setdefault(i + GUN_N, []).append(("D", i))
    Ti, Di, son = [], [], None
    for t in range(n):
        for tur, i in teyit.get(t, []):
            (Ti if tur == "T" else Di).append(i)
        if not Di or t < 1 or not (np.isfinite(c[t]) and np.isfinite(c[t - 1])):
            continue
        sv = l[Di[-1]]
        if c[t] < sv <= c[t - 1]:
            son = (t, sv, _yapi([h[i] for i in Ti[-2:]], [l[i] for i in Di[-2:]]))
    if son is None or n - 1 - son[0] > KIRILIM_BAKIS:
        return None
    b, sv, gy = son
    at = a[b] if np.isfinite(a[b]) and a[b] > 0 else a[-1]
    if not (np.isfinite(at) and at > 0):
        return None
    z = max(0, b - BOLGE_BAKIS) + int(np.argmax(h[max(0, b - BOLGE_BAKIS):b + 1]))
    zu = float(h[z])
    za = max(o[z], c[z])
    za = float(max(min(za, zu - BOLGE_MIN * at), zu - BOLGE_MAX * at))
    if not np.isfinite(c[-1]) or c[-1] > zu:
        return None
    return {"alt": za, "ust": zu, "tur": _PY.kirilim_turu(gy, -1), "seviye": float(sv),
            "gun_once": int(n - 1 - b)}


# ---------------------------------------------------------------- panel: son günün okuması
NEDEN_METIN = {
    "veri": "Veri yetersiz (ATR ya da fiyat eksik).",
    "kirilim_yok": "Son 20 günde günlük yapı kırılımı (son tepenin üstünde kapanış) yok.",
    "bolge_kullanildi": "Kırılımın talep bölgesine ilk dönüş geçti; yeni kırılım beklenir.",
    "bolge_kirildi": "Fiyat talep bölgesinin altında kapandı: bölge bozuldu.",
    "stop_uzak": "Yapısal zarar kes 2,5 ATR'den uzak: risk çok büyük.",
    "hedef_yok": "Üstte hedef olacak teyitli tepe yok.",
    "htf": "Haftalık yapı yükselişte değil: alım şartı yok.",
    "mum": "Bölgede teyit mumu yok (yeşil ve gün aralığının üst yarısında kapanış gerekir).",
    "hacim": "Bölgede hacim teyidi yok (ortalamanın en az 1,2 katı gerekir).",
    "likidite": "Düşük likidite (20 günlük medyan işlem tutarı 20 milyon TL altında).",
    "rr": "Risk/ödül 2'nin altında.",
}


BOZULDU_AD = {"yukselis": "yükseliş yapısı bozuldu (son haftalık dibin altında kapandı), dönüş riski",
              "dusus": "düşüş yapısı bozuldu (son haftalık tepenin üstünde kapandı), dönüş deneniyor"}


def oku(d, bist=True):
    """Son günün yapı okuması (panel). Dönüş: {htf, htf_ad, gunluk, gunluk_ad, kirilim (tur, seviye, gun_once) | None,
    bolge (alt, ust) | None, durum: 'sinyal' | 'bekliyor' | 'yok', neden, plan {giris, stop, tp1, tp2, rr} | None,
    sart (giriş şartı metni), supurme}."""
    from ozet import _f
    s = seriler(d, bist)
    if not len(s):
        return None
    r = s.iloc[-1]
    t = len(s) - 1
    out = {"htf": r["htf"], "htf_ad": YAPI_AD.get(r["htf"]), "gunluk": r["gunluk"], "gunluk_ad": YAPI_AD.get(r["gunluk"]),
           "kirilim": None, "bolge": None, "plan": None, "supurme": bool(r["supurme"]), "durum": "yok",
           "neden": NEDEN_METIN.get(r["neden"], ""), "sart": None}
    try:                                    # yalnız ekrandaki söz için: son haftalık dip/tepe kapanışla kırıldıysa yapı artık "yükseliş/düşüş" diye anılmaz
        import piyasa_yapisi as _PY         # (BTC 21.12.2026: 87 binden 45 bine inmişken "haftalık yapı yükseliş" yazıyordu). Sinyal kuralı 'htf'yi kullanmaya devam eder.
        q = _PY.vade_durumu(d, "haftalik", "W-FRI")      # bu motorun kendi haftası
        out["htf_bozuldu"] = bool(q["yon"] == "yatay" and q["pivot_yapi"] == r["htf"] and r["htf"] in ("yukselis", "dusus"))
    except (KeyError, ValueError, IndexError):
        out["htf_bozuldu"] = False
    try:
        out["arz"] = arz_bolgesi(d)
    except (KeyError, ValueError, IndexError):
        out["arz"] = None
    if np.isfinite(r["kir_b"]):
        out["kirilim"] = {"tur": r["kir_tur"], "seviye": float(r["kir_seviye"]), "gun_once": int(t - r["kir_b"])}
        out["bolge"] = (float(r["z_alt"]), float(r["z_ust"]))
    if r["sinyal"]:
        out["durum"] = "sinyal"
        out["plan"] = {"giris": float(d["Close"].iloc[-1]), "stop": float(r["stop"]), "tp1": float(r["tp1"]),
                       "tp2": None if not np.isfinite(r["tp2"]) else float(r["tp2"]), "rr": float(r["rr"])}
        out["sart"] = "Bütün şartlar bugün kapanışta oluştu: ertesi gün açılışta giriş."
    elif r["bolge_bekliyor"] and r["htf"] == "yukselis":
        out["durum"] = "bekliyor"
        za, zu = out["bolge"]
        out["sart"] = (f"Fiyat {_f(za)} – {_f(zu)} talep bölgesine ilk kez geri gelir, yeşil mumla gün aralığının üst "
                       f"yarısında ve ortalamanın ≥ 1,2 katı hacimle {_f(za)} üstünde kapanırsa al.")
        out["neden"] = "Kırılım var; talep bölgesine dönüş bekleniyor."
    return out


def yapi_satiri(y):
    """Tek satırlık sade özet: 'Haftalık: yükselen tepe ve dipler · Günlük: BOS 3 gün önce (412,50) · Talep bölgesi 398–402'."""
    if not y:
        return "Yapı okunamadı."
    from ozet import _f
    p = [f"Haftalık: {BOZULDU_AD[y['htf']] if y.get('htf_bozuldu') else y['htf_ad']}", f"Günlük: {y['gunluk_ad']}"]
    if y["kirilim"]:
        k = y["kirilim"]
        p.append(f"{ {'BOS': 'yapı kırılımı (BOS)', 'CHoCH': 'yapı değişimi (CHoCH)'}.get(k['tur'], 'kırılım (yön belirsizken)')} "
                 f"{k['gun_once']} gün önce "
                 f"({_f(k['seviye'])})")
        p.append(f"talep bölgesi {_f(y['bolge'][0])} – {_f(y['bolge'][1])}")
    if y.get("supurme"):
        p.append("bölgede likidite süpürmesi")
    z = y.get("arz")
    if z:
        p.append(f"arz bölgesi {_f(z['alt'])} – {_f(z['ust'])} (düşüş kırılımı {z['gun_once']} gün önce, "
                 "arz bölgesi ölçülmedi)")
    return " · ".join(p)


SONUC_JSON = "yapi.json"     # olcum/sonuclar/yapi.json (RAPOR_33)


def kanit_notu(ist, tur="bist_spot"):
    """Ekranda yapı satırının yanındaki kanıt notu. ist: RAPOR_33 JSON'u (yoksa None). tur: enstrüman türü."""
    if tur != "bist_spot":
        return "Ölçülmedi (yalnız BIST hissesinde ölçüldü): harita, karar değil."
    if not ist:
        return "Ölçülmedi: harita, karar değil."
    if ist.get("gecti"):
        return "Geçmiş testte geçti (RAPOR_33); canlı kayıt bekleniyor."
    if "VERİLEMEZ" in str(ist.get("karar", "")):
        return "Ölçüldü (RAPOR_33): geçmişte çok az sinyal verdi, kanıtı yok: harita, karar değil."
    return "Ölçüldü, tutmadı (RAPOR_33): harita, karar değil."


def panel_satiri(y, ist=None, tur="bist_spot"):
    """Karar kutusundaki 'Yapı' satırı: {metin, sart (varsa), not}. Sinyal günü bile 'al' denmez; şart ve not gösterilir."""
    out = {"metin": yapi_satiri(y), "sart": None, "not": kanit_notu(ist, tur)}
    if y and y["durum"] == "sinyal":
        p = y["plan"]
        from ozet import _f
        out["sart"] = (f"Yapı şartları bugün oluştu (bölgeye ilk dönüş, teyit mumu, hacim): zarar kes {_f(p['stop'])}, "
                       f"TP1 {_f(p['tp1'])}.")
    elif y and y["durum"] == "bekliyor":
        out["sart"] = y["sart"]
    return out
