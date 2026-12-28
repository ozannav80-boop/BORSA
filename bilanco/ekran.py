"""Temel ekranı: şirket karnesi, ustalar, bilanço, fiyat, sektör, enflasyon. Hesap yapmaz; bilanco.sirket nesnesini gösterir. AL/SAT üretmez. Yatırım tavsiyesi değildir."""
from __future__ import annotations

import html
import threading
import time
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import date, timedelta

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from bilanco import deger as D, enflasyon as E, evren, gecmis as G, holding, karne as K, olay, olcu, sirket, tablo as T, usta
from bilanco.tablo import BANKA, SANAYI, SIGORTA
from kurum.bicim import f, s, y

TAVSIYE = "Yatırım tavsiyesi değildir."
BOLUM = ("Karne", "Ustalar", "Bilanço", "Fiyatı", "Sektörü", "Olaylar", "Enflasyon", "Notlar")
MAVI, TURUNCU, TURKUAZ, GRI, IZGARA, YAZI, YAZI2 = "#338CED", "#E76624", "#00A888", "#6B7280", "#1F2937", "#F9FAFB", "#B4BCCA"
DURUM = {K.IYI: ("iyi", "İyi", "✓"), K.ORTA: ("orta", "Orta", "~"), K.ZAYIF: ("zayif", "Zayıf", "!"), K.YOK: ("yok", "Veri yok", "–"), K.UCUZ: ("iyi", "Ucuz", "✓"), K.PAHALI: ("zayif", "Pahalı", "!")}
e = html.escape


# ---------- veri ----------
BEKLE, TAZE, DEPO_N = 3.0, 43200, 150                                            # kayıtlı tablo varken derin tablo en çok bu kadar saniye beklenir


@st.cache_resource(show_spinner=False)
def _depo() -> dict:
    """Derin tabloların arka plan istekleri: {sembol: (iş, zaman)}. Kişisel veri içermez."""
    return dict(kilit=threading.Lock(), isler={}, havuz=ThreadPoolExecutor(2, thread_name_prefix="bilanco"))


def tablo_iste(sembol: str) -> Future:
    """10 yıllık tabloyu arka planda ister; aynı şirket 12 saat içinde yeniden istenmez, hata veren bir dakika sonra yeniden denenir."""
    d, z = _depo(), time.time()
    with d["kilit"]:
        k = d["isler"].get(sembol)
        if k is None or z - k[1] > TAZE or z - k[1] > 60 and k[0].done() and k[0].exception() is not None:
            while len(d["isler"]) >= DEPO_N:
                d["isler"].pop(next(iter(d["isler"])))
            k = d["isler"][sembol] = (d["havuz"].submit(sirket.tablo_al, sembol), z)
    return k[0]


def _tablo(sembol: str) -> dict:
    """Derin tablo hazırsa o; kaynak yavaşsa kayıtlı tablo ('yedek' işaretli)."""
    y = evren.yedek(sembol) if sembol.endswith(".IS") else None
    try:
        t = tablo_iste(sembol).result(timeout=BEKLE if y else 90)
    except TimeoutError:
        if y is None:
            raise
        return y
    if t is None:
        raise LookupError("mali tablo bulunamadı")
    return t


def _gelince_yenile(sembol: str, cekim: str) -> None:
    """Kayıtlı tabloyla açılan ekranı, derin tablo gelince kendiliğinden tamamlar."""
    if tablo_iste(sembol).done():
        st.caption(f":material/history: Bilanço kaynağı yanıt vermiyor; {pd.Timestamp(cekim):%d.%m.%Y} tarihinde kaydedilen tablolar gösteriliyor.")
        return

    @st.fragment(run_every=2)
    def bekle():
        st.caption(":material/hourglass_top: 10 yıllık geçmiş yükleniyor; gelince ekran kendiliğinden tamamlanır. O ana kadar bazı sorular \"veri yok\" görünebilir.")
        if tablo_iste(sembol).done():
            st.rerun()
    bekle()


@st.cache_data(ttl=3600, max_entries=120, show_spinner=False)
def _fiyatlar(sembol: str) -> tuple[pd.Series, pd.Series]:
    """(kapanış, temettü): bölünmeye göre düzeltilmiş, temettüsü düşülmemiş. BIST'in bilinen kaynak hataları düzeltilir."""
    import yfinance as yf
    from veri import bolunme_duzelt, vadeli_duzelt
    h = yf.Ticker(sembol).history(period="max" if not sembol.endswith(".IS") else "15y", auto_adjust=False)
    if h is None or not len(h):
        raise LookupError("fiyat geçmişi alınamadı")
    h = bolunme_duzelt(h) if sembol.endswith(".IS") else vadeli_duzelt(h, sembol)
    return h["Close"].dropna(), h["Dividends"] if "Dividends" in h else pd.Series(dtype=float)


@st.cache_data(ttl=900, max_entries=60, show_spinner=False)
def _nesne(sembol: str, fiyat: float, _t: dict, _g: pd.Series | None, _d: pd.Series | None, tarih: str) -> dict:
    return sirket.kur(sembol, _t, fiyat, _g, _d)


def nesne(sembol: str, fiyat: float) -> dict:
    t = _tablo(sembol)
    try:
        g, d = _fiyatlar(sembol)
    except Exception:                                                             # fiyat geçmişi yoksa karne yine çıkar; geçmişe bağlı sorular "veri yok" kalır
        g, d = None, None
    return _nesne(sembol, round(float(fiyat), 4), t, g, d, f"{t['cekim']}|{len(t['donem'])}|{evren.surum(evren.DOSYA)}")


# ---------- parçalar ----------
def yaz(h: str) -> None:
    st.html(h)


def rozet(d: str) -> str:
    k, ad, im = DURUM[d]
    return f"<span class='bl-rozet bl-{k}'><b aria-hidden='true'>{im}</b> {ad}</span>"


def tablo_html(basliklar: list[str], satirlar: list[list[str]], vurgu: int | None = None, alt: str = "") -> str:
    """İlk sütunu sabit, dar ekranda yana kayan tablo."""
    b = "".join(f"<th>{e(x)}</th>" for x in basliklar)
    g = "".join(f"<tr{' class=vurgu' if n == vurgu else ''}>" + "".join(f"<td>{x}</td>" for x in r) + "</tr>" for n, r in enumerate(satirlar))
    return f"<div class='bl-tablo' role='region' aria-label='{e(alt)}' tabindex='0'><table><thead><tr>{b}</tr></thead><tbody>{g}</tbody></table></div>"


def cubuk(p: float | None) -> str:
    return "<span class='bl-yok-yazi'>kıyas yok</span>" if p is None else f"<span class='bl-cubuk' title='100 üzerinden {p:.0f}'><i style='width:{max(3, p):.0f}%' class='bl-{'iyi' if p >= 60 else 'zayif' if p <= 40 else 'orta'}'></i></span><span class='bl-kucuk'>{p:.0f}</span>"


def olcu_yaz(v: float | None, bic: str) -> str:
    return "–" if v is None else y(v, 1 if abs(v) < .1 else 0) if bic == "y" else s(v, 1 if abs(v) >= 1 else 2)


def cizim(fig: go.Figure, anahtar: str, yuk: int = 260, alt: str = "") -> None:
    fig.update_layout(height=yuk, margin=dict(l=4, r=4, t=30, b=4), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font=dict(family="Inter, sans-serif", size=13, color=YAZI2), dragmode=False, hoverlabel=dict(bgcolor="#1F2937", font=dict(color=YAZI, size=13)),
                      legend=dict(orientation="h", y=1.12, x=0, font=dict(color=YAZI)), separators=",.")
    fig.update_xaxes(showgrid=False, fixedrange=True, linecolor=IZGARA, tickfont_color=YAZI2)
    fig.update_yaxes(gridcolor=IZGARA, zerolinecolor="#374151", fixedrange=True, tickfont=dict(color=YAZI2))
    st.plotly_chart(fig, width="stretch", key=anahtar, config=dict(displayModeBar=False, responsive=True), alt=alt)


# ---------- 1. karne ----------
def _ust(a: dict) -> None:
    b, m, r = a["karne"]["sonuc"]
    renk = {"green": "iyi", "orange": "orta", "red": "zayif", "gray": "yok"}[r]
    d = K.donem_adi(a["o"]["donem"]) if a["bist"] else f"son çeyrek {pd.Timestamp(a['t']['ceyrek']):%d.%m.%Y}" if a["t"].get("ceyrek") else "son yıl"
    pu, fs = a["karne"]["puan"], a["o"].get("f")
    kutu = lambda ad, v, ust, p: f"<div class='bl-pkutu'><div class='bl-etiket'>{ad}</div><div class='bl-psayi'><b>{v}</b> / {ust}</div><span class='bl-cubuk tam'><i class='bl-{'yok' if p is None else 'iyi' if p >= K.IYI_SINIR else 'orta' if p >= K.ORTA_SINIR else 'zayif'}' style='width:{max(3, p or 0):.0f}%'></i></span></div>"
    sk = kutu("Temel puan", "–" if pu["puan"] is None else f"{pu['puan']:.0f}", 100, pu["puan"]) + (kutu("F-Skoru", fs["puan"], fs["soru"], 100 * fs["puan"] / fs["soru"]) if fs else "")
    yaz(f"<div class='bl-ust bl-kenar-{renk}'><div class='bl-puanlar'>{sk}</div><div class='bl-etiket'>Şirket karnesi</div><div class='bl-baslik'>{e(b)}</div><div class='bl-metin'>{e(m)}</div>"
        f"<div class='bl-alt'>Son bilanço: {e(d)} · Piyasa değeri {e(K.lira(a['c'].get('piyasa'), a['para']))} · Kaynak: {e(a['t']['kaynak'])} · {TAVSIYE}</div></div>")


def _karne(a: dict) -> None:
    yaz("<div class='bl-izgara'>" + "".join(f"<div class='bl-kart'><div class='bl-kart-ust'><span class='bl-soru'>{e(q['soru'])}</span>{rozet(q['durum'])}</div><div class='bl-sayi'>{e(str(q['sayi']))}</div><div class='bl-metin'>{e(q['cumle'])}</div></div>" for q in a["karne"]["sorular"]) + "</div>")
    with st.expander("Puan nasıl hesaplandı?", icon=":material/calculate:"):
        yaz(tablo_html(["Parça", "Not", "Ağırlık"], [[f"<b>{e(ad)}</b><div class='bl-neden'>{e(m or 'veri yok')}</div>", "–" if v is None else f"<b>{v:.0f}</b>", f"%{w}"] for ad, w, v, m in a["karne"]["puan"]["parca"]], alt="Temel puanın parçaları"))
        st.caption("Puan, notların ağırlıklı ortalamasıdır; verisi olmayan parçanın ağırlığı ötekilere dağılır. " + ("F-Skoru (Piotroski) son iki tam yılı dokuz soruda kıyaslar. " if a["o"]["tur"] == SANAYI else "F-Skoru bankada ve sigortada hesaplanmaz. ") + f"Başlıktaki söz fiyatsız nota göredir ({'yok' if a['karne']['puan']['kalite'] is None else round(a['karne']['puan']['kalite'])}): {K.IYI_SINIR} ve üstü iyi, {K.ORTA_SINIR} altı zayıf; ucuz diye şirket iyi sayılmaz. Ağırlıklar ve sınırlar bizim seçimimizdir; {K.sinav_notu()}")
    if a["dikkat"]:
        yaz("<div class='bl-not'><b>Dikkat edilecekler</b><ul class='bl-liste'>" + "".join(f"<li>{e(q)}</li>" for q in a["dikkat"]) + "</ul></div>")
    st.caption(("Ucuz ya da pahalı sözü yalnız Borsa İstanbul'daki benzer şirketlerle kıyastır; ABD hisseleriyle karşılaştırılmaz." if a["bist"] else "Ucuz ya da pahalı sözü yalnız büyük ABD şirketleriyle kıyastır; Borsa İstanbul'la karşılaştırılmaz.") + " Bu karne şirketi tanıtır, alım zamanını söylemez." + (f" {K.bist_kisa()}" if a["bist"] else ""))
    if a["bist"]:
        _son_olay(a)
    st.markdown("##### Usta yatırımcılar bu şirkete ne derdi?")
    _usta_ozet(a)
    st.caption("Sayı, ustanın sorularından kaçına olumlu cevap çıktığını gösterir. Soruların tamamı yukarıdaki **Ustalar** bölümünde.")


def _usta_ozet(a: dict) -> None:
    def kart(u: dict) -> str:
        p = u["evet"] / u["soru"] if u["soru"] else None
        k = "yok" if p is None else "iyi" if p >= .7 else "orta" if p >= .45 else "zayif"
        return f"<div class='bl-usta'><div class='bl-soru'>{e(u['ad'])}</div><div class='bl-usta-puan'><b>{u['evet']}</b> / {u['soru']}</div><span class='bl-cubuk tam'><i class='bl-{k}' style='width:{0 if p is None else max(4, 100 * p):.0f}%'></i></span></div>"
    yaz("<div class='bl-ustalar'>" + "".join(kart(u) for u in a["ustalar"]) + "</div>")


# ---------- 2. ustalar ----------
def _ustalar(a: dict) -> None:
    _usta_ozet(a)
    if a["tur"]:
        ad, ne = usta.LYNCH_TUR[a["tur"]]
        yaz(f"<div class='bl-not'><b>Peter Lynch'e göre türü: {e(ad)}.</b> {e(ne[0].upper() + ne[1:])}</div>")
    if a["o"]["tur"] != SANAYI:
        st.caption("Smith, Greenblatt ve Piotroski'nin soruları sanayi ve hizmet şirketi içindir; banka ve sigortada kullanılmaz." + (" Bunun yerine bankaya özel sorular eklendi." if a["o"]["tur"] == BANKA else "") + " Graham'ın borç soruları da bu şirketlerde sorulmaz.")
    elif a["kol"] in ("Elektrik ve gaz", "Gayrimenkul", "Yatırım ortaklığı", "Aracı kurum"):
        st.caption("Greenblatt elektrik ve gaz şirketlerini listesine almaz." if a["kol"] == "Elektrik ve gaz" else "Smith gayrimenkul ve finans şirketlerine yatırım yapmaz; sorularını burada sormuyoruz.")
    for n, u in enumerate(a["ustalar"]):
        z = usta.USTALAR[u["anahtar"]]
        with st.expander(f"**{u['ad']}** · {u['evet']} / {u['soru']} olumlu", expanded=n == 0, icon=":material/school:"):
            st.markdown(f"{z['kim']} **{z['fikir']}**")
            sat = []
            for q in u["maddeler"]:
                k, im, ne = {True: ("iyi", "✓", "evet"), False: ("zayif", "✕", "hayır"), None: ("yok", "–", "veri yok")}[q["durum"]]
                sat.append(f"<div class='bl-madde'><span class='bl-isaret bl-{k}' role='img' aria-label='{ne}'>{im}</span><div><div class='bl-soru'>{e(q['soru'])}</div><div class='bl-metin'>{e(q['deger'][0].upper() + q['deger'][1:])} <span class='bl-esik'>(aranan: {e(q['esik'])}{'*' if q['bizim'] else ''})</span></div><div class='bl-neden'>{e(q['neden'])}</div></div></div>")
            yaz("".join(sat))
            st.markdown("**Rakamların cevaplayamadığı, senin düşünmen gerekenler**\n" + "\n".join(f"- {q}" for q in z["sen"]))
    st.caption("* Sınır, ustanın verdiği kesin bir sayı değil; yazdıklarından bizim uyarladığımız ölçüdür. Bu listelerin Borsa İstanbul'da kazandırdığı ölçülmedi; alım satım sinyali değildir. Ustaların hepsi önce işi anlamayı, sonra rakama bakmayı söyler.")


# ---------- 3. bilanço ----------
GELIR = {SANAYI: (("Satış", "satis"), ("Brüt kâr", "brut"), ("Faaliyet kârı", "fvok"), ("FAVÖK", "favok"), ("Vergi öncesi kâr", "vergi_oncesi"), ("Net kâr", "net")),
         BANKA: (("Net faiz geliri", "net_faiz"), ("Ücret ve komisyon", "komisyon"), ("Toplam gelir", "faaliyet_gelir"), ("Karşılık gideri", "karsilik"), ("Faaliyet gideri", "gider"), ("Net kâr", "net")),
         SIGORTA: (("Yazılan prim", "satis"), ("Kazanılan prim", "kazanilmis_prim"), ("Teknik kâr", "teknik_kar"), ("Yatırım geliri", "yatirim_gelir"), ("Net kâr", "net"))}
VARLIK = {SANAYI: (("Dönen varlıklar", "donen"), ("Nakit ve yatırım", "nakit_top"), ("Stok", "stok"), ("Toplam varlık", "aktif"), ("Kısa vadeli borçlar", "kisa_yuk"), ("Finansal borç", "borc"), ("Net borç", "net_borc"), ("Özkaynak", "ozkaynak")),
          BANKA: (("Krediler", "kredi"), ("Toplam varlık", "aktif"), ("Mevduat", "mevduat"), ("Özkaynak", "ozkaynak")), SIGORTA: (("Toplam varlık", "aktif"), ("Özkaynak", "ozkaynak"))}
NAKIT = (("İşletmeden giren nakit", "isletme_nakit"), ("Yatırım harcaması", "capex"), ("Serbest nakit", "serbest2"), ("Ödenen temettü", "temettu"))
TERS = {"karsilik", "gider", "net_borc", "borc", "kisa_yuk", "stok"}                # artması iyi haber sayılmayan kalemler: yüzde renksiz yazılır
PARA = ("Bugünkü parayla", "Rapordaki", "Dolar")
S12 = "Son 12 ay"


@st.cache_data(ttl=43200, show_spinner=False)
def _dolar_kuru() -> pd.Series:
    c, _ = _fiyatlar("USDTRY=X")
    c = c.copy()
    c.index = pd.DatetimeIndex(c.index).tz_localize(None)
    return c


def _kalem(t: dict, d, k: str, tek: bool, para: str, son=None) -> float | None:
    """Tablodaki bir hücre. d: dönem ya da S12 (son dönemine biten 12 ay; varsayılan eldeki son dönem); tek: tek çeyrek; para: PARA'dan biri, boşsa kaynaktaki sayı."""
    ham, son = t.get("para", "TRY") != "TRY", son or t["son"]
    g = "bugun" if para == PARA[0] else son if d == S12 else d

    def al(q: str) -> float | None:
        if d == S12:
            if q in T.BILANCO:
                return t["guncel"].get(q, T.deger(t, t["son"], q, "kayit")) if ham else T.deger(t, son, q, g)
            if ham or g != "bugun":
                return T.son12(t, q, None if son == t["son"] else son)
            z = [T.deger(t, w, q, g) for w in ((son,) if son[1] == 12 else (son, (son[0] - 1, 12), (son[0] - 1, son[1])))]
            return None if None in z else z[0] if len(z) == 1 else z[0] + z[1] - z[2]
        return T.deger(t, d, q, "kayit") if ham else T.ceyrek(t, q, d, g) if tek else T.deger(t, d, q, "yayin" if g == d else g)
    top = lambda *q: olcu._top(*(al(z) for z in q))
    v = {"favok": lambda: None if None in (al("fvok"), al("amortisman")) else al("fvok") + al("amortisman"), "nakit_top": lambda: top("nakit", "fin_yat"), "borc": lambda: top("fb_kisa", "fb_uzun"),
         "net_borc": lambda: None if top("fb_kisa", "fb_uzun") is None else top("fb_kisa", "fb_uzun") - (top("nakit", "fin_yat") or 0), "serbest2": lambda: None if None in (al("isletme_nakit"), al("capex")) else al("isletme_nakit") + al("capex")}.get(k, lambda: al(k))()
    if para == PARA[2] and not ham and v is not None:
        c, w = _dolar_kuru(), son if d == S12 else d
        bit, bas = pd.Timestamp(G.ay_sonu(w)), pd.Timestamp(G.ay_sonu(T.geri(w) if tek else T.geri(w, 4) if d == S12 else (w[0] - 1, 12)))
        # enflasyon muhasebesinde tutar dönem sonunun parasıyladır: dönem sonu kuru; ötekilerde dönemin ortalama kuru
        kur = c[c.index <= bit].iloc[-1] if t["endeksli"] and w[0] >= 2023 or k in T.BILANCO | {"nakit_top", "borc", "net_borc"} else c[(c.index > bas) & (c.index <= bit)].mean()
        return float(v / kur)
    return v


def _mr(v: float | None) -> str:
    """Hücredeki tutar: 720 mr, 12,4 mr, 950 mn."""
    if v is None:
        return "–"
    x = abs(v)
    for b, ad in ((1e12, "tr"), (1e9, "mr"), (1e6, "mn")):
        if x >= b:
            return f"{'−' if v < 0 else ''}{s(x / b, 0 if x / b >= 100 else 1)} {ad}"
    return f(round(v))


def _bilanco(a: dict) -> None:
    t, tur = a["t"], a["o"]["tur"]
    c1 = st.container(horizontal=True, gap="small", vertical_alignment="bottom")
    tek = c1.segmented_control("Dönem", ["Yıllık", "Çeyreklik"], default="Yıllık", key="bl_donem", required=True) == "Çeyreklik" if a["bist"] else False
    para = c1.segmented_control("Tutarlar", PARA, default=PARA[0], key="bl_para", required=True, help="Bugünkü parayla: her dönem, son açıklanan TÜFE'ye göre bugünün lirasına çevrilir; yalnız gerçek büyüme görünür. Rapordaki haliyle: şirketin o gün yazdığı tutar.") if a["bist"] else "Dolar"
    son = t["son"]
    donemler = [T.geri(son, n) for n in range(8)] if tek else ([S12] if son[1] != 12 or (t.get("ceyrek") or "") > t.get("yil_sonu", "9") else []) + [(yil, 12) for yil in reversed(olcu.yillar(t, 6))]
    donemler = [d for d in donemler if (d == S12 or d in t["donem"]) and _kalem(t, d, "net", tek, para if a["bist"] else "") is not None]
    if not donemler:
        st.info("Bu görünüm için yeterli tablo yok.")
        return
    ad = lambda d: d if d == S12 else f"{d[0]}/{d[1]}" if tek else str(d[0])
    pr = para if a["bist"] else ""
    birim = "$" if para == "Dolar" else "TL"
    kal = GELIR[tur]
    gost = ("satis", "favok", "net") if tur == SANAYI else ("faaliyet_gelir", "net_faiz", "net") if tur == BANKA else ("satis", "teknik_kar", "net")
    with st.grid("auto", min_column_width=320):
        for k in gost:
            v = [_kalem(t, d, k, tek, pr) for d in reversed(donemler)]
            if all(q is None for q in v):
                continue
            et = next((n for n, q in kal if q == k), k)
            bol, bad = (1e9, "milyar") if max(abs(q or 0) for q in v) >= 1e9 else (1e6, "milyon")
            u = v[-1]
            yaz_ = [""] * (len(v) - 1) + ["" if u is None else f"<b>{s(u / bol, 0 if abs(u / bol) >= 100 else 1)}</b>"]
            fig = go.Figure(go.Bar(x=["12 ay" if d == S12 else f"{d[0] % 100}/{d[1]}" if tek else ad(d) for d in reversed(donemler)], y=[None if q is None else q / bol for q in v], text=yaz_, textposition="outside", textfont=dict(color=YAZI, size=13), cliponaxis=False, marker=dict(color=MAVI, cornerradius=4), width=.62, hovertemplate="%{x}: %{y:,.1f} " + f"{bad} {birim}<extra>{et}</extra>"))
            fig.update_layout(title=dict(text=f"<b>{et}</b> <span style='color:{YAZI2}'>({bad} {birim})</span>", font=dict(size=14, color=YAZI), x=0, y=.98), showlegend=False)
            fig.update_xaxes(type="category", tickangle=0, tickfont=dict(size=11, color=YAZI2))
            cizim(fig, f"bl_g_{k}", 210, f"{et}, son dönemler")

    def tb(baslik, kalemler, ilk=S12):
        n = donemler[:5]
        if n[0] == S12:                                                           # bir yıl önceki aynı dönem: son 12 ayın karşılığı bir önceki 12 ay
            onceki = lambda k: _kalem(t, S12, k, False, pr, (son[0] - 1, son[1])) if a["bist"] and (son[0] - 1, son[1]) in t["donem"] else None
        else:
            onceki = lambda k: _kalem(t, (n[0][0] - 1, n[0][1]), k, tek, pr) if (n[0][0] - 1, n[0][1]) in t["donem"] else None
        sat = []
        for et, k in kalemler:
            v = [_kalem(t, d, k, tek, pr) for d in n]
            if all(q is None for q in v):
                continue
            o = onceki(k)
            p = v[0] / o - 1 if None not in (v[0], o) and o > 0 else None
            r = "–" if p is None else f"<span class='{'' if k in TERS else 'poz' if p > .005 else 'neg' if p < -.005 else ''}'>{y(p, 0, True) if p < 10 else f'{s(1 + p, 0)} kat'}</span>"
            sat.append([e(et), f"<b>{_mr(v[0])}</b>", r, *(_mr(q) for q in v[1:])])
        if sat:
            kiyas = any(r[2] != "–" for r in sat)                                 # ABD'de bir önceki 12 ay kaynakta yok: boş sütun yazılmaz
            st.markdown(f"**{baslik}**")
            yaz(tablo_html([birim, ilk if n[0] == S12 else ad(n[0]), *(["Değişim"] if kiyas else []), *(ad(d) for d in n[1:])], sat if kiyas else [r[:2] + r[3:] for r in sat], alt=baslik))
    tb("Gelir tablosu: ne kazandı?", kal)
    tb("Bilanço: neyi var, ne borcu var?", VARLIK[tur], "Son bilanço")
    if tur == SANAYI:
        tb("Nakit: kasaya ne girdi?", NAKIT)
    if a["bist"]:
        st.caption({PARA[0]: f"Tutarlar {E.ay_adi(E.son_ay())} parasıyla; artış oranları enflasyondan arındırılmış gerçek değişimdir (TÜFE: {E.KAYNAK}).", PARA[1]: "Tutarlar şirketin o günkü raporundaki parayla; yüksek enflasyonda bu görünüm büyümeyi olduğundan büyük gösterir.",
                    PARA[2]: "Tutarlar dolar karşılığı: enflasyon muhasebesi uygulanan dönemde dönem sonu, ötekilerde dönemin ortalama kuruyla."}[para] + " Değişim: bir yıl önceki aynı döneme göre. mr: milyar, mn: milyon. 2021 ve öncesi enflasyon muhasebesinden öncedir; o yılların özkaynak ve varlıkları olduğundan küçük görünür.")
    st.markdown("##### Bilançoyu birlikte okuyalım")
    st.caption("Her satırda önce nereye ve neden bakıldığı, sonra bu şirkette ne görüldüğü yazar.")
    yaz("".join(f"<div class='bl-oku'><div class='bl-soru'>{e(q['baslik'])}</div><div class='bl-gor'>{e(q['gor'])}</div><div class='bl-neden'>{e(q['bak'])}</div></div>" for q in a["okuma"]))
    _beklenti_tablosu(a)


# ---------- 4. fiyatı ----------
def _kur() -> dict[str, float | None]:
    k = {}
    for p, q in (("USD", "USDTRY=X"), ("EUR", "EURTRY=X")):
        try:
            k[p] = float(_fiyatlar(q)[0].dropna().iloc[-1])
        except Exception:
            k[p] = None
    return k


def _net_deger(a: dict) -> None:
    """Holding ve gayrimenkul şirketinde fiyatı elindeki varlıklarla kıyaslar (bilanco/holding.py)."""
    o, c, m = a["o"], a["c"], a["c"].get("piyasa")
    if a["bist"] and holding.var_mi(a["sembol"]) and m:
        h = holding.hesap(a["sembol"], m, {k: v.get("piyasa") for k, v in evren.oku()["sirket"].items()}, _kur()["USD"])
        if h is None:
            return
        t = pd.Timestamp(h["tarih"])
        ucuz = 1 - h["oran"]
        if h["tam"]:
            cum = f"Elindeki şirketler ve kasası toplam {K.lira(h['nad'])} ediyor, borsadaki fiyatı ise {K.lira(m)}. Yani 100 liralık varlığı {s(100 * h['oran'], 0)} liraya satılıyor" + (f"; iskonto {y(ucuz)}." if ucuz > 0 else ".")
        else:
            cum = (f"Yalnız borsadaki şirketlerinde elinde tuttuğu paylar {K.lira(h['borsa'])} ediyor; holdingin kendi fiyatı {K.lira(m)}. " + (f"Yani fiyatı, sadece bu payların bile {y(ucuz)} altında. " if ucuz > 0 else "")
                   + "Borsada olmayan şirketleri ile kasası ve borcu bu hesapta yok.")
        yaz(f"<div class='bl-kart'><div class='bl-kart-ust'><span class='bl-soru'>Elindeki varlıklara göre fiyatı</span></div><div class='bl-metin'>{e(cum)} Holdingler çoğu zaman varlıklarının altında fiyatlanır; iskonto tek başına ucuzluk değildir ve yıllarca kapanmayabilir.</div></div>")
        with st.expander(f"Hesabın dökümü ({len(h['pay'])} şirket)", icon=":material/account_tree:"):
            sat = [[f"<b>{e(k)}</b>", y(o_, 1), _mr(v), y(v / h["nad"])] for k, o_, v in h["pay"]]
            sat += [["Borsada olmayan şirketleri", "–", _mr(h["diger"]), y(h["diger"] / h["nad"])], ["Net nakit", "–", _mr(h["nakit"]), y(h["nakit"] / h["nad"])]] if h["tam"] else []
            yaz(tablo_html(["Şirket", "Payı", "Payının değeri", "Toplamdaki yeri"], sat, alt="Net aktif değerin dökümü"))
            st.caption(f"Pay oranları: {h['kaynak']} ({t:%d.%m.%Y}). Borsadaki şirketler son kapanış değeriyle" + ("; borsada olmayanlar ve nakit şirketin kendi tablosundaki dolar tutarıyla, bugünkü kurla." if h["tam"] else "."))
    elif a["bist"] and a["kol"] == "Gayrimenkul" and c.get("pddd") and o.get("ozkaynak"):
        gm, stk = o.get("gm_pay"), (a["t"]["donem"][a["t"]["son"]].get("stok") or 0) / o["aktif"] if o.get("aktif") else None
        cum = f"Defterdeki net varlığı {K.lira(o['ozkaynak'])}, borsadaki fiyatı {K.lira(m)}: 100 liralık net varlık {s(100 * c['pddd'], 0)} liraya satılıyor." if m else ""
        ek = ("Varlığının çoğu yapım ya da satış aşamasındaki stok. Stok maliyetiyle yazılır, bu yüzden gerçek değeri defterdekinden farklı olabilir." if stk is not None and stk > .4 else
              f"Varlığının {y(gm)} kadarı kira ya da değer artışı için tuttuğu gayrimenkul; bunlar çoğu şirkette ekspertiz değeriyle yazılır, ekspertiz piyasada o fiyata satılacağı anlamına gelmez." if gm else "")
        if cum:
            yaz(f"<div class='bl-kart'><div class='bl-kart-ust'><span class='bl-soru'>Elindeki varlıklara göre fiyatı</span></div><div class='bl-metin'>{e(cum)} {e(ek)} Bu şirketlerde F/K'dan çok bu orana bakılır, çünkü kârın büyük kısmı değerleme farkından gelir.</div></div>")


# ---------- olaylar ----------
@st.cache_data(ttl=3600, max_entries=60, show_spinner=False)
def _olay(sembol: str, gun: str) -> dict:
    """{haber, sermaye}; gelmeyen kaynak None (boş liste ile karışmasın)."""
    from datetime import date as _d
    from arama import kisa_ad
    kod, b, ad = sembol.removesuffix(".IS"), _d.fromisoformat(gun), kisa_ad(sembol)
    z = {}
    for k, al in (("haber", lambda: olay.haberden(olay.haber_al(kod, ad), kod, (olay.kucuk(ad),) if ad else (), b)), ("sermaye", lambda: olay.sermayeden(olay.sermaye_al(kod), kod, b))):
        try:
            z[k] = al()
        except Exception:
            z[k] = None
    if None in z.values():
        raise _Eksik(z)                                                           # yarım sonuç önbelleğe girmez, sonraki açılışta yeniden denenir
    return z


class _Eksik(Exception):
    pass


def _olay_al(a: dict) -> dict:
    try:
        return _olay(a["sembol"], str(date.today()))
    except _Eksik as h:
        return h.args[0]


def _haber_satiri(a: dict, q: dict) -> str:
    kiy = olay.kiyas(q, a["c"].get("piyasa"), a["o"].get("satis"), _kur()) if q["tutar"] else ""
    bag = f"<a href='{e(q['link'])}' target='_blank' rel='noopener' style='color:var(--y1)'>{e(q['baslik'])}</a>" if str(q.get("link") or "").startswith("https://") else e(q["baslik"])
    return (f"<div class='bl-oku'><div class='bl-kucuk'>{q['tarih']:%d.%m.%Y} · {e(q['ad'])} · {e(q['kaynak'])}{f' ve {q['n'] - 1} haber daha' if q['n'] > 1 else ''}</div><div class='bl-gor'>{bag}</div><div class='bl-neden'>{e(' '.join(z for z in (kiy, q['bak']) if z))}</div></div>")


def _son_olay(a: dict) -> None:
    """Karnenin altında en yeni iki duyuru; tamamı Olaylar bölümünde."""
    h = _olay_al(a)["haber"]
    if h:
        yaz("<div class='bl-not'><b>Son duyurular</b>" + "".join(_haber_satiri(a, q) for q in h[:2]) + "</div>")
        st.caption("Haber başlıklarından okunur, puana katılmaz. Tamamı yukarıdaki **Olaylar** bölümünde.")


def _olaylar(a: dict) -> None:
    with st.spinner("Duyurular geliyor..."):
        z = _olay_al(a)
    st.markdown(f"##### Son {olay.HABER_GUN} günün duyuruları")
    if z["haber"] is None:
        st.info("Haber kaynağına şu an ulaşılamadı. Biraz sonra yeniden dene.")
    elif not z["haber"]:
        st.caption("Haberlerde geri alım, yeni iş, sermaye artırımı, birleşme ya da dava duyurusu bulunamadı. Bu, duyuru olmadığı anlamına gelmez; kap.org.tr'den bak.")
    else:
        yaz("<div class='bl-kart'>" + "".join(_haber_satiri(a, q) for q in z["haber"][:12]) + "</div>")
    st.markdown("##### Sermaye artırımı ve temettü, son üç yıl")
    if z["sermaye"] is None:
        st.info("Sermaye kaydı şu an okunamadı. Biraz sonra yeniden dene.")
    elif not z["sermaye"]:
        st.caption("Son üç yılda kayıt yok.")
    else:
        yaz(tablo_html(["Olay", "Ne oldu?"], [[f"<b>{e(q['ad'])}</b><div class='bl-kucuk'>{q['tarih']:%d.%m.%Y}</div>", f"<span style='white-space:normal'>{e(q['metin'])}</span>"] for q in z["sermaye"][:20]], alt="Sermaye artırımı ve temettü geçmişi"))
    st.caption("Duyurular haber başlıklarından okunur (KAP'ın sitesi otomatik okumaya kapalı); eksik ya da yanlış başlık olabilir, aslı kap.org.tr'dedir. Sermaye ve temettü kaydı İş Yatırım'dan. Bir duyurunun hisseyi yükselteceği ölçülmedi, "
               "temel puana ve teknik karara katılmaz. " + TAVSIYE)


def _fiyati(a: dict) -> None:
    o, c, x, tur = a["o"], a["c"], a["x"], a["o"]["tur"]
    q = next(z for z in a["karne"]["sorular"] if z["kod"] == "fiyat")
    yaz(f"<div class='bl-kart'><div class='bl-kart-ust'><span class='bl-soru'>Benzerlerine göre fiyatı</span>{rozet(q['durum'])}</div><div class='bl-metin'>{e(q['cumle'])}</div></div>")
    _net_deger(a)
    hep = [z for k, z in (K.bist() if a["bist"] else _abd()).items() if k != a["sembol"] and z["tur"] == tur]
    kod = [k for k in ("fk", "fd_favok", "pddd", "fd_satis", "nakit_verimi") if c.get(k) is not None or tur == SANAYI and k != "nakit_verimi"]
    g = a["gecmis"]
    sat = []
    for k in kod:
        ad, yon, bic, ne = evren.OLCU[k]
        gm = G.orta(g[k]) if g is not None and k in g else None
        sat.append([f"<b>{e(ad)}</b><div class='bl-kucuk'>{e(usta.para_dili(ne, a['bist']))}</div>", f"<b>{olcu_yaz(c.get(k), bic)}</b>", olcu_yaz(x["medyan"].get(k), bic), olcu_yaz(olcu.medyan([z.get(k) for z in hep]), bic), olcu_yaz(gm, bic)])
    if c.get("temettu_verimi"):
        sat.append([f"<b>Temettü verimi</b><div class='bl-kucuk'>100 {'liralık' if a['bist'] else 'dolarlık'} hisseye son bir yılda ödenen</div>", f"<b>{y(c['temettu_verimi'], 1)}</b>", "–", "–", "–"])
    yaz(tablo_html(["Ölçü", "Şirket", "Benzeri", "Borsa" if a["bist"] else "ABD", "Geçmişi"], sat, alt="Fiyat oranları karşılaştırması"))
    st.caption(f"Benzeri: {x['akran_ad']}, {len(x['akran'])} şirketin ortası. {'Borsa: Borsa İstanbul' if a['bist'] else 'ABD: büyük ABD şirketleri'}nin ortası. Geçmişi: son yılların ay sonu değerlerinin ortası; bilanço, açıklanmış sayılacağı günden önce kullanılmadı. Eksi kârda oran yazılmaz.")
    if g is not None and len(g) >= 12:
        var = [k for k in ("F/K", "PD/DD", "FD/FAVÖK") if g[{"F/K": "fk", "PD/DD": "pddd", "FD/FAVÖK": "fd_favok"}[k]].notna().sum() >= 12] or ["PD/DD"]
        if st.session_state.get("bl_gecmis") not in (None, *var):                 # önceki şirketin seçimi bu şirkette yoksa
            del st.session_state["bl_gecmis"]
        sec = st.segmented_control("Kendi geçmişiyle kıyasla", var, default=var[0], key="bl_gecmis", required=True) or var[0]
        k = {"F/K": "fk", "PD/DD": "pddd", "FD/FAVÖK": "fd_favok"}[sec]
        sr = g[k]
        if sr.notna().sum() >= 12:
            m, ust = float(sr.median()), float(sr.quantile(.97))
            fig = go.Figure(go.Scatter(x=sr.index, y=sr.clip(upper=ust * 1.3), mode="lines", line=dict(color=MAVI, width=2), name=sec, hovertemplate="%{x|%m.%Y}: %{y:.1f}<extra></extra>", connectgaps=False))
            fig.add_hline(y=m, line=dict(color=YAZI2, width=1.5, dash="dash"), annotation_text=f"ortası {s(m)}", annotation_font_color=YAZI, annotation_position="top left")
            z = sr.dropna()
            fig.add_trace(go.Scatter(x=[z.index[-1]], y=[z.iloc[-1]], mode="markers+text", marker=dict(size=9, color=MAVI, line=dict(color="#111827", width=2)), text=[s(float(z.iloc[-1]))], textposition="top center", textfont=dict(color=YAZI), hoverinfo="skip"))
            fig.update_layout(showlegend=False, title=dict(text=f"<b>{sec}</b>, ay sonlarında", font=dict(size=14, color=YAZI), x=0, y=.98))
            cizim(fig, "bl_carpan", 260, f"{sec} geçmişi")
    v = D.emsal_fiyatlari(a)
    if v["liste"]:
        st.markdown("##### Benzer şirketler gibi fiyatlansaydı")
        yaz(tablo_html(["Yöntem", f"Fiyat ({a['para']})", "Bugüne göre", "Dayanak"], [[e(b["ad"]), f"<b>{f(round(b['fiyat'], 1 if b['fiyat'] < 100 else 0))}</b>", y(b["fiyat"] / a["fiyat"] - 1, 0, True), e(b["nasil"])] for b in v["liste"]], alt="Emsal çarpanlarına göre fiyatlar"))
        st.caption("Hedef fiyat değildir. " + ("Yöntemler birbirinden çok farklı sonuç veriyor; hiçbirine güvenme." if v["dagnik"] else "Benzerlerinin hepsi pahalıysa bu hesap da pahalı çıkar."))
    if a["graham"]:
        yaz(f"<div class='bl-not'><b>Graham sayısı: {f(round(a['graham'], 1))} {e(a['para'])}.</b> Graham'ın iki sınırını (F/K 15, PD/DD 1,5) birlikte taşıyan en yüksek fiyat. Bugünkü fiyat {f(a['fiyat'])}. Az varlıkla çok kazanan şirketler (yazılım, marka) bu ölçüde hep pahalı görünür.</div>")
    n = D.nakit_tablosu(a)
    if n:
        with st.expander("Nakit akışı hesabı: varsayımını seç, değeri gör", icon=":material/calculate:"):
            yaz(tablo_html(["İstenen yıllık kazanç", *(f"Büyüme {y(q)}" for q in n["buyume"])], [[y(r), *(f(round(v_, 1 if v_ < 100 else 0)) for v_ in sat_)] for r, sat_ in zip(n["iskonto"], n["tablo"])], alt="Nakit akışı duyarlılık tablosu"))
            st.caption(f"Bir şirketin değeri, ömrü boyunca ortağa bırakacağı nakdin bugünkü karşılığıdır (Buffett'ın tanımı). Son {n['yil']} yılın ortalama serbest nakit marjı ({y(n['marj'], 1)}) kullanıldı. Oranlar enflasyonun üstüne eklenen, kanıtlanmamış varsayımlardır: hücreler arasındaki fark, bu hesabın ne kadar oynak olduğunu gösterir.")
    _iki_borsa(a["bist"])


@st.cache_data(ttl=43200, show_spinner=False)
def _abd_oku(tarih: str) -> dict:
    from bilanco import abd
    return {k: K.carpanli(v) for k, v in abd.oku()["sirket"].items()}


def _abd() -> dict:
    from bilanco import abd
    return _abd_oku(str(abd.oku()["cekim"]))


def _iki_borsa(bist: bool) -> None:
    """Neden Türk ve ABD hissesi birbiriyle kıyaslanmaz?"""
    tr, us = [[z for z in d.values() if z["tur"] == SANAYI] for d in (K.bist(), _abd())]
    if len(tr) < 50 or len(us) < 20:
        return
    sat = [[e(evren.OLCU[k][0]), olcu_yaz(olcu.medyan([z.get(k) for z in tr]), evren.OLCU[k][2]), olcu_yaz(olcu.medyan([z.get(k) for z in us]), evren.OLCU[k][2])] for k in ("fk", "fd_favok", "pddd", "roe_gercek")]
    with st.expander("Neden iki borsa ayrı kıyaslanıyor?", icon=":material/public:"):
        yaz(tablo_html(["Ortadaki şirket", f"Borsa İstanbul ({len(tr)})", f"ABD büyükleri ({len(us)})"], sat, alt="İki borsanın ortancaları"))
        st.markdown("Bir Türk hissesinin F/K'sı ABD'dekinden düşük diye ucuz sayılmaz. Türkiye'de faiz ve enflasyon yüksek, lira değer kaybediyor ve ülke riski büyük; yatırımcı aynı kâra daha az öder. Bu yüzden burada her hisse yalnız **kendi borsasındaki** benzerleriyle kıyaslanır.")


# ---------- 5. sektörü ----------
def _sektoru(a: dict) -> None:
    o, c, x, tur = a["o"], a["c"], a["x"], a["o"]["tur"]
    q = next(z for z in a["karne"]["sorular"] if z["kod"] == "sektor")
    yaz(f"<div class='bl-kart'><div class='bl-kart-ust'><span class='bl-soru'>{e(x['akran_ad'])}</span>{rozet(q['durum'])}</div><div class='bl-sayi'>{e(q['sayi'])}</div><div class='bl-metin'>{e(q['cumle'])}</div></div>")
    ben = {**o, **c}
    st.markdown("##### Nerede güçlü, nerede zayıf?")
    st.caption("Çubuk, şirketin benzerleri arasındaki yeridir: 100 en iyi, 0 en kötü. Borçta ve fiyatta düşük oran iyi sayılır.")
    bol = []
    for g, l in evren.GRUPLAR[tur].items():
        r = [(k, K.yuzdelik(ben.get(k), [z.get(k) for z in x["akran"].values()], evren.OLCU[k][1])) for k in l if ben.get(k) is not None]
        if r:
            bol.append(f"<div class='bl-kart'><div class='bl-kart-ust'><span class='bl-soru'>{e(g)}</span></div>" + "".join(f"<div class='bl-olcu'><span>{e(evren.OLCU[k][0])}</span><b>{olcu_yaz(ben[k], evren.OLCU[k][2])}</b><span class='bl-kucuk'>{olcu_yaz(x['medyan'].get(k), evren.OLCU[k][2])}</span><span class='bl-cubuk-h'>{cubuk(p)}</span></div>" for k, p in r) + "</div>")
    yaz("<div class='bl-olcu bl-olcu-bas'><span>Ölçü</span><b>Şirket</b><span class='bl-kucuk'>Benzerleri</span><span class='bl-cubuk-h'>Yeri</span></div><div class='bl-izgara'>" + "".join(bol) + "</div>")
    st.markdown("##### Bütün rakipler")
    hep = {**x["akran"], a["sembol"]: ben}
    pu = {k: K.puan(z, [w for m, w in hep.items() if m != k], K.BASARI[tur]) for k, z in hep.items()}
    sira = sorted(hep, key=lambda k: -(pu[k] if pu[k] is not None else -1))
    kisa = dict(satis_buyume="Büyüme", favok_marj="FAVÖK marjı", roe_gercek="Kârlılık", net_borc_favok="Borç (yıl)", faiz_marji="Faiz marjı", ozkaynak_aktif="Özkaynak payı", net_marj="Net marj")
    kol = ("satis_buyume", "favok_marj", "roe_gercek", "net_borc_favok", "fk", "pddd") if tur == SANAYI else ("satis_buyume", "faiz_marji", "roe_gercek", "ozkaynak_aktif", "fk", "pddd") if tur == BANKA else ("satis_buyume", "net_marj", "roe_gercek", "ozkaynak_aktif", "fk", "pddd")
    n = sira[:40] if a["sembol"] in sira[:40] else [*sira[:39], a["sembol"]]
    kod = lambda k: k.removesuffix(".IS")
    yaz(tablo_html(["Şirket", *(kisa.get(k, evren.OLCU[k][0]) for k in kol), "Piyasa değeri"], [[f"<span class='bl-kucuk'>{sira.index(k) + 1}.</span> <b>{e(kod(k))}</b>", *(olcu_yaz(hep[k].get(z), evren.OLCU[z][2]) for z in kol), _mr(hep[k].get("piyasa"))] for k in n], vurgu=n.index(a["sembol"]), alt="Rakipler tablosu"))
    st.caption("Sıra, kârlılık ve büyüme ölçülerinin ortalama yerine göredir; fiyat sıraya katılmaz. " + (f"{len(sira)} şirketin ilk {len(n)} tanesi yazıldı. " if len(sira) > len(n) else "") + f"Liste {pd.Timestamp(a['evren_tarihi']):%d.%m.%Y} tarihli." if a["evren_tarihi"] else "")
    _harita(a, hep)
    dg = [k for k in n if k != a["sembol"]]
    with st.container(horizontal=True, vertical_alignment="bottom", gap="small"):
        sec = st.selectbox("Bir rakibi aç", dg, index=None, format_func=lambda k: f"{kod(k)} · {hep[k].get('ad', '')}", placeholder="Şirket seç", key="bl_rakip")
        st.button("Aç", icon=":material/chevron_right:", key="bl_rakip_ac", disabled=not sec, on_click=_ac, args=(sec,))


def _ac(sembol: str | None) -> None:
    if sembol:
        st.session_state.update(acilacak_sembol=sembol.removesuffix(".IS"), acilacak_gorunum="Temel")


def _harita(a: dict, hep: dict) -> None:
    """Kârlılık ve fiyat tek resimde: sol üst köşe 'çok kazanan ve ucuz'."""
    k = "pddd" if a["o"]["tur"] != SANAYI else "fk"
    z = {q: (v[k], 100 * v["roe_gercek"]) for q, v in hep.items() if v.get(k) and v.get("roe_gercek") is not None and v[k] < 80 and -.6 < v["roe_gercek"] < 1}
    if len(z) < 6 or a["sembol"] not in z:
        return
    d = [q for q in z if q != a["sembol"]]
    xs, ys = [z[q][0] for q in d], [z[q][1] for q in d]
    fig = go.Figure(go.Scatter(x=xs, y=ys, mode="markers", marker=dict(size=9, color=GRI, line=dict(color="#0B0F19", width=2)), text=[q.removesuffix(".IS") for q in d], hovertemplate="%{text}<br>" + evren.OLCU[k][0] + " %{x:.1f}<br>Kârlılık %{y:.0f}<extra></extra>"))
    b = z[a["sembol"]]
    fig.add_trace(go.Scatter(x=[b[0]], y=[b[1]], mode="markers+text", marker=dict(size=14, color=TURUNCU, line=dict(color="#0B0F19", width=2)), text=[a["sembol"].removesuffix(".IS")], textposition="top center", textfont=dict(color=YAZI, size=14), hovertemplate="%{text}<extra></extra>"))
    fig.add_hline(y=float(np.median(ys)), line=dict(color=IZGARA, width=1))
    fig.add_vline(x=float(np.median(xs)), line=dict(color=IZGARA, width=1))
    fig.update_layout(showlegend=False, title=dict(text="<b>Kârlılık ve fiyat birlikte</b>: sol üst köşe çok kazanan ve ucuz", font=dict(size=14, color=YAZI), x=0, y=.98))
    fig.update_xaxes(title=evren.OLCU[k][0], type="log" if max(xs) / max(min(xs), .1) > 8 else "linear")
    fig.update_yaxes(title="Özkaynak kârlılığı (%)" + (", enflasyon düşülmüş" if a["bist"] else ""))
    cizim(fig, "bl_harita", 340, "Benzer şirketlerin kârlılık ve fiyat haritası")


# ---------- 6. enflasyon ----------
SURE = {"1 yıl": 1, "3 yıl": 3, "5 yıl": 5, "10 yıl": 10}


def _enflasyon(a: dict) -> None:
    ad = a["sembol"].removesuffix(".IS")
    st.markdown(f"##### {ad} enflasyonu yendi mi?")
    kazanc(a["sembol"], ad, "bl")
    if not a["bist"]:
        return
    t = a["t"]
    sat, net = olcu.yil_serisi(t, "satis" if a["o"]["tur"] != BANKA else "faaliyet_gelir"), olcu.yil_serisi(t, "net")
    y1 = sorted(sat)
    if len(y1) >= 4:
        st.markdown("##### Şirketin kendisi enflasyonun üstünde büyüdü mü?")
        ne = "gelirleri" if a["o"]["tur"] == BANKA else "satışı"
        b, u = sat[y1[0]], sat[y1[-1]]
        st.markdown(f"{y1[0]} yılından {y1[-1]} yılına {ne}, bugünkü parayla **{K.lira(b)}** tutarından **{K.lira(u)}** tutarına geldi: enflasyonun üstünde {K.deg(u / b - 1) if b > 0 else 'hesaplanamadı'}." + (f" Net kârı aynı hesapla {K.lira(net[y1[0]])} iken {K.lira(net[y1[-1]])} oldu." if y1[0] in net and y1[-1] in net else ""))
        st.caption("2022 ve sonrası enflasyon muhasebesiyle, öncesi o yılın ortalama fiyat düzeyiyle bugüne çevrildi. İki dönemin yöntemi farklı olduğu için sınırdaki değişim olduğundan büyük ya da küçük görünebilir." if t["endeksli"] else "Yıllar, o yılın ortalama fiyat düzeyiyle bugüne çevrildi.")


def kazanc(sembol: str, ad: str, on: str, tutar0: int = 100_000) -> None:
    """Paranın hissede, dolarda, altında ve enflasyon karşısında gelişimi. Enflasyon sayfası da bunu kullanır."""
    with st.container(horizontal=True, gap="small", vertical_alignment="bottom"):
        tutar = st.number_input("Yatırılan para (TL)", min_value=1_000, value=tutar0, step=10_000, key=f"{on}_tutar")
        sure = st.segmented_control("Ne kadar önce?", list(SURE), default="5 yıl", key=f"{on}_sure", required=True)
    bas = date.today() - timedelta(days=round(365.25 * SURE[sure]))
    try:
        p, d = _fiyatlar(sembol)
    except Exception:
        st.warning("Fiyat geçmişi alınamadı; biraz sonra yeniden dene.")
        return
    tl = sembol.endswith(".IS") or sembol in ("USDTRY=X", "EURTRY=X", "GBPTRY=X")
    kur = _dolar_kuru()
    g = _seri(p, d, bas)
    if g is None or (g.index[0].date() - bas).days > 20:
        st.info(f"{ad} için {sure} önceki fiyat yok; daha kısa süre seç.")
        return
    if not tl:
        g = g * kur.reindex(g.index, method="ffill")
    seri = {ad: g / g.iloc[0] * tutar}
    k0 = kur[kur.index >= pd.Timestamp(bas)]
    if sembol != "USDTRY=X" and len(k0):
        seri["Dolar"] = k0 / k0.iloc[0] * tutar
    try:
        al = _seri(*_fiyatlar("GC=F"), bas)
        al = al * kur.reindex(al.index, method="ffill")
        seri["Gram altın"] = al / al.iloc[0] * tutar
    except Exception:
        pass
    enf, tahmin = G.enflasyon_carpani(bas)
    ger = tutar * enf
    son = float(seri[ad].iloc[-1])
    gk = son / ger - 1
    k = "iyi" if gk > .02 else "zayif" if gk < -.02 else "orta"
    yaz("<div class='bl-izgara uclu'>" + "".join(f"<div class='bl-kart'><div class='bl-etiket'>{e(b)}</div><div class='bl-sayi {r}'>{v}</div><div class='bl-kucuk'>{e(z)}</div></div>" for b, v, z, r in (
        (f"{ad} ile bugün", f"{f(round(son))} TL", f"{K.deg(son / tutar - 1)}, temettüler yeniden yatırıldı", ""),
        ("Fiyatlar aynı sürede", f"{s(enf)} kat", f"Aynı şeyleri almak için {f(round(ger))} TL gerekir", ""),
        ("Gerçek kazanç", y(gk, 0, True), "alım gücün arttı" if k == "iyi" else "alım gücün azaldı" if k == "zayif" else "alım gücün aynı kaldı", f"bl-yazi-{k}"))) + "</div>")
    ay = pd.date_range(pd.Timestamp(bas), pd.Timestamp(date.today()), freq="MS")
    enfs = pd.Series([tutar * G.enflasyon_carpani(bas, q.date())[0] for q in ay], index=ay)
    fig = go.Figure()
    for (n, z), r in zip(seri.items(), (MAVI, TURUNCU, TURKUAZ)):
        w = z.resample("W").last().dropna()
        fig.add_trace(go.Scatter(x=w.index, y=w, name=n, mode="lines", line=dict(color=r, width=2.5 if n == ad else 1.75), hovertemplate="%{y:,.0f} TL"))
    fig.add_trace(go.Scatter(x=enfs.index, y=enfs, name="Enflasyon", mode="lines", line=dict(color=YAZI2, width=1.75, dash="dash"), hovertemplate="%{y:,.0f} TL"))
    fig.update_layout(hovermode="x unified")
    fig.update_xaxes(hoverformat="%d.%m.%Y")
    cizim(fig, f"{on}_kazanc", 320, f"{ad}, dolar, altın ve enflasyon karşılaştırması")
    sir = sorted([(n, float(z.iloc[-1])) for n, z in seri.items()] + [("Enflasyon", ger)], key=lambda q: -q[1])
    st.caption("Sıralama: " + ", ".join(f"{n} {f(round(v))} TL" for n, v in sir) + f". Vergi ve komisyon yok. Enflasyon {E.KAYNAK}, son ay {E.ay_adi(E.son_ay())}" + ("; içinde bulunulan ayın enflasyonu henüz açıklanmadı, hesaba katılmadı" if tahmin else "") + ". Geçmiş, geleceği göstermez.")


def _seri(p: pd.Series, d: pd.Series | None, bas: date) -> pd.Series | None:
    """Temettüler yeniden yatırılmış değer serisi (başlangıçta fiyatın kendisi)."""
    p = p.copy()
    p.index = pd.DatetimeIndex(p.index).tz_localize(None).normalize()
    p = p[p.index >= pd.Timestamp(bas)]
    if len(p) < 2:
        return None
    if d is not None and len(d) and (d > 0).any():
        m = d[d > 0].copy()
        m.index = pd.DatetimeIndex(m.index).tz_localize(None).normalize()
        kat = pd.Series(1.0, index=p.index)
        for g, v in m[m.index > p.index[0]].items():
            q = p[p.index >= g]
            if len(q):
                kat[kat.index >= q.index[0]] *= 1 + float(v) / float(q.iloc[0])
        p = p * kat
    return p


def _beklenti_tablosu(a: dict) -> None:
    """Bilançoda beklenti ile gelen kâr yan yana, altında sıradaki bilanço. Yalnız Yahoo'nun beklenti topladığı şirketlerde."""
    from kurum import gundem
    try:
        b = _beklenti(a["sembol"])
    except Exception:
        return
    t = gundem.beklenti_tablosu(b["bilanco"]["liste"]) if b and b["bilanco"] else []
    if not t:
        return
    st.markdown("##### Kâr beklentiyi karşıladı mı?")
    st.dataframe(pd.DataFrame(t), hide_index=True, width="stretch", alt="Beklenen ve açıklanan hisse başı kâr")
    h, m = b["h"], "Hisse başına çeyreklik kâr. Beklenti analistlerin tahminidir (Yahoo Finance); küçük şirketlerde tek bir analistin sayısı olabilir."
    if h.get("sonraki") and h["sonraki"] >= str(date.today()):
        q = _siradaki_beklenti(a["sembol"], str(date.today()))
        st.markdown(f"**Sıradaki bilanço:** {pd.Timestamp(h['sonraki']):%d.%m.%Y} (tahminî gün)" + (f"; beklenen hisse başı kâr {f(round(q, 2))}." if q is not None else "."))
    st.caption(m + " Beklentiyi aşan bilançonun sonradan kazandırdığı ölçümümüzde kanıtlanmadı. " + TAVSIYE)


@st.cache_data(ttl=43200, max_entries=100, show_spinner=False)
def _siradaki_beklenti(sembol: str, gun: str) -> float | None:
    try:
        import yfinance as yf
        v = (yf.Ticker(sembol).calendar or {}).get("Earnings Average")
        return float(v) if v is not None and np.isfinite(float(v)) else None
    except Exception:
        return None


# ---------- 7. notlar ----------
@st.cache_data(ttl=43200, max_entries=100, show_spinner=False)
def _beklenti(sembol: str) -> dict | None:
    """Analist hedefi, beklenen kâr ve bilanço takvimi: yalnız Yahoo'da var. Kayıtlı liste yoksa o an alınır."""
    from kurum import temel
    h = (temel.oku_dosya() if sembol.endswith(".IS") else temel.oku_abd())["hisseler"].get(sembol)
    if h is None:
        from kurum.temel_veri import topla
        h = topla(sembol)
    return dict(h=h, bilanco=temel.bilanco_karnesi(h), ileri=temel.carpanlar(h)[1])


def _notlar(a: dict) -> None:
    for n in a["notlar"]:
        yaz(f"<div class='bl-not'>{e(n)}</div>")
    try:
        b = _beklenti(a["sembol"])
    except Exception:
        b = None
    if b:
        h, k = b["h"], b["bilanco"]
        m = []
        if h.get("hedef") and (h.get("analist") or 0) >= 3 and 1 / 3 < h["hedef"] / a["fiyat"] < 3:
            m.append(f"**Analist hedefi:** {int(h['analist'])} analistin 12 aylık hedef ortalaması {f(round(h['hedef'], 1))} (en düşük {f(round(h['hedef_alt'], 1))}, en yüksek {f(round(h['hedef_ust'], 1))}); bugünkü fiyata göre {y(h['hedef'] / a['fiyat'] - 1, 0, True)}. " + (f"Yıllık enflasyon {y(E.yillik())} olduğu için bundan küçük bir hedef gerçekte kayıptır." if a["bist"] else "Hedefler çoğu zaman iyimserdir."))
        if b["ileri"] and a["c"].get("fk"):
            m.append(f"**Beklenen F/K:** {s(b['ileri'])}. Bugünkü F/K {s(a['c']['fk'])}; " + ("analistler kârın artmasını bekliyor." if b["ileri"] < .95 * a["c"]["fk"] else "analistler kârın azalmasını bekliyor." if b["ileri"] > 1.05 * a["c"]["fk"] else "analistler kârda belirgin değişim beklemiyor.") + (" Nominal beklentidir: enflasyonu içerir." if a["bist"] else ""))
        if k:
            m.append(f"**Bilanço karnesi:** beklenti bilinen son {k['n']} açıklamanın {k['ustunde']} tanesinde kâr beklentiyi aştı. Beklentiyi aşan bilançonun sonradan kazandırdığını kendi ölçümümüzde kanıtlayamadık.")
        if h.get("sonraki") and h["sonraki"] >= str(date.today()):
            m.append(f"**Sıradaki bilanço:** {pd.Timestamp(h['sonraki']):%d.%m.%Y} (kaynağın tahmini; KAP'tan doğrula).")
        if m:
            st.markdown("\n\n".join(m).replace("$", "\\$"))
    st.markdown("##### Bu rakamlar nereden geliyor?")
    st.markdown((f"Mali tablolar İş Yatırım'ın yayımladığı KAP bildirimlerinden, enflasyon TCMB'nin tablosundan ({E.ay_adi(E.son_ay())}: yıllık {y(E.yillik(), 1)}), fiyatlar Yahoo Finance'ten (yaklaşık 15 dakika gecikmeli)." if a["bist"] else f"Mali tablolar: {a['t']['kaynak']}. SEC hisse fiyatı yayımlamaz: fiyat, piyasa değeri ve sektör Yahoo Finance'ten.")
                + " Bilançonun aslı her zaman üstündür: " + ("kap.org.tr." if a["bist"] else "sec.gov."))
    st.caption("Temel analiz, sayfadaki teknik kararı değiştirmez. Bilanço ve ucuzluk puanının hisse seçimine katkısı kendi ölçümlerimizde kanıtlanmadı. Uzun vadeli yatırımda şirketi tanımak için kullan. " + TAVSIYE)


CIZ = dict(zip(BOLUM, (_karne, _ustalar, _bilanco, _fiyati, _sektoru, _olaylar, _enflasyon, _notlar)))


def temel_ekrani(sembol: str, fiyat: float) -> bool:
    """Ekranı çizer. Mali tablo alınamazsa False döner; çağıran taraf önceki ekrana geçer."""
    try:
        with st.spinner("Bilançolar okunuyor..."):
            a = nesne(sembol, fiyat)
    except LookupError:                                                           # kaynakta hiç tablosu yok (leasing, faktoring, fon): önceki ekranın da verisi yoksa nedeni yazılır
        from kurum import temel
        if sembol in (temel.oku_dosya() if sembol.endswith(".IS") else temel.oku_abd())["hisseler"]:
            return False
        st.info("Bu şirketin mali tabloları kaynağımızda yok. Leasing, faktoring ve finansman şirketlerinde ve fonlarda bu normaldir. " + ("Bilançosuna kap.org.tr adresinden bak." if sembol.endswith(".IS") else ""))
        return True
    except Exception:
        return False
    _ust(a)
    if a["t"].get("yedek"):
        _gelince_yenile(sembol, a["t"]["cekim"])
    bl = BOLUM if a["bist"] else tuple(q for q in BOLUM if q != "Olaylar")           # olay kaynağı yalnız Borsa İstanbul
    if st.session_state.get("bl_bolum") not in (None, *bl):
        st.session_state["bl_bolum"] = bl[0]
    b = st.pills("Temel analiz bölümü", bl, key="bl_bolum", default=BOLUM[0], required=True, label_visibility="collapsed") or BOLUM[0]
    CIZ[b](a)
    return True
