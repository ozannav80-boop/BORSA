"""Enstrüman profilleri (PLAN.md 37, 1. adım): BIST spot hisse, VİOP pay vadeli kontratı, ABD hissesi, emtia/altın,
döviz, kripto, endeks.

Her enstrümanın seansı, günlük mumun ne zaman kesinleştiği, fiyat adımı, açığa satış yolu, hacim verisinin güvenilir
olup olmadığı ve düşük likidite eşiği BURADA tek yerde durur. Analiz modülleri "sembol .IS ile mi bitiyor" diye ayrı
ayrı bakmak yerine profili kullanır; böylece spot hisse kartında VİOP'a özel yönlendirme (ya da tersi) çıkmaz.

Streamlit'siz; akşam defteri ve testler de kullanabilir. Bu modül al/sat kuralı değildir: yalnızca "hangi piyasa,
hangi kurallar" bilgisidir. Likidite eşiği ölçülmemiş bir güvenlik filtresidir (işlem koşulu aranmaz der, sinyal üretmez).
"""
from dataclasses import dataclass, replace
from datetime import datetime, time, timezone
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

IST = ZoneInfo("Europe/Istanbul")
NY = ZoneInfo("America/New_York")
UTC = timezone.utc

BIST_ENDEKSLER = ("XU100.IS", "XU030.IS", "XBANK.IS", "XUSIN.IS", "XU050.IS", "XUTUM.IS")
SENTETIK = ("GRAM-ALTIN", "GRAM-GUMUS")
KRIPTO_SON = ("-USD", "-EUR", "-TRY", "-USDT")

LIKIDITE_GUN = 20        # düşük likidite: son 20 günün medyan günlük işlem tutarı (kapanış × hacim) ...
MIN_BAR = 60             # bundan kısa veride plan aranmaz


@dataclass(frozen=True)
class Profil:
    tur: str             # bist_spot | viop | abd_hisse | emtia | doviz | kripto | endeks
    ad: str              # ekranda kısa ad
    tz: ZoneInfo | timezone
    kesin: time | None   # günlük mumun kesinleştiği yerel saat (None: o günün mumu gün bitmeden kesinleşmez)
    seans: str           # ekranda tek satır
    bist_adim: bool      # Borsa İstanbul fiyat adımı tablosu
    aciga_satis: str     # "yok" (spot: kartta açığa satış önerilmez) | "viop" (yalnız VİOP ekranında) | "serbest"
    hacim_var: bool      # hacim verisi anlamlı mı (sentetik gram, döviz, endeks: hayır)
    likidite_esik: float | None   # medyan günlük işlem tutarı (yerel para) bunun altındaysa "düşük likidite"
    gunluk_limit: float | None    # günlük fiyat sınırı (BIST ±%10)
    islem_yapilir: bool = True    # endeks doğrudan alınıp satılmaz


PROFILLER = {
    # BIST: sürekli işlem 10:00–18:00, kapanış seansı 18:10'da biter; akşam defteri / tarayıcı 18:30'dan sonra kesin sayar
    "bist_spot": Profil("bist_spot", "BIST spot hisse", IST, time(18, 30),
                        "Borsa İstanbul pay piyasası · 10:00–18:00, kapanış seansı 18:10 (İstanbul)", True, "viop", True,
                        20_000_000.0, 0.10),
    # VİOP pay vadeli: Yahoo'da kontrat fiyatı yok; dayanak hissenin spot verisi + teorik vadeli fiyat kullanılır
    "viop": Profil("viop", "VİOP pay vadeli kontratı", IST, time(18, 30),
                   "VİOP · 09:30–18:15 normal seans, akşam seansı 19:00–23:00 (İstanbul); uzlaşma fiyatıyla günlük değerleme",
                   True, "serbest", True, 20_000_000.0, 0.10),
    # ABD: 09:30–16:00 New York; günlük mum 16:15'ten sonra kesin sayılır
    "abd_hisse": Profil("abd_hisse", "ABD hissesi", NY, time(16, 15),
                        "NYSE / Nasdaq · 09:30–16:00 (New York) = 17:30–00:00 İstanbul (yaz saatinde 16:30–23:00)",
                        False, "yok", True, 5_000_000.0, None),
    # Emtia vadelileri (CME/ICE) ve gram altın: neredeyse 24 saat; günlük mum ertesi gün kesin
    "emtia": Profil("emtia", "Emtia / altın", NY, None,
                    "Vadeli emtia (CME/ICE) · pazar akşamı–cuma, neredeyse 24 saat; günlük mum gün bitince kesin",
                    False, "yok", False, None, None),
    "doviz": Profil("doviz", "Döviz", UTC, None, "Döviz · 24 saat (hafta içi); hacim verisi yok", False, "yok", False,
                    None, None),
    "kripto": Profil("kripto", "Kripto", UTC, None, "Kripto · 7/24; günlük mum 00:00 UTC'de kapanır", False, "yok", True,
                     10_000_000.0, None),
    "endeks": Profil("endeks", "Endeks", IST, time(18, 30), "Endeks · doğrudan alınıp satılmaz (fon / vadeli ile)", True,
                     "yok", False, None, None, islem_yapilir=False),
}


def tur(sembol, viop=False):
    """Sembolden enstrüman türü. viop=True: bir BIST hissesinin VİOP kontratı olarak değerlendirilmesi (VİOP ekranı)."""
    s = (sembol or "").upper()
    if s in SENTETIK or s.endswith("=F"):
        return "emtia"
    if s.endswith("=X") or s == "DX-Y.NYB":
        return "doviz"
    if s.startswith("^") or s in BIST_ENDEKSLER:
        return "endeks"
    if s.endswith(KRIPTO_SON):
        return "kripto"
    if s.endswith(".IS"):
        return "viop" if viop else "bist_spot"
    return "abd_hisse"


def profil(sembol, viop=False):
    return PROFILLER[tur(sembol, viop)]


def varlik_turu(sembol):
    """Eski dört/beş türlü ayrım (veri.varlik_turu ile aynı sonuç): hisse | emtia | doviz | endeks | kripto."""
    t = tur(sembol)
    return "hisse" if t in ("bist_spot", "abd_hisse", "viop") else t


# ---------------------------------------------------------------- günlük mumun kesinleşmesi
def _simdi(simdi=None):
    if simdi is None:
        return datetime.now(UTC)
    if simdi.tzinfo is None:            # saat dilimsiz verilirse İstanbul saati sayılır (akşam defteriyle aynı)
        return simdi.replace(tzinfo=IST)
    return simdi


def _seans(sembol, viop=False):
    """Profil, yabancı endekste kendi borsasının kapanış saatiyle. S&P 500 mumu İstanbul 18.30'da kapanmış sayılıyordu; o saatte New York yeni açılmıştır (23.12.2026)."""
    p, s = profil(sembol, viop), (sembol or "").upper()
    if p.tur != "endeks" or not s.startswith("^"):
        return p
    return replace(p, tz=ZoneInfo("Europe/Berlin"), kesin=time(18, 0)) if s == "^GDAXI" else replace(p, tz=NY, kesin=time(16, 15))


def son_mum_kesin(son_tarih, sembol, simdi=None, viop=False):
    """Verinin son günlük mumu kesinleşti mi? son_tarih: verinin son indeks değeri."""
    p = _seans(sembol, viop)
    yerel = _simdi(simdi).astimezone(p.tz)
    gun = pd.Timestamp(son_tarih).date()     # mumun kendi etiket günü (yfinance borsanın yerel gününü yazar)
    if gun < yerel.date():
        return True
    if gun > yerel.date():              # saat dilimi farkı (ör. veri gününden önceki yerel gün): kesin değil
        return False
    return p.kesin is not None and yerel.time() >= p.kesin


def kapali_mumlar(h, sembol, simdi=None, viop=False):
    """Kesinleşmemiş son mumu atar (plan son KAPANMIŞ mumla kurulur). Dönüş: (kapalı veri, canlı satır ya da None)."""
    if h is None or not len(h):
        return h, None
    if son_mum_kesin(h.index[-1], sembol, simdi, viop):
        return h, None
    return h.iloc[:-1], h.iloc[-1]


def beklenen_son_kapanis(sembol, simdi=None, viop=False):
    """Şu an kesinleşmiş olması beklenen son günlük mumun günü (hafta sonu atlanır; resmî tatiller bilinmez, bu yüzden
    tatilde 'eski' denebilir: yeniden taramak zararsızdır). 7/24 piyasalarda dün."""
    p = _seans(sembol, viop)
    yerel = _simdi(simdi).astimezone(p.tz)
    gun = pd.Timestamp(yerel.date())
    if p.kesin is None or yerel.time() < p.kesin:
        gun -= pd.Timedelta(days=1)
    if p.tur != "kripto":
        while gun.weekday() >= 5:
            gun -= pd.Timedelta(days=1)
    return gun.date()


# ---------------------------------------------------------------- veri ve likidite denetimi
def likidite(h, sembol, viop=False):
    """Son LIKIDITE_GUN günün medyan günlük işlem tutarı (kapanış × hacim) ve eşik. Hacim anlamsızsa tutar None."""
    p = profil(sembol, viop)
    if h is None or not len(h) or not p.hacim_var or "Volume" not in h:
        return {"tutar": None, "esik": p.likidite_esik, "dusuk": False}
    x = h.tail(LIKIDITE_GUN)
    t = (pd.to_numeric(x["Close"], errors="coerce") * pd.to_numeric(x["Volume"], errors="coerce")).replace(
        [np.inf, -np.inf], np.nan).dropna()
    if not len(t):
        return {"tutar": None, "esik": p.likidite_esik, "dusuk": p.likidite_esik is not None}
    med = float(t.median())
    return {"tutar": med, "esik": p.likidite_esik, "dusuk": p.likidite_esik is not None and med < p.likidite_esik}


def veri_durumu(h, sembol, viop=False, min_bar=MIN_BAR):
    """Plan kurmadan önce veri denetimi. Dönüş: {tamam: bool, nedenler: [str], likidite: {...}}.
    tamam=False ise ekran "Uzak Dur" der ve nedeni yazar (sinyal üretilmez)."""
    p = profil(sembol, viop)
    ned = []
    if h is None or not len(h):
        return {"tamam": False, "nedenler": ["Veri yok."], "likidite": likidite(None, sembol, viop)}
    gerek = [k for k in ("Open", "High", "Low", "Close") if k not in h]
    if gerek:
        return {"tamam": False, "nedenler": [f"Veride {', '.join(gerek)} yok."], "likidite": likidite(None, sembol, viop)}
    son = h[["Open", "High", "Low", "Close"]].iloc[-1]
    if son.isna().any() or not np.isfinite(son.to_numpy(float)).all():
        ned.append("Son mumda eksik fiyat (NaN) var.")
    n = int(h["Close"].notna().sum())
    if n < min_bar:
        ned.append(f"Veri çok kısa ({n} gün; en az {min_bar} gün gerekir).")
    if not p.islem_yapilir:
        ned.append("Endeks doğrudan alınıp satılmaz; plan bilgi amaçlıdır.")
    lk = likidite(h, sembol, viop)
    if lk["dusuk"]:
        ned.append("Düşük likidite: son 20 günün medyan işlem tutarı "
                   + (f"{_kisa(lk['tutar'])}" if lk["tutar"] is not None else "hesaplanamadı")
                   + f" (eşik {_kisa(lk['esik'])}); kayma ve boşluk riski yüksek.")
    if p.hacim_var and "Volume" in h and len(h) >= 20 and float(h["Volume"].tail(20).fillna(0).sum()) == 0:
        ned.append("Son 20 günde hacim sıfır: işlem durdurma ya da bayat veri olabilir.")
    return {"tamam": not ned, "nedenler": ned, "likidite": lk}


def _kisa(x):
    if x is None:
        return "—"
    for b, ek in ((1e9, " milyar"), (1e6, " milyon"), (1e3, " bin")):
        if abs(x) >= b:
            return f"{x / b:.1f}".replace(".", ",") + ek
    return f"{x:.0f}"


def zaman_satiri(h_kapali, canli, sembol, simdi=None, viop=False, para=""):
    """Çıktıdaki veri zaman damgası: 'Plan: 15.12.2026 kapanışı 312,25 · canlı 314,00 (16.12 14:32, kesinleşmedi)'."""
    from ozet import _f
    if h_kapali is None or not len(h_kapali):
        return "Kapanmış mum yok."
    t = pd.Timestamp(h_kapali.index[-1])
    s = f"Plan: {t:%d.%m.%Y} kapanışı {_f(float(h_kapali['Close'].iloc[-1]))}{(' ' + para) if para else ''}"
    if canli is not None:
        yerel = _simdi(simdi).astimezone(IST)
        s += f" · canlı {_f(float(canli['Close']))} ({yerel:%d.%m %H:%M} İstanbul, gün kapanmadı)"
    return s
