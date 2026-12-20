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
SEVIYE_BAKIS = 250             # en eski aday: son 250 gün (120 günden eskisi yalnız haftalık tepe/dip ise)
GUNLUK_BAKIS = 120             # günlük tepe/dip adayları son 120 gün
SEVIYE_N = 3
TEPKI_ATR, TEPKI_GUN = 1.0, 5  # gerçek dönüş: sonraki 5 günde ters yönde en az 1 ATR
BIRLESME_ATR = 0.5             # komşu dönüşler arası en çok 0,5 ATR ise aynı seviye
GENISLIK_MAX_ATR = 0.6         # bölge genişliği en çok 0,6 ATR
UZAK_ATR, UZAK_ORAN = 3.0, 0.10  # gösterilen seviye fiyattan en çok min(3 ATR, %10) uzakta
GERI_MAX_ATR = 1.5             # geri çekilme alımı en çok 1,5 ATR aşağıda
BANT_MAX_ATR = 0.5             # alım bandı en çok 0,5 ATR geniş
KIRILIM_HACIM = 1.2            # kırılım onayı: hacim 20 günlük ortalamanın en az 1,2 katı
GUC_MIN_HISSE = 20             # güç listesi 20'den az hisseyle hesaplanmaz ("VERİ YOK")
UZUN_UZAK = 0.15               # uzun vade iptali fiyattan %15'ten uzaksa "plan için çok uzak"
BAYAT_GUN = 5                  # son mum endeksten 5 takvim gününden eskiyse veri bayat
ZK_MIN_ATR = 1.0               # zarar kes girişten en az 1 ATR uzak
ZK_PAY_ATR = 0.25              # zarar kes destek bölgesinin 0,25 ATR altında
PAY_DAR_ATR = 0.25            # giriş ile en yüksek giriş arası bundan azsa "giriş payı çok dar" yazılır (yalnız uyarı)
RO_MIN = 1.5                   # ilk güçlü dirence masraf sonrası (net) kazanç/zarar oranı en az 1,5
KOVALAMA_ATR = 2.0             # 20 günlük ortalamadan 2 ATR uzak = kovalama
HACIM_GUN = 20
SIKISMA_ORAN = 0.75            # ATR(20) / ATR(100) < 0,75 = sıkışma
GUC_GUCLU, GUC_ZAYIF = 67, 34  # hisse gücü 0-100: ≥67 GÜÇLÜ, <34 ZAYIF
SEKTOR_MIN = 3
BENZER_MIN = 30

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
    if not any(z in s for z in "123456789"):                          # yuvarlanınca sıfır: '%-0,0' yazılmaz
        s = s.lstrip("+-")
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
    """Güç listesinin evreni önbellekten: {sembol: DataFrame}. Canlı kullanımda yalnız BIST 50 (site, tarayıcı, akşam görevi ve
    hisse sayfası aynı listeyi kullansın); ölçümde (canli=False) ölçüm evreninin 31 hissesi de eklenir."""
    from olcum.evren import BIST
    out = {}
    for s in sorted(set(bist50()) | (set() if canli else set(BIST))):
        d = onbellek_yukle(s, canli)
        if d is not None and len(d) > 60:
            out[s] = d
    return out


_EVREN = None


def evren_ayarla(ev):
    """Panel BIST 50'yi toplu indirdiyse (sitede önbellek yok) varsayılan evren o olur. None: önbellekten yeniden okunur."""
    global _EVREN
    _EVREN = ev or None


def _iz(evren, endeks):
    """Veri değişince önbellek de değişsin: son günler ve son kapanışların toplamı."""
    return (len(evren or {}), round(sum(float(d["Close"].iloc[-1]) for d in (evren or {}).values()), 4),
            None if endeks is None else (endeks.index[-1], float(endeks["Close"].iloc[-1])))


def _evren_varsayilan():
    global _EVREN
    if _EVREN is None:
        _EVREN = evren_yukle()
    return _EVREN


def veri_durumu(x, endeks, tarih=None, not_=None):
    """Veri eksik ya da bayatsa neden metni (karar üretilmez). Geçmiş analizde (tarih verilmiş) endeks aynı güne kesilir."""
    son = x.index[-1]
    e = kes(endeks, tarih)
    neden = not_
    if neden is None and (e is None or len(e) < 221):
        neden = "endeks (BIST100) verisi yok ya da çok kısa"
    if neden is None and (e.index[-1] - son).days > BAYAT_GUN:
        neden = f"hissenin son verisi {_t(son)}, endeksinki {_t(e.index[-1])}: veri bayat"
    if neden is None and (son - e.index[-1]).days > BAYAT_GUN:
        neden = f"endeksin son verisi {_t(e.index[-1])}: piyasa durumu bilinmiyor"
    if neden is None and not np.isfinite(x[["Open", "High", "Low", "Close"]].iloc[-1].to_numpy(float)).all():
        neden = "son günün fiyatı eksik"
    return {"neden": neden, "yeterli": neden is None, "son_tarih": son}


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


def kurusla(d):
    """Fiyatlar kuruşa yuvarlanır (1 TL altında 4 hane). Yahoo temettüye göre düzeltilmiş fiyatı her indirişte 0,0001 TL'ye kadar
    farklı verir; yuvarlanmazsa aynı gün iki ekranda farklı seviye ve iptal çıkıyordu (BIMAS 18.12.2026: 369,25 ve 375,50)."""
    if d is None or not len(d):
        return d
    d = d.copy()
    for k in ("Open", "High", "Low", "Close"):
        v = d[k].to_numpy(float)
        d[k] = np.where(np.abs(v) < 1, np.round(v, 4), np.round(v, 2))
    return d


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
    k = (pd.Timestamp(tarih) if tarih is not None else None, _iz(evren, endeks))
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
        # Bugün sayfası ve tarayıcıyla aynı ışık (trader_kurulum.piyasa_serisi; tests/test_ekranlar_ayni.py eşitliği denetler)
        if cc > a50 and a50 > float(s50.iloc[-11]):
            isik = "yesil"
        else:
            isik = "sari" if cc > a200 else "kirmizi"
        atrp = (_atr(e, 20) / c)
        op, med = float(atrp.iloc[-1]), float(atrp.iloc[-252:].median())
        out.update({"isik": isik, "isik_ad": {"yesil": "YEŞİL", "sari": "SARI", "kirmizi": "KIRMIZI"}[isik],
                    "endeks": cc, "sma50": a50, "sma200": a200, "egim200": egim,
                    "oynaklik": op, "oynaklik_medyan": med,
                    "oynaklik_ad": "yüksek" if op > 1.3 * med else "düşük" if op < 0.8 * med else "normal"})
        out["trend_metin"] = (f"BIST100 {_f(cc, 0)}: 200 günlük ortalamanın ({_f(a200, 0)}) "
                              f"{'üstünde' if cc > a200 else 'altında'}, 50 günlük ortalama ({_f(a50, 0)}) "
                              f"200 günlüğün {'üstünde' if a50 > a200 else 'altında'}. Piyasa ışığı {out['isik_ad']}.")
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
    anahtar = (t0, tuple(sorted(evren)), _iz(evren, endeks))
    if anahtar in _GUC_ONBELLEK:
        return _GUC_ONBELLEK[anahtar], t0
    ham = {s: _guc_ham(d, endeks, t0) for s, d in evren.items()}
    ham = {s: v for s, v in ham.items() if v}
    if len(ham) < GUC_MIN_HISSE:                  # az hisseyle yüzdelik uydurma olur (tek hisse = sahte 100 puan)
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
                "guncel": guncel, "metin": f"Hisse gücü: VERİ YOK (en az {GUC_MIN_HISSE} hissenin 1 yıllık verisi ve endeks gerekir)."}
    p = g["puan"]
    et = "GÜÇLÜ" if p >= GUC_GUCLU else "ZAYIF" if p < GUC_ZAYIF else "ORTA"
    pr = g["parcalar"]
    metin = (f"Hisse gücü {p:.0f}/100 ({et}); {_t(t0)} ay sonu listesinde {g['adet']} hisse içinde {g['sira']}. "
             f"{_t(t0)} itibarıyla: 1 ay {_y(pr.get('rs1'))}, 3 ay {_y(pr.get('rs3'))}, 6 ay {_y(pr.get('rs6'))}, "
             f"12 ay {_y(pr.get('rs12'))} (XU100'e göre); 52 hafta konumu {_y(pr.get('konum52'), 0, False)}; "
             f"200 gün eğimi {_y(pr.get('egim200'))}. Bugün itibarıyla (XU100'e göre): 1 ay {_y(guncel.get('rs1'))}, "
             f"3 ay {_y(guncel.get('rs3'))}.")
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
    out["metin"] = (f"Sektör {ad} ({len(uyeler)} hisse), bugün itibarıyla: hisse sektörüne göre 1 ay {_y(sonuc['1a']['hisse_sektore'])}, "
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


def donusler(x):
    """Gerçek dönüşler: teyitli günlük tepe/dip (n=3) ve sonraki 5 günde ters yönde en az 1 ATR hareket. Tepki oluşana
    kadar aday değildir (gelecek görülmez). Son 120 gün; daha eskisi (en çok 250 gün) yalnız tamamlanmış haftalık grafikte
    de tepe/dip ise. Dönüş: [{tarih, fiyat, tur ('tepe'|'dip'), haftalik}]."""
    from seviyeler import _pivotlar
    y = x.tail(SEVIYE_BAKIS)
    h, l = y["High"].to_numpy(float), y["Low"].to_numpy(float)
    a = _atr(x).tail(len(y)).to_numpy(float)
    n = len(y)

    def tepki(i, tur):
        hh, ll = h[i + 1:i + 1 + TEPKI_GUN], l[i + 1:i + 1 + TEPKI_GUN]
        if not len(hh) or not np.isfinite(a[i]):
            return False
        return bool((h[i] - ll.min() if tur == "tepe" else hh.max() - l[i]) >= TEPKI_ATR * a[i])

    ph, pl = _pivotlar(h, l, SEVIYE_N)               # i+n. günde bilinir: yalnız teyitli olanlar döner
    adaylar = {("tepe", int(i)) for i in PY._tekille(ph, h, SEVIYE_N)} | {("dip", int(i)) for i in PY._tekille(pl, l, SEVIYE_N)}
    w = PY.haftalik_veri(y)                           # yalnız tamamlanmış haftalar
    haftalik = set()
    if len(w) > 2 * PY.HAFTA_N:
        yer = y.index.searchsorted(w.index)           # haftanın son işlem günü
        wh, wl = _pivotlar(w["High"].to_numpy(float), w["Low"].to_numpy(float), PY.HAFTA_N)
        for tur, liste in (("tepe", wh), ("dip", wl)):
            for j in liste:
                b0, b1 = (int(yer[j - 1]) + 1 if j else 0), int(yer[j]) + 1
                dilim = h[b0:b1] if tur == "tepe" else l[b0:b1]
                haftalik.add((tur, b0 + int(np.argmax(dilim) if tur == "tepe" else np.argmin(dilim))))
    out = []
    for tur, i in sorted(adaylar | haftalik, key=lambda z: z[1]):
        hf = (tur, i) in haftalik
        if (hf or i >= n - GUNLUK_BAKIS) and tepki(i, tur):
            out.append({"tarih": y.index[i], "fiyat": float(h[i] if tur == "tepe" else l[i]), "tur": tur, "haftalik": hf})
    return out


def _gun_ay(t, bugun):
    t = pd.Timestamp(t)
    return f"{t:%d.%m}" if t.year == pd.Timestamp(bugun).year else f"{t:%d.%m.%Y}"


def _donus_metni(tarihler, haftalik, bugun):
    g = [_gun_ay(t, bugun) for t in tarihler]
    s = g[-1] if len(g) == 1 else ", ".join(g[:-1]) + " ve " + g[-1]
    return f"{len(g)} kez döndü: {s}" + (" (haftalık grafikte de dönüş)" if haftalik else "")


def seviyeler(x, atr, bist=True):
    """Bütün bölgeler (fiyat sırasıyla). Küme: komşu dönüşler arası en çok 0,5 ATR, toplam genişlik en çok 0,6 ATR. Ana çizgi
    = dönüşlerin medyanı. Tek dönüşlü seviye tek çizgidir. Güçlü = en az 2 ayrı dönüş ya da haftalık dönüş."""
    kumeler = []
    sinirla = lambda k: (yuvarla(min(z["fiyat"] for z in k), bist, -1), yuvarla(max(z["fiyat"] for z in k), bist, 1))
    for z in sorted(donusler(x), key=lambda z: z["fiyat"]):
        if kumeler:
            alt, ust = sinirla(kumeler[-1] + [z])
            if z["fiyat"] - kumeler[-1][-1]["fiyat"] <= BIRLESME_ATR * atr and ust - alt <= GENISLIK_MAX_ATR * atr:
                kumeler[-1].append(z)
                continue
        kumeler.append([z])
    c, bugun = float(x["Close"].iloc[-1]), x.index[-1]
    bolgeler = []
    for k in kumeler:
        ana = yuvarla(float(np.median([z["fiyat"] for z in k])), bist)
        alt, ust = (ana, ana) if len(k) == 1 else sinirla(k)
        tarihler = sorted({z["tarih"] for z in k})
        hf = any(z["haftalik"] for z in k)
        rol, sinandi, asildi = _rol(x.tail(SEVIYE_BAKIS), alt, ust, c)
        bolgeler.append({"alt": alt, "ust": ust, "ana": ana, "orta": ana, "uyeler": k, "donus": len(tarihler),
                         "haftalik": hf, "guclu": len(tarihler) >= 2 or hf, "rol": rol, "sinandi": sinandi,
                         "asildi_tarih": asildi, "neden": _donus_metni(tarihler, hf, bugun), "tarihler": tarihler,
                         "ilk_tarih": tarihler[0], "son_tarih": tarihler[-1]})
    return bolgeler


def uzaklik_siniri(c, atr):
    """Gösterilecek seviyeler için en çok uzaklık: 3 ATR ya da fiyatın %10'u, hangisi yakınsa."""
    return min(UZAK_ATR * atr, UZAK_ORAN * c)


def sec_seviyeler(bolgeler, c, atr, ortalama=None):
    """Fiyata EN YAKIN en çok 2 güçlü destek + 2 güçlü direnç, uzaklık sınırı içinde. Sınırın dışındakiler 'uzak', tek
    dönüşlüler 'zayif' diye ayrı tutulur. ortalama: {50: fiyat, 200: fiyat} → hareketli destek/direnç."""
    sinir = uzaklik_siniri(c, atr)
    yakin = lambda b: abs(b["ana"] - c) <= sinir
    uzk = lambda b: abs(b["ana"] - c)
    alt_b = sorted((b for b in bolgeler if b["ust"] < c), key=uzk)
    ust_b = sorted((b for b in bolgeler if b["alt"] > c), key=uzk)
    icinde = next((b for b in bolgeler if b["alt"] <= c <= b["ust"]), None)
    guclu = lambda l: [b for b in l if b["guclu"]]
    ilk = lambda l: l[0] if l else None
    hareketli = []
    for gun, p in (ortalama or {}).items():
        if p is not None and math.isfinite(p) and abs(p - c) <= sinir:
            hareketli.append({"gun": gun, "fiyat": float(p), "yon": "destek" if p < c else "direnç"})
    return {"destekler": [b for b in guclu(alt_b) if yakin(b)][:2], "direncler": [b for b in guclu(ust_b) if yakin(b)][:2],
            "icinde": icinde, "ilk_guclu_direnc": ilk(guclu(ust_b)), "tum_ust": ust_b, "tum_alt": alt_b, "sinir": sinir,
            "zayif_destek": ilk([b for b in alt_b if not b["guclu"] and yakin(b)]),
            "zayif_direnc": ilk([b for b in ust_b if not b["guclu"] and yakin(b)]),
            "uzak_destek": ilk([b for b in guclu(alt_b) if not yakin(b)]),
            "uzak_direnc": ilk([b for b in guclu(ust_b) if not yakin(b)]), "hareketli": hareketli}


def buyuk_bas(m):
    """İlk harfi Türkçe kurala göre büyütür (i → İ)."""
    return {"i": "İ", "ı": "I"}.get(m[0], m[0].upper()) + m[1:] if m else m


def araligi(b):
    """'358,00 (356,00–360,25)' ya da tek çizgide '347,75'."""
    return _f(b["ana"]) + ("" if b["alt"] == b["ust"] else f" ({_f(b['alt'])}–{_f(b['ust'])})")


# ---------------------------------------------------------------- e2. alım yeri: iki kapı
def net_ro(giris, zarar_kes, hedef, bist=True):
    """Masraf sonrası kazanç/zarar oranı: her yönde %0,15 komisyon + 1 fiyat adımı (olcum/maliyet.py)."""
    from olcum.maliyet import KOMISYON
    al = (giris + fiyat_adimi(giris, bist)) * (1 + KOMISYON)
    sat = lambda p: (p - fiyat_adimi(p, bist)) * (1 - KOMISYON)
    r = al - sat(zarar_kes)
    return (sat(hedef) - al) / r if r > 0 else None


def en_fazla_giris(zarar_kes, hedef, bist=True):
    """Net oranın 1,5 kaldığı en yüksek giriş fiyatı. Yalnız üst sınırdır, alım yeri değildir."""
    p = yuvarla((hedef + RO_MIN * zarar_kes) / (1 + RO_MIN), bist, -1)
    while p > zarar_kes and (net_ro(p, zarar_kes, hedef, bist) or 0) < RO_MIN:
        p = yuvarla(p - fiyat_adimi(p, bist) * 0.999, bist, -1)
    return p if p > zarar_kes else None


def _zarar_kes(yapi_alt, giris, atr, bist):
    """Yapının 0,25 ATR altı ve girişten en az 1 ATR (hangisi aşağıdaysa), fiyat adımına aşağı yuvarlı."""
    return yuvarla(min(yapi_alt - ZK_PAY_ATR * atr, giris - ZK_MIN_ATR * atr), bist, -1)


def _kapi_hesap(b, giris, guclu_b, atr, bist):
    """Bir bölgeye dayanan girişin zarar kesi, hedefi (üstteki ilk güçlü direncin alt ucu) ve net oranı."""
    zk = _zarar_kes(b["alt"], giris, atr, bist)
    hb = next((z for z in guclu_b if z["alt"] > giris and z is not b), None)
    if hb is None:
        return {"zarar_kes": zk, "hedef": None, "hedef_bolge": None, "net_ro": None, "brut_ro": None, "en_fazla": None}
    hedef = yuvarla(hb["alt"], bist, -1)
    ef = en_fazla_giris(zk, hedef, bist)
    return {"zarar_kes": zk, "hedef": hedef, "hedef_bolge": hb, "net_ro": net_ro(giris, zk, hedef, bist),
            "brut_ro": (hedef - giris) / (giris - zk), "en_fazla": ef,
            "pay_dar": ef is not None and ef - giris < PAY_DAR_ATR * atr}


def _kapi(ad, b=None, **k):
    """Kapı sözlüğü. Uygun değilse giriş fiyatı YAZILMAZ (hiçbir ekran uydurma fiyat gösteremez). kod: nedenin türü (yok /
    denenmedi / uzak / hedefsiz / dar / hacimsiz), kod_bolge: nedenin sözünü ettiği seviye. Başka cümleler yazıya değil koda bakar."""
    out = {"ad": ad, "uygun": False, "onay": False, "dayanak": b is not None, "giris": None, "alt": None, "ust": None,
           "zarar_kes": None, "hedef": None, "hedef_bolge": None, "net_ro": None, "brut_ro": None, "en_fazla": None,
           "bolge": b, "neden": "", "kural": "", "kod": None, "kod_bolge": b, "pay_dar": False}
    out.update(k)
    if not out["uygun"]:
        out.update(giris=None, zarar_kes=None, hedef=None, en_fazla=None)
    return out


def _geri_kapisi(x, sv, atr, guclu_b, bist):
    o, l, c = (float(x[k].iloc[-1]) for k in ("Open", "Low", "Close"))
    ad = "geri_cekilme"
    guclu_alt = [b for b in sv["tum_alt"] if b["guclu"]]
    b = next((z for z in guclu_alt if z["sinandi"] and z["rol"] == "destek"), None)
    ilk = guclu_alt[0] if guclu_alt else None
    uzak = lambda z: c - z["ana"] > GERI_MAX_ATR * atr
    if ilk is None:
        return _kapi(ad, kod="yok", neden="aşağıda fiyatın en az iki kez döndüğü bir destek yok")
    if ilk is not b:                                                   # en yakın güçlü seviye henüz sınanmamış
        if uzak(ilk):
            b = ilk
        elif b is None or uzak(b):
            return _kapi(ad, kod="denenmedi", kod_bolge=ilk, neden=f"{_f(ilk['ana'])} üstüne çıkıldı ama destek olarak henüz denenmedi")
    if uzak(b):
        return _kapi(ad, kod="uzak", kod_bolge=b, neden=f"ilk güçlü {'destek' if b['rol'] == 'destek' else 'seviye'} {_f(b['ana'])} fiyattan %{_f((c - b['ana']) / c * 100, 1)} aşağıda, alım için çok uzak")
    ust = b["ust"]
    alt = max(b["alt"], yuvarla(ust - BANT_MAX_ATR * atr, bist, 1))     # bant en çok 0,5 ATR
    onay = bool(l <= ust and c > ust and c > o)                        # banda değdi, üstünde yeşil kapandı
    giris = yuvarla(c, bist) if onay else ust
    h = _kapi_hesap(b, giris, guclu_b, atr, bist)
    kural = (f"Geri çekilme: {_f(alt)}–{_f(ust)} arasına" if alt < ust else f"Geri çekilme: {_f(ust)} fiyatına") + \
        " inip orada yeşil (açılışın üstünde) kapanış"
    if h["hedef"] is None:
        return _kapi(ad, b, onay=onay, kod="hedefsiz", neden=f"{_f(b['ana'])} desteğinin üstünde güçlü direnç yok: hedef hesaplanamıyor")
    if h["net_ro"] < RO_MIN and b is not ilk:
        return _kapi(ad, kod="denenmedi", kod_bolge=ilk, neden=f"{_f(ilk['ana'])} üstüne çıkıldı ama destek olarak henüz denenmedi")
    if h["net_ro"] < RO_MIN:
        return _kapi(ad, b, onay=onay, net_ro=h["net_ro"], brut_ro=h["brut_ro"],
                     kod="dar", neden=(f"{_f(giris)} girişte kazanç yeri dar: hedef {_f(h['hedef'])}, bu alım için zarar kes {_f(h['zarar_kes'])}; masraf sonrası kazanç/zarar oranı "
                            f"{_f(h['net_ro'], 1)} (en az 1,5 gerekir)"))
    return _kapi(ad, b, uygun=True, onay=onay, giris=giris, alt=alt, ust=ust, kural=kural, **h)


def _kirilim_kapisi(x, sv, atr, guclu_b, hacim_orani, bist):
    ad = "kirilim"
    c, once = float(x["Close"].iloc[-1]), float(x["Close"].iloc[-2])
    hacimli = (hacim_orani or 0) >= KIRILIM_HACIM
    kural = lambda p: f"Kırılım: {_f(p)} üstünde günlük kapanış ve işlem hacmi 20 günlük ortalamanın en az 1,2 katı"
    nedenler = []
    bugun = next((b for b in reversed(guclu_b) if once <= b["ust"] < c), None)          # bugün aşılan en üst güçlü seviye
    if bugun is not None and hacimli:
        h = _kapi_hesap(bugun, yuvarla(c, bist), guclu_b, atr, bist)
        if h["hedef"] is None:
            nedenler.append((f"{_f(bugun['ust'])} bugün aşıldı ama üstte güçlü direnç yok: hedef hesaplanamıyor", "hedefsiz", bugun))
        elif h["net_ro"] >= RO_MIN:
            return _kapi(ad, bugun, uygun=True, onay=True, giris=yuvarla(c, bist), alt=bugun["ust"], ust=yuvarla(c, bist),
                         kural=kural(bugun["ust"]) + " (bugün gerçekleşti)", **h)
        else:
            nedenler.append((f"{_f(bugun['ust'])} bugün aşıldı ama hemen üstte {araligi(h['hedef_bolge'])} direnci var", "dar", bugun))
    elif bugun is not None:
        nedenler.append((f"{_f(bugun['ust'])} bugün aşıldı ama hacim yetersiz ({_f(hacim_orani, 1)} kat, en az 1,2 gerekir)",
                         "hacimsiz", bugun))
    adaylar = [b for b in guclu_b if b["ust"] >= c and (b is sv["icinde"] or abs(b["ana"] - c) <= sv["sinir"])]
    ilk = None
    for b in adaylar:
        h = _kapi_hesap(b, b["ust"], guclu_b, atr, bist)
        if h["hedef"] is None:
            nedenler.append((f"{_f(b['ust'])} üstünde güçlü direnç yok: hedef hesaplanamıyor", "hedefsiz", b))
        elif h["net_ro"] >= RO_MIN:
            return _kapi(ad, b, uygun=True, giris=b["ust"], alt=b["ust"], ust=b["ust"], kural=kural(b["ust"]), **h)
        else:
            ilk = ilk or h
            nedenler.append((f"{_f(b['ust'])} aşılsa da sıradaki direnç {araligi(h['hedef_bolge'])} yakın, kazanç yeri dar", "dar", b))
    yazi, kod, kb = nedenler[0] if nedenler else ("yukarıda yakında fiyatın en az iki kez döndüğü bir direnç yok", "yok", None)
    return _kapi(ad, adaylar[0] if adaylar else bugun, net_ro=ilk["net_ro"] if ilk else None, onay=bool(bugun is not None and hacimli),
                 neden=yazi, kod=kod, kod_bolge=kb)


YOK_METNI = "Şu an ne aşağıda ne yukarıda uygun alım yeri var"


def kapilar(x, sv, atr, ho, bist=True):
    """Alım yeri yalnız buradan çıkar: geri çekilme kapısı ve kırılım kapısı. Uygun değilse nedeni yazılır, fiyat verilmez.
    'aktif': onaylı kapı, yoksa fiyata en yakın uygun kapı, yoksa None."""
    c = float(x["Close"].iloc[-1])
    hepsi = sv["tum_alt"] + ([sv["icinde"]] if sv["icinde"] else []) + sv["tum_ust"]
    guclu_b = sorted((b for b in hepsi if b["guclu"]), key=lambda b: b["ana"])
    g = _geri_kapisi(x, sv, atr, guclu_b, bist)
    k = _kirilim_kapisi(x, sv, atr, guclu_b, ho.get("hacim_orani"), bist)
    uygun = sorted((z for z in (g, k) if z["uygun"]), key=lambda z: (not z["onay"], abs(z["giris"] - c)))
    metin = None if uygun else f"{YOK_METNI}. Geri çekilmede: {g['neden']}. Kırılımda: {k['neden']}."
    return {"geri_cekilme": g, "kirilim": k, "aktif": uygun[0] if uygun else None, "uygunlar": uygun, "metin": metin}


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
        cs = "yüksek hacme rağmen günün en yüksek ve en düşük fiyatı birbirine yakın"
    elif oran is not None and oran < 0.7 and rng > 1.3 * atr:
        cs = "fiyat çok oynadı ama hacim düşük (hareketin kalıcılığı şüpheli)"
    else:
        cs = "günün fiyat hareketi bu hacme göre olağan"
    out = {"hacim_orani": oran, "caba_sonuc": cs, "kapanis_yeri": yer, "atr": atr, "atr_yuzde": atr / c if c else None,
           "sikisma": sik, "atr20_100": (a20 / a100) if a100 else None, "sma20": s20, "sma20_uzaklik_atr": uzak,
           "kovalama": bool(uzak is not None and uzak > KOVALAMA_ATR)}
    out["metin"] = (f"Hacim 20 günlük ortalamanın {_f(oran, 1)} katı; {cs}. Kapanış günün aralığının "
                    f"{'üst' if (yer or 0) >= 0.6 else 'alt' if (yer or 0) <= 0.4 else 'orta'} kısmında "
                    f"({_y(yer, 0, False)}). Günlük oynaklık (ATR) {_f(atr)} TL = {_y(out['atr_yuzde'], 1, False)}"
                    + ("; fiyat sıkışıyor (oynaklık 100 günlük ortalamanın %75'inin altında)" if sik else "")
                    + (f". KOVALAMA UYARISI: fiyat 20 günlük ortalamanın {_f(uzak, 1)} ATR üstünde." if out["kovalama"]
                       else "."))
    return out


# ---------------------------------------------------------------- i. uyarılar
def _seviye_tutunamadi(x, bolgeler):
    """Son 3 günde güçlü bir seviyenin üstünde ilk kez kapanıp bugün bandın altına dönen hisse. Yalnız bilgidir, kararı değiştirmez:
    kararın UZAK DUR şartı son teyitli tepenin kırılıp tutunamamasıdır (basarisiz_yukari); bu geniş tanım ölçülmedi."""
    c = x["Close"].to_numpy(float)
    en = None
    for b in bolgeler:
        if not b["guclu"] or b["alt"] <= c[-1]:
            continue
        j = next((j for j in range(len(c) - 2, max(len(c) - 5, 0), -1) if c[j - 1] <= b["ust"] < c[j]), None)
        if j is not None and (en is None or b["ana"] < en[0]["ana"]):
            en = (b, j)
    if en is None:
        return None
    b, j = en
    return {"tur": "seviye_tutunamadi", "seviye": b["ust"], "metin": f"{_f(b['ana'])} seviyesinde tutunamadı: {_t(x.index[j])} günü "
            f"{_f(b['ust'])} üstünde kapandı, {_t(x.index[-1])} günü {_f(b['alt'])} altına döndü. Bu uyarı kararı tek başına değiştirmez "
            "(UZAK DUR için son tepenin kırılıp tutunamaması gerekir)."}


def uyarilar(x, yapi_g, atr, bolgeler=()):
    out = []
    ol, _, _ = PY.olaylar(x)
    n = len(x)
    for e in reversed(ol[-6:]):
        if e["yon"] > 0 and e["geri_dondu"] and n - 1 - e["i"] <= 10:
            out.append({"tur": "basarisiz_yukari", "metin": f"Başarısız yukarı kırılım: {_t(e['tarih'])} günü "
                        f"{_f(e['seviye'])} üstünde kapandı, {_t(next(x.index[j] for j in range(e['i'] + 1, n) if x['Close'].iloc[j] < e['seviye']))} günü altına "
                        "geri döndü (o gün alanlar zararda kalmış olabilir).",
                        "seviye": e["seviye"]})
            break
    if not out and (z := _seviye_tutunamadi(x, bolgeler)):
        out.append(z)
    for e in reversed(ol[-6:]):
        if e["yon"] < 0 and n - 1 - e["i"] <= 20:
            c = float(x["Close"].iloc[-1])
            # Geri test: kırılımdan SONRAKİ bir gün (son 3 gün içinde) fiyat seviyeye alttan yükselerek yaklaşmış olmalı.
            # Kırılım gününün kendisi ya da düşüşün sürdüğü gün geri test değildir.
            kp, hg = x["Close"].to_numpy(float), x["High"].to_numpy(float)
            yaklasti = any(kp[j - 1] < e["seviye"] and hg[j] > kp[j - 1] and hg[j] >= e["seviye"] - 0.5 * atr
                           for j in range(max(e["i"] + 1, n - 3), n))
            if c < e["seviye"] and yaklasti:
                out.append({"tur": "asagi_geritest", "metin": f"Aşağı kırılım sonrası geri test: {_t(e['tarih'])} günü "
                            f"kırılan {_f(e['seviye'])} seviyesine aşağıdan yaklaşıldı; üstünde kapanış gelmezse direnç olarak çalışmış olur.",
                            "seviye": e["seviye"]})
            break
    if "Volume" in x and len(x) > 60:
        v = x["Volume"].astype(float)
        obv = (np.sign(x["Close"].diff().fillna(0)) * v).cumsum()
        c = x["Close"]
        son, onc = slice(-20, None), slice(-60, -20)
        if c.iloc[son].max() > c.iloc[onc].max() and obv.iloc[son].max() < obv.iloc[onc].max():
            out.append({"tur": "obv_negatif", "metin": "Negatif OBV uyumsuzluğu: son 20 günün en yüksek kapanışı önceki 40 günü aştı "
                        f"({_f(float(c.iloc[son].max()))}) ama hacim dengesi (OBV) önceki tepesini geçemedi; yükselişi hacim desteklemiyor olabilir."})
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
    "yok": "Tanımlı bir kurulum yok.",
}


def kurulum(x, yg, sv, ho, uy, atr):
    """Son günün kurulumu (durumun adı) ve genel kuralı. Alım yeri buradan değil, yalnız kapılardan (kapilar) çıkar."""
    c, o = float(x["Close"].iloc[-1]), float(x["Open"].iloc[-1])
    lo = float(x["Low"].iloc[-1])
    yon = yg["yon"]
    ol = yg["son_3"]
    son = ol[-1] if ol else None
    n_gun = (len(x) - 1 - son["i"]) if son else None
    destek = sv["destekler"][0] if sv["destekler"] else None
    aktif = sv["kapilar"]["aktif"]
    if any(u["tur"] == "basarisiz_yukari" for u in uy):
        tur = "basarisiz_kirilim"
    elif aktif is not None and aktif["onay"]:             # alım bugün bir kapıdan onaylandı: durumun adı o kapıdır
        tur = aktif["ad"]
    elif son and son["yon"] > 0 and n_gun is not None and n_gun <= 2 and son["gecerli"]:
        tur = "kirilim"
    elif son and son["yon"] > 0 and son["gecerli"] and n_gun is not None and 3 <= n_gun <= 20 \
            and lo <= son["seviye"] + 0.5 * atr:
        tur = "geri_test"
    elif yon == "yukselis" and destek and c - destek["ust"] <= GERI_MAX_ATR * atr:
        tur = "geri_cekilme"
    elif ho["sikisma"]:
        tur = "sikisma"
    elif yon == "dusus":
        tur = "dususte_tepki"
    else:
        tur = "yok"
    onay = False
    if aktif is not None and aktif["onay"] and tur == aktif["ad"]:
        onay = True
    elif tur == "kirilim":
        onay = bool((son.get("hacim_orani") or 0) >= 1.2 and c > son["seviye"])
    elif tur == "geri_test":
        onay = bool(lo <= son["seviye"] + 0.5 * atr and c > son["seviye"] and c >= o)
    elif tur == "geri_cekilme":
        onay = sv["kapilar"]["geri_cekilme"]["onay"]
    elif tur == "sikisma":
        onay = False
    return {"tur": tur, "ad": KURULUM_AD[tur], "kural": KURULUM_KURAL[tur], "onay": onay,
            "kirilim": son if tur in ("kirilim", "geri_test", "basarisiz_kirilim") else None}


# ---------------------------------------------------------------- h. risk ve iptal
def iptaller(x, sv, yg, yh, atr, bist=True):
    """Kısa vade iptali (günlük kapanış) ve uzun vade iptali (haftalık kapanış). İkisi de fiyatın altındadır; kısa iptal
    uzun iptalin altında olamaz.
    Kısa: geri çekilme kapısı uygunsa ya da kapı bugün onaylandıysa kapının zarar kesi; değilse en yakın güçlü desteğin 0,25
    ATR altı; o da yoksa son teyitli günlük dip; o da yoksa fiyatın 1,5 ATR altı. Her durumda fiyattan en az 1 ATR uzak."""
    c = float(x["Close"].iloc[-1])
    g, ak = sv["kapilar"]["geri_cekilme"], sv["kapilar"]["aktif"]
    destek = sv["destekler"][0] if sv["destekler"] else None
    dip = yg.get("tetik_asagi")
    if ak is not None and ak["onay"]:
        kisa, neden = ak["zarar_kes"], f"{_f(ak['bolge']['ana'])} seviyesinin altı"
    elif g["uygun"]:
        kisa, neden = g["zarar_kes"], f"{_f(g['bolge']['ana'])} seviyesinin altı"
    elif destek is not None:
        kisa, neden = _zarar_kes(destek["alt"], c, atr, bist), f"{_f(destek['ana'])} seviyesinin altı"
    elif dip is not None and dip < c and c - dip <= sv["sinir"]:
        kisa, neden = _zarar_kes(dip, c, atr, bist), f"son dibin ({_f(dip)}) altı"
    else:
        kisa, neden = yuvarla(c - 1.5 * atr, bist, -1), "yakında dip ya da destek yok; hissenin 1,5 günlük olağan hareketi kadar altı"
    if "seviyesinin altı" in neden and destek is not None and kisa < yuvarla(destek["alt"] - ZK_PAY_ATR * atr, bist, -1):
        neden += "; fiyata çok yakın olmasın diye en az bir günlük olağan hareket kadar aşağıda"
    tetik = yh.get("tetik_asagi") if yh.get("yon") != "dusus" else None
    dipler = [p for _, p in reversed(yh.get("dipler") or [])]
    uzun = next((p for p in ([tetik] if tetik is not None else []) + dipler if p <= kisa), None)
    if yh.get("yon") == "dusus":                       # bozuk yapıda altta "bozulacak" bir fiyat yok
        uzun = None
        duz = yh.get("tetik_yukari") or yh.get("bozan_fiyat")
        um = ("Uzun vade yapısı bozuk" + (f": {_f(duz)} üstünde haftalık kapanış düzeltir." if duz and duz > c else "."))
    elif uzun is None:
        um = "Uzun vade: haftalık grafikte altta dayanılacak bir dip yok."
    elif (c - uzun) / c > UZUN_UZAK:
        um = f"Uzun vade iptal: {_f(uzun)} altında haftalık kapanış (%{_f((c - uzun) / c * 100, 0)} aşağıda, plan için çok uzak)."
    else:
        um = f"Uzun vade iptal: {_f(uzun)} altında haftalık kapanış."
    return {"iptal_kisa": kisa, "iptal_kisa_neden": neden, "iptal_uzun": uzun, "iptal_uzun_metin": um}


def risk(x, sv, ip, atr, bist=True, sermaye=VARSAYILAN_SERMAYE, risk_orani=VARSAYILAN_RISK):
    """Aktif kapının hesabı; uygun kapı yoksa 'bugünkü fiyattan alınsa ne olurdu' hesabı (onerilen=False, yalnız bilgi)."""
    c = float(x["Close"].iloc[-1])
    k = sv["kapilar"]["aktif"]
    if k is not None:
        giris, zk, hedef, ro, brut, en_fazla, engel = (k["giris"], k["zarar_kes"], k["hedef"], k["net_ro"], k["brut_ro"],
                                                       k["en_fazla"], k["hedef_bolge"])
    else:
        giris, zk = yuvarla(c, bist), ip["iptal_kisa"]
        engel = next((b for b in sv["tum_ust"] if b["guclu"]), None)
        hedef = yuvarla(engel["alt"], bist, -1) if engel else None
        ro = net_ro(giris, zk, hedef, bist) if hedef else None
        brut = (hedef - giris) / (giris - zk) if hedef else None
        en_fazla = en_fazla_giris(zk, hedef, bist) if hedef else None
    ara = [b for b in sv["tum_ust"] if b["alt"] > giris and not b["guclu"] and hedef is not None and b["alt"] < hedef]
    r = giris - zk
    lot = int(math.floor(sermaye * risk_orani / r)) if r > 0 else 0
    # Alımın ertesi günü en kötü açılış: günlük limit girişe uygulanır (giriş bugünkü fiyattan farklı olabilir)
    taban = yuvarla(giris * (1 - GUNLUK_LIMIT), bist, 1)
    tavan = yuvarla(giris * (1 + GUNLUK_LIMIT), bist, -1)
    taban_kayip = (giris - taban) * lot if lot else 0.0
    out = {"onerilen": k is not None, "kapi": k["ad"] if k else None, "giris": giris, "zarar_kes": zk, "hedef": hedef, "ro": ro,
           "ro_brut": brut, "ilk_guclu": engel, "atlanan": ara, "en_fazla": en_fazla, "lot": lot, "risk_tl": r * lot,
           "sermaye": sermaye, "risk_orani": risk_orani, "taban": taban, "tavan": tavan, "taban_kayip": taban_kayip,
           "gunluk_limit": GUNLUK_LIMIT, "zk_atr": r / atr if atr else None, "fiyat_adimi": fiyat_adimi(giris, bist)}
    bas = (f"Beklenen plan ({'geri çekilme' if k['ad'] == 'geri_cekilme' else 'kırılım'}): giriş {_f(giris)}" if k else
           f"Bugünkü fiyattan ({_f(giris)}) alınsaydı (öneri değil, yalnız hesap)")
    m = f"{bas}, zarar kes {_f(zk)}"
    if hedef is None:
        m += "; üstte güçlü direnç yok, hedef hesaplanamıyor. "
    else:
        m += (f", hedef {_f(hedef)} ({_f(engel['ana'])} direnci{'' if _f(engel['ana']) == _f(hedef) else 'nin alt ucu'}); masraf sonrası kazanç/zarar oranı {_f(ro, 1)} "
              f"({'yeterli' if ro >= RO_MIN else 'yetersiz'}; en az 1,5 gerekir). ")
        if ara:
            m += f"Arada zayıf ara direnç var: {', '.join(_f(b['ana']) for b in ara[:2])}. "
        ho_ = [_f(h_["fiyat"]) for h_ in sv["hareketli"] if h_["yon"] == "direnç" and giris < h_["fiyat"] < hedef]
        if ho_:
            m += f"Arada hareketli direnç (günlük ortalama) da var: {', '.join(ho_)}. "
    if k:
        m += (f"En fazla {_f(en_fazla)} TL'den girilirse oran 1,5 kalır; bu bir alım yeri değil, üst sınırdır. "
              f"{_f(sermaye, 0)} TL sermaye ve %{risk_orani * 100:.0f} riskle {lot} lot (zarar kes çalışırsa kayıp {_f(r * lot, 0)} TL, "
              f"masraf hariç). Günlük limit %{GUNLUK_LIMIT * 100:.0f}: hisse tabana ({_f(taban)}) boşlukla açılırsa kayıp {_f(taban_kayip, 0)} TL olabilir.")
    out["metin"] = m.strip()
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
                    f"XU100'e göre 5 gün sonra ortanca getiri {_y(out['medyan5'])}, 20 gün sonra {_y(out['medyan20'])}; "
                    f"kazanma oranı {_y(out['kazanma20'], 0, False)}; en kötü onda birinde getiri {_y(out['kotu10_20'])} ya da altı; rastgele güne "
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
    # Tepki yalnız bilinen AÇIKLANMA gününden ölçülür. mostRecentQuarter dönemin bittiği gündür, açıklanma günü değildir.
    son_bil = bil if bil is not None and pd.Timestamp(bil) <= x.index[-1] else None
    if son_bil is not None:
        ix = x.index.searchsorted(pd.Timestamp(son_bil))
        c = x["Close"].to_numpy(float)
        if ix < len(c) - 1 and ix > 0:
            tepki = {g: (c[min(ix + g, len(c) - 1)] / c[ix - 1] - 1) for g in (1, 5, 20) if ix + g < len(c)}
    out["bilanco_tepki"] = tepki
    out["haber"] = haber
    out["etken"] = etken
    parca = [f"Bilanço: {bil.strftime('%d.%m.%Y') if bil else 'açıklanma tarihi bilinmiyor'}",
             f"temettü: {tem.strftime('%d.%m.%Y') if tem else 'veri yok'}"]
    parca.append("bilançodan sonraki tepki: " + (", ".join(f"{g} gün {_y(v)}" for g, v in tepki.items()) if tepki else
                                                  "henüz açıklanmadı" if bil else "ölçülmedi"))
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
OLCULMEDI_KANIT, GECMEDI, GECTI = "ölçülmedi", "testi geçmedi", "testi geçti"
KANIT = {       # (durum, açıklama). Yeşil renk yalnız GECTI ise kullanılır.
    "geri_cekilme": (OLCULMEDI_KANIT, "Bu kural geçmiş veride henüz ölçülmedi; benzer eski kurallar (destekten ve geri çekilmede "
                                      "alım) testi geçmedi (RAPOR_28, RAPOR_35). Gözlemdir, AL sinyali değildir."),
    "kirilim": (OLCULMEDI_KANIT, "Bu kural geçmiş veride henüz ölçülmedi; benzer eski kural (kırılımda alım) testi geçmedi "
                                 "(RAPOR_28). Gözlemdir, AL sinyali değildir."),
    None: (OLCULMEDI_KANIT, "Bu kararın şartları geçmiş veride henüz ölçülmedi. Gözlemdir, AL/SAT sinyali değildir."),
}
SART_AD = ("Piyasa", "Hisse gücü", "Yapı", "Seviye", "Hacim / onay", "Kazanç / zarar")


def ay_sonu_adi(t):
    """'kasım sonu': güç listesinin ait olduğu gün (liste ayda bir, ay sonunda çıkar)."""
    import anlatim_motoru as AN
    return f"{AN.AY[pd.Timestamp(t).month - 1]} sonu" if t is not None else "ay sonu"


def _sartlar(guc, pz, yapi, sv, ho, kr):
    """Altı şart: [{ad, tamam, metin}]. ŞARTLAR TAMAM ancak altısı birden tamamsa çıkar."""
    kp = sv["kapilar"]
    g, k = kp["geri_cekilme"], kp["kirilim"]
    kapi = kp["aktif"] or (g if g["dayanak"] else k if k["dayanak"] else None)
    yg, yh = yapi["gunluk"]["yon"], yapi["haftalik"]["yon"]
    isik = pz.get("isik")
    s = [(isik in ("yesil", "sari"), {"yesil": "piyasa ışığı yeşil", "sari": "piyasa ışığı sarı", "kirmizi":
                                      "BIST100 uzun vadeli ortalamasının altında"}.get(isik, "endeks verisi yok"))]
    et = guc.get("etiket")
    s.append((et in ("GÜÇLÜ", "ORTA"), f"{ay_sonu_adi(guc.get('liste_tarihi'))} güç puanı zayıf sayılma sınırının ({GUC_ZAYIF}) " + ("altında" if et == "ZAYIF" else "üstünde")
              if et in ("GÜÇLÜ", "ORTA", "ZAYIF") else "hisse gücü için veri yok"))
    if kr["tur"] == "basarisiz_kirilim":
        s.append((False, "son yukarı kırılım tutunamadı"))
    else:
        ad = lambda z: YON_AD.get(z, "okunamadı")
        s.append(("yukselis" in (yg, yh) and "dusus" not in (yg, yh), f"günlük yapı {ad(yg)}, haftalık yapı {ad(yh)}"))
    if kapi is None:
        s.append((False, "yakında dayanılacak güçlü bir seviye yok"))
    elif ho["kovalama"]:
        s.append((False, "fiyat son 20 günün ortalamasından çok uzaklaştı, kovalama riski var"))
    else:
        ne = ("izlenen destek" if kapi["ad"] == "geri_cekilme" else "bugün aşılan direnç" if kapi["bolge"]["ust"] < (sv.get("fiyat") or 0) else
              "izlenen direnç (fiyat henüz altında)")
        s.append((True, f"{ne} {_f(kapi['bolge']['ana'])}, {kapi['bolge']['neden']}"))
    if kapi and kapi["onay"]:
        s.append((True, "bugün desteğe değip üstünde yeşil kapandı" if kapi["ad"] == "geri_cekilme" else
                  "direnç bugün en az 1,2 kat hacimle aşıldı"))
    else:
        s.append((False, "bugün alım onayı yok (desteğe değip yeşil kapanış ya da direncin üstünde en az 1,2 kat hacimle kapanış gerekir)"))
    if kp["aktif"] is not None:
        s.append((True, f"{_f(kp['aktif']['giris'])} fiyatından alınsa masraf sonrası kazanç/zarar oranı {_f(kp['aktif']['net_ro'], 1)} (en az 1,5)"))
    else:
        oran, yer = next(((z["net_ro"], f"bugünkü kapanıştan ({_f(sv.get('kapanis') or 0)}) alınsa" if z["onay"] else
                           f"{_f(z['bolge']['ust'])} {ad_}") for z, ad_ in (
            (g, "desteğine inince alınsa"), (k, "aşılınca alınsa")) if z["net_ro"] is not None and z["bolge"]), (None, ""))
        s.append((False, f"kazanç yeri dar: {yer} masraf sonrası oran {_f(oran, 1)}, en az 1,5 gerekir" if oran is not None else
                  "uygun alım yeri yok, bu yüzden alım planının oranı da yok"))
    return [{"ad": a, "tamam": bool(t), "metin": m} for a, (t, m) in zip(SART_AD, s)]


def karar(guc, pz, yapi, sv, ho, kr, rk, uy, ip, veri=None):
    """Hisse: GÜÇLÜ/ORTA/ZAYIF/VERİ YOK. Giriş: ŞARTLAR TAMAM / BEKLE / UZAK DUR / VERİ YETERSİZ. Altı şartın hepsi tamam
    değilse ŞARTLAR TAMAM çıkamaz. Alım yeri yalnız kapılardan gelir; uygun kapı yoksa fiyat verilmez, 'yok' denir."""
    hisse = guc.get("etiket") or "VERİ YOK"
    isik = pz.get("isik")
    yg, yh = yapi["gunluk"]["yon"], yapi["haftalik"]["yon"]
    kp = sv["kapilar"]
    s = _sartlar(guc, pz, yapi, sv, ho, kr)
    eksik = [z for z in s if not z["tamam"]]
    veri_neden = (veri or {}).get("neden") or (None if isik else "endeks (BIST100) verisi yok")
    if veri_neden:
        giris, nedenler = "VERİ YETERSİZ", [f"Karar üretilmedi: {veri_neden}."]
    elif kr["tur"] == "basarisiz_kirilim" or (yg == "dusus" and yh == "dusus") or (hisse == "ZAYIF" and isik == "kirmizi"):
        giris, nedenler = "UZAK DUR", []
        if kr["tur"] == "basarisiz_kirilim":
            u = next((u for u in uy or [] if u["tur"] == "basarisiz_yukari" and u.get("seviye") is not None), None)
            nedenler.append(f"Fiyat {_f(u['seviye']) + ' direncini' if u else 'bir direnci'} aştı ama tutunamayıp geri döndü.")
        if yg == "dusus" and yh == "dusus":
            nedenler.append("Hem günlük hem haftalık grafikte tepeler ve dipler alçalıyor.")
        if hisse == "ZAYIF" and isik == "kirmizi":
            nedenler.append("Hisse endeksten zayıf ve borsanın geneli de zayıf.")
    elif not eksik:
        giris, nedenler = "ŞARTLAR TAMAM", ["Altı şartın altısı da tamam."]
    else:
        giris = "BEKLE"
        nedenler = [buyuk_bas(z["metin"]) + "." for z in eksik]
    bek = bek_m = None
    if giris == "BEKLE":
        if kp["uygunlar"]:
            bek = kp["uygunlar"][0]["giris"]
            bek_m = " ya da ".join(z["kural"] for z in kp["uygunlar"])
            if isik == "kirmizi":
                bek_m += ". Borsanın geneli zayıfken bu yerler yalnız izlenir, alım yapılmaz"
        else:
            bek_m = kp["metin"]
    yanlis_yer = hisse == "GÜÇLÜ" and giris in ("BEKLE", "UZAK DUR")
    tur = kp["aktif"]["ad"] if kp["aktif"] and giris in ("BEKLE", "ŞARTLAR TAMAM") else None
    kd, ka = KANIT[tur]
    return {"hisse": hisse, "giris": giris, "yanlis_yer": yanlis_yer, "etiket": "Güçlü hisse, yanlış yer" if yanlis_yer else
            {"ORTA": "Orta güçte hisse, doğru yer bekleniyor", "ZAYIF": "Zayıf hisse, önce güçlenmesi beklenir"}.get(hisse)
            if giris == "BEKLE" else None,
            "nedenler": nedenler, "engeller": [z["metin"] for z in eksik], "sartlar": s, "sart_sayisi": 6 - len(eksik),
            "beklenen_fiyat": bek, "beklenen_metin": bek_m, "iptal_kisa": ip["iptal_kisa"],
            "iptal_kisa_metin": f"Kısa vade iptal: {_f(ip['iptal_kisa'])} altında günlük kapanış.",
            "iptal_kisa_neden": ip.get("iptal_kisa_neden"), "iptal_uzun": ip["iptal_uzun"],
            "iptal_uzun_metin": ip["iptal_uzun_metin"], "kanit": kd, "plan_testi": ka}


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
    veri: dict = field(default_factory=dict)
    gun: dict = field(default_factory=dict)
    anlatim: list = field(default_factory=list)
    ozet: str = ""
    tavsiye_notu: str = TAVSIYE_DEGIL
    kisa_vade: dict = field(default_factory=dict)   # tepki_motoru: tepki bölgeleri + tetik (karar kuralına girmez)

    def kisa(self):
        """Ekranlar arası karşılaştırma için sayılar (karne [5])."""
        r, k, kp = self.risk, self.karar, self.seviyeler["kapilar"]
        return {"yon_g": self.yapi["gunluk"]["yon"], "yon_h": self.yapi["haftalik"]["yon"],
                "destek": [round(b["ana"], 4) for b in self.seviyeler["destekler"]],
                "direnc": [round(b["ana"], 4) for b in self.seviyeler["direncler"]],
                "kapilar": {ad: (kp[ad]["giris"], kp[ad]["zarar_kes"], kp[ad]["hedef"]) for ad in ("geri_cekilme", "kirilim")},
                "zarar_kes": r["zarar_kes"], "hedef": r["hedef"], "ro": None if r["ro"] is None else round(r["ro"], 2),
                "hisse": k["hisse"], "giris": k["giris"], "beklenen": k["beklenen_fiyat"],
                "iptal_kisa": k["iptal_kisa"], "iptal_uzun": k["iptal_uzun"]}


def _tek_fiyat(yp, uy, kr, bolgeler, bist=True):
    """Aynı yer tek sayıyla yazılır: yapı olaylarının ham fiyatı (ör. 63,83) borsanın fiyat adımına yuvarlanır; bir adım yakınında
    seviye çizgisi varsa onun fiyatı (63,85) kullanılır. Fark en çok bir fiyat adımıdır; kararın şartları ham fiyatla hesaplandı."""
    ana = [b["ana"] for b in bolgeler]
    uc = [b[k] for b in bolgeler for k in ("alt", "ust")]

    def duz(p):
        if p is None:
            return None
        q = yuvarla(p, bist)
        for liste in (ana, uc):                          # önce seviye çizgisi, yoksa bölgenin ucu (metinde ikisi de geçer)
            yakin = min(liste, key=lambda z: abs(z - q), default=None)
            if yakin is not None and abs(yakin - q) <= fiyat_adimi(p, bist) * 1.01:
                return yakin
        return q

    def metni(m, *eski):
        for p in eski:
            if p is not None:
                m = m.replace(_f(p), _f(duz(p)))
        return m

    for v in ("gunluk", "haftalik"):
        z = yp[v]
        z["metin"] = metni(z["metin"], z["tetik_yukari"], z["tetik_asagi"])
        for k in ("tetik_yukari", "tetik_asagi", "bozan_fiyat"):
            z[k] = duz(z[k])
        if z["son_olay"]:
            z["son_olay"] = dict(z["son_olay"], seviye=duz(z["son_olay"]["seviye"]))
    yp["grafik"] = [dict(e, seviye=duz(e["seviye"])) for e in yp["grafik"]]
    for u in uy:
        if u.get("seviye") is not None:
            u["metin"], u["seviye"] = metni(u["metin"], u["seviye"]), duz(u["seviye"])
    if kr["kirilim"]:
        kr["kirilim"] = dict(kr["kirilim"], seviye=duz(kr["kirilim"]["seviye"]))


def analiz_et(sembol, d, endeks=None, evren=None, tarih=None, info=None, haber=None, etken=None,
              sermaye=VARSAYILAN_SERMAYE, risk_orani=VARSAYILAN_RISK, onceki=None, benzer=True, veri_notu=None):
    """Tek giriş noktası. evren verilmezse önbellekten okunur; böylece her ekran aynı güç listesini kullanır. onceki: geriye
    uyum için duruyor, karara girmez (dünkü karara bakan ekranla bakmayan ekran farklı karar verirdi). d: günlük OHLCV (yalnız kapanmış günler). tarih verilirse o güne kadar kesilir (geçmiş analiz)."""
    import anlatim_motoru as AM
    d = kurusla(naif(d))
    x = kes(d, tarih)
    if x is None or len(x) < 120:
        return None
    evren = _evren_varsayilan() if evren is None else evren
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
    ho = hacim_oynaklik(x, atr)
    ort = {g: float(x["Close"].iloc[-g:].mean()) for g in (50, 200) if len(x) >= g}
    bl = seviyeler(x, atr, bist)
    sv = sec_seviyeler(bl, c, atr, ort)
    sv["hepsi"], sv["ortalama"], sv["fiyat"], sv["kapanis"] = bl, ort, c, yuvarla(c, bist)
    sv["kapilar"] = kapilar(x, sv, atr, ho, bist)
    uy = uyarilar(x, yp["gunluk"], atr, bl)
    kr = kurulum(x, yp["gunluk"], sv, ho, uy, atr)
    _tek_fiyat(yp, uy, kr, bl, bist)
    ip = iptaller(x, sv, yp["gunluk"], yp["haftalik"], atr, bist)
    rk = risk(x, sv, ip, atr, bist, sermaye, risk_orani)
    bz = benzer_durumlar(sembol, x, endeks, evren, t) if benzer else {"sayi": 0, "yeterli": False,
                                                                          "metin": "Benzer durumlar hesaplanmadı."}
    bg = baglam(sembol, x, info, haber, etken)
    vd = veri_durumu(x, endeks, tarih, veri_notu)
    kd = karar(gc, pz, yp, sv, ho, kr, rk, uy, ip, vd)
    gun = {"onceki": float(x["Close"].iloc[-2]), "degisim": c / float(x["Close"].iloc[-2]) - 1}
    a = Analiz(sembol=sembol, tarih=t, fiyat=c, atr=atr, piyasa=pz, guc=gc, sektor=sk, yapi=yp, seviyeler=sv, hacim=ho,
               kurulum=kr, risk=rk, uyarilar=uy, benzer=bz, baglam=bg, karar=kd, derin=derin(x), veri=vd, gun=gun)
    a.anlatim = AM.anlatim(a)
    a.ozet = AM.tek_cumle(a)
    try:                                                 # ek katman: hata verirse eski analiz aynen kalır
        import tepki_motoru as TM
        a.kisa_vade = TM.kisa_vade(x, atr, bl, ho.get("hacim_orani"), bist)
    except Exception as e:                               # pragma: no cover
        a.kisa_vade = {"hata": f"{type(e).__name__}: {e}"}
    return a


def gunluk_seri(sembol, d, endeks, evren, gunler, benzer=False):
    """Geçmiş günler için ardışık analiz."""
    out = [analiz_et(sembol, d, endeks, evren, tarih=t, benzer=benzer) for t in gunler]
    return [a for a in out if a is not None]
