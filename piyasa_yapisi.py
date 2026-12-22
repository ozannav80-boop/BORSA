"""Piyasa yapısı: BOS / CHoCH için TEK hesap (SARTNAME.md madde 2).

trader.yapi() ile yapi_motoru.seriler()'in ayrı ayrı yaptığı kırılım etiketlemesinin yerine geçer. Düzeltilen hatalar:
  - tür bugünkü yapıdan değil, KIRILIM GÜNÜNDEKİ yapıdan belirlenir ve o gün sabitlenir;
  - aşağı kırılım (son dibin altında kapanış) da izlenir;
  - kararsız (yatay) yapıdaki kırılıma CHoCH denmez, "kırılım" denir.

Tanımlar (eşikler ölçülmedi, yalnız etiket; AL/SAT üretmez):
  tepe / dip   : sağında ve solunda n mum daha düşük tepe / daha yüksek dip (günlük n=3, haftalık n=2); i+n. mumda bilinir.
  yapı         : son iki teyitli tepe ve dip; ikisi yükseliyorsa yükseliş, ikisi düşüyorsa düşüş, değilse kararsız.
  kırılım      : KAPANIŞIN, o gün bilinen son teyitli tepenin üstüne (yukarı) ya da son teyitli dibin altına (aşağı)
                 ilk kez geçmesi. İğne (yalnız gün içi aşma) sayılmaz. Her seviye bir kez kırılır.
  BOS          : yapı yönünde kırılım (yükselişte yukarı, düşüşte aşağı).
  CHoCH        : yapıya ters İLK kırılım (yükselişte ilk aşağı, düşüşte ilk yukarı). Aynı yöndeki sonrakiler "kırılım".
  KIRILIM      : kararsız yapıdaki kırılım (ve aynı yapı içinde ikinci ters kırılım).
Her olay: tarih, seviye (kırılan fiyat), kapanış, hacim oranı (o günün hacmi / önceki 20 günün ortalaması), ATR gücü
(kapanışın seviyeden uzaklığı / ATR), geçerli mi (son kapanış hâlâ seviyenin kırılım tarafında mı), 3 günde geri döndü mü
(kırılımdan sonraki 3 kapanıştan biri seviyenin öbür tarafına döndü mü; 3 gün geçmeden None).
Haftalık hesap yalnız TAMAMLANMIŞ haftalarla yapılır (son gün cuma değilse o hafta girmez).
Streamlit'siz. Yatırım tavsiyesi değildir.
"""
import numpy as np
import pandas as pd

from seviyeler import _pivotlar

GUN_N, HAFTA_N = 3, 2
ATR_N = 14
HACIM_GUN = 20
GERI_DONUS_GUN = 3

YAPI_AD = {"yukselis": "yükseliş (yükselen tepe ve dipler)", "dusus": "düşüş (alçalan tepe ve dipler)",
           "yatay": "kararsız (tepe ve dipler aynı yöne gitmiyor)", None: "okunamadı (veri az)"}
TUR_AD = {"BOS": "BOS (yapı yönünde kırılım: trend sürüyor)",
          "CHoCH": "CHoCH (yapıya ters ilk kırılım: trend dönüşünün ilk işareti)",
          "KIRILIM": "kırılım (yön belirsizken seviye kırıldı)"}


def _yapi(tepeler, dipler):
    if len(tepeler) < 2 or len(dipler) < 2:
        return None
    if tepeler[-1] > tepeler[-2] and dipler[-1] > dipler[-2]:
        return "yukselis"
    if tepeler[-1] < tepeler[-2] and dipler[-1] < dipler[-2]:
        return "dusus"
    return "yatay"


def kirilim_turu(yapi, yon, choch_once_var=False):
    """Tek tür kuralı (bütün motorlar bunu çağırır). yapi: kırılım günündeki yapı; yon: +1 yukarı / -1 aşağı."""
    if (yapi == "yukselis" and yon > 0) or (yapi == "dusus" and yon < 0):
        return "BOS"
    if yapi in ("yukselis", "dusus") and not choch_once_var:
        return "CHoCH"
    return "KIRILIM"


def _atr(h, l, c, n=ATR_N):
    pc = np.r_[np.nan, c[:-1]]
    tr = np.nanmax(np.vstack([h - l, np.abs(h - pc), np.abs(l - pc)]), axis=0)
    return pd.Series(tr).rolling(n, min_periods=n).mean().to_numpy(float)


def _tekille(idx, fiyat, n):
    """Yan yana eşit tepe/dipler (aynı fiyat, aradaki fark ≤ n mum) tek pivot sayılır: ilki kalır."""
    out = []
    for i in idx:
        if out and fiyat[i] == fiyat[out[-1]] and i - out[-1] <= n:
            continue
        out.append(int(i))
    return np.array(out, int)


def _gecis(o, h, l, c, v, n):
    """İleri geçiş. Dönüş: (olaylar listesi, son durum sözlüğü). Her t yalnız t'ye kadarki veriyi kullanır."""
    N = len(c)
    a = _atr(h, l, c)
    hort = pd.Series(v).shift(1).rolling(HACIM_GUN, min_periods=5).mean().to_numpy(float)
    ph, pl = _tekille(_pivotlar(h, l, n)[0], h, n), _tekille(_pivotlar(h, l, n)[1], l, n)
    teyit = {}
    for i in ph:
        teyit.setdefault(int(i) + n, []).append(("T", int(i)))
    for i in pl:
        teyit.setdefault(int(i) + n, []).append(("D", int(i)))
    Ti, Di = [], []
    aktif = {+1: None, -1: None}          # kırılmayı bekleyen seviye: (pivot indeksi, fiyat)
    olaylar = []
    yapi_onceki, choch_yapildi = None, {+1: False, -1: False}
    yapi_t = [None] * N
    for t in range(N):
        for tur, i in teyit.get(t, []):
            if tur == "T":
                Ti.append(i)
                aktif[+1] = (i, float(h[i]))
            else:
                Di.append(i)
                aktif[-1] = (i, float(l[i]))
        y = _yapi([h[i] for i in Ti[-2:]], [l[i] for i in Di[-2:]])
        if y != yapi_onceki:
            choch_yapildi = {+1: False, -1: False}
            yapi_onceki = y
        yapi_t[t] = y
        if not np.isfinite(c[t]):
            continue
        for yon in (+1, -1):
            sv = aktif[yon]
            if sv is None:
                continue
            pi, p = sv
            if (c[t] > p) if yon > 0 else (c[t] < p):
                tur = kirilim_turu(y, yon, choch_yapildi[yon])
                if tur == "CHoCH":
                    choch_yapildi[yon] = True
                at = a[t]
                olaylar.append({
                    "i": t, "yon": yon, "tur": tur, "yapi": y, "seviye": p, "pivot_i": pi, "kapanis": float(c[t]),
                    "hacim_orani": (float(v[t] / hort[t]) if np.isfinite(hort[t]) and hort[t] > 0 else None),
                    "atr_gucu": (float((c[t] - p) * yon / at) if np.isfinite(at) and at > 0 else None),
                })
                aktif[yon] = None
    # türetilen alanlar (geri dönüş: 3 gün sonra kesinleşir; geçerli: son kapanışa göre)
    son_c = float(c[-1]) if N else np.nan
    for e in olaylar:
        t, p, yon = e["i"], e["seviye"], e["yon"]
        sonra = c[t + 1:t + 1 + GERI_DONUS_GUN]
        if len(sonra) < GERI_DONUS_GUN:
            e["geri_dondu"] = (True if (np.any(sonra < p) if yon > 0 else np.any(sonra > p)) else None)
        else:
            e["geri_dondu"] = bool(np.any(sonra < p) if yon > 0 else np.any(sonra > p))
        e["gecerli"] = bool(son_c > p) if yon > 0 else bool(son_c < p)
        e["arada_dondu"] = bool(np.any(c[t + 1:] < p) if yon > 0 else np.any(c[t + 1:] > p))     # olaydan beri hiç geri döndü mü
    durum = {"yapi": yapi_t[-1] if N else None,
             "son_tepe": (int(Ti[-1]), float(h[Ti[-1]])) if Ti else None,
             "son_dip": (int(Di[-1]), float(l[Di[-1]])) if Di else None,
             "aktif_yukari": aktif[+1], "aktif_asagi": aktif[-1], "atr": float(a[-1]) if N else np.nan,
             "tepeler": [(int(i), float(h[i])) for i in Ti], "dipler": [(int(i), float(l[i])) for i in Di],
             "yapi_serisi": yapi_t}
    return olaylar, durum


def _diziler(d):
    o, h, l, c = (d[k].to_numpy(float) for k in ("Open", "High", "Low", "Close"))
    v = d["Volume"].to_numpy(float) if "Volume" in d else np.zeros(len(d))
    return o, h, l, c, np.nan_to_num(v)


def yedi_gun(index):
    """Hafta sonu da işlem gören seri mi (kripto)? Son 28 günde en az 4 hafta sonu günü varsa evet."""
    return int((pd.DatetimeIndex(index[-28:]).weekday >= 5).sum()) >= 4


def haftalik_veri(d, hafta=None):
    """Tamamlanmış haftalar (cuma biter; 7/24 piyasada pazar). Son günün haftası, hafta bitmediyse dışarıda. İndeks: haftanın son işlem günü.
    hafta: 'W-FRI' verilirse eski motorun takvimi zorlanır."""
    if not len(d):
        return d.iloc[:0]
    idx = pd.DatetimeIndex(d.index)
    naive = idx.tz_localize(None) if idx.tz is not None else idx
    hafta = hafta or ("W-SUN" if yedi_gun(naive) else "W-FRI")
    son_gun = 6 if hafta == "W-SUN" else 4
    hafta = naive.to_period(hafta)
    x = d.copy()
    x["_h"] = hafta
    x["_t"] = d.index
    agg = {"Open": "first", "High": "max", "Low": "min", "Close": "last", "_t": "last"}
    if "Volume" in d:
        agg["Volume"] = "sum"
    w = x.groupby("_h", sort=True).agg(agg)
    if naive[-1].weekday() != son_gun:
        w = w.iloc[:-1]
    return w.set_index("_t")


def olaylar(d, vade="gunluk", hafta=None):
    """Bütün kırılım olayları (zaman sırasıyla). vade: 'gunluk' | 'haftalik'. Her olaya 'tarih' ve 'pivot_tarih' eklenir."""
    x = d if vade == "gunluk" else haftalik_veri(d, hafta)
    if len(x) < 10:
        return [], {"yapi": None, "son_tepe": None, "son_dip": None, "aktif_yukari": None, "aktif_asagi": None,
                    "atr": np.nan, "tepeler": [], "dipler": []}, x
    ol, du = _gecis(*_diziler(x), GUN_N if vade == "gunluk" else HAFTA_N)
    for e in ol:
        e["tarih"] = x.index[e["i"]]
        e["pivot_tarih"] = x.index[e["pivot_i"]]
        e["vade"] = vade
    return ol, du, x


def _f(x):
    from ozet import _f as f
    return f(x)


def vade_durumu(d, vade="gunluk", hafta=None):
    """Bir vadenin tek yön tanımı + son olaylar + yapıyı bozacak fiyat.
    Dönüş: {vade, yon ('yukselis'|'dusus'|'yatay'|None), yon_ad, pivot_yapi, son_olay, son_3, bozan_fiyat, bozan_yon,
    tetik_yukari, tetik_asagi, olay_sayisi, metin}."""
    ol, du, x = olaylar(d, vade, hafta)
    yp = du["yapi"]
    son = ol[-1] if ol else None
    yon = yp
    # yapıya ters, hâlâ geçerli bir CHoCH son olaysa yön "kararsız (dönüş deneniyor)" olur
    donus = bool(son and son["tur"] == "CHoCH" and son["gecerli"])
    if donus:
        yon = "yatay"
    tetik_y = du["aktif_yukari"][1] if du["aktif_yukari"] else None
    tetik_a = du["aktif_asagi"][1] if du["aktif_asagi"] else None
    if yon == "yukselis":
        bozan, bozan_yon = tetik_a, "alti"
    elif yon == "dusus":
        bozan, bozan_yon = tetik_y, "ustu"
    else:
        bozan, bozan_yon = None, None
    ad = YAPI_AD.get(yon)
    if donus:
        ad = (f"kararsız: {YAPI_AD.get(son['yapi'], '').split(' (')[0]} yapısına ters CHoCH geldi "
              f"({'yukarı' if son['yon'] > 0 else 'aşağı'}), dönüş deneniyor")
    kapanis = "günlük" if vade == "gunluk" else "haftalık"
    son_c = float(x["Close"].iloc[-1]) if len(x) else None
    uz = lambda p: " (bugünkü fiyattan çok uzak)" if son_c and abs(p / son_c - 1) > 0.25 else ""
    if bozan is not None:
        metin = (f"{'Günlük' if vade == 'gunluk' else 'Haftalık'} yapı {ad}. {'Yükseliş' if yon == 'yukselis' else 'Düşüş'} yapısını bozacak fiyat {_f(bozan)}{uz(bozan)}: "
                 f"{kapanis} kapanış bu fiyatın {'altında' if bozan_yon == 'alti' else 'üstünde'} olursa.")
    else:
        parca = []
        if tetik_y is not None:
            parca.append(f"{_f(tetik_y)}{uz(tetik_y)} üstünde {kapanis} kapanış yukarı")
        if tetik_a is not None:
            parca.append(f"{_f(tetik_a)}{uz(tetik_a)} altında {kapanis} kapanış aşağı")
        metin = f"{'Günlük' if vade == 'gunluk' else 'Haftalık'} yapı {ad}." + (
            " Yön için: " + ", ".join(parca) + " kırılım olur." if parca else "")
    return {"vade": vade, "yon": yon, "yon_ad": ad, "pivot_yapi": yp, "son_olay": son, "son_3": ol[-3:],
            "bozan_fiyat": bozan, "bozan_yon": bozan_yon, "tetik_yukari": tetik_y, "tetik_asagi": tetik_a,
            "olay_sayisi": len(ol), "dipler": du["dipler"][-12:], "metin": metin, "son_tarih": x.index[-1] if len(x) else None}


def oku(d):
    """İki vade birlikte: {'gunluk': vade_durumu, 'haftalik': vade_durumu}."""
    return {"gunluk": vade_durumu(d, "gunluk"), "haftalik": vade_durumu(d, "haftalik")}


def olay_cumlesi(e, bugun=None):
    """'12.12.2026: günlük CHoCH yukarı, 412,50 üstünde kapanış (hacim 1,8 kat, 0,6 ATR); 3 günde geri dönmedi.'"""
    if not e:
        return "Kırılım olayı yok."
    tarih = pd.Timestamp(e["tarih"]).strftime("%d.%m.%Y")
    yon = "yukarı" if e["yon"] > 0 else "aşağı"
    ne = "üstünde" if e["yon"] > 0 else "altında"
    ek = []
    if e.get("hacim_orani") is not None and e["hacim_orani"] > 0:
        ek.append(f"hacim ortalamanın {e['hacim_orani']:.1f} katı".replace(".", ","))
    if e.get("atr_gucu") is not None:
        ek.append(f"seviyeden {e['atr_gucu']:.1f} ATR uzakta kapandı".replace(".", ","))
    gd = e.get("geri_dondu")
    birim = "gün" if e.get("vade", "gunluk") == "gunluk" else "hafta"
    dn = (f"3 {birim} içinde seviyenin öbür tarafına geri döndü (tutunamadı)" if gd else
          f"3 {birim} içinde {'günlük' if birim == 'gün' else 'haftalık'} kapanış geri dönmedi" if gd is False else f"3 {birim} henüz dolmadı")
    gc = (f"bugünkü kapanış {'yeniden' if gd or e.get('arada_dondu') else 'hâlâ'} kırılım tarafında" if e.get("gecerli") else
          "bugünkü kapanış seviyenin öbür tarafında: bu kırılım artık geçersiz")
    vade = "günlük" if e.get("vade", "gunluk") == "gunluk" else "haftalık"
    tur = {"BOS": "BOS", "CHoCH": "CHoCH", "KIRILIM": "kırılım"}[e["tur"]]
    return (f"{tarih}: {vade} {tur} {yon} — {_f(e['seviye'])} {ne} kapanış ({_f(e['kapanis'])}"
            + (", " + ", ".join(ek) if ek else "") + f"); {dn}; {gc}.")


def grafik_olaylari(d, adet=3):
    """Grafikte çizilecek son `adet` olay (günlük + haftalık birlikte, en yeniler): [{tarih, pivot_tarih, seviye, etiket,
    yon, vade}]. Etiket: 'BOS ↑', 'CHoCH ↓ (H)' gibi; H = haftalık."""
    out = []
    for v in ("gunluk", "haftalik"):
        ol, _, _ = olaylar(d, v)
        for e in ol:
            et = {"BOS": "BOS", "CHoCH": "CHoCH", "KIRILIM": "Kırılım"}[e["tur"]] + (" ↑" if e["yon"] > 0 else " ↓")
            out.append({"tarih": e["tarih"], "pivot_tarih": e["pivot_tarih"], "seviye": e["seviye"],
                        "etiket": et + (" (H)" if v == "haftalik" else ""), "yon": e["yon"], "vade": v, "tur": e["tur"]})
    out.sort(key=lambda z: pd.Timestamp(z["tarih"]))
    return out[-adet:]


def yapi_serisi(d):
    """Her gün için o güne kadar teyitli tepe/diplerle günlük yapı (Series: yukselis / dusus / yatay / None)."""
    if len(d) < 10:
        return pd.Series([None] * len(d), index=d.index, dtype=object)
    _, du = _gecis(*_diziler(d), GUN_N)
    return pd.Series(du["yapi_serisi"], index=d.index, dtype=object)


DEGISMEZ = ("i", "yon", "tur", "yapi", "seviye", "pivot_i", "kapanis", "hacim_orani", "atr_gucu")
