"""Tek analiz motoru (SARTNAME.md madde 3-4).

analiz_et(...) tek bir Analiz nesnesi döndürür. Özet, Trader koçu, grafik, anlatım, PDF ve Telegram YALNIZ bu nesneyi okur;
ekran kodu hesap yapmaz. Eski motorlar (trader.analiz, islem_plani, yapi_motoru, ozet.grafik_okuma_*) yalnız "Derin analiz"
bölümünde bilgi olarak kalır, karar için çağrılmaz (tests/test_tek_motor.py).

Bütün eşikler aşağıda sabittir ve sonuca bakılarak seçilmedi; hiçbiri 2025-2026 verisiyle ayarlanmadı. Bu motorun karar
eşikleri YENİDİR ve HENÜZ ÖLÇÜLMEDİ: karar bir kontrol listesidir, kazanç iddiası değildir. Her gün t yalnız t'ye kadarki
veriyle hesaplanır (gelecek görülmez). Streamlit'siz. Yatırım tavsiyesi değildir.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

import piyasa_yapisi as PY

KOK = Path(__file__).resolve().parent
ONBELLEK = KOK / "olcum" / "onbellek"
ONBELLEK_CANLI = KOK / "olcum" / "onbellek_canli"
TAVSIYE_DEGIL = "Yatırım tavsiyesi değildir."
OLCULMEDI = "henüz ölçülmedi"

# ---------------------------------------------------------------- sabitler (ölçümden önce yazıldı, ayar yapılmadı)
GUNLUK_LIMIT = 0.10            # BIST pay piyasası günlük fiyat değişim sınırı (tek ayar; taban riski bundan)
VARSAYILAN_SERMAYE = 100_000.0
VARSAYILAN_RISK = 0.01         # işlem başına sermayenin %1'i
SEVIYE_BAKIS = 250             # seviye adayları: son 250 gün teyitli tepe/dip
SEVIYE_N = 3
BIRLESME_ATR = 1.0             # 1 ATR'den yakın adaylar birleşir
GENISLIK_MAX_ATR = 1.5         # bölge genişliği en çok 1,5 ATR
GENISLIK_MIN_ATR = 0.2
SEVIYE_UZAK = 0.20             # gösterilecek seviyeler fiyattan en çok %20 uzakta
GUCLU_KALITE = 3.0             # "güçlü engel": kalite puanı en az 3
ZK_MIN_ATR = 1.0               # zarar kes girişten en az 1 ATR uzak
ZK_PAY_ATR = 0.25              # zarar kes destek bölgesinin 0,25 ATR altında
RO_MIN = 1.5                   # ilk engele R/Ö en az 1,5
KOVALAMA_ATR = 2.0             # 20 günlük ortalamadan 2 ATR uzak = kovalama
HACIM_GUN = 20
SIKISMA_ORAN = 0.75            # ATR(20) / ATR(100) < 0,75 = sıkışma
GUC_GUCLU, GUC_ZAYIF = 67, 34  # hisse gücü 0-100: ≥67 GÜÇLÜ, <34 ZAYIF
SEKTOR_MIN = 3
BENZER_MIN = 30
HISTEREZIS_ATR = 0.15          # karar sınırına bu kadar yakın fiyat, bir önceki günün kararını korur (madde 7 [7])

YON_AD = {"yukselis": "yükseliş", "dusus": "düşüş", "yatay": "kararsız", None: "okunamadı"}


def _f(x, nd=2):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "—"
    s = f"{x:,.{nd}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def _y(x, nd=1, isaret=True):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "—"
    s = f"{x * 100:+.{nd}f}" if isaret else f"{x * 100:.{nd}f}"
    return "%" + s.replace(".", ",")


def _t(ts):
    return pd.Timestamp(ts).strftime("%d.%m.%Y") if ts is not None else "—"


def fiyat_adimi(p, bist=True):
    from plan import fiyat_adimi as fa
    return fa(float(p), bist)


def yuvarla(p, bist=True, yon=0):
    from plan import _yuvarla
    if p is None or not math.isfinite(p):
        return None
    return _yuvarla(float(p), fiyat_adimi(p, bist), yon)


# ---------------------------------------------------------------- veri
def _oku(dosya):
    try:
        d = pd.read_parquet(dosya)
    except Exception:
        return None
    d.index = pd.to_datetime(d.index)
    if d.index.tz is not None:
        d.index = d.index.tz_localize(None)
    return d[d["Close"].notna()]


def onbellek_yukle(sembol, canli=True):
    """sembol ('TUPRS.IS'). Önce canlı önbellek (olcum/onbellek_canli), yoksa ölçüm önbelleği."""
    ad = sembol.replace("^", "_").replace(".", "_") + "_1d.parquet"
    for k in ((ONBELLEK_CANLI, ONBELLEK) if canli else (ONBELLEK,)):
        if (k / ad).exists():
            d = _oku(k / ad)
            if d is not None and len(d):
                return d
    return None


def bist50():
    try:
        return json.loads((KOK / "bist50.json").read_text(encoding="utf-8"))["semboller"]
    except Exception:
        return []


def evren_yukle(canli=True):
    """BIST 50 (+ ölçüm evreni 31 hisse) önbellekten: {sembol: DataFrame}."""
    from olcum.evren import BIST
    out = {}
    for s in sorted(set(bist50()) | set(BIST)):
        d = onbellek_yukle(s, canli)
        if d is not None and len(d) > 60:
            out[s] = d
    return out


def naif(d):
    """Saat dilimsiz, gün başına normalize indeks (panel verisi tz'li gelebilir)."""
    if d is None or not len(d):
        return d
    idx = pd.DatetimeIndex(d.index)
    if idx.tz is not None:
        idx = idx.tz_localize(None)
    d = d.copy()
    d.index = idx.normalize()
    return d[~d.index.duplicated(keep="last")]


def kes(d, tarih):
    return d if (d is None or tarih is None) else d[d.index <= pd.Timestamp(tarih)]


# ---------------------------------------------------------------- yardımcı seriler
def _atr(d, n=14):
    h, l, c = d["High"], d["Low"], d["Close"]
    pc = c.shift(1)
    tr = pd.concat([h - l, (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1)
    return tr.rolling(n, min_periods=n).mean()


def _getiri(c, gun):
    if len(c) <= gun:
        return None
    a, b = float(c.iloc[-1 - gun]), float(c.iloc[-1])
    return b / a - 1 if a > 0 else None


def _hizala(c, e):
    """Endeks kapanışını hissenin günlerine hizala (eksik günler önceki değerle)."""
    return e.reindex(c.index, method="ffill")


# ---------------------------------------------------------------- a. piyasa
_PIYASA_ONBELLEK = {}


def piyasa(endeks, evren, tarih):
    k = (pd.Timestamp(tarih) if tarih is not None else None, len(evren or {}),
         None if endeks is None else endeks.index[-1])
    if k not in _PIYASA_ONBELLEK:
        _PIYASA_ONBELLEK[k] = _piyasa(endeks, evren, tarih)
    return _PIYASA_ONBELLEK[k]


def _piyasa(endeks, evren, tarih):
    """BIST100 trendi (yeşil/sarı/kırmızı), oynaklık, BIST 50'de 50/200 gün ortalaması üstündeki hisse yüzdesi (bugün ve
    20 gün önce)."""
    out = {"isik": None, "isik_ad": "veri yok", "trend_metin": "Endeks verisi yok.", "oynaklik": None,
           "genislik50": None, "genislik200": None, "genislik50_20": None, "genislik200_20": None, "hisse_sayisi": 0}
    e = kes(endeks, tarih)
    if e is not None and len(e) > 220:
        c = e["Close"]
        s50, s200 = c.rolling(50).mean(), c.rolling(200).mean()
        cc, a50, a200 = float(c.iloc[-1]), float(s50.iloc[-1]), float(s200.iloc[-1])
        egim = float(s200.iloc[-1] / s200.iloc[-21] - 1)
        if cc > a200 and a50 > a200:
            isik = "yesil"
        elif cc < a200 and a50 < a200:
            isik = "kirmizi"
        else:
            isik = "sari"
        atrp = (_atr(e, 20) / c)
        op, med = float(atrp.iloc[-1]), float(atrp.iloc[-252:].median())
        out.update({"isik": isik, "isik_ad": {"yesil": "YEŞİL", "sari": "SARI", "kirmizi": "KIRMIZI"}[isik],
                    "endeks": cc, "sma50": a50, "sma200": a200, "egim200": egim,
                    "oynaklik": op, "oynaklik_medyan": med,
                    "oynaklik_ad": "yüksek" if op > 1.3 * med else "düşük" if op < 0.8 * med else "normal"})
        out["trend_metin"] = (f"BIST100 {_f(cc, 0)}: 200 günlük ortalamanın ({_f(a200, 0)}) "
                              f"{'üstünde' if cc > a200 else 'altında'}, 50 günlük ortalama ({_f(a50, 0)}) "
                              f"{'üstte' if a50 > a200 else 'altta'}. Piyasa ışığı {out['isik_ad']}.")
    if evren:
        u50 = u200 = u50e = u200e = n = 0
        for s, d in evren.items():
            x = kes(d, tarih)
            if x is None or len(x) < 221 or (pd.Timestamp(tarih or x.index[-1]) - x.index[-1]).days > 7:
                continue
            c = x["Close"]
            m50, m200 = c.rolling(50).mean(), c.rolling(200).mean()
            n += 1
            u50 += bool(c.iloc[-1] > m50.iloc[-1])
            u200 += bool(c.iloc[-1] > m200.iloc[-1])
            u50e += bool(c.iloc[-21] > m50.iloc[-21])
            u200e += bool(c.iloc[-21] > m200.iloc[-21])
        if n:
            out.update({"hisse_sayisi": n, "genislik50": u50 / n, "genislik200": u200 / n,
                        "genislik50_20": u50e / n, "genislik200_20": u200e / n})
    return out


# ---------------------------------------------------------------- b. hisse gücü
GUC_PARCA = {"rs1": "1 ay XU100'e göre", "rs3": "3 ay XU100'e göre", "rs6": "6 ay XU100'e göre",
             "rs12": "12 ay XU100'e göre", "konum52": "52 hafta aralığındaki konum", "egim200": "200 gün ortalama eğimi"}


def _guc_ham(d, endeks, tarih):
    x = kes(d, tarih)
    e = kes(endeks, tarih)
    if x is None or e is None or len(x) < 260:
        return None
    c = x["Close"]
    ec = _hizala(c, e["Close"])
    out = {}
    for k, g in (("rs1", 21), ("rs3", 63), ("rs6", 126), ("rs12", 252)):
        a, b = _getiri(c, g), _getiri(ec, g)
        out[k] = None if a is None or b is None else (1 + a) / (1 + b) - 1
    son = c.iloc[-252:]
    lo, hi = float(x["Low"].iloc[-252:].min()), float(x["High"].iloc[-252:].max())
    out["konum52"] = (float(c.iloc[-1]) - lo) / (hi - lo) if hi > lo else None
    m200 = c.rolling(200).mean()
    out["egim200"] = float(m200.iloc[-1] / m200.iloc[-21] - 1) if len(son) and np.isfinite(m200.iloc[-21]) else None
    return out


def ay_sonu(tarih, endeks):
    """t'den önceki ya da t'ye eşit son ay sonu işlem günü (liste her ay yenilenir)."""
    e = kes(endeks, tarih)
    if e is None or not len(e):
        return None
    idx = e.index
    son = idx[-1]
    ay = idx[idx.to_period("M") == son.to_period("M")]
    # ay bitmediyse bir önceki ayın son günü
    onceki = idx[idx.to_period("M") < son.to_period("M")]
    return onceki[-1] if len(onceki) else ay[-1]


_GUC_ONBELLEK = {}


def guc_listesi(evren, endeks, tarih):
    """Ay sonu (t'den önceki son ay sonu) güç listesi: {sembol: {puan, sira, parcalar, yuzdelik}}. Her ay yenilenir."""
    t0 = ay_sonu(tarih, endeks)
    if t0 is None:
        return None, None
    anahtar = (t0, tuple(sorted(evren)))
    if anahtar in _GUC_ONBELLEK:
        return _GUC_ONBELLEK[anahtar], t0
    ham = {s: _guc_ham(d, endeks, t0) for s, d in evren.items()}
    ham = {s: v for s, v in ham.items() if v}
    if not ham:
        return None, t0
    tab = pd.DataFrame(ham).T.astype(float)
    yuz = tab.rank(pct=True)
    puan = (yuz.mean(axis=1, skipna=True) * 100).where(yuz.notna().sum(axis=1) >= 4)
    sira = puan.rank(ascending=False, method="first")
    out = {s: {"puan": float(puan[s]) if pd.notna(puan[s]) else None,
               "sira": int(sira[s]) if pd.notna(sira[s]) else None, "adet": int(puan.notna().sum()),
               "parcalar": {k: (None if pd.isna(tab.loc[s, k]) else float(tab.loc[s, k])) for k in tab.columns},
               "yuzdelik": {k: (None if pd.isna(yuz.loc[s, k]) else float(yuz.loc[s, k])) for k in yuz.columns}}
           for s in tab.index}
    _GUC_ONBELLEK[anahtar] = out
    return out, t0


def hisse_gucu(sembol, d, endeks, evren, tarih):
    ev = dict(evren or {})
    ev.setdefault(sembol, d)
    lst, t0 = guc_listesi(ev, endeks, tarih)
    g = (lst or {}).get(sembol)
    guncel = _guc_ham(d, endeks, tarih) or {}
    if not g or g["puan"] is None:
        return {"puan": None, "etiket": "VERİ YOK", "sira": None, "adet": 0, "liste_tarihi": t0, "parcalar": {},
                "guncel": guncel, "metin": "Hisse gücü için en az 1 yıllık veri ve endeks gerekir."}
    p = g["puan"]
    et = "GÜÇLÜ" if p >= GUC_GUCLU else "ZAYIF" if p < GUC_ZAYIF else "ORTA"
    pr = g["parcalar"]
    metin = (f"Hisse gücü {p:.0f}/100 ({et}); {_t(t0)} ay sonu listesinde {g['adet']} hisse içinde {g['sira']}. "
             f"Parçalar: 1 ay {_y(pr.get('rs1'))}, 3 ay {_y(pr.get('rs3'))}, 6 ay {_y(pr.get('rs6'))}, "
             f"12 ay {_y(pr.get('rs12'))} (XU100'e göre); 52 hafta konumu {_y(pr.get('konum52'), 0, False)}; "
             f"200 gün eğimi {_y(pr.get('egim200'))}.")
    return {"puan": p, "etiket": et, "sira": g["sira"], "adet": g["adet"], "liste_tarihi": t0, "parcalar": pr,
            "yuzdelik": g["yuzdelik"], "guncel": guncel, "metin": metin}


# ---------------------------------------------------------------- c. sektör
def sektor(sembol, d, endeks, evren, tarih):
    from risk.sektor import sektor as sk
    ad = sk(sembol)
    uyeler = [s for s in (evren or {}) if sk(s) == ad and ad != "Diğer"]
    if sembol not in uyeler and ad != "Diğer":
        uyeler.append(sembol)
    out = {"ad": ad, "uyeler": sorted(u.replace(".IS", "") for u in uyeler), "yeterli": len(uyeler) >= SEKTOR_MIN}
    if not out["yeterli"]:
        out["metin"] = (f"Sektör ({ad}): yetersiz veri — listede {len(uyeler)} hisse var, en az {SEKTOR_MIN} gerekir.")
        return out
    x = kes(d, tarih)
    e = kes(endeks, tarih)
    sonuc = {}
    for k, g in (("1a", 21), ("3a", 63)):
        r = [_getiri(kes((evren or {}).get(u, d), tarih)["Close"], g) for u in uyeler]
        r = [v for v in r if v is not None]
        sr = float(np.mean(r)) if r else None
        hr = _getiri(x["Close"], g)
        er = _getiri(_hizala(x["Close"], e["Close"]), g) if e is not None else None
        sonuc[k] = {"sektor": sr, "hisse_sektore": None if hr is None or sr is None else (1 + hr) / (1 + sr) - 1,
                    "sektor_xu100": None if sr is None or er is None else (1 + sr) / (1 + er) - 1}
    out.update(sonuc)
    out["metin"] = (f"Sektör {ad} ({len(uyeler)} hisse): hisse sektörüne göre 1 ay {_y(sonuc['1a']['hisse_sektore'])}, "
                    f"3 ay {_y(sonuc['3a']['hisse_sektore'])}; sektör XU100'e göre 1 ay {_y(sonuc['1a']['sektor_xu100'])}, "
                    f"3 ay {_y(sonuc['3a']['sektor_xu100'])}.")
    return out


# ---------------------------------------------------------------- e. seviyeler
def _rol(x, alt, ust, c):
    """Rol geçmiş kapanıştan. Dönüş: (rol, sinandi, asildi_tarih)."""
    cl, lo, hi = x["Close"].to_numpy(float), x["Low"].to_numpy(float), x["High"].to_numpy(float)
    if alt <= c <= ust:
        return "içinde", None, None
    if ust < c:
        alt_kap = np.where(cl < alt)[0]
        if len(alt_kap) == 0:
            sinandi = bool(np.any((lo <= ust) & (cl >= alt)))
            return ("destek" if sinandi else "destek (sınanmadı)"), sinandi, None
        j = int(alt_kap[-1])
        ustu = np.where(cl[j + 1:] > ust)[0]
        if not len(ustu):
            return "destek (sınanmadı)", False, None
        k = j + 1 + int(ustu[0])                     # bölgenin üstüne çıkılan ilk gün
        sonra = slice(k + 1, len(cl))
        sinandi = bool(np.any(lo[sonra] <= ust))
        return ("destek" if sinandi else "yeni aşıldı, sınanmadı"), sinandi, x.index[k]
    # bölge fiyatın üstünde
    ust_kap = np.where(cl > ust)[0]
    if len(ust_kap) == 0:
        sinandi = bool(np.any((hi >= alt) & (cl <= ust)))
        return ("direnç" if sinandi else "direnç (sınanmadı)"), sinandi, None
    j = int(ust_kap[-1])
    alti = np.where(cl[j + 1:] < alt)[0]
    if not len(alti):
        return "direnç (sınanmadı)", False, None
    k = j + 1 + int(alti[0])
    sinandi = bool(np.any(hi[k + 1:] >= alt))
    return ("direnç" if sinandi else "yeni kırıldı, sınanmadı"), sinandi, x.index[k]


def seviyeler(x, atr, bist=True):
    """Bütün bölgeler (fiyata göre sıralı) + seçilenler. Her bölge: alt, ust, orta, kalite, uyeler [(tarih, fiyat, tür)],
    rol, sinandi, neden, ilk_tarih, son_tarih."""
    from seviyeler import _pivotlar
    y = x.tail(SEVIYE_BAKIS)
    h, l = y["High"].to_numpy(float), y["Low"].to_numpy(float)
    ph, pl = _pivotlar(h, l, SEVIYE_N)
    son_teyit = len(y) - 1 - SEVIYE_N                 # i+n'de bilinir: yalnız teyitli olanlar
    aday = [(y.index[i], float(h[i]), "tepe") for i in ph if i <= son_teyit] + \
           [(y.index[i], float(l[i]), "dip") for i in pl if i <= son_teyit]
    i52h, i52l = int(np.argmax(h)), int(np.argmin(l))
    aday += [(y.index[i52h], float(h[i52h]), "52 hafta en yüksek"), (y.index[i52l], float(l[i52l]), "52 hafta en düşük")]
    aday.sort(key=lambda z: z[1])
    kumeler = []
    for a in aday:
        if kumeler:
            k = kumeler[-1]
            yeni_alt, yeni_ust = min(k[0][1], a[1]), max(k[-1][1], a[1])
            if a[1] - k[-1][1] <= BIRLESME_ATR * atr and yeni_ust - yeni_alt <= GENISLIK_MAX_ATR * atr:
                k.append(a)
                continue
        kumeler.append([a])
    c = float(x["Close"].iloc[-1])
    bolgeler = []
    for k in kumeler:
        fiyatlar = [z[1] for z in k]
        alt, ust = min(fiyatlar), max(fiyatlar)
        if ust - alt < GENISLIK_MIN_ATR * atr:
            m = (alt + ust) / 2
            alt, ust = m - GENISLIK_MIN_ATR * atr / 2, m + GENISLIK_MIN_ATR * atr / 2
        alt, ust = yuvarla(alt, bist, -1), yuvarla(ust, bist, 1)
        tarihler = sorted({z[0] for z in k})
        dokunus = len({(z[0], z[2]) for z in k if z[2] in ("tepe", "dip")})
        yakin = any((x.index[-1] - z[0]).days <= 90 for z in k)
        uc = any("52 hafta" in z[2] for z in k)
        kalite = dokunus + (0.5 if yakin else 0) + (1.0 if uc else 0)
        rol, sinandi, asildi = _rol(x.tail(SEVIYE_BAKIS), alt, ust, c)
        turler = sorted({z[2] for z in k})
        if dokunus:
            neden = (f"{dokunus} kez dönüş noktası ({', '.join(turler)}; "
                     f"{', '.join(_t(t) for t in tarihler[-3:])})")
        else:
            neden = f"{', '.join(turler)} ({', '.join(_t(t) for t in tarihler[-3:])})"
        bolgeler.append({"alt": alt, "ust": ust, "orta": (alt + ust) / 2, "kalite": kalite, "uyeler": k, "rol": rol,
                         "sinandi": sinandi, "asildi_tarih": asildi, "neden": neden, "ilk_tarih": tarihler[0],
                         "son_tarih": tarihler[-1], "guclu": kalite >= GUCLU_KALITE})
    return bolgeler


def sec_seviyeler(bolgeler, c, atr):
    """En çok 2 destek + 2 direnç. Kalite yalnız hangisinin gösterileceğini seçer. İlk güçlü direnç ve ondan önceki
    (atlanan) en yakın direnç her zaman gösterilir."""
    alt_b = [b for b in bolgeler if b["ust"] < c and c - b["ust"] <= SEVIYE_UZAK * c]
    ust_b = [b for b in bolgeler if b["alt"] > c and b["alt"] - c <= SEVIYE_UZAK * c]
    icinde = [b for b in bolgeler if b["alt"] <= c <= b["ust"]]
    destek = sorted(sorted(alt_b, key=lambda b: -b["kalite"])[:2], key=lambda b: -b["ust"])
    ust_b.sort(key=lambda b: b["alt"])
    ilk_guclu = next((b for b in ust_b if b["guclu"]), None)
    atlanan = [b for b in ust_b if ilk_guclu is not None and b["alt"] < ilk_guclu["alt"]]
    if ilk_guclu is not None:
        direnc = ([atlanan[0]] if atlanan else []) + [ilk_guclu]
        if len(direnc) < 2:
            kalan = [b for b in ust_b if b is not ilk_guclu]
            direnc += kalan[:1]
    else:
        direnc = ust_b[:2]
    direnc = sorted(direnc, key=lambda b: b["alt"])
    return {"destekler": destek, "direncler": direnc, "icinde": icinde[0] if icinde else None,
            "ilk_guclu_direnc": ilk_guclu, "atlanan_direncler": atlanan, "tum_ust": ust_b, "tum_alt": alt_b}


# ---------------------------------------------------------------- f. hacim ve oynaklık
def hacim_oynaklik(x, atr):
    c, h, l, o = (float(x[k].iloc[-1]) for k in ("Close", "High", "Low", "Open"))
    v = x["Volume"].astype(float)
    ort = float(v.iloc[-HACIM_GUN - 1:-1].mean()) if len(v) > HACIM_GUN else None
    oran = float(v.iloc[-1] / ort) if ort else None
    rng = h - l
    yer = (c - l) / rng if rng > 0 else None
    a20, a100 = float(_atr(x, 20).iloc[-1]), float(_atr(x, 100).iloc[-1]) if len(x) > 100 else None
    sik = bool(a100 and a20 / a100 < SIKISMA_ORAN)
    s20 = float(x["Close"].rolling(20).mean().iloc[-1])
    uzak = (c - s20) / atr if atr else None
    if oran is not None and oran >= 1.5 and rng < 0.7 * atr:
        cs = "çaba var, sonuç yok: yüksek hacme rağmen dar gün (emilim olabilir)"
    elif oran is not None and oran < 0.7 and rng > 1.3 * atr:
        cs = "çabasız hareket: geniş gün ama düşük hacim (kalıcılığı şüpheli)"
    else:
        cs = "çaba ile sonuç uyumlu"
    out = {"hacim_orani": oran, "caba_sonuc": cs, "kapanis_yeri": yer, "atr": atr, "atr_yuzde": atr / c if c else None,
           "sikisma": sik, "atr20_100": (a20 / a100) if a100 else None, "sma20": s20, "sma20_uzaklik_atr": uzak,
           "kovalama": bool(uzak is not None and uzak > KOVALAMA_ATR)}
    out["metin"] = (f"Hacim 20 günlük ortalamanın {_f(oran, 1)} katı; {cs}. Kapanış günün aralığının "
                    f"{'üst' if (yer or 0) >= 0.66 else 'alt' if (yer or 0) <= 0.33 else 'orta'} kısmında "
                    f"({_y(yer, 0, False)}). Günlük oynaklık (ATR) {_f(atr)} TL = {_y(out['atr_yuzde'], 1, False)}"
                    + ("; fiyat sıkışıyor (oynaklık 100 günlük ortalamanın %75'inin altında)" if sik else "")
                    + (f". KOVALAMA UYARISI: fiyat 20 günlük ortalamanın {_f(uzak, 1)} ATR üstünde." if out["kovalama"]
                       else "."))
    return out


# ---------------------------------------------------------------- i. uyarılar
def uyarilar(x, yapi_g, atr):
    out = []
    ol, _, _ = PY.olaylar(x)
    n = len(x)
    for e in reversed(ol[-6:]):
        if e["yon"] > 0 and e["geri_dondu"] and n - 1 - e["i"] <= 10:
            out.append({"tur": "basarisiz_yukari", "metin": f"Başarısız yukarı kırılım: {_t(e['tarih'])} günü "
                        f"{_f(e['seviye'])} üstünde kapandı, 3 gün içinde altına geri döndü (yukarıda alanlar tuzakta).",
                        "seviye": e["seviye"]})
            break
    for e in reversed(ol[-6:]):
        if e["yon"] < 0 and n - 1 - e["i"] <= 20:
            c = float(x["Close"].iloc[-1])
            hi = float(x["High"].iloc[-3:].max())
            if c < e["seviye"] and hi >= e["seviye"] - 0.5 * atr:
                out.append({"tur": "asagi_geritest", "metin": f"Aşağı kırılım sonrası geri test: {_t(e['tarih'])} günü "
                            f"kırılan {_f(e['seviye'])} seviyesine aşağıdan yaklaşıldı; seviye artık direnç olabilir.",
                            "seviye": e["seviye"]})
            break
    if "Volume" in x and len(x) > 60:
        v = x["Volume"].astype(float)
        obv = (np.sign(x["Close"].diff().fillna(0)) * v).cumsum()
        c = x["Close"]
        son, onc = slice(-20, None), slice(-60, -20)
        if c.iloc[son].max() > c.iloc[onc].max() and obv.iloc[son].max() < obv.iloc[onc].max():
            out.append({"tur": "obv_negatif", "metin": "Negatif OBV uyumsuzluğu: fiyat son 20 günde yeni tepe yaptı "
                        f"({_f(float(c.iloc[son].max()))}) ama hacim dengesi (OBV) önceki tepesini geçemedi."})
    return out


# ---------------------------------------------------------------- g. kurulum
KURULUM_AD = {"geri_cekilme": "geri çekilme", "kirilim": "kırılım", "geri_test": "geri test", "sikisma": "sıkışma",
              "basarisiz_kirilim": "başarısız kırılım", "dususte_tepki": "düşüşte tepki", "yok": "kurulum yok"}
KURULUM_KURAL = {
    "geri_cekilme": "Giriş: yükseliş yapısında fiyat sınanmış desteğe çekilince. Onay: desteğin üstünde yeşil günlük "
                    "kapanış. İptal: destek bölgesinin altında günlük kapanış. Hedef: ilk güçlü direnç.",
    "kirilim": "Giriş: direncin üstünde günlük kapanıştan sonra ertesi gün. Onay: kırılım günü hacim ortalamanın en az "
               "1,2 katı ve kapanış seviyenin üstünde kalıyor. İptal: kırılan seviyenin altında günlük kapanış. Hedef: "
               "bir sonraki güçlü direnç.",
    "geri_test": "Giriş: yeni aşılan seviyeye üstten dönüşte. Onay: seviyeye değip üstünde kapanış. İptal: seviyenin "
                 "altında günlük kapanış. Hedef: son tepe / ilk güçlü direnç.",
    "sikisma": "Giriş: sıkışma aralığının üstünde günlük kapanış. Onay: hacim ortalamanın en az 1,2 katı. İptal: "
               "aralığın altında kapanış. Hedef: ilk güçlü direnç.",
    "basarisiz_kirilim": "Giriş yok. Yukarı kırılım tutunamadı. Fikri bozan: kırılan seviyenin yeniden üstünde kapanış.",
    "dususte_tepki": "Düşüş yapısında tepki: trend tersine olduğu için giriş yalnız CHoCH (son alçalan tepenin üstünde "
                     "günlük kapanış) sonrası. İptal: son dibin altında kapanış.",
    "yok": "Tanımlı bir giriş kurulumu yok: beklenen fiyata gelinmesi beklenir.",
}


def kurulum(x, yg, sv, ho, uy, atr):
    """Son günün kurulumu ve kuralı. yg: günlük vade_durumu. sv: sec_seviyeler çıktısı."""
    c, o = float(x["Close"].iloc[-1]), float(x["Open"].iloc[-1])
    lo = float(x["Low"].iloc[-1])
    yon = yg["yon"]
    ol = yg["son_3"]
    son = ol[-1] if ol else None
    n_gun = (len(x) - 1 - son["i"]) if son else None
    destek = sv["destekler"][0] if sv["destekler"] else None
    if any(u["tur"] == "basarisiz_yukari" for u in uy):
        tur = "basarisiz_kirilim"
    elif son and son["yon"] > 0 and n_gun is not None and n_gun <= 2 and son["gecerli"]:
        tur = "kirilim"
    elif son and son["yon"] > 0 and son["gecerli"] and n_gun is not None and 3 <= n_gun <= 20 \
            and lo <= son["seviye"] + 0.5 * atr:
        tur = "geri_test"
    elif yon == "yukselis" and destek and c - destek["ust"] <= 1.0 * atr:
        tur = "geri_cekilme"
    elif ho["sikisma"]:
        tur = "sikisma"
    elif yon == "dusus":
        tur = "dususte_tepki"
    else:
        tur = "yok"
    onay = False
    if tur == "kirilim":
        onay = bool((son.get("hacim_orani") or 0) >= 1.2 and c > son["seviye"])
    elif tur == "geri_test":
        onay = bool(lo <= son["seviye"] + 0.5 * atr and c > son["seviye"] and c >= o)
    elif tur == "geri_cekilme":
        onay = bool(c > destek["ust"] and c >= o)
    elif tur == "sikisma":
        onay = False
    return {"tur": tur, "ad": KURULUM_AD[tur], "kural": KURULUM_KURAL[tur], "onay": onay,
            "kirilim": son if tur in ("kirilim", "geri_test", "basarisiz_kirilim") else None}


# ---------------------------------------------------------------- h. risk
def risk(x, kr, sv, yg, atr, bist=True, sermaye=VARSAYILAN_SERMAYE, risk_orani=VARSAYILAN_RISK):
    c = float(x["Close"].iloc[-1])
    destek = sv["destekler"][0] if sv["destekler"] else None
    tur = kr["tur"]
    if tur in ("kirilim", "geri_test") and kr["kirilim"]:
        giris = c
        yapisal = kr["kirilim"]["seviye"] - ZK_PAY_ATR * atr
    elif destek is not None:
        giris = c if tur == "geri_cekilme" else min(c, destek["ust"] + 0.25 * atr)
        yapisal = destek["alt"] - ZK_PAY_ATR * atr
    else:
        giris = c
        yapisal = c - 1.5 * atr
    zk_ham = min(yapisal, giris - ZK_MIN_ATR * atr)
    for b in sv["destekler"]:                      # zarar kes bir destek bölgesinin içinde kalmaz
        if b["alt"] <= zk_ham <= b["ust"]:
            zk_ham = b["alt"] - ZK_PAY_ATR * atr
    giris_r = yuvarla(giris, bist)
    zk = yuvarla(zk_ham, bist, -1)
    if giris_r - zk < ZK_MIN_ATR * atr - 1e-9:
        zk = yuvarla(giris_r - ZK_MIN_ATR * atr, bist, -1)
    ust = [b for b in sv["tum_ust"] if b["alt"] > giris_r]
    ilk_guclu = next((b for b in ust if b["guclu"]), None)
    atlanan = [b for b in ust if ilk_guclu is not None and b["alt"] < ilk_guclu["alt"]]
    ilk_engel = ust[0] if ust else None
    hedef = yuvarla(ilk_guclu["alt"], bist, -1) if ilk_guclu else None
    r = giris_r - zk
    ro = (hedef - giris_r) / r if hedef is not None and r > 0 else None
    ro_ilk = (yuvarla(ilk_engel["alt"], bist, -1) - giris_r) / r if ilk_engel is not None and r > 0 else None
    en_fazla = None
    if hedef is not None:
        en_fazla = yuvarla((hedef + RO_MIN * zk) / (1 + RO_MIN), bist, -1)   # R/Ö tam 1,5 olan giriş
    lot = int(math.floor(sermaye * risk_orani / r)) if r > 0 else 0
    taban = yuvarla(c * (1 - GUNLUK_LIMIT), bist, 1)
    tavan = yuvarla(c * (1 + GUNLUK_LIMIT), bist, -1)
    taban_kayip = (giris_r - taban) * lot if lot else 0.0
    out = {"giris": giris_r, "zarar_kes": zk, "hedef": hedef, "ro": ro, "ro_ilk_engel": ro_ilk,
           "ilk_engel": ilk_engel, "ilk_guclu": ilk_guclu, "atlanan": atlanan, "en_fazla": en_fazla, "lot": lot,
           "risk_tl": r * lot, "sermaye": sermaye, "risk_orani": risk_orani, "taban": taban, "tavan": tavan,
           "taban_kayip": taban_kayip, "gunluk_limit": GUNLUK_LIMIT, "zk_atr": r / atr if atr else None,
           "fiyat_adimi": fiyat_adimi(giris_r, bist)}
    at = ("; araya giren daha zayıf direnç: " + ", ".join(f"{_f(b['alt'])}–{_f(b['ust'])}" for b in atlanan)
          + f" (bu dirence R/Ö {_f(ro_ilk, 1)})") if atlanan else ""
    out["metin"] = (f"Giriş {_f(giris_r)}, zarar kes {_f(zk)} ({_f(out['zk_atr'], 1)} ATR), ilk güçlü engel "
                    f"{_f(hedef) if hedef else 'yok (üstte güçlü direnç yok)'}; R/Ö {_f(ro, 1)}{at}. "
                    + (f"En fazla {_f(en_fazla)} TL'den girilirse R/Ö 1,5 kalır. " if en_fazla else "")
                    + f"{_f(sermaye, 0)} TL sermaye ve %{risk_orani * 100:.0f} riskle {lot} lot (risk {_f(r * lot, 0)} TL). "
                    + f"Günlük limit %{GUNLUK_LIMIT * 100:.0f}: taban {_f(taban)}; tabana kadar açılışta düşüş "
                      f"{_f(taban_kayip, 0)} TL kayıp demek (zarar kes boşlukta çalışmayabilir).")
    return out


# ---------------------------------------------------------------- j. benzer durumlar
_SERI_ONBELLEK = {}


def _durum_serisi(sembol, d, endeks):
    """Her gün için benzerlik anahtarı + 5/20 gün sonraki XU100'e göre getiri."""
    k = (sembol, d.index[-1], len(d))
    if k in _SERI_ONBELLEK:
        return _SERI_ONBELLEK[k]
    c = d["Close"]
    ec = _hizala(c, endeks["Close"])
    ys = PY.yapi_serisi(d)
    s200 = c.rolling(200).mean()
    rs = (c / c.shift(63)) / (ec / ec.shift(63)) - 1
    a = _atr(d)
    uzak = (c - c.rolling(20).mean()) / a
    anahtar = pd.DataFrame({"yon": ys, "ust200": c > s200, "rs_poz": rs > 0, "kov": uzak > KOVALAMA_ATR}, index=d.index)
    gelecek = {g: (c.shift(-g) / c) / (ec.shift(-g) / ec) - 1 for g in (5, 20)}
    out = (anahtar, gelecek, s200.notna() & rs.notna())
    _SERI_ONBELLEK[k] = out
    return out


def benzer_durumlar(sembol, d, endeks, evren, tarih):
    """Aynı günlük yapı yönü + 200 gün ortalamasına göre aynı taraf + 3 ay XU100'e göre aynı işaret + aynı kovalama
    durumu olan geçmiş günler (bütün evren, yalnız t-20'den önce biten pencereler). 30'dan azsa "örnek yetersiz"."""
    x = kes(d, tarih)
    e = kes(endeks, tarih)
    if x is None or e is None or len(x) < 260:
        return {"sayi": 0, "yeterli": False, "metin": "Benzer durumlar: veri yetersiz."}
    a0, _, _ = _durum_serisi(sembol, x, e)
    bugun = a0.iloc[-1]
    t = x.index[-1]
    r5, r20, h20 = [], [], []
    for s, ds in {**(evren or {}), sembol: d}.items():
        xs = kes(ds, t)                       # yalnız t'ye kadarki veri: ileri getiriler t'yi geçemez (NaN olur)
        if xs is None or len(xs) < 260 or (t - xs.index[-1]).days > 7:
            continue
        a, g, ok = _durum_serisi(s, xs, e)
        m = (ok & (a["yon"] == bugun["yon"]) & (a["ust200"] == bugun["ust200"]) & (a["rs_poz"] == bugun["rs_poz"])
             & (a["kov"] == bugun["kov"])).fillna(False).to_numpy(bool)
        r5.extend(g[5][m].dropna().tolist())
        r20.extend(g[20][m].dropna().tolist())
        h20.extend(g[20][ok.to_numpy(bool)].dropna().iloc[::5].tolist())
    if len(r20) < BENZER_MIN:
        return {"sayi": len(r20), "yeterli": False,
                "metin": f"Benzer durumlar: {len(r20)} örnek — örnek yetersiz (en az {BENZER_MIN} gerekir)."}
    r5, r20 = np.array(r5), np.array(r20)
    out = {"sayi": int(len(r20)), "yeterli": True, "medyan5": float(np.median(r5)), "medyan20": float(np.median(r20)),
           "kazanma20": float(np.mean(r20 > 0)), "kotu10_20": float(np.percentile(r20, 10)),
           "rastgele_medyan20": float(np.median(h20)) if h20 else None}
    out["rastgele_fark20"] = out["medyan20"] - (out["rastgele_medyan20"] or 0)
    out["metin"] = (f"Benzer durumlar ({out['sayi']} gün, {len(evren or {})} hisse, yapı {YON_AD.get(bugun['yon'])}, 200 gün ortalamasının "
                    f"{'üstü' if bugun['ust200'] else 'altı'}, 3 ay XU100'e göre {'güçlü' if bugun['rs_poz'] else 'zayıf'}): "
                    f"XU100'e göre 5 gün sonra medyan {_y(out['medyan5'])}, 20 gün sonra {_y(out['medyan20'])}; "
                    f"kazanma oranı {_y(out['kazanma20'], 0, False)}; en kötü %10 {_y(out['kotu10_20'])}; rastgele güne "
                    f"göre fark {_y(out['rastgele_fark20'])}. Geçmiş, geleceği garanti etmez.")
    return out


# ---------------------------------------------------------------- k. bağlam
def baglam(sembol, x, info=None, haber=None, etken=None):
    info = info or {}
    out = {}
    from datetime import datetime, timezone

    def _ts(k):
        v = info.get(k)
        try:
            return datetime.fromtimestamp(int(v), tz=timezone.utc).date() if v else None
        except Exception:
            return None
    bil, tem = _ts("earningsTimestamp") or _ts("earningsTimestampStart"), _ts("exDividendDate")
    out["bilanco"] = bil
    out["temettu"] = tem
    tepki = None
    son_bil = _ts("mostRecentQuarter")
    if son_bil is not None:
        ix = x.index.searchsorted(pd.Timestamp(son_bil))
        c = x["Close"].to_numpy(float)
        if ix < len(c) - 1 and ix > 0:
            tepki = {g: (c[min(ix + g, len(c) - 1)] / c[ix - 1] - 1) for g in (1, 5, 20) if ix + g < len(c)}
    out["bilanco_tepki"] = tepki
    out["haber"] = haber
    out["etken"] = etken
    parca = [f"Bilanço tarihi: {bil.strftime('%d.%m.%Y') if bil else 'veri yok'}",
             f"temettü: {tem.strftime('%d.%m.%Y') if tem else 'veri yok'}"]
    parca.append("son bilanço tepkisi: " + (", ".join(f"{g} gün {_y(v)}" for g, v in tepki.items()) if tepki else "veri yok"))
    parca.append(f"haber: {haber if haber else 'veri yok'}")
    parca.append(f"sektör etkeni: {etken if etken else ('rafineri marjı — veri yok' if 'TUPRS' in sembol else 'veri yok')}")
    out["metin"] = "; ".join(parca) + "."
    return out


# ---------------------------------------------------------------- derin analiz (bilgi)
def derin(x):
    from gostergeler import macd, rsi
    c = x["Close"]
    r = float(rsi(c).iloc[-1])
    m, s, _ = macd(c)
    return {"rsi": r, "macd": float(m.iloc[-1]), "macd_sinyal": float(s.iloc[-1]),
            "metin": f"RSI(14) {_f(r, 0)}, MACD {_f(float(m.iloc[-1]))} / sinyal {_f(float(s.iloc[-1]))}. "
                     "Bunlar yalnız bilgidir; karar bunlara bakmaz (eşikleri bu motorda henüz ölçülmedi)."}


# ---------------------------------------------------------------- 4. karar
PLAN_TESTI = {
    "kirilim": "Bu kurulum yeni tanım, henüz ölçülmedi; benzer eski plan türü (kırılımda al) RAPOR_28'de GEÇMEDİ.",
    "geri_cekilme": "Bu kurulum yeni tanım, henüz ölçülmedi; benzer eski plan türü (şu olursa al) RAPOR_28'de GEÇMEDİ.",
    "geri_test": "Bu kurulum yeni tanım, henüz ölçülmedi; benzer eski yapı kuralı RAPOR_33'te karar verilemedi.",
    "sikisma": "Bu kurulum yeni tanım, henüz ölçülmedi.",
    "dususte_tepki": "Bu kurulum yeni tanım, henüz ölçülmedi.",
    "basarisiz_kirilim": "Uyarı kuralı yeni tanım, henüz ölçülmedi.",
    "yok": "Plan türü yok.",
}


def karar(guc, pz, yapi, sv, ho, kr, rk, uy, onceki=None, atr=None):
    """Hisse: GÜÇLÜ/ORTA/ZAYIF. Giriş: ŞARTLAR TAMAM / BEKLE / UZAK DUR. Yasaklar: piyasa kırmızı, ilk engele R/Ö < 1,5,
    destek sınanmamış → ŞARTLAR TAMAM çıkamaz. BEKLE her zaman beklenen fiyatla yazılır."""
    hisse = guc.get("etiket") if guc.get("puan") is not None else "ORTA"
    hisse = "ORTA" if hisse == "VERİ YOK" else hisse
    yg, yh = yapi["gunluk"], yapi["haftalik"]
    nedenler, engeller = [], []
    tur = kr["tur"]
    destek = sv["destekler"][0] if sv["destekler"] else None
    # yasaklar
    if pz.get("isik") == "kirmizi":
        engeller.append(("piyasa", "Piyasa ışığı KIRMIZI (BIST100 200 günlük ortalamanın altında)."))
    if rk["ro"] is None or rk["ro"] < RO_MIN:
        engeller.append(("ro", f"İlk güçlü engele R/Ö {_f(rk['ro'], 1)} (en az 1,5 gerekir)."))
    if rk["ro_ilk_engel"] is not None and rk["ro_ilk_engel"] < RO_MIN and rk["atlanan"]:
        engeller.append(("ro_ara", f"Araya giren dirence R/Ö {_f(rk['ro_ilk_engel'], 1)}: önce o direnç geçilmeli."))
    sinanmis = tur in ("kirilim",) or (tur == "geri_test") or bool(destek and destek["sinandi"] and destek["rol"] == "destek")
    if tur in ("kirilim", "geri_test"):
        sinanmis = tur == "geri_test" and kr["onay"]
        if tur == "kirilim":
            engeller.append(("sinanmadi", "Kırılan seviye henüz geri test edilmedi (sınanmadı)."))
    if tur == "yok":
        engeller.append(("kurulum", "Tanımlı bir giriş kurulumu yok."))
    elif not sinanmis and tur != "kirilim":
        engeller.append(("sinanmadi", "Altındaki destek henüz sınanmadı."))
    if ho["kovalama"]:
        engeller.append(("kovalama", "Fiyat 20 günlük ortalamadan 2 ATR'den fazla uzak (kovalama)."))
    if not kr["onay"] and tur != "yok":
        engeller.append(("onay", f"{kr['ad'].capitalize()} için onay henüz yok."))
    if rk["en_fazla"] is not None and rk["giris"] > rk["en_fazla"]:
        engeller.append(("fiyat", f"Planlanan giriş {_f(rk['giris'])}; R/Ö 1,5 için en fazla {_f(rk['en_fazla'])} olmalı."))
    uzak = (tur == "basarisiz_kirilim" or (yg["yon"] == "dusus" and yh["yon"] == "dusus")
            or hisse == "ZAYIF" and pz.get("isik") == "kirmizi")
    if uzak:
        giris = "UZAK DUR"
        if tur == "basarisiz_kirilim":
            nedenler.append("Yukarı kırılım tutunamadı (başarısız kırılım).")
        if yg["yon"] == "dusus" and yh["yon"] == "dusus":
            nedenler.append("Günlük ve haftalık yapı düşüşte.")
        if hisse == "ZAYIF" and pz.get("isik") == "kirmizi":
            nedenler.append("Zayıf hisse ve kırmızı piyasa.")
    elif not engeller and tur in ("geri_cekilme", "geri_test", "kirilim"):
        giris = "ŞARTLAR TAMAM"
        nedenler.append(f"{kr['ad'].capitalize()} onaylandı, R/Ö {_f(rk['ro'], 1)}, piyasa {pz.get('isik_ad')}.")
    else:
        giris = "BEKLE"
        nedenler += [m for _, m in engeller] or ["Tanımlı kurulum yok."]
    # histerezis (madde 7 [7]): karar sınırına çok yakın fiyatta dünkü karar korunur
    if onceki and atr and onceki.get("giris") != giris and giris != "UZAK DUR" and onceki.get("giris") != "UZAK DUR":
        sinirlar = [v for v in (rk.get("en_fazla"),) if v is not None]
        if any(abs(rk["giris"] - s) <= HISTEREZIS_ATR * atr for s in sinirlar):
            giris = onceki["giris"]
            nedenler.append("Fiyat karar sınırına çok yakın: dünkü karar korundu.")
    # beklenen fiyat
    beklenen = None
    if giris == "BEKLE":
        adaylar = []
        kodlar = {k for k, _ in engeller}
        if "fiyat" in kodlar or "ro" in kodlar:
            if rk["en_fazla"] is not None:
                adaylar.append((rk["en_fazla"], f"{_f(rk['en_fazla'])} ve altı (R/Ö 1,5 sağlanır)"))
        if "sinanmadi" in kodlar or "onay" in kodlar or "kovalama" in kodlar:
            if tur in ("kirilim", "geri_test") and kr["kirilim"]:
                p = yuvarla(kr["kirilim"]["seviye"] + 0.25 * atr, True)
                adaylar.append((p, f"{_f(p)} (kırılan seviyeye geri test)"))
            elif destek is not None:
                p = min(rk["giris"], rk["en_fazla"]) if rk["en_fazla"] is not None else rk["giris"]
                adaylar.append((p, f"{_f(p)} (destek bölgesine dönüş ve üstünde kapanış)"))
        if not adaylar and yg.get("tetik_yukari"):
            p = yg["tetik_yukari"]
            adaylar.append((p, f"{_f(p)} üstünde günlük kapanış (yapı kırılımı)"))
        if not adaylar and destek is not None:
            p = yuvarla(destek["ust"], True)
            adaylar.append((p, f"{_f(p)} (destek)"))
        if not adaylar:
            p = rk["giris"]
            adaylar.append((p, f"{_f(p)}"))
        beklenen = min(adaylar, key=lambda z: z[0])
    yanlis_yer = hisse == "GÜÇLÜ" and giris != "ŞARTLAR TAMAM"
    # iptal: kısa vade günlük kapanış (zarar kes), uzun vade haftalık kapanış (haftalık yapıyı bozan fiyat)
    iptal_kisa = rk["zarar_kes"]
    iptal_uzun = yh.get("bozan_fiyat") if yh.get("bozan_yon") == "alti" else yh.get("tetik_asagi")
    return {"hisse": hisse, "giris": giris, "yanlis_yer": yanlis_yer,
            "etiket": "Güçlü hisse, yanlış yer" if yanlis_yer else None,
            "nedenler": nedenler, "engeller": [m for _, m in engeller],
            "beklenen_fiyat": beklenen[0] if beklenen else None, "beklenen_metin": beklenen[1] if beklenen else None,
            "iptal_kisa": iptal_kisa, "iptal_kisa_metin": f"Kısa vade iptal: {_f(iptal_kisa)} altında günlük kapanış.",
            "iptal_uzun": iptal_uzun,
            "iptal_uzun_metin": (f"Uzun vade iptal: {_f(iptal_uzun)} altında haftalık kapanış." if iptal_uzun else
                                 "Uzun vade iptal: haftalık grafikte altta teyitli dip yok."),
            "plan_testi": PLAN_TESTI.get(tur, "henüz ölçülmedi")}


# ---------------------------------------------------------------- Analiz nesnesi
@dataclass
class Analiz:
    sembol: str
    tarih: pd.Timestamp
    fiyat: float
    atr: float
    piyasa: dict
    guc: dict
    sektor: dict
    yapi: dict
    seviyeler: dict
    hacim: dict
    kurulum: dict
    risk: dict
    uyarilar: list
    benzer: dict
    baglam: dict
    karar: dict
    derin: dict
    anlatim: list = field(default_factory=list)
    ozet: str = ""
    tavsiye_notu: str = TAVSIYE_DEGIL

    def kisa(self):
        """Ekranlar arası karşılaştırma için sayılar (karne [2])."""
        r, k = self.risk, self.karar
        return {"yon_g": self.yapi["gunluk"]["yon"], "yon_h": self.yapi["haftalik"]["yon"],
                "destek": [round(b["ust"], 4) for b in self.seviyeler["destekler"]],
                "direnc": [round(b["alt"], 4) for b in self.seviyeler["direncler"]],
                "zarar_kes": r["zarar_kes"], "hedef": r["hedef"], "ro": None if r["ro"] is None else round(r["ro"], 2),
                "hisse": k["hisse"], "giris": k["giris"], "beklenen": k["beklenen_fiyat"],
                "iptal_kisa": k["iptal_kisa"], "iptal_uzun": k["iptal_uzun"]}


def analiz_et(sembol, d, endeks=None, evren=None, tarih=None, info=None, haber=None, etken=None,
              sermaye=VARSAYILAN_SERMAYE, risk_orani=VARSAYILAN_RISK, onceki=None, benzer=True):
    """Tek giriş noktası. d: günlük OHLCV (yalnız kapanmış günler). tarih verilirse o güne kadar kesilir (geçmiş analiz)."""
    import anlatim_motoru as AM
    d = naif(d)
    x = kes(d, tarih)
    if x is None or len(x) < 120:
        return None
    t = x.index[-1]
    endeks = naif(endeks if endeks is not None else onbellek_yukle("XU100.IS"))
    bist = sembol.endswith(".IS")
    atr = float(_atr(x).iloc[-1])
    c = float(x["Close"].iloc[-1])
    pz = piyasa(endeks, evren, t)
    gc = hisse_gucu(sembol, x, endeks, evren, t)
    sk = sektor(sembol, x, endeks, evren, t)
    yp = {"gunluk": PY.vade_durumu(x, "gunluk"), "haftalik": PY.vade_durumu(x, "haftalik")}
    yp["grafik"] = PY.grafik_olaylari(x, 3)
    bl = seviyeler(x, atr, bist)
    sv = sec_seviyeler(bl, c, atr)
    sv["hepsi"] = bl
    ho = hacim_oynaklik(x, atr)
    uy = uyarilar(x, yp["gunluk"], atr)
    kr = kurulum(x, yp["gunluk"], sv, ho, uy, atr)
    rk = risk(x, kr, sv, yp["gunluk"], atr, bist, sermaye, risk_orani)
    bz = benzer_durumlar(sembol, x, endeks, evren, t) if benzer else {"sayi": 0, "yeterli": False,
                                                                          "metin": "Benzer durumlar hesaplanmadı."}
    bg = baglam(sembol, x, info, haber, etken)
    kd = karar(gc, pz, yp, sv, ho, kr, rk, uy, onceki, atr)
    a = Analiz(sembol=sembol, tarih=t, fiyat=c, atr=atr, piyasa=pz, guc=gc, sektor=sk, yapi=yp, seviyeler=sv, hacim=ho,
               kurulum=kr, risk=rk, uyarilar=uy, benzer=bz, baglam=bg, karar=kd, derin=derin(x))
    a.anlatim = AM.anlatim(a)
    a.ozet = AM.tek_cumle(a)
    return a


def gunluk_seri(sembol, d, endeks, evren, gunler, benzer=False):
    """Geçmiş günler için ardışık analiz (önceki günün kararı histerezise girer). Karne ve canlı defter kullanır."""
    out, onceki = [], None
    for t in gunler:
        a = analiz_et(sembol, d, endeks, evren, tarih=t, onceki=onceki, benzer=benzer)
        if a is None:
            continue
        out.append(a)
        onceki = a.karar
    return out
