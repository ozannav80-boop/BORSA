"""Favorilerim: yıldızlanan varlıklar ana sayfada anlık fiyatıyla durur. Kayıt kişiseldir ve kayitlar.py'den geçer (bilgisayarda favoriler.csv, sitede hesabın)."""
from __future__ import annotations

from typing import Callable

import pandas as pd
import streamlit as st

import kayitlar as K
from kurum.bicim import y

EN_COK = 24
_ANAHTAR = "_favori"


def liste() -> list[str] | None:
    """Semboller, eklenme sırasıyla. Sitede giriş yapılmadıysa ya da kayda ulaşılamıyorsa None. Oturumda bir kez okunur."""
    try:
        d = K.depo()
        n = st.session_state.get(_ANAHTAR)
        if not n or n[0] != d.kullanici:
            n = st.session_state[_ANAHTAR] = (d.kullanici, [s for s in K.oku("favori", d)["sembol"] if s])
        return list(n[1])
    except (K.GirisGerekli, K.KayitHatasi):
        return None


def degistir(sembol: str) -> str:
    """Varsa çıkarır, yoksa sona ekler. Önce kayıttan taze okur: başka cihazda eklenen silinmesin. Dönüş: ekranda gösterilecek cümle; hata: KayitHatasi."""
    d = K.depo()
    st.session_state.pop(_ANAHTAR, None)
    l = [s for s in K.oku("favori", d)["sembol"] if s]
    if sembol in l:
        l.remove(sembol)
        m = "Favorilerden çıkarıldı."
    elif len(l) >= EN_COK:
        return f"En çok {EN_COK} favori olabilir. Önce birini çıkar."
    else:
        l.append(sembol)
        m = "Favorilere eklendi; ana sayfada görünür."
    K.yaz("favori", pd.DataFrame({"sembol": l}), d)
    st.session_state[_ANAHTAR] = (d.kullanici, l)
    return m


def _bas(sembol: str) -> None:
    try:
        st.toast(degistir(sembol))
    except (K.GirisGerekli, K.KayitHatasi) as ex:
        st.toast(f"Kaydedilemedi. {ex}", icon=":material/error:")


def dugme(sembol: str) -> None:
    """Varlık sayfasındaki yıldız. Kişisel kayıt yoksa (girişsiz ziyaretçi) çizilmez."""
    l = liste()
    if l is None:
        return
    var = sembol in l
    st.button("Favorilerimde" if var else "Favorilere ekle", icon=":material/star:" if var else ":material/star_border:", key="favori_dugme", type="primary" if var else "secondary",
              on_click=_bas, args=(sembol,), help="Çıkarmak için yeniden bas" if var else "Ana sayfada fiyatıyla görünsün")


def fiyat_yaz(v: float, sembol: str) -> str:
    n = 0 if v >= 10_000 else 2 if v >= 1 and not sembol.endswith("=X") else 4
    return f"{v:,.{n}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def bolum(ac: Callable[[str], None], fiyat: Callable[[str], tuple[float, float] | None], ad: Callable[[str], str], onyukle: Callable[[list[str]], None]) -> None:
    """Ana sayfadaki kutular. fiyat(sembol) -> (şimdi, önceki kapanış)."""
    l = liste()
    if l is None:
        return
    st.markdown("##### Favorilerim")
    if not l:
        st.caption(":material/star_border: Henüz favorin yok. Bir hisse, altın ya da kripto aç ve **Favorilere ekle**'ye bas; fiyatı burada görünür.")
        return
    onyukle(l)
    with st.grid("auto", min_column_width=150, gap=10, key="fv_izgara"):
        for s in l:
            try:
                v = fiyat(s)
            except Exception:
                v = None
            if v:
                d = v[0] / v[1] - 1
                m = f"**{ad(s)}** {fiyat_yaz(v[0], s)} :{'green' if d > 0 else 'red' if d < 0 else 'gray'}[{y(d, 2, True)}]"
            else:
                m = f"**{ad(s)}** – :gray[fiyat gelmedi]"
            if st.button(m, key=f"fv_{s}", width="stretch"):
                ac(s)
