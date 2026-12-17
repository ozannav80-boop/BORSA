"""Seviyelerin tepki gücü (PLAN.md 41) → RAPOR_34_SEVIYE_TEPKI.md ve sonuclar/seviye_tepki.json

Kullanım: python -m olcum.seviye_tepki_testi            (tarihsel likit-50, 2018 – verinin son günü)
          python -m olcum.seviye_tepki_testi --hizli    (5 hisse; rapor yazmaz, yalnız hata ayıklama)

Şartlar ölçümden ve betikten ÖNCE yazıldı (PLAN.md 41, ayrı commit 7db7798). Seviyeler panelin kendi fonksiyonuyla
(`islem_plani.ortak_harita`, v2.1) her gün yalnız o güne kadarki veriyle kurulur; bu betik panel koduna dokunmaz.
Harita günü t−1, temas günü t, sonuç t+1 … t+10. Kıyas: aynı hissede, aynı dönemde rastgele günde, aynı ATR
uzaklığında ve genişliğinde sahte bölge (yakınında gerçek bölge olanlar atılır). Yatırım tavsiyesi değildir.
"""
import json
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from olcum.tarayici_testi import EVREN_N, OLCUM_BAS, evren_maskesi, tarihce

warnings.filterwarnings("ignore")
KOK = Path(__file__).resolve().parent
RAPOR = KOK / "RAPOR_34_SEVIYE_TEPKI.md"
IST = KOK / "sonuclar" / "seviye_tepki.json"
TEMAS_DOSYA = KOK / "onbellek" / "seviye_tepki_temaslar.parquet"
KOMUT = "olcum/seviye_tepki_testi.py"
ON_KAYIT = "7db7798"

SURE = 10            # tepki penceresi (gün)
TEPKI_ATR = 1.0      # bu kadar ters yöne gitmek = tepki
KIRIK_ATR = 0.5      # seviyenin bu kadar ötesinde kapanış = kırıldı
YAKIN_ATR = 0.25     # sahte bölgeye bundan yakın gerçek bölge varsa sahte atılır (islem_plani.KUME_ATR)
DENEME = 50          # her gerçek temas için en çok bu kadar sahte gün denemesi
N_MIN = 300
FARK_MIN = 0.05
BH_Q = 0.10
BOOT = 2000
TOHUM = 0
DONEM_AD = {"gelistirme": "Geliştirme 2018–2022", "dogrulama": "Doğrulama 2023–2024",
            "son_sinav": "2025 – veri sonu (yalnız bilgi)"}
DON = ("gelistirme", "dogrulama", "son_sinav")
TURLER = ("pivot", "haftalik", "SMA50", "SMA200", "poc", "yuvarlak", "rol")
GRUPLAR = TURLER + ("guclu", "zayif", "tumu")
GRUP_AD = {"pivot": "Tepe/dip", "haftalik": "Haftalık tepe/dip", "SMA50": "50 günlük ortalama",
           "SMA200": "200 günlük ortalama", "poc": "En çok işlem gören fiyat", "yuvarlak": "Yuvarlak sayı",
           "rol": "Kırılan destek", "guclu": "Güçlü bölge", "zayif": "Zayıf bölge", "tumu": "Tümü"}
FIYAT_SUTUN = ("Open", "High", "Low", "Close", "SMA20", "SMA50", "SMA100", "SMA200", "BBu", "BBl", "ATR")
UZAKLIK_DILIM = ((0, 1, "< 1 ATR"), (1, 2, "1–2 ATR"), (2, 4, "2–4 ATR"), (4, np.inf, "≥ 4 ATR"))


def _maske(tur):
    return sum(1 << i for i, k in enumerate(TURLER) if k in tur)


# ---------------------------------------------------------------- harita (panel fonksiyonları, yalnız t'ye kadar)
def harita_gunu(g, car, u, igd_k, igd_u):
    """u günü kapanışındaki panel haritası (yalnız g.iloc[:u+1]). Fiyatlar o günün gerçek ölçeğinde kurulur, düzeltilmiş
    ölçekte döner. igd_k / igd_u: {gün: (alt, ust) düzeltilmiş ölçekte} önceki günlerin ilk güçlü desteği (kırılım için);
    bu fonksiyon u gününün ilk güçlü desteklerini de bu sözlüklere yazar.
    Dönüş: [(alt, ust, tür maskesi, guclu)] fiyata göre sıralı."""
    import islem_plani as P
    from seviyeler import trend_cizgileri
    c = float(car[u])
    x = g.iloc[:u + 1].copy()
    for k in FIYAT_SUTUN:
        if k in x:
            x[k] = x[k] * c
    try:
        tc = trend_cizgileri(x)
    except Exception:
        tc = None
    for prm, sz in ((P.KISA, igd_k), (P.UZUN, igd_u)):
        z = P.ilk_guclu_destek(x, tc, prm)
        sz[u] = None if z is None else (z[0] / c, z[1] / c)
    ok = {k: (None if igd_k.get(u - k) is None else (igd_k[u - k][0] * c, igd_k[u - k][1] * c))
          for k in range(1, P.KIRILIM_GUN + 1) if (u - k) in igd_k}
    ou = {k: (None if igd_u.get(u - k) is None else (igd_u[u - k][0] * c, igd_u[u - k][1] * c))
          for k in range(1, P.KIRILIM_GUN + 1) if (u - k) in igd_u}
    h = P.ortak_harita(x, tc, ok, ou)
    out = [(m["alt"] / c, m["ust"] / c, _maske(m["tur"]), bool(m["guclu"])) for m in h["destekler"] + h["direncler"]]
    return sorted(out, key=lambda z: z[0])


# ---------------------------------------------------------------- tepki kuralı
def tepki_sonucu(H, L, C, t, alt, ust, A, yon, sure=SURE):
    """yon +1 destek, −1 direnç. Sayım t+1'de başlar. Dönüş: (durum, gün) — durum 'tepki' / 'kirildi' / 'sonucsuz';
    aynı gün ikisi de olduysa 'kirildi'. Veri t+sure'ye ulaşmıyorsa (None, None)."""
    if t + sure >= len(C):
        return None, None
    for j in range(t + 1, t + sure + 1):
        if yon > 0:
            kir = C[j] < alt - KIRIK_ATR * A
            tep = H[j] >= ust + TEPKI_ATR * A
        else:
            kir = C[j] > ust + KIRIK_ATR * A
            tep = L[j] <= alt - TEPKI_ATR * A
        if kir:
            return "kirildi", j
        if tep:
            return "tepki", j
    return "sonucsuz", t + sure


def _en_yakin(zon, c, yon):
    """Fiyatı içermeyen en yakın destek (yon +1) ya da direnç (−1) ve onun ötesindeki bir sonraki bölge."""
    if yon > 0:
        z = sorted([b for b in zon if b[1] < c], key=lambda b: -b[1])
    else:
        z = sorted([b for b in zon if b[0] > c], key=lambda b: b[0])
    return (z[0] if z else None), (z[1] if len(z) > 1 else None)


def _donem(t):
    from olcum.dogrulama import donem
    return donem(t)


# ---------------------------------------------------------------- bir hisse
def _sembol(s, son_gun=None):
    import tarayici as TR
    from gostergeler import gostergeler
    from olcum.altyapi import supheli_gunler
    from olcum.veri_duzelt import temiz_veri
    r = temiz_veri(s)
    if r is None:
        return None
    d, carpan, _ = r
    g = gostergeler(d[["Open", "High", "Low", "Close", "Volume"]])
    g = g[g["Close"].notna()]
    if son_gun is not None:
        g = g[g.index <= son_gun]
    n = len(g)
    car = carpan.reindex(g.index).ffill().bfill().to_numpy(float)
    sup = supheli_gunler(g, s)
    ev = evren_maskesi(g.index, s, tarihce()) & (g.index >= OLCUM_BAS)
    H, L, C, O_ = (g[k].to_numpy(float) for k in ("High", "Low", "Close", "Open"))
    A = g["ATR"].to_numpy(float)
    don = np.array([_donem(x) for x in g.index])
    gunler = [t for t in np.flatnonzero(ev) if t - 1 >= TR.MIN_GUN - 1]
    if not gunler:
        return None
    # haritalar: her temas adayı gününün bir önceki günü (u = t − 1); kırılım için 3 gün öncesinin ilk güçlü desteği
    gerek = sorted({t - 1 for t in gunler})
    igd_k, igd_u, har = {}, {}, {}
    bas = max(TR.MIN_GUN - 1, gerek[0] - 3)
    hesap = sorted(set(range(bas, gerek[0])) | set(gerek))
    onceki = None
    for u in hesap:
        if onceki is not None and u - onceki > 1:          # evren boşluğundan sonra: kırılım için 3 gün öncesi
            for w in range(max(onceki + 1, u - 3), u):
                harita_gunu(g, car, w, igd_k, igd_u)
        try:
            har[u] = harita_gunu(g, car, u, igd_k, igd_u)
        except Exception:
            har[u] = None
        onceki = u
    temiz = np.array([t + SURE < n and not sup[t:t + SURE + 1].any() for t in range(n)])

    # 1) gerçek temaslar
    tem = []
    acik = {1: -1, -1: -1}
    for t in gunler:
        zon = har.get(t - 1)
        a = A[t - 1]
        if not zon or not np.isfinite(a) or a <= 0 or not temiz[t]:
            continue
        c = C[t - 1]
        for yon in (1, -1):
            if t <= acik[yon]:
                continue
            b, sonraki = _en_yakin(zon, c, yon)
            if b is None:
                continue
            alt, ust, mk, gu = b
            if (yon > 0 and L[t] > ust) or (yon < 0 and H[t] < alt):
                continue
            durum, j = tepki_sonucu(H, L, C, t, alt, ust, a, yon)
            if durum is None:
                continue
            acik[yon] = j
            uz = ((c - ust) if yon > 0 else (alt - c)) / a
            kay = {"sembol": s, "tarih": g.index[t], "t": int(t), "donem": don[t], "yon": yon, "alt": alt, "ust": ust,
                   "atr": a, "uzaklik": uz, "genislik": (ust - alt) / a, "maske": mk, "guclu": gu, "durum": durum,
                   "sonuc_gun": int(j - t), "sahte": False, "eslesme": -1, "sonraki_ulasti": None}
            if durum == "kirildi" and sonraki is not None and j + SURE < n:
                hedef = sonraki[1] if yon > 0 else sonraki[0]
                pen = slice(j + 1, j + SURE + 1)
                kay["sonraki_ulasti"] = bool(L[pen].min() <= hedef if yon > 0 else H[pen].max() >= hedef)
            tem.append(kay)

    # 2) sahte seviyeler: aynı hisse, aynı dönem, aynı ATR uzaklığı ve genişliği
    rng = np.random.default_rng(TOHUM)
    aday = {}
    for t in gunler:
        zon = har.get(t - 1)
        if zon is not None and temiz[t] and np.isfinite(A[t - 1]) and A[t - 1] > 0:
            aday.setdefault(don[t], []).append(t)
    say = {"deneme": 0, "temas_yok": 0, "yakin_gercek": 0, "kabul": 0, "eslesmesiz": 0}
    sah = []
    for i, r_ in enumerate(tem):
        hav = aday.get(r_["donem"]) or []
        bul = False
        for _ in range(DENEME if hav else 0):
            v = int(hav[rng.integers(len(hav))])
            say["deneme"] += 1
            a, c, zon = A[v - 1], C[v - 1], har[v - 1]
            if r_["yon"] > 0:
                ust = c - r_["uzaklik"] * a
                alt = ust - r_["genislik"] * a
                temas = L[v] <= ust
            else:
                alt = c + r_["uzaklik"] * a
                ust = alt + r_["genislik"] * a
                temas = H[v] >= alt
            if not temas:
                say["temas_yok"] += 1
                continue
            if any(b[0] <= ust + YAKIN_ATR * a and b[1] >= alt - YAKIN_ATR * a for b in zon):
                say["yakin_gercek"] += 1
                continue
            durum, j = tepki_sonucu(H, L, C, v, alt, ust, a, r_["yon"])
            if durum is None:
                continue
            say["kabul"] += 1
            sah.append({**r_, "tarih": g.index[v], "t": v, "alt": alt, "ust": ust, "atr": a, "durum": durum,
                        "sonuc_gun": int(j - v), "sahte": True, "eslesme": i, "eslesme_tarih": r_["tarih"],
                        "sonraki_ulasti": None})
            bul = True
            break
        if not bul:
            say["eslesmesiz"] += 1

    # 3) ulaşma: en yakın destek / direnç, t … t+9 içinde temas
    ula = []
    for t in gunler:
        zon = har.get(t - 1)
        a = A[t - 1]
        if not zon or not np.isfinite(a) or a <= 0 or t + SURE - 1 >= n or sup[t:t + SURE].any():
            continue
        c = C[t - 1]
        for yon in (1, -1):
            b, _ = _en_yakin(zon, c, yon)
            if b is None:
                continue
            uz = ((c - b[1]) if yon > 0 else (b[0] - c)) / a
            pen = slice(t, t + SURE)
            ok = L[pen].min() <= b[1] if yon > 0 else H[pen].max() >= b[0]
            ula.append((don[t], yon, uz, bool(ok)))
    ula = pd.DataFrame(ula, columns=["donem", "yon", "uzaklik", "ulasti"])
    ozet = {"gun": len(gunler), "harita_hata": int(sum(1 for u in gerek if har.get(u) is None)), **say}
    return pd.DataFrame(tem + sah), ula, ozet


# ---------------------------------------------------------------- istatistik
def fark_bootstrap(gercek, gercek_hafta, sahte, sahte_hafta, n=BOOT, tohum=TOHUM, guven=0.90):
    """Tepki oranı farkı (gerçek − sahte), temas haftasına göre kümelenmiş bootstrap. Dönüş: {fark, alt, ust, p}."""
    g, s = np.asarray(gercek, float), np.asarray(sahte, float)
    if len(g) < 5 or len(s) < 5:
        return {"fark": np.nan, "alt": np.nan, "ust": np.nan, "p": np.nan, "kume": 0}
    hafta = pd.Index(pd.unique(np.concatenate([np.asarray(gercek_hafta), np.asarray(sahte_hafta)])))
    ig, is_ = hafta.get_indexer(gercek_hafta), hafta.get_indexer(sahte_hafta)
    K = len(hafta)
    gs, gn = np.bincount(ig, g, K), np.bincount(ig, None, K)
    ss, sn = np.bincount(is_, s, K), np.bincount(is_, None, K)
    sec = np.random.default_rng(tohum).integers(0, K, size=(n, K))
    with np.errstate(invalid="ignore", divide="ignore"):
        fb = gs[sec].sum(1) / gn[sec].sum(1) - ss[sec].sum(1) / sn[sec].sum(1)
    fb = fb[np.isfinite(fb)]
    a = (1 - guven) / 2
    return {"fark": float(g.mean() - s.mean()), "alt": float(np.quantile(fb, a)), "ust": float(np.quantile(fb, 1 - a)),
            "p": float(max((fb <= 0).mean(), 1.0 / n)), "kume": int(K)}


def grup_maskesi(df, grup):
    if grup == "tumu":
        return np.ones(len(df), bool)
    if grup == "guclu":
        return df["guclu"].to_numpy(bool)
    if grup == "zayif":
        return ~df["guclu"].to_numpy(bool)
    b = 1 << TURLER.index(grup)
    return (df["maske"].to_numpy(int) & b) > 0


def olc(tem):
    from olcum.altyapi import bh_duzeltme
    ger, sah = tem[~tem.sahte], tem[tem.sahte]
    ist = {"donem": {}}
    for dn in DON:
        gd, sd = ger[ger.donem == dn], sah[sah.donem == dn]
        satir = {}
        for gr in GRUPLAR:
            mg, ms = grup_maskesi(gd, gr), grup_maskesi(sd, gr)
            r, f = (gd.durum[mg] == "tepki").to_numpy(float), (sd.durum[ms] == "tepki").to_numpy(float)
            wg = pd.DatetimeIndex(gd.tarih[mg]).to_period("W")
            ws = pd.DatetimeIndex(sd.eslesme_tarih[ms]).to_period("W")
            b = fark_bootstrap(r, wg, f, ws)
            yonler = {}
            for yon, ad in ((1, "destek"), (-1, "direnc")):
                gy, sy = gd[mg & (gd.yon == yon).to_numpy()], sd[ms & (sd.yon == yon).to_numpy()]
                yonler[ad] = {"n": int(len(gy)), "oran": float((gy.durum == "tepki").mean()) if len(gy) else None,
                              "sahte_n": int(len(sy)),
                              "sahte_oran": float((sy.durum == "tepki").mean()) if len(sy) else None}
            dur = gd.durum[mg].value_counts(normalize=True).to_dict()
            satir[gr] = {"n": int(mg.sum()), "oran": float(r.mean()) if len(r) else None,
                         "sahte_n": int(ms.sum()), "sahte_oran": float(f.mean()) if len(f) else None,
                         "kirildi": float(dur.get("kirildi", 0.0)), "sonucsuz": float(dur.get("sonucsuz", 0.0)),
                         **b, "yon": yonler}
        ps = [satir[gr]["p"] if np.isfinite(satir[gr]["p"]) else 1.0 for gr in GRUPLAR]
        bh = bh_duzeltme(ps, q=BH_Q)
        for gr, ok in zip(GRUPLAR, bh):
            z = satir[gr]
            z["bh"] = bool(ok)
            z["gecer"] = bool(z["n"] >= N_MIN and np.isfinite(z["fark"]) and z["fark"] >= FARK_MIN
                              and np.isfinite(z["alt"]) and z["alt"] > 0 and ok)
        # kırılınca sıradaki seviye
        k = gd[gd.sonraki_ulasti.notna()]
        ist["donem"][dn] = {"grup": satir, "temas": int(len(gd)), "sahte": int(len(sd)),
                            "sonraki": {"n": int(len(k)), "oran": float(k.sonraki_ulasti.astype(bool).mean()) if len(k) else None}}
    ist["gecen"] = [gr for gr in GRUPLAR if ist["donem"]["gelistirme"]["grup"][gr]["gecer"]
                    and ist["donem"]["dogrulama"]["grup"][gr]["gecer"]]
    ist["gecti"] = bool(ist["gecen"])
    return ist


def ulasma_tablosu(ula):
    out = {}
    for dn in DON:
        u = ula[ula.donem == dn]
        out[dn] = {}
        for yon, ad in ((1, "destek"), (-1, "direnc")):
            for a, b, et in UZAKLIK_DILIM:
                x = u[(u.yon == yon) & (u.uzaklik >= a) & (u.uzaklik < b)]
                out[dn][f"{ad} {et}"] = {"n": int(len(x)), "oran": float(x.ulasti.mean()) if len(x) else None}
    return out


# ---------------------------------------------------------------- rapor
def _y(x, nd=1):
    return "—" if x is None or not np.isfinite(x) else f"%{100 * x:.{nd}f}".replace(".", ",")


def _p(x, nd=1):
    return "—" if x is None or not np.isfinite(x) else f"{100 * x:+.{nd}f}".replace(".", ",")


def _pv(x):
    return "—" if x is None or not np.isfinite(x) else f"{x:.3f}".replace(".", ",")


def _f2(x):
    return f"{x:.2f}".replace(".", ",")


def _s(x):
    return f"{x:,}".replace(",", ".")


def rapor_yaz(ist, ula, ozet, elle):
    L = [f"# RAPOR_34 — Seviyelerin tepki gücü ({datetime.now():%d.%m.%Y})", "",
         f"Ön kayıt: PLAN.md madde 41 (commit {ON_KAYIT}), ölçümden önce. Betik: `{KOMUT}`. Evren: tarihsel likit-{EVREN_N} "
         f"({ozet['hisse']} hisse), düzeltilmiş veri, 2018 – {ozet['son_gun']}. Seviyeler panelin kendi haritası "
         "(`islem_plani.ortak_harita`, v2.1), her gün yalnız o güne kadarki veriyle.", "",
         "**Soru:** Fiyat paneldeki bir seviyeye değince, aynı uzaklıktaki rastgele (sahte) bir seviyeye değdiğinden daha sık "
         "geri dönüyor mu?", "",
         "**Tepki:** temastan sonraki 10 günde (sayım ertesi gün başlar), seviyenin 0,5 ATR ötesinde kapanmadan önce 1 ATR "
         "ters yöne gitmek. Aynı gün ikisi de olursa başarısız.", "",
         f"## Sonuç: {'GEÇTİ — ' + ', '.join(GRUP_AD[g] for g in ist['gecen']) if ist['gecti'] else 'GEÇMEDİ'}", ""]
    if not ist["gecti"]:
        L += ["Hiçbir grup iki dönemde birden şartı geçemedi: **panelin seviyeleri rastgele seviyeden belirgin daha iyi "
              "tepki vermiyor.**", ""]
    L += ["Şart (her grup için): geliştirme ve doğrulamanın ikisinde de ≥ 300 temas, fark ≥ 5 puan, %90 aralığın alt ucu "
          "> 0, BH (q = 0,10) anlamlı.", ""]
    for dn in DON:
        z = ist["donem"][dn]
        L += [f"### {DONEM_AD[dn]}", "", f"Gerçek temas {_s(z['temas'])}, sahte temas {_s(z['sahte'])}.", "",
              "| Grup | Temas | Tepki | Kırıldı | Sonuçsuz | Sahte temas | Sahte tepki | Fark (puan) | %90 aralık | p | BH | Şart |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for gr in GRUPLAR:
            x = z["grup"][gr]
            L.append(f"| {GRUP_AD[gr]} | {_s(x['n'])} | {_y(x['oran'])} | {_y(x['kirildi'])} | {_y(x['sonucsuz'])} | "
                     f"{_s(x['sahte_n'])} | {_y(x['sahte_oran'])} | {_p(x['fark'])} | {_p(x['alt'])} … {_p(x['ust'])} | "
                     f"{_pv(x['p'])} | "
                     f"{'evet' if x['bh'] else 'hayır'} | {('bilgi: şartı karşılardı' if x['gecer'] else 'bilgi') if dn == 'son_sinav' else 'geçer' if x['gecer'] else 'geçmez'} |")
        L += ["", "Yöne göre (bilgi): tepki oranı gerçek / sahte.", "",
              "| Grup | Destek temas | Destek gerçek / sahte | Direnç temas | Direnç gerçek / sahte |", "|---|---|---|---|---|"]
        for gr in GRUPLAR:
            y = z["grup"][gr]["yon"]
            L.append(f"| {GRUP_AD[gr]} | {_s(y['destek']['n'])} | {_y(y['destek']['oran'])} / {_y(y['destek']['sahte_oran'])} | "
                     f"{_s(y['direnc']['n'])} | {_y(y['direnc']['oran'])} / {_y(y['direnc']['sahte_oran'])} |")
        L.append("")
    L += ["## Sahte seviye seçimi", "",
          f"Deneme {_s(ozet['deneme'])}: o gün fiyat sahte seviyeye değmedi {_s(ozet['temas_yok'])}, "
          f"yakınında (0,25 ATR) gerçek bölge olduğu için atıldı {_s(ozet['yakin_gercek'])}, kabul {_s(ozet['kabul'])}.",
          f"Temas olan denemeler içinde yakınında gerçek seviye olduğu için atılanların oranı: "
          f"{_y(ozet['yakin_gercek'] / max(1, ozet['yakin_gercek'] + ozet['kabul']))}. "
          f"Sahtesi bulunamayan gerçek temas: {_s(ozet['eslesmesiz'])}.", "",
          "Not: harita çok yoğun (tepe/dip, ortalamalar, Bollinger, trend çizgisi, yuvarlak sayı, günlük pivot…); bu yüzden "
          "\"yakınında hiç seviye olmayan\" fiyat azdır ve sahte seviyeler haritanın boşluklarından gelir.", "",
          "## Ek (bilgi, şart değil)", "", "**Seviyeye ulaşma:** en yakın destek / direnç sonraki 10 günde görüldü mü.", "",
          "| Uzaklık | " + " | ".join(DONEM_AD[d] for d in DON) + " |", "|---|---|---|---|"]
    for k in ula["gelistirme"]:
        L.append(f"| {k} | " + " | ".join(f"{_y(ula[d][k]['oran'])} (n {_s(ula[d][k]['n'])})" for d in DON) + " |")
    L += ["", "Not: en yakın seviye çoğu gün 1 ATR'den yakın olduğu için ulaşma oranı yüksek görünür; bu seviyenin gücünü "
          "değil, haritanın yoğunluğunu gösterir.", "",
          "**Kırılınca sıradaki seviye:** kırılış gününden sonraki 10 günde aynı haritanın bir sonraki bölgesine ulaşma.", "",
          "| Dönem | Kırılan temas (sonraki bölge var) | Sıradakine ulaştı |", "|---|---|---|"]
    for dn in DON:
        k = ist["donem"][dn]["sonraki"]
        L.append(f"| {DONEM_AD[dn]} | {_s(k['n'])} | {_y(k['oran'])} |")
    L += ["", "Not: harita yoğun olduğu için sıradaki bölge genelde kırılan bölgenin hemen altında (üstünde) durur; bu oran "
          "\"kırılırsa büyük düşüş\" anlamına gelmez, yalnız bir sonraki çizgiye değildiğini söyler.", "",
          "## Ne anlama geliyor", "",
          "Fiyat paneldeki bir seviyeye değince yaklaşık yarı yarıya döndü, yarı yarıya kırdı. Aynı uzaklıktaki rastgele bir "
          "seviyede de oran neredeyse aynı. Destek tarafında küçük bir fark var ama şartı geçecek kadar büyük ve düzenli değil. "
          "2025 – veri sonunda fark büyüdü (güçlü bölge, yuvarlak sayı); bu dönem daha önce görüldüğü için yalnız bilgi, "
          "canlı defterle izlenebilir. Ters ya da beklenmeyen bulgular kurala çevrilmez.", "",
          "## Elle doğrulama", "", elle, "",
          "## Sınırlar", "",
          "- Hayatta kalma yanlılığı azaltıldı (o yılın likit-50'si) ama borsadan çıkmış hisselerin verisi yok.",
          "- Bir bölge birden çok türe girebilir; türler birbirinden bağımsız değildir.",
          "- 2025 – veri sonu daha önceki işlerde görüldü; yalnız bilgi.",
          "- Kırılım tanımı ayrı bir oturumda değişiyorsa bu ölçüm bugünkü (v2.1) tanımla yapıldı.",
          f"- Harita kurulamayan gün: {_s(ozet['harita_hata'])}.", "", "Yatırım tavsiyesi değildir.", ""]
    RAPOR.write_text("\n".join(L), encoding="utf-8")


def elle_ornek(tem):
    """İlk gerçek destek temasını ham veriden yeniden kontrol eder (rapor için metin)."""
    from olcum.veri_duzelt import temiz_veri
    ger = tem[(~tem.sahte) & (tem.yon == 1)].sort_values(["sembol", "t"])
    if not len(ger):
        return "Örnek yok."
    r = ger.iloc[len(ger) // 2]
    d = temiz_veri(r.sembol)[0]
    d = d[d["Close"].notna()]
    i = d.index.get_loc(r.tarih)
    H, L_, C = (d[k].to_numpy(float) for k in ("High", "Low", "Close"))
    durum, j = tepki_sonucu(H, L_, C, i, r.alt, r.ust, r.atr, 1)
    return (f"{r.sembol.replace('.IS', '')} {r.tarih:%d.%m.%Y}: destek bölgesi {_f2(r.alt)}–{_f2(r.ust)}, ATR {_f2(r.atr)} "
            f"(düzeltilmiş fiyat); o gün düşük {_f2(L_[i])} (≤ {_f2(r.ust)}, temas). Tepki eşiği {_f2(r.ust + r.atr)} (yüksek), "
            f"kırılış eşiği {_f2(r.alt - 0.5 * r.atr)} (kapanış). Betik: {r.durum} ({r.sonuc_gun}. gün); ham veriden yeniden "
            f"hesap: {durum} ({j - i}. gün). {'Aynı.' if durum == r.durum else 'FARKLI!'}")


PANEL = KOK / "sonuclar" / "seviye_tepki_panel.json"


def panel_ozeti(tem):
    """Özet'teki dört satır için (PLAN.md 44) aynı temas tablosundan yalnız SAYIM: dönem × güçlü/zayıf × destek/direnç
    başına gerçek ve sahte seviyede tepki ve kırılma oranı, kırılan gerçek seviyede sıradakine ulaşma. Yeni ölçüm değil;
    sahte seviyede 'sıradakine ulaşma' ölçülmedi (None)."""
    out = {"kaynak": "RAPOR_34", "on_kayit": ON_KAYIT, "donem": {}}
    for dn in DON:
        x = tem[tem.donem == dn]
        out["donem"][dn] = {}
        for g in ("guclu", "zayif"):
            for yon, ad in ((1, "destek"), (-1, "direnc")):
                m = grup_maskesi(x, g) & (x["yon"].to_numpy(int) == yon)
                ger, sah = x[m & ~x["sahte"].to_numpy(bool)], x[m & x["sahte"].to_numpy(bool)]
                k = ger[ger.sonraki_ulasti.notna()]
                oran = lambda df, d_: float((df.durum == d_).mean()) if len(df) else None
                out["donem"][dn][f"{g}_{ad}"] = {
                    "n": int(len(ger)), "tepki": oran(ger, "tepki"), "kirildi": oran(ger, "kirildi"),
                    "sahte_n": int(len(sah)), "sahte_tepki": oran(sah, "tepki"), "sahte_kirildi": oran(sah, "kirildi"),
                    "sonraki_n": int(len(k)), "sonraki": float(k.sonraki_ulasti.astype(bool).mean()) if len(k) else None,
                    "sahte_sonraki": None}
    return out


def panel_yaz():
    """Temas tablosundan seviye_tepki_panel.json (ölçüm yeniden çalışmaz)."""
    tem = pd.read_parquet(TEMAS_DOSYA)
    oz = panel_ozeti(tem)
    oz["uretim"] = datetime.now().isoformat(timespec="seconds")
    PANEL.write_text(json.dumps(oz, ensure_ascii=False, indent=1), encoding="utf-8")
    return oz


def main():
    if "--panel" in sys.argv:
        panel_yaz()
        print("yazıldı", PANEL)
        return
    hizli = "--hizli" in sys.argv
    tar = tarihce()
    semboller = sorted(set(tar[tar.sira <= EVREN_N].sembol))
    if hizli:
        semboller = ["BIMAS.IS", "THYAO.IS", "ASELS.IS", "TUPRS.IS", "KCHOL.IS"]
    t0 = datetime.now()
    tems, ulas, oz = [], [], []
    with ProcessPoolExecutor() as ex:
        for s, r in zip(semboller, ex.map(_sembol, semboller)):
            if r is None:
                print(s, "veri yok", flush=True)
                continue
            tems.append(r[0]), ulas.append(r[1]), oz.append(r[2])
            print(s, "tamam", len(r[0]), f"{(datetime.now() - t0).seconds}s", flush=True)
    tem = pd.concat(tems, ignore_index=True)
    ula = pd.concat(ulas, ignore_index=True)
    ozet = {k: int(sum(o[k] for o in oz)) for k in ("gun", "harita_hata", "deneme", "temas_yok", "yakin_gercek", "kabul",
                                                     "eslesmesiz")}
    ozet["hisse"] = len(oz)
    ozet["son_gun"] = f"{tem.tarih.max():%d.%m.%Y}"
    ist = olc(tem)
    ut = ulasma_tablosu(ula)
    for dn in DON:
        print(DONEM_AD[dn], {g: (ist["donem"][dn]["grup"][g]["n"], round(ist["donem"][dn]["grup"][g]["fark"] * 100, 1)
                                 if np.isfinite(ist["donem"][dn]["grup"][g]["fark"]) else None,
                                 ist["donem"][dn]["grup"][g]["gecer"]) for g in GRUPLAR})
    print("GEÇTİ" if ist["gecti"] else "GEÇMEDİ", ist["gecen"], ozet)
    if hizli:
        return
    TEMAS_DOSYA.parent.mkdir(exist_ok=True)
    tem.drop(columns=["eslesme_tarih"], errors="ignore").to_parquet(TEMAS_DOSYA)
    rapor_yaz(ist, ut, ozet, elle_ornek(tem))
    kayit = {"uretim": datetime.now().isoformat(timespec="seconds"), "on_kayit": ON_KAYIT, "gecti": ist["gecti"],
             "gecen": ist["gecen"], "ozet": ozet, "donem": ist["donem"], "ulasma": ut}
    IST.write_text(json.dumps(kayit, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    panel_yaz()
    print("yazıldı", RAPOR, IST, PANEL)


if __name__ == "__main__":
    main()
