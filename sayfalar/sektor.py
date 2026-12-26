"""Sektör haritası: bugün hangi iş kolu yükseldi, hangisi düştü. Fiyatlar anlık listeden, iş kolu kayıtlı dosyadan. Karar üretmez."""
from __future__ import annotations

from typing import Callable

import pandas as pd
import streamlit as st

from bilanco import evren
from bilanco.ekran import yaz
from kurum.bicim import y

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
    sec = st.session_state.get("sk_sec")
    with st.container(horizontal=True, gap="xsmall", key="sk_harita"):
        for i, (k, r) in enumerate(o.iterrows()):
            c = f"sk_{renk(r['degisim'])}_{max(1, round(6 * (r['piyasa'] / en) ** .5))}_{i}"
            if st.button(f"**{k}** {y(r['degisim'] / 100, 2, True)}", key=c, width="stretch", help=f"{r['n']:.0f} şirket: {r['artan']:.0f} yükseldi, {r['azalan']:.0f} düştü"):
                sec = st.session_state["sk_sec"] = k
    if sec in o.index:
        r = o.loc[sec]
        st.markdown(f"##### {sec}")
        yaz(f"<div class='bl-metin'>Sektörün toplam değeri <b class='{'bl-yazi-iyi' if r['degisim'] > 0 else 'bl-yazi-zayif' if r['degisim'] < 0 else ''}'>{y(r['degisim'] / 100, 2, True)}</b> değişti. {r['n']:.0f} şirketten {r['artan']:.0f} yükseldi, {r['azalan']:.0f} düştü.</div>")
        z = d[d["kol"] == sec].sort_values("piyasa", ascending=False).reset_index(drop=True)
        g = pd.DataFrame({"Şirket": z["kod"], "Ad": z["ad"], "Fiyat (TL)": z["fiyat"], "Değişim": z["degisim"], "Piyasa değeri": z["piyasa"] / 1e9})
        stil = g.style.map(lambda v: f"color:{'#34D399' if v > 0 else '#F87171' if v < 0 else '#B4BCCA'}", subset=["Değişim"])
        n = st.column_config.NumberColumn
        s = st.dataframe(stil, hide_index=True, on_select="rerun", selection_mode="single-cell", key=f"sk_liste_{sec}", height=min(38 + 35 * len(g), 500), alt=f"{sec} şirketleri",
                         column_config={"Şirket": st.column_config.TextColumn(pinned=True, width=78), "Fiyat (TL)": n(format="%.2f"), "Değişim": n(format="%%%+.2f"), "Piyasa değeri": n(format="%.1f mr", help="Milyar TL")}).selection.cells
        st.caption("Bir satıra dokununca şirketin sayfası açılır.")
        if s:
            ac(z.iloc[s[0][0]]["kod"])
    st.caption("Fiyatlar Yahoo Finance'ten, yaklaşık 15 dakika gecikmeli. Günlük %25'ten büyük değişimler veri hatası sayılıp dışarıda bırakılır. Bir sektörün bugün yükselmesi yarın da yükseleceğini göstermez. Yatırım tavsiyesi değildir.")
