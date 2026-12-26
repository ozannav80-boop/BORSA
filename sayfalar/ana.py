"""Ana sayfanın arama kutusunun altındaki bölümü: piyasa şeridi, bugünün özeti, yükselen ve düşenler, kısa yollar. Veri gelmezse ilgili parça hiç görünmez."""
from __future__ import annotations

import html
from typing import Callable

import streamlit as st

from bilanco import enflasyon as E
from bilanco.ekran import yaz
from kurum.bicim import s, y

SERIT = (("BIST 100", "XU100.IS", 0), ("Dolar", "USDTRY=X", 2), ("Euro", "EURTRY=X", 2), ("Gram altın", "GRAM-ALTIN", 0), ("Bitcoin ($)", "BTC-USD", 0))


def _tr(v: float, n: int) -> str:
    return f"{v:,.{n}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def _al(canli: Callable, gunluk: Callable, sembol: str) -> tuple[float, float] | None:
    """(şimdi, önceki kapanış). Anlık fiyat yoksa (kurda hafta sonu) günlük tablonun son iki kapanışı."""
    if sembol == "GRAM-ALTIN":
        o, k = _al(canli, gunluk, "GC=F"), _al(canli, gunluk, "USDTRY=X")
        return (o[0] * k[0] / 31.1035, o[1] * k[1] / 31.1035) if o and k else None
    c = canli(sembol)
    if c and c.get("onceki"):
        return c["Close"], c["onceki"]
    h = gunluk(sembol)
    k = h["Close"].dropna() if h is not None else []
    return (float(k.iloc[-1]), float(k.iloc[-2])) if len(k) >= 2 else None


def serit(canli: Callable, onyukle: Callable, gunluk: Callable) -> bool:
    """Piyasa şeridi. Hiç anlık fiyat gelmezse (bağlantı yok) çizilmez."""
    onyukle([(canli, k) for k in ("XU100.IS", "USDTRY=X", "EURTRY=X", "GC=F", "BTC-USD")])
    if not any(canli(k) for k in ("XU100.IS", "EURTRY=X", "BTC-USD")):
        return False
    kut = []
    for ad, k, n in SERIT:
        try:
            v = _al(canli, gunluk, k)
        except Exception:
            v = None
        if v:
            d = v[0] / v[1] - 1
            kut.append(f"<div class='an-kutu'><div class='bl-kucuk'>{ad}</div><div class='d'>{_tr(v[0], n)}</div><div class='y {'bl-yazi-iyi' if d > 0 else 'bl-yazi-zayif' if d < 0 else ''}'>{y(d, 2, True)}</div></div>")
    if not kut:
        return False
    kut.append(f"<div class='an-kutu'><div class='bl-kucuk'>Yıllık enflasyon</div><div class='d'>{y(E.yillik(), 1)}</div><div class='bl-kucuk'>{E.ay_adi(E.son_ay())}</div></div>")
    yaz(f"<div class='an-serit'>{''.join(kut)}</div>")
    return True


@st.cache_data(ttl=900, show_spinner=False)
def _kotasyon() -> dict:
    from bilanco.evren import kotasyon
    return kotasyon()


def hareketli(ac: Callable[[str], None]) -> None:
    """BIST 50'de günün en çok yükselen ve düşenleri."""
    from arama import b50
    try:
        k = {q[:-3]: v for q, v in _kotasyon().items() if q[:-3] in b50() and v.get("degisim") is not None}
    except Exception:
        return
    if len(k) < 20:
        return
    sr = sorted(k, key=lambda q: -k[q]["degisim"])
    st.markdown("##### BIST 50'de günün hareketlileri")
    with st.grid("auto", min_column_width=280):
        for ad, l in (("En çok yükselenler", sr[:5]), ("En çok düşenler", sr[::-1][:5])):
            with st.container(border=True):
                st.markdown(f"**{ad}**")
                yaz("<div class='an-liste'>" + "".join(f"<div class='an-satir'><span><b>{q}</b> <span class='bl-kucuk'>{html.escape(_tr(k[q]['fiyat'], 2))} TL</span></span><span class='{'bl-yazi-iyi' if k[q]['degisim'] > 0 else 'bl-yazi-zayif' if k[q]['degisim'] < 0 else ''}'>{y(k[q]['degisim'] / 100, 2, True)}</span></div>" for q in l) + "</div>")
                sec = st.pills(f"{ad}: aç", l, key=f"an_{ad[-9:]}", label_visibility="collapsed")
                if sec:
                    ac(sec)
    st.caption("Fiyatlar Yahoo Finance'ten, yaklaşık 15 dakika gecikmeli. Çok yükselmek ya da düşmek tek başına alım satım nedeni değildir.")


def kisayollar(sayfa: dict) -> None:
    """Öteki sayfalara büyük düğmeler."""
    st.markdown("##### Ne yapmak istersin?")
    with st.grid("auto", min_column_width=200):
        for k, ad, ne in (("sirketler", "Sağlam şirket ara", "Bütün borsayı kârlılık, borç ve büyümeye göre sırala"), ("ustalar", "Buffett neye bakar?", "Usta yatırımcıların soruları ve bilanço okuma"), ("enflasyon", "Param eridi mi?", "Enflasyon hesabı; hisse, dolar ve altınla kıyas"),
                          ("bugun", "Bugünün kararları", "BIST 50'nin teknik durumu, aylık ilk 5"), ("araclar", "Portföyüm ve takip", "Elindekiler, izlediklerin, işlem günlüğün")):
            with st.container(border=True, key=f"an_kart_{k}"):
                st.page_link(sayfa[k], label=f"**{ad}**", icon=next(i for a, _, _, i, *_ in _sayfalar() if a == k), width="stretch")
                st.caption(ne)


def _sayfalar():
    from arayuz import SAYFALAR
    return SAYFALAR


__all__ = ["serit", "hareketli", "kisayollar", "s"]
