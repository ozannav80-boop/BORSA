"""Kullanıcının "toplam param" bilgisi tek yerdedir: Teknik ve Araçlar > Risk aynı sayıyı okur (26.12.2026).

Kutunun kendi hafızası yetmez: Streamlit, ekranda olmayan kutunun değerini siler; ayrıca her hissenin kutusu ayrıydı. Bu yüzden 50.000 yazıp başka hisseye
ya da Araçlar'a geçince sayı 100.000'e dönüyor, aynı plana iki farklı adet çıkıyordu. TL ve dolar ayrı tutulur. Yalnız bu oturumdadır, dosyaya yazılmaz.
"""
from __future__ import annotations

from typing import Callable

import streamlit as st

VARSAYILAN = 100_000


def oku(para: str) -> float:
    return float(st.session_state.get(f"_para_{para}", VARSAYILAN))


def _sakla(anahtar: str, para: str, sonra: tuple[Callable, tuple] | None) -> None:
    st.session_state[f"_para_{para}"] = float(st.session_state[anahtar])
    if sonra and sonra[0]:
        sonra[0](*sonra[1])


def kutu(etiket: str, para: str, anahtar: str, yer=None, sonra: tuple[Callable, tuple] | None = None, **kw) -> None:
    """Para kutusu; değer değişince ortak yere yazılır. sonra: (işlev, girdiler), isteğe bağlı ek geri çağırma."""
    st.session_state[anahtar] = int(round(oku(para)))
    (yer or st).number_input(etiket, min_value=1_000, step=5_000, key=anahtar, on_change=_sakla, args=(anahtar, para, sonra), **kw)
