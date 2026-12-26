"""Resmî TÜFE (TCMB'nin yayımladığı TÜİK tablosu) ve paranın satın alma gücü hesabı. Streamlit'siz.

Endeks yıllık orandan zincirlenir: I(ay) = I(bir yıl önceki ay) × (1 + yıllık oran). Aylık oranlar iki haneye yuvarlandığı için uzun dönemde hata biriktirir; yıllık oranla
bir yılda en çok on binde bir kayma olur. İlk 12 ay (2005) aylık orandan kurulur.
python -m bilanco.enflasyon   tabloyu yeniler (olcum/sonuclar/tufe.json).
"""
from __future__ import annotations

import json
import re
import sys
import urllib.request
from datetime import date
from functools import lru_cache
from pathlib import Path

DOSYA = Path(__file__).resolve().parent.parent / "olcum" / "sonuclar" / "tufe.json"
ADRES = "https://www.tcmb.gov.tr/wps/wcm/connect/TR/TCMB+TR/Main+Menu/Istatistikler/Enflasyon+Verileri/Tuketici+Fiyatlari"
KAYNAK = "TÜİK, TCMB tüketici fiyatları tablosu"
AYLAR = ("Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık")


def coz(html: str) -> dict[str, list[float]]:
    """Sayfadaki tablo -> {'2026-11': [yıllık %, aylık %]}."""
    out = {}
    for ay, yil, y, a in re.findall(r"<td[^>]*>\s*(\d{2})-(\d{4})\s*</td>\s*<td[^>]*>\s*(-?[\d.,]+)\s*</td>\s*<td[^>]*>\s*(-?[\d.,]+)\s*</td>", html):
        out[f"{yil}-{ay}"] = [float(y.replace(",", ".")), float(a.replace(",", "."))]
    return dict(sorted(out.items()))


def indir() -> dict[str, list[float]]:
    r = urllib.request.Request(ADRES, headers={"User-Agent": "Mozilla/5.0"})
    return coz(urllib.request.urlopen(r, timeout=30).read().decode("utf-8", "ignore"))


def tazele() -> int:
    """Tabloyu indirir. Eksik ya da kısalmış tablo eskisinin üstüne yazılmaz."""
    yeni, eski = indir(), oku()["aylar"]
    if len(yeni) < max(200, len(eski)):
        print("TÜFE tablosu eksik geldi, eskisi duruyor", len(yeni), len(eski))
        return 0
    DOSYA.write_text(json.dumps(dict(kaynak=KAYNAK, adres=ADRES, cekim=str(date.today()), aylar=yeni), ensure_ascii=False), encoding="utf-8")
    return len(yeni)


def _surum() -> int:
    return DOSYA.stat().st_mtime_ns if DOSYA.exists() else 0


def oku() -> dict:
    return _oku(_surum())


@lru_cache(maxsize=1)
def _oku(s: int) -> dict:
    return json.loads(DOSYA.read_text(encoding="utf-8")) if s else dict(aylar={}, cekim=None)


def _sira(yil: int, ay: int) -> int:
    return yil * 12 + ay - 1


def endeks() -> dict[int, float]:
    """{ay sırası: endeks}. İlk ay 100."""
    return _endeks(_surum())


@lru_cache(maxsize=1)
def _endeks(s: int) -> dict[int, float]:
    a = {_sira(int(k[:4]), int(k[5:])): v for k, v in oku()["aylar"].items()}
    out: dict[int, float] = {}
    for s in sorted(a):
        if s - 12 in out:
            out[s] = out[s - 12] * (1 + a[s][0] / 100)
        else:
            out[s] = out[s - 1] * (1 + a[s][1] / 100) if s - 1 in out else 100.0
    return out


def son_ay() -> tuple[int, int]:
    s = max(endeks())
    return s // 12, s % 12 + 1


def i(yil: int, ay: int) -> float:
    """O ayın endeksi. Henüz açıklanmamış ay için son açıklanan, 2005'ten öncesi için ilk ay kullanılır."""
    e = endeks()
    return e[min(max(_sira(yil, ay), min(e)), max(e))]


def ort(yil: int, ay: int) -> float:
    """Yılın başından o aya kadarki ortalama endeks (yıl içine yayılan satış ve kâr için)."""
    return sum(i(yil, k) for k in range(1, ay + 1)) / ay


def carpan(bas: tuple[int, int], son: tuple[int, int] | None = None) -> float:
    """bas ayındaki 1 liranın son aydaki karşılığı."""
    return i(*(son or son_ay())) / i(*bas)


def yillik(yil: int | None = None, ay: int | None = None) -> float:
    """O ayın yıllık enflasyonu (0,30 = %30)."""
    y, a = (yil, ay) if yil else son_ay()
    return i(y, a) / i(y - 1, a) - 1


def ay_adi(t: tuple[int, int]) -> str:
    return f"{AYLAR[t[1] - 1]} {t[0]}"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print(tazele(), son_ay(), yillik())
