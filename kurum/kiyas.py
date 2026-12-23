"""Yeni motor ile uygulamadaki öteki listeler ayrışıyorsa nedenini yazar. Karar üretmez, yalnız kayıtlı dosyaları okur."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

SONUC = Path(__file__).resolve().parent.parent / "olcum" / "sonuclar"
ESKI_GUN = 7                                                                    # bundan eski kayıtla kıyas yapılmaz


def _oku(ad: str) -> dict:
    try:
        d = json.loads((SONUC / ad).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _taze(gun: str | None, tarih: date) -> bool:
    try:
        return abs((tarih - date.fromisoformat(str(gun))).days) <= ESKI_GUN
    except ValueError:
        return False


def farklar(a: dict, siralama: dict | None = None) -> list[str]:
    """Ekranda gösterilecek cümleler; ayrışma yoksa boş liste."""
    if not a["gecerli"]:
        return []
    yeni, tarih, out = a["karar"]["etiket"], a["tarih"].date(), []
    s = (_oku("siralama.json") if siralama is None else siralama)
    son = s.get("son") or {}
    ilk = [k.get("sembol") for k in son.get("liste", [])[:s.get("ilk_n", 5)]]
    if yeni == "UZAK DUR" and a["sembol"] in ilk and _taze(son.get("tarih"), tarih):
        out.append("Bu hisse Aylık ilk 5 listesinde de var. O liste hisseleri birbirine göre sıralar ve bir ay taşınır; buradaki uyarı ise hissenin kendi yönüne bakar. İki kural ayrı ayrı sınandı, birlikte ölçülmedi.")
    return out
