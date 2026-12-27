"""Sektör haritası: bugün hangi iş kolu yükseldi, hangisi düştü. Fiyatlar anlık listeden, iş kolu kayıtlı dosyadan. Karar üretmez."""
from __future__ import annotations

from typing import Callable

import pandas as pd
import streamlit as st

from bilanco import evren
from bilanco.ekran import yaz
from kurum.bicim import f, y

EN_AZ = 3                                                                          # üçten az şirketli kol tek hissenin hareketini sektör gibi gösterir
UC = 25.0                                                                          # bundan büyük günlük "değişim" çoğunlukla kaynağa işlenmemiş bölünmedir (26.12.2026: 621 şirketin en büyüğü %10)


def tablo(kot: dict[str, dict], kol: Callable[[str], str | None] = evren.kol) -> pd.DataFrame:
    """Şirket başına: sembol, kol, fiyat, değişim (%), piyasa değeri."""
    s = [dict(sembol=k, kod=k.removesuffix(".IS"), ad=v.get("ad") or k, kol=kol(k), fiyat=v["fiyat"], degisim=float(v["degisim"]), piyasa=float(v["piyasa"]))
         for k, v in kot.items() if v.get("degisim") is not None and v.get("piyasa") and abs(v["degisim"]) <= UC and kol(k)]
    return pd.DataFrame(s, columns=["sembol", "kod", "ad", "kol", "fiyat", "degisim", "piyasa"])


def ozet(d: pd.DataFrame) -> pd.DataFrame:
    """Kol başına değişim: önceki günkü piyasa değeriyle ağırlıklı (toplam değer yüzde kaç değişti). Büyük şirket daha çok sayılır."""
    if d.empty:
        return pd.DataFrame(columns=["degisim", "piyasa", "artan", "azalan", "n"])
    d = d.assign(once=d["piyasa"] / (1 + d["degisim"] / 100))
    g = d.groupby("kol").agg(piyasa=("piyasa", "sum"), once=("once", "sum"), n=("kod", "size"), artan=("degisim", lambda q: int((q > 0).sum())), azalan=("degisim", lambda q: int((q < 0).sum())))
    g["degisim"] = 100 * (g["piyasa"] / g["once"] - 1)
    return g[g["n"] >= EN_AZ].sort_values("degisim", ascending=False)[["degisim", "piyasa", "artan", "azalan", "n"]]


def renk(v: float) -> str:
    """Kutunun renk basamağı. Sayı kutunun içinde de yazar; renk tek başına bilgi taşımaz."""
    return "a3" if v >= 2 else "a2" if v >= 1 else "a1" if v >= .15 else "e3" if v <= -2 else "e2" if v <= -1 else "e1" if v <= -.15 else "s0"


SIRALA = {"En çok artan": ("degisim", False), "En çok düşen": ("degisim", True), "En büyük": ("piyasa", False)}


def _liste(k: str, r: pd.Series, z: pd.DataFrame, ac: Callable[[str], None]) -> None:
    """Sektörün şirketleri: kod, ad, fiyat, günlük değişim. Satırın tamamı düğmedir, hisse sayfasını açar."""
    yaz(f"<div class='bl-metin'>Sektörün toplam değeri <b class='{'bl-yazi-iyi' if r['degisim'] > 0 else 'bl-yazi-zayif' if r['degisim'] < 0 else ''}'>{y(r['degisim'] / 100, 2, True)}</b> değişti. {r['n']:.0f} şirketten {r['artan']:.0f} yükseldi, {r['azalan']:.0f} düştü.</div>")
    sec = st.segmented_control("Sıra", list(SIRALA), default="En çok artan", key="sk_sirala", required=True, label_visibility="collapsed") or "En çok artan"
    a, artan = SIRALA[sec]
    st.caption("Son işlem günündeki değişim. Bir şirkete dokununca sayfası açılır.")
    with st.container(height=440, border=False, gap=None):
        for q in z.sort_values([a, "kod"], ascending=[artan, True]).itertuples():
            rk = "green" if q.degisim > 0 else "red" if q.degisim < 0 else "gray"
            ad = q.ad if len(q.ad) <= 34 else q.ad[:33].rstrip() + "…"
            if st.button(f"**{q.kod}** :gray[{f(q.fiyat)}] :gray[{ad.replace('[', '(').replace(']', ')')}] :{rk}[{y(q.degisim / 100, 2, True)}]", key=f"an_ac_sk_{q.kod}", type="tertiary", width="stretch"):
                ac(q.kod)


def pencere(k: str, r: pd.Series, z: pd.DataFrame, ac: Callable[[str], None]) -> None:
    """Kutuya basınca açılır. Eskiden liste haritanın en altına yazılıyordu; basan kişi hiçbir şey olmadı sanıyordu (27.12.2026, kullanıcının gördüğü)."""
    st.dialog(k, width="medium", icon=":material/grid_view:")(_liste)(k, r, z, ac)


def sayfa(ac: Callable[[str], None], kotasyon: Callable[[], dict]) -> None:
    st.markdown("# Sektör haritası")
    try:
        with st.spinner("Bütün borsanın fiyatları geliyor..."):
            d = tablo(kotasyon())
    except Exception:
        d = pd.DataFrame()
    if len(d) < 100:                                                               # yarım liste yanlış resim verir
        st.warning("Fiyat listesi şu an alınamadı. Biraz sonra yeniden dene. Kaynak: Yahoo Finance.")
        return
    o = ozet(d)
    art, az = int((d["degisim"] > 0).sum()), int((d["degisim"] < 0).sum())
    st.caption(f"Son işlem gününde {len(d)} şirketten {art} tanesi yükseldi, {az} tanesi düştü. Kutu ne kadar genişse sektör o kadar büyük; yeşil yükseldi, kırmızı düştü. Bir kutuya basınca şirketleri açılır.")
    en = o["piyasa"].max()
    with st.container(horizontal=True, gap="xsmall", key="sk_harita"):
        for i, (k, r) in enumerate(o.iterrows()):
            c = f"sk_{renk(r['degisim'])}_{max(1, round(6 * (r['piyasa'] / en) ** .5))}_{i}"
            if st.button(f"**{k}** {y(r['degisim'] / 100, 2, True)}", key=c, width="stretch", help=f"{r['n']:.0f} şirket: {r['artan']:.0f} yükseldi, {r['azalan']:.0f} düştü"):
                pencere(k, r, d[d["kol"] == k], ac)
    st.caption("Fiyatlar Yahoo Finance'ten, yaklaşık 15 dakika gecikmeli. Günlük %25'ten büyük değişimler veri hatası sayılıp dışarıda bırakılır. Bir sektörün bugün yükselmesi yarın da yükseleceğini göstermez. Yatırım tavsiyesi değildir.")
