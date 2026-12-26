"""Karşılaştır: iki hissenin getirisi, fiyatı, kârlılığı, büyümesi ve borcu yan yana. İki hisse de aynı borsadan seçilir: enflasyon ve muhasebe farkı BIST ile ABD'yi kıyaslanamaz yapar.
Kayıtlı ölçüleri okur, "hangisini al" demez."""
from __future__ import annotations

from html import escape as e
from typing import Callable

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from bilanco import abd, evren, karne as K
from bilanco.ekran import _fiyatlar, cizim, olcu_yaz, tablo_html, yaz
from kurum import getiri
from kurum.bicim import y

RENK = ("#338ced", "#e76624")                                                      # renk hissenin sırasına bağlıdır, kazanana değil
BORSA = ("Borsa İstanbul", "ABD")
ILK = {"Borsa İstanbul": ("THYAO.IS", "PGSUS.IS"), "ABD": ("AAPL", "MSFT")}
AZ_FARK = .02                                                                      # iki sayı birbirine %2'den yakınsa üstünlük yazılmaz


@st.cache_data(ttl=43200, show_spinner=False)
def _sirketler(borsa: str, surum: str) -> dict[str, dict]:
    if borsa == BORSA[0]:
        t = K.toplu(surum)
        return {k: {**o, "puan": t[k]["puan"], "baslik": t[k]["baslik"]} for k, o in K.bist().items()}
    return {k: K.carpanli(o) for k, o in abd.oku()["sirket"].items()}


def onde(a: float | None, b: float | None, yon: int) -> int | None:
    """0: ilki, 1: ikincisi, None: veri yok ya da fark önemsiz."""
    if a is None or b is None or abs(a - b) <= AZ_FARK * max(abs(a), abs(b)):
        return None
    return 0 if (a - b) * yon > 0 else 1


def bolumler(a: dict, b: dict) -> dict[str, list[tuple]]:
    """{başlık: [(ölçü adı, biçim, açıklama, a, b, önde olan)]}. Türleri farklıysa (banka ile sanayi) yalnız ikisinde de anlamlı olan ölçüler kalır."""
    ga, gb = evren.GRUPLAR.get(a["tur"], {}), evren.GRUPLAR.get(b["tur"], {})
    out = {}
    for g, l in ga.items():
        s = []
        for k in l:
            if k in gb.get(g, ()):
                ad, yon, bic, ne = evren.OLCU[k]
                va, vb = a.get(k), b.get(k)
                if va is not None or vb is not None:
                    s.append((ad, bic, ne, va, vb, onde(va, vb, yon)))
        if s:
            out[g] = s
    return out


def cumle(bl: dict[str, list[tuple]], ad: tuple[str, str]) -> str:
    """Hangi başlıkta hangi şirketin daha çok ölçüsü önde: tek cümle. Eşitse o başlık yazılmaz."""
    k = {0: [], 1: []}
    for g, l in bl.items():
        n = [sum(q[5] == i for q in l) for i in (0, 1)]
        if n[0] != n[1]:
            k[0 if n[0] > n[1] else 1].append({"Fiyat": "fiyatının ucuzluğunda"}.get(g, {"Kârlılık": "kârlılıkta", "Büyüme": "büyümede", "Borç": "borçta", "Nakit": "nakitte", "Sağlamlık": "sağlamlıkta"}.get(g, g.lower())))
    p = [f"{ad[i]} {', '.join(k[i])} önde" for i in (0, 1) if k[i]]
    return ("; ".join(p) + ".") if p else "Ölçülerin çoğunda belirgin bir fark yok."


def seriler(fa: pd.Series, fb: pd.Series, vade: str) -> tuple[pd.Series, pd.Series, bool] | None:
    """İki fiyatın ortak ilk günden bu yana yüzde değişimi. Üçüncü: ikisinden birinin geçmişi vadeyi doldurmuyor."""
    a, b = (q.set_axis(pd.DatetimeIndex(q.index).tz_localize(None).normalize()) for q in (fa.dropna(), fb.dropna()))
    o = pd.concat([a[~a.index.duplicated(keep="last")], b[~b.index.duplicated(keep="last")]], axis=1, join="inner").dropna()
    if len(o) < 2:
        return None
    g = getiri.bas_gunu(o.index[-1], vade)
    bas = o.index[o.index <= g]
    kisa = not len(bas) and o.index[0] - g > getiri.PAY
    o = o[o.index >= (bas[-1] if len(bas) else o.index[0])]
    o = 100 * (o / o.iloc[0] - 1)
    return o.iloc[:, 0], o.iloc[:, 1], kisa


def _grafik(sa: str, sb: str, ad: tuple[str, str]) -> None:
    v = st.segmented_control("Süre", [q for q, _ in getiri.VADE if q != "1 hafta"], default="1 yıl", key="ks_vade", required=True, label_visibility="collapsed") or "1 yıl"
    try:
        with st.spinner("Fiyat geçmişi geliyor..."):
            fa, fb = _fiyatlar(sa)[0], _fiyatlar(sb)[0]
        s = seriler(fa, fb, v)
    except Exception:
        s = None
    if not s:
        st.info("Fiyat geçmişi şu an alınamadı; aşağıdaki ölçüler kayıtlı bilançodan.")
        return
    fig = go.Figure()
    for q, a, r in zip(s[:2], ad, RENK):
        fig.add_trace(go.Scatter(x=q.index, y=q, name=a, mode="lines", line=dict(color=r, width=2), hovertemplate="%{y:+.1f}%"))
    fig.update_layout(hovermode="x unified", yaxis=dict(ticksuffix="%", zeroline=True))
    fig.update_xaxes(hoverformat="%d.%m.%Y", tickformat="%d.%m.%y")
    cizim(fig, "ks_grafik", 320, f"{ad[0]} ve {ad[1]}: {v} getirisi, yüzde")
    if s[2]:
        st.caption(f"Birinin geçmişi {v} öncesine gitmiyor: çizgiler {s[0].index[0]:%d.%m.%Y} tarihinden başlıyor.")
    va, vb = ({q["ad"]: q["getiri"] for q in getiri.vadeler(f)} for f in (fa, fb))
    h = lambda t, k: "–" if k not in t else f"<span class='{'poz' if t[k] > 0 else 'neg' if t[k] < 0 else ''}'>{y(t[k], 1, True)}</span>"
    yaz(tablo_html(["Getiri"] + [k for k, _ in getiri.VADE], [[f"<b>{e(a)}</b>"] + [h(t, k) for k, _ in getiri.VADE] for a, t in zip(ad, (va, vb))], alt="Vadeye göre getiri"))
    st.caption("Getiriye temettü ve enflasyon dahil değildir.")


def sayfa(ac: Callable[[str], None]) -> None:
    st.markdown("# Karşılaştır")
    borsa = st.segmented_control("Borsa", BORSA, default=BORSA[0], key="ks_borsa", required=True, label_visibility="collapsed") or BORSA[0]
    kayit = evren.oku() if borsa == BORSA[0] else abd.oku()
    if not kayit.get("cekim"):
        st.info("Şirket listesi henüz hazırlanmadı. Bilgisayarda: python -m bilanco.evren")
        return
    h = _sirketler(borsa, f"{kayit['cekim']}|{evren.surum(evren.DOSYA)}")
    l = sorted(h, key=lambda k: -(h[k].get("piyasa") or 0))
    yaz_ad = lambda k: f"{k.removesuffix('.IS')} · {h[k].get('ad') or ''}".rstrip(" ·")
    i = [l.index(k) if k in l else n for n, k in enumerate(ILK[borsa])]
    with st.grid(2, min_column_width=260, gap=12):
        sa = st.selectbox("İlk hisse", l, index=i[0], format_func=yaz_ad, key=f"ks_a_{borsa}")
        sb = st.selectbox("İkinci hisse", l, index=i[1], format_func=yaz_ad, key=f"ks_b_{borsa}")
    if sa == sb:
        st.info("İki farklı hisse seç.")
        return
    a, b, ad = h[sa], h[sb], (sa.removesuffix(".IS"), sb.removesuffix(".IS"))
    _grafik(sa, sb, ad)
    bl = bolumler(a, b)
    st.markdown("##### Şirketler yan yana")
    yaz(f"<div class='bl-not'>{e(cumle(bl, ad))}" + (" Biri banka ya da sigorta: yalnız ikisinde de anlamlı olan ölçüler gösteriliyor." if a["tur"] != b["tur"] else "") + "</div>")
    para = "TL" if borsa == BORSA[0] else "$"
    satir = [["<b>Piyasa değeri</b>", e(K.lira(a.get("piyasa"), para)), e(K.lira(b.get("piyasa"), para))], ["<b>İş kolu</b>", e(str(a.get("kol") or "–")), e(str(b.get("kol") or "–"))]]
    if "puan" in a:
        satir.append(["<b>Temel puan</b><div class='bl-neden'>100 üzerinden</div>"] + ["–" if q["puan"] is None else f"{q['puan']:.0f}" for q in (a, b)])
    for g, m in bl.items():
        for ad_, bic, ne, va, vb, o in m:
            w = [olcu_yaz(v, bic) for v in (va, vb)]
            if o is not None:
                w[o] = f"<b class='ks-onde'>{w[o]} <span aria-label='daha iyi'>✓</span></b>"
            satir.append([f"<b>{e(ad_)}</b><div class='bl-neden'>{e(ne)}</div>", *w])
    yaz("<div class='ks-tablo'>" + tablo_html(["", *ad], satir, alt=f"{ad[0]} ile {ad[1]} karşılaştırması") + "</div>")
    st.caption(f"✓ o ölçüde daha iyi olanı gösterir (F/K, PD/DD ve borçta düşük olan). Ölçüler {pd.Timestamp(kayit['cekim']):%d.%m.%Y} tarihli kayıttan. Düşük F/K tek başına ucuzluk, çok ✓ almak da alım nedeni değildir.")
    with st.container(horizontal=True, gap="small"):
        for s, k in zip((sa, sb), ad):
            if st.button(f"{k} sayfasını aç", icon=":material/arrow_forward:", icon_position="right", key=f"ks_ac_{s}"):
                ac(k)
    st.caption("Yatırım tavsiyesi değildir.")
