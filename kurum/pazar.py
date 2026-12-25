"""Pazar bilgisi: fiyat adımı, para birimi, kıyas endeksi. Motorun kuralları her pazarda aynıdır; ölçümler yalnız BIST'te yapıldı.

Etkin pazar iş parçacığına özeldir (Streamlit'te iki kullanıcı birbirini etkilemez). Varsayılan BIST'tir.
"""
from __future__ import annotations

import math
import re
from contextvars import ContextVar
from functools import wraps

from enstruman import BIST_ENDEKSLER
from olcum.maliyet import KOMISYON
from olcum.maliyet import fiyat_adimi as _bist_adimi
from olcum.maliyet import net_getiri as _bist_net

PAZAR = {
    "bist": dict(kod="bist", para="TL", birim="lira", endeks="BIST 100", evren="BIST 50", olculdu=True),
    "abd": dict(kod="abd", para="dolar", birim="dolar", endeks="S&P 500", evren=None, olculdu=False,
                not_="Bu motorun yön sözleri 101 ABD hissesinde sınandı ve tutmadı: aşağı yönlü denen hisseler geride kalmadı. Yalnız grafik okumasıdır."),
    "ons": dict(kod="ons", para="dolar", birim="dolar", endeks=None, evren=None, olculdu=False),
    "gram": dict(kod="gram", para="TL", birim="lira", endeks=None, evren=None, olculdu=False),
    # 7/24 piyasa: hafta pazar biter, gün 03.00'te (00:00 UTC) kapanır, adet kesirli olabilir; günlük hacim vardır ama saatlik hacim güvenilmez
    "kripto": dict(kod="kripto", para="dolar", birim="dolar", endeks=None, evren=None, olculdu=False, hacim=True, kesirli=True,
                   not_="Bu motorun yön sözleri ve alım planı 33 coinde sınandı ve tutmadı: aşağı yönlü denen coinler üç dönemin ikisinde geride kalmadı. Yalnız grafik okumasıdır."),
    # 23.12.2026, kullanıcı isteği (tek motor): döviz ve endeks. Döviz dört ondalıkla yazılır; endeks doğrudan alınmaz, adet hesaplanmaz
    "kur": dict(kod="kur", para="TL", birim="lira", endeks=None, evren=None, olculdu=False, ondalik=4),
    "parite": dict(kod="parite", para="dolar", birim="dolar", endeks=None, evren=None, olculdu=False, ondalik=4),
    "endeks": dict(kod="endeks", para="puan", birim="puan", endeks=None, evren=None, olculdu=False, hacim=True, alinmaz=True),
    "dxy": dict(kod="dxy", para="puan", birim="puan", endeks=None, evren=None, olculdu=False, alinmaz=True),
}
SINANMADI = "Bu motorun kuralları yalnız BIST'te sınandı, burada sınanmadı. Yalnız grafik okumasıdır."
_ETKIN: ContextVar[str] = ContextVar("kurum_pazar", default="bist")


def bul(sembol: str) -> str:
    """Sembolden pazar kodu."""
    s = (sembol or "").upper()
    if s.startswith("^") or s in BIST_ENDEKSLER:
        return "endeks"
    if s.startswith("DX-Y"):
        return "dxy"
    if s.endswith("=X"):
        return "kur" if s.endswith("TRY=X") else "parite"
    return "gram" if s.startswith("GRAM-") else "ons" if s.endswith("=F") else "kripto" if s.endswith(("-USD", "-USDT")) else "bist" if s.endswith(".IS") or not s else "abd"


def ayarla(kod: str | dict) -> dict:
    """Etkin pazarı seçer. Analiz nesnesi de verilebilir."""
    k = kod.get("pazar", "bist") if isinstance(kod, dict) else kod
    _ETKIN.set(k)
    return PAZAR[k]


def etkin() -> dict:
    return PAZAR[_ETKIN.get()]


def hacimli() -> bool:
    """Bu pazarda günlük hacim okunabilir mi? Altın, gümüş ve öteki emtiada hayır."""
    return bool(etkin().get("hacim", etkin()["endeks"]))


def _kripto_hane(fiyat: float) -> int:
    """Kripto fiyatının ondalık sayısı: 45.712 / 1.485,7 / 57,45 / 7,542 / 0,7497 / 0,04741. Küçük fiyatta en az dört anlamlı basamak kalır."""
    v = abs(fiyat)
    return 0 if v >= 10_000 else 1 if v >= 1_000 else 2 if v >= 10 or v == 0 else 3 - math.floor(math.log10(v))


def hane(fiyat: float) -> int:
    """Fiyatın ekranda kaç ondalıkla yazılacağı."""
    return _kripto_hane(fiyat) if _ETKIN.get() == "kripto" else etkin().get("ondalik", 2)


def fiyat_adimi(fiyat: float) -> float:
    """BIST'te resmî tablo; ABD hissesi, ons ve gramda 0,01 (1'in altındaki fiyatta 0,0001); kriptoda fiyatın büyüklüğüne göre."""
    if _ETKIN.get() == "kripto":
        return 10.0 ** -_kripto_hane(fiyat)
    if etkin().get("ondalik"):
        return 10.0 ** -etkin()["ondalik"]
    return _bist_adimi(fiyat) if _ETKIN.get() == "bist" else 0.01 if fiyat >= 1 else 0.0001


def net_getiri(giris: float, cikis: float) -> float:
    """Masraf sonrası getiri: her yönde binde 1,5 komisyon varsayımı + bir fiyat adımı kayma."""
    if _ETKIN.get() == "bist":
        return float(_bist_net(giris, cikis))
    return (cikis - fiyat_adimi(cikis)) * (1 - KOMISYON) / ((giris + fiyat_adimi(giris)) * (1 + KOMISYON)) - 1


# BIST için yazılmış cümleler öteki pazarlarda bu karşılıklarla okunur; BIST metni hiç değişmez
_PARA = [("lirasıyla", "dolarıyla"), ("liradan", "dolardan"), ("liraya", "dolara"), ("lirası", "doları"), ("lira", "dolar"), (" TL", " dolar")]
_PUAN = [("lirasıyla", "puanıyla"), ("liradan", "puandan"), ("liraya", "puana"), ("lirası", "puanı"), ("lira", "puan"), (" TL", " puan")]
_HACIMSIZ = [("hacimli bir günlük kapanış", "günlük kapanış"), ("hacimli bir kapanış", "kapanış"), ("hacimli kapanış", "kapanış"), (" ve ortalamanın en az 1,2 katı hacim", "")]
_GUN724 = [("ertesi açılışta en çok", "yeni günün başında (03.00) en çok"), ("Kurala göre giriş ertesi açılıştır, ", "Kurala göre giriş yeni günün başındadır (03.00), "), ("iriş ertesi açılıştır, ", "iriş yeni günün başındadır (03.00), "), ("giriş ertesi açılış, ", "giriş yeni günün başında (03.00), "),
           ("Fiyat stopun altında açılırsa", "Fiyat hızlı düşüp stopu atlarsa"), ("ertesi açılış", "yeni günün başında (03.00) fiyat"), ("üstünde açılırsa", "üstündeyse"), ("Sonraki seansta", "Yeni günde"),
           ("işlem gününün", "günün"), ("işlem günü", "gün"), ("dünkü kapanışa", "son günlük kapanışa"),
           ("on bir yılda", "on 250 günde"), ("on bir yılın", "on 250 günün"), ("bir yılın", "son 250 günün"), ("bir yıldan eski", "250 günden eski")]      # 250 mum borsada bir yıl, kriptoda sekiz aydır
KRIPTO_AD = {"BTC": "Bitcoin", "ETH": "Ethereum", "SOL": "Solana", "DOGE": "Dogecoin", "ADA": "Cardano", "AVAX": "Avalanche", "LINK": "Chainlink", "LTC": "Litecoin"}
VARLIK_AD = {"GC=F": "Ons altın", "SI=F": "Ons gümüş", "GRAM-ALTIN": "Gram altın", "GRAM-GUMUS": "Gram gümüş",
            "BZ=F": "Brent petrol", "CL=F": "Ham petrol", "NG=F": "Doğalgaz", "HG=F": "Bakır", "PL=F": "Platin",
            "USDTRY=X": "Dolar/TL", "EURTRY=X": "Euro/TL", "GBPTRY=X": "Sterlin/TL", "EURUSD=X": "Euro/Dolar", "DX-Y.NYB": "Dolar endeksi",
            "XU100.IS": "BIST 100", "XU030.IS": "BIST 30", "XBANK.IS": "BIST Banka", "XUSIN.IS": "BIST Sınai", "^GSPC": "S&P 500", "^IXIC": "Nasdaq", "^GDAXI": "DAX"}
_ENDEKS = [("Hissenin ", "Endeksin "), ("bu hissenin", "bu endeksin"), ("Bu hissenin", "Bu endeksin"), ("hissenin", "endeksin"), ("Hisse ", "Endeks "), ("hisseyi", "endeksi")]
_ALTIN = [("Hissenin ", "Fiyatın "), ("bu hissenin", "bunun"), ("Bu hissenin", "Bunun"), ("hissenin", "fiyatın"), ("Hisse ", "Fiyat "), ("hisseyi", "bunu"), ("hisselerin", "varlıkların"), ("hisseler", "varlıklar"), ("hisse ", "varlık "), ("hisse", "varlık")]


def uyarla(m: str) -> str:
    p = etkin()
    if p["kod"] == "bist" or not m:
        return m
    m = re.sub(r" lot\b", " adet", m)
    m = m.replace("Yönü iyi ama BIST 50'nin en güçlüleri arasında değil; beklemek", "Yönü iyi; yine de beklemek")
    if p["birim"] == "puan":
        for a, b in _PUAN:
            m = re.sub(rf"{a}(?!\w)", b, m)
    if p["birim"] == "dolar":
        for a, b in _PARA:
            m = re.sub(rf"{a}(?!\w)", b, m)
    if p["endeks"]:
        m = m.replace("BIST 100", p["endeks"])
    else:
        for a, b in ([] if hacimli() else _HACIMSIZ) + (_GUN724 if p["kod"] == "kripto" else []) + (_ENDEKS if p.get("alinmaz") else []) + _ALTIN:      # altın ve gümüşte güvenilir hacim yok
            m = m.replace(a, b)
    return m


def _gez(o, f=uyarla):
    return f(o) if isinstance(o, str) else [_gez(q, f) for q in o] if isinstance(o, list) else tuple(_gez(q, f) for q in o) if isinstance(o, tuple) else {k: _gez(v, f) for k, v in o.items()} if isinstance(o, dict) else o


def metin(islev):
    """Analiz nesnesinden metin üreten işlevler için: pazarı seçer, çıkan yazıyı o pazara (gün içinde ayrıca gün içi diline) uyarlar."""
    from kurum.an_dili import cevir

    @wraps(islev)
    def sar(a, *k, **kw):
        ayarla(a)
        o = _gez(islev(a, *k, **kw))
        return _gez(o, lambda m: cevir(m, a)) if a.get("canli") else o
    return sar
