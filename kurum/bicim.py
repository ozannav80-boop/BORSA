"""Türkçe sayı yazımı (tek yer)."""
from __future__ import annotations


def f(v: float) -> str:
    """Fiyat: 1.234,50 biçimi; gereksiz ondalık yazılmaz."""
    s = f"{v:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return s[:-3] if s.endswith(",00") else s


def y(v: float, n: int = 0, isaret: bool = False) -> str:
    return "%" + (f"{100 * v:+.{n}f}" if isaret else f"{100 * v:.{n}f}").replace(".", ",").replace("-", "−")


def s(v: float, n: int = 1) -> str:
    return f"{v:.{n}f}".replace(".", ",").replace("-", "−")


def bolge(b: dict) -> str:
    return f(b["alt"]) if b["alt"] == b["ust"] else f"{f(b['alt'])}–{f(b['ust'])}"
