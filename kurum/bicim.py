"""Türkçe sayı yazımı (tek yer)."""
from __future__ import annotations

from kurum import pazar


def f(v: float) -> str:
    """Fiyat: 1.234,50 biçimi; gereksiz ondalık yazılmaz."""
    n = pazar.hane(v)                                                             # yalnız kriptoda 2'den farklıdır
    s = f"{v:,.{n}f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return s[:-3] if s.endswith(",00") else s


def adet(v: float) -> str:
    """Lot ya da adet: tam sayı, kriptoda kesirli (0,4444)."""
    if v == int(v):
        return f"{int(v):,}".replace(",", ".")
    return f"{v:,.4f}".rstrip("0").replace(",", "_").replace(".", ",").replace("_", ".")


def y(v: float, n: int = 0, isaret: bool = False) -> str:
    return "%" + (f"{100 * v:+.{n}f}" if isaret and round(100 * v, n) else f"{0:.{n}f}" if not round(100 * v, n) else f"{100 * v:.{n}f}").replace(".", ",").replace("-", "−")


def s(v: float, n: int = 1) -> str:
    return f"{v:.{n}f}".replace(".", ",").replace("-", "−")


def oran(v: float, sinir: float = 1.5) -> str:
    """Kazanç/risk oranı. Sınırın altındaki oran yuvarlanıp sınıra eşit görünmesin: 1,48 -> "1,48", 1,42 -> "1,4"."""
    v = max(v, 0)
    return s(v, 2) if v < sinir <= round(v, 1) else s(v)


def bolge(b: dict) -> str:
    return f(b["alt"]) if b["alt"] == b["ust"] else f"{f(b['alt'])}–{f(b['ust'])}"


def direncler(l: list[dict]) -> str:
    """Bölgelerin hepsi: "404–408,25 ve 414,50–419,75 dirençleri"; tek bölgede "404–408,25 direnci"."""
    b = [bolge(q) for q in l]
    return f"{b[0]} direnci" if len(b) == 1 else f"{', '.join(b[:-1])} ve {b[-1]} dirençleri"
