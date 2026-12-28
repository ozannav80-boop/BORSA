"""Temel verinin akşam yenilenmesi. Akşam görevi çağırır; hata verirse öteki defterler etkilenmez.

TÜFE her akşam (tek istek), fiyat ve piyasa değerleri her akşam, tablolar parça parça: en eski 120 şirket. Bütün borsa yaklaşık bir haftada döner. ABD listesi haftada bir. Banka oranları (üç aylık) ve holding tablosu (aylık) haftada bir sorulur.
"""
from __future__ import annotations

from datetime import date

from bilanco import abd, banka_oran, enflasyon, evren, holding, takvim

PARCA, TABLO_GUN, ABD_GUN = 120, 5, 7


def aksam(yazdir=print) -> None:
    for ad, is_ in (("TÜFE", enflasyon.tazele), ("BIST temel listesi", lambda: evren.tazele(en_cok=PARCA, gun=TABLO_GUN)), ("ABD temel listesi", _abd),
                    ("Banka oranları", banka_oran.tazele), ("Sabancı net aktif değeri", holding.tazele), ("Takvim ve politika faizi", takvim.tazele)):
        try:
            yazdir(f"{ad}: {is_()}")
        except Exception as h:
            yazdir(f"{ad} yenilenemedi: {type(h).__name__}")


def _abd() -> int | str:
    c = abd.oku()["cekim"]
    return "güncel" if c and (date.today() - date.fromisoformat(c)).days < ABD_GUN else abd.tazele()


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    aksam()
