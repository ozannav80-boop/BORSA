"""Enflasyon hesabı: paranın alım gücü, bir varlığın enflasyon karşısında gelişimi, zam ve kazanç hesabı. TÜFE resmîdir (TÜİK, TCMB tablosu)."""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from bilanco import ekran as BE, enflasyon as E
from kurum.bicim import f, s, y


def sayfa(coz=None, adi=None) -> None:
    st.markdown("# Enflasyon hesabı")
    sy, sa = E.son_ay()
    ay = E.oku()["aylar"][f"{sy}-{sa:02d}"]
    st.caption(f"Son açıklanan: {E.ay_adi((sy, sa))}. Yıllık {y(ay[0] / 100, 2)}, aylık {y(ay[1] / 100, 2)}. Kaynak: {E.KAYNAK}.")
    sec = st.pills("Hesap", ["Paranın alım gücü", "Yatırımım enflasyonu yendi mi?", "Yıllık getirim gerçek mi?"], default="Paranın alım gücü", key="en_sec", required=True, label_visibility="collapsed")
    if sec == "Yatırımım enflasyonu yendi mi?":
        m = st.text_input("Hisse, altın, dolar ya da kripto", value="THYAO", key="en_varlik", help="THYAO, BIMAS, AAPL, gram altın yerine ons altın (GC=F), dolar, bitcoin")
        k = coz(m) if coz else m
        if not k:
            st.warning("Bu adı tanıyamadım. THYAO, AAPL, dolar ya da bitcoin yaz.")
            return
        if k.startswith("GRAM-"):
            st.info("Gram altın aşağıdaki karşılaştırmada zaten var; başka bir varlık yaz.")
            return
        with st.container(border=True):
            BE.kazanc(k, adi(k) if adi else k, "en")
    elif sec == "Yıllık getirim gerçek mi?":
        with st.container(border=True):
            g = st.number_input("Yıllık getirin (%)", value=40.0, step=1.0, key="en_getiri") / 100
            e = st.number_input("Yıllık enflasyon (%)", value=float(ay[0]), step=.5, key="en_oran") / 100
            r = (1 + g) / (1 + e) - 1
            k = "iyi" if r > .005 else "zayif" if r < -.005 else "orta"
            st.html(f"<div class='bl-kart'><div class='bl-etiket'>Gerçek getirin</div><div class='bl-sayi bl-yazi-{k}'>{y(r, 1, True)}</div><div class='bl-metin'>{'Alım gücün arttı' if r > .005 else 'Kazanmış görünsen de alım gücün azaldı' if g > 0 and r < -.005 else 'Alım gücün azaldı' if r < -.005 else 'Alım gücün hemen hemen aynı'}: "
                    f"100 liralık alım gücün {s(100 * (1 + r), 1)} liraya {'çıktı' if r > .005 else 'indi' if r < -.005 else 'denk'}.</div></div>")
            st.caption("Hesap: (1 + getiri) ÷ (1 + enflasyon) − 1. Getiriden enflasyonu düz çıkarmak yüksek enflasyonda yanlış sonuç verir.")
    else:
        _alim_gucu(sy, sa)
    st.caption("Kendi harcama sepetin TÜFE'den farklı olabilir. Yatırım tavsiyesi değildir.")


def _alim_gucu(sy: int, sa: int) -> None:
    with st.container(border=True):
        c = st.container(horizontal=True, gap="small", vertical_alignment="bottom")
        t = c.number_input("Tutar (TL)", min_value=1.0, value=10_000.0, step=1_000.0, format="%.0f", key="en_tutar")
        yil = c.selectbox("Yıl", list(range(sy, 2004, -1)), index=5, key="en_yil")
        ad = c.selectbox("Ay", list(E.AYLAR), index=sa - 1, key="en_ay")
        a = E.AYLAR.index(ad) + 1
        if (yil, a) > (sy, sa):
            st.info(f"{ad} {yil} enflasyonu henüz açıklanmadı.")
            return
        k = E.carpan((yil, a))
        st.html(f"<div class='bl-izgara'><div class='bl-kart'><div class='bl-etiket'>{ad} {yil} tarihindeki {f(round(t))} TL'nin aldığını almak için bugün gereken</div><div class='bl-sayi'>{f(round(t * k))} TL</div><div class='bl-metin'>Fiyatlar {s(k, 2)} katına çıktı.</div></div>"
                f"<div class='bl-kart'><div class='bl-etiket'>O gün yastık altına konan {f(round(t))} TL bugün</div><div class='bl-sayi bl-yazi-zayif'>{f(round(t / k))} TL</div><div class='bl-metin'>değerinde: alım gücünün {y(1 - 1 / k)} kadarı eridi.</div></div></div>")
    e = E.endeks()
    n = [q for q in sorted(e) if q >= sy * 12 + sa - 1 - 120]
    fig = go.Figure(go.Scatter(x=[pd.Timestamp(q // 12, q % 12 + 1, 1) for q in n], y=[100 * (e[q] / e[q - 12] - 1) for q in n if q - 12 in e], mode="lines", line=dict(color=BE.MAVI, width=2.5), hovertemplate="%{x|%m.%Y}: %{y:.1f}%<extra></extra>"))
    u = 100 * (e[n[-1]] / e[n[-1] - 12] - 1)
    fig.add_trace(go.Scatter(x=[pd.Timestamp(sy, sa, 1)], y=[u], mode="markers+text", marker=dict(size=9, color=BE.MAVI), text=[f"%{s(u)}"], textposition="top center", textfont=dict(color=BE.YAZI, size=14), hoverinfo="skip"))
    fig.update_layout(showlegend=False, title=dict(text="<b>Yıllık enflasyon</b>, son on yıl (%)", font=dict(size=14, color=BE.YAZI), x=0, y=.98))
    BE.cizim(fig, "en_grafik", 280, "Yıllık enflasyonun son on yılı")
