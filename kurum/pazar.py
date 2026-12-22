"""Pazar bilgisi: fiyat adımı, para birimi, kıyas endeksi. Motorun kuralları her pazarda aynıdır; ölçümler yalnız BIST'te yapıldı.

Etkin pazar iş parçacığına özeldir (Streamlit'te iki kullanıcı birbirini etkilemez). Varsayılan BIST'tir.
"""
from __future__ import annotations

import re
from contextvars import ContextVar
from functools import wraps

from olcum.maliyet import KOMISYON
from olcum.maliyet import fiyat_adimi as _bist_adimi
from olcum.maliyet import net_getiri as _bist_net

PAZAR = {
    "bist": dict(kod="bist", para="TL", birim="lira", endeks="BIST 100", evren="BIST 50", olculdu=True),
    "abd": dict(kod="abd", para="dolar", birim="dolar", endeks="S&P 500", evren=None, olculdu=False,
                not_="Bu motorun yön sözleri 101 ABD hissesinde sınandı ve tutmadı: aşağı yönlü denen hisseler geride kalmadı. Yalnız grafik okumasıdır."),
    "ons": dict(kod="ons", para="dolar", birim="dolar", endeks=None, evren=None, olculdu=False),
    "gram": dict(kod="gram", para="TL", birim="lira", endeks=None, evren=None, olculdu=False),
}
SINANMADI = "Bu motorun kuralları yalnız BIST'te sınandı, burada sınanmadı. Yalnız grafik okumasıdır."
_ETKIN: ContextVar[str] = ContextVar("kurum_pazar", default="bist")


def bul(sembol: str) -> str:
    """Sembolden pazar kodu. Altın ve gümüş dışındaki emtia, döviz ve kripto kapsam dışıdır; onlar için motor çağrılmaz."""
    s = (sembol or "").upper()
    return "gram" if s.startswith("GRAM-") else "ons" if s.endswith("=F") else "bist" if s.endswith(".IS") or not s else "abd"


def ayarla(kod: str | dict) -> dict:
    """Etkin pazarı seçer. Analiz nesnesi de verilebilir."""
    k = kod.get("pazar", "bist") if isinstance(kod, dict) else kod
    _ETKIN.set(k)
    return PAZAR[k]


def etkin() -> dict:
    return PAZAR[_ETKIN.get()]


def fiyat_adimi(fiyat: float) -> float:
    """BIST'te resmî tablo; ABD hissesi, ons ve gramda 0,01 (1'in altındaki fiyatta 0,0001)."""
    return _bist_adimi(fiyat) if _ETKIN.get() == "bist" else 0.01 if fiyat >= 1 else 0.0001


def net_getiri(giris: float, cikis: float) -> float:
    """Masraf sonrası getiri: her yönde binde 1,5 komisyon varsayımı + bir fiyat adımı kayma."""
    if _ETKIN.get() == "bist":
        return float(_bist_net(giris, cikis))
    return (cikis - fiyat_adimi(cikis)) * (1 - KOMISYON) / ((giris + fiyat_adimi(giris)) * (1 + KOMISYON)) - 1


# BIST için yazılmış cümleler öteki pazarlarda bu karşılıklarla okunur; BIST metni hiç değişmez
_PARA = [("lirasıyla", "dolarıyla"), ("liradan", "dolardan"), ("liraya", "dolara"), ("lirası", "doları"), ("lira", "dolar"), (" TL", " dolar")]
_HACIMSIZ = [("hacimli bir günlük kapanış", "günlük kapanış"), ("hacimli bir kapanış", "kapanış"), ("hacimli kapanış", "kapanış"), (" ve ortalamanın en az 1,2 katı hacim", "")]
VARLIK_AD = {"GC=F": "Ons altın", "SI=F": "Ons gümüş", "GRAM-ALTIN": "Gram altın", "GRAM-GUMUS": "Gram gümüş"}
_ALTIN = [("Hissenin ", "Fiyatın "), ("bu hissenin", "bunun"), ("Bu hissenin", "Bunun"), ("hissenin", "fiyatın"), ("Hisse ", "Fiyat "), ("hisseyi", "bunu"), ("hisselerin", "varlıkların"), ("hisseler", "varlıklar"), ("hisse ", "varlık "), ("hisse", "varlık")]


def uyarla(m: str) -> str:
    p = etkin()
    if p["kod"] == "bist" or not m:
        return m
    m = re.sub(r" lot\b", " adet", m)
    m = m.replace("Yönü iyi ama BIST 50'nin en güçlüleri arasında değil; beklemek", "Yönü iyi; yine de beklemek")
    if p["birim"] == "dolar":
        for a, b in _PARA:
            m = re.sub(rf"{a}(?!\w)", b, m)
    if p["endeks"]:
        m = m.replace("BIST 100", p["endeks"])
    else:
        for a, b in _HACIMSIZ + _ALTIN:                                           # altın ve gümüşte güvenilir hacim yok
            m = m.replace(a, b)
    return m


def _gez(o):
    return uyarla(o) if isinstance(o, str) else [_gez(q) for q in o] if isinstance(o, list) else tuple(_gez(q) for q in o) if isinstance(o, tuple) else {k: _gez(v) for k, v in o.items()} if isinstance(o, dict) else o


def metin(islev):
    """Analiz nesnesinden metin üreten işlevler için: pazarı seçer, çıkan yazıyı o pazara uyarlar."""
    @wraps(islev)
    def sar(a, *k, **kw):
        ayarla(a)
        return _gez(islev(a, *k, **kw))
    return sar
