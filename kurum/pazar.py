"""Pazar bilgisi: fiyat adımı, para birimi, kıyas endeksi. Motorun kuralları her pazarda aynıdır; ölçümler yalnız BIST'te yapıldı.

Etkin pazar iş parçacığına özeldir (Streamlit'te iki kullanıcı birbirini etkilemez). Varsayılan BIST'tir.
"""
from __future__ import annotations

from contextvars import ContextVar

from olcum.maliyet import KOMISYON
from olcum.maliyet import fiyat_adimi as _bist_adimi
from olcum.maliyet import net_getiri as _bist_net

PAZAR = {
    "bist": dict(kod="bist", para="TL", birim="lira", endeks="BIST 100", evren="BIST 50", olculdu=True),
    "abd": dict(kod="abd", para="dolar", birim="dolar", endeks="S&P 500", evren=None, olculdu=False),
    "ons": dict(kod="ons", para="dolar", birim="dolar", endeks=None, evren=None, olculdu=False),
    "gram": dict(kod="gram", para="TL", birim="lira", endeks=None, evren=None, olculdu=False),
}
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
