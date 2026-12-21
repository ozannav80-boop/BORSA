"""Taşınabilir Lightweight Charts görünümü. Streamlit veya pandas bağımlılığı yok."""
from functools import lru_cache
import json
from pathlib import Path

KOK=Path(__file__).resolve().parent


@lru_cache(maxsize=1)
def _kutuphane():
    return (KOK/"tv_lightweight-charts.standalone.production.js").read_text(encoding="utf-8")


def html(veri, *, gelismis=False, plan=False):
    """grafik_analizi.hazirla çıktısını tek dosyalık çevrimdışı HTML'e çevirir."""
    ayar=dict(veri=veri, gelismis=gelismis, plan=plan)
    metin=json.dumps(ayar,allow_nan=False,ensure_ascii=False,separators=(",",":")).replace("<","\\u003c")
    sablon=(KOK/"trader_grafik.html").read_text(encoding="utf-8")
    return sablon.replace("/*LIB*/",_kutuphane()).replace("/*DATA*/",metin)
