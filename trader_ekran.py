"""Eski TRADER sekmesi (24.12.2026'da ekrandan kaldırıldı; trader_ekrani() panelde çağrılmaz) ve Araçlar → Analist karnesi
(kayit_ekrani: analist çağrıları, gerçek işlemler; alım ya da stop üretmez). Hesaplar trader_kurulum.py'de; burada yalnızca ekran, kayıtlar ve formlar.
Kişisel kayıtlar (sanal/gerçek işlemler, analist çağrıları, trader ayarı) kayitlar.py'den geçer.
Yatırım tavsiyesi değildir."""
import html
import io
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import kayitlar as K
import trader_kurulum as T
from olcum.evren import BIST
from risk.gunluk import _gun, _sayi

KOK = Path(__file__).resolve().parent
SANAL, GERCEK, CAGRI = "sanal_islemler", "gercek_islemler", "analist_cagrilari"   # kayitlar.py türleri
SANAL_ALAN = ["kayit", "sembol", "kod", "sinyal_tarih", "stop", "tp1", "tp2", "risk", "lot", "sermaye"]
GERCEK_ALAN = ["tarih", "sembol", "alis", "adet", "zarar_kes", "satis_tarihi", "satis"]
CAGRI_ALAN = ["tarih", "sembol", "kanal", "giris", "zarar_kes", "hedef1", "hedef2"]
f_ = T._f


def _e(x):
    return html.escape(str(x), quote=False)


def _simdi():
    return datetime.now(timezone.utc) + timedelta(hours=3)


def _kod(s):
    return s[:-3] if s.endswith(".IS") else s


def _yz(x, nd=1, isaret=True):
    if x is None or not np.isfinite(x):
        return "—"
    return (f"%{x * 100:+.{nd}f}" if isaret else f"%{x * 100:.{nd}f}").replace(".", ",").replace("-", "−")


# ---------------------------------------------------------------- veri
@st.cache_data(ttl=1800, show_spinner="BIST hisseleri ve BIST100 indiriliyor...")
def _veri(_gun):
    import yfinance as yf
    from olcum.gunluk_defter import _kesinlesmemisi_at
    sem = BIST + ["XU100.IS"]
    out = {}
    try:
        df = yf.download(sem, period="5y", auto_adjust=True, group_by="ticker", threads=True, progress=False)
    except Exception:
        return out
    simdi = _simdi()
    for s in sem:
        try:
            x = df[s][["Open", "High", "Low", "Close", "Volume"]].dropna(subset=["Close"])
            x.index = pd.DatetimeIndex(x.index).tz_localize(None).normalize()
            x = _kesinlesmemisi_at(x, s, simdi)       # gün içi yok: bugünün mumu kapanmadıysa kullanılmaz
            if len(x) >= 260:
                out[s] = x
        except Exception:
            continue
    from veri import bosluk_doldur                    # Yahoo'nun geç ya da eksik verdiği işlem günü; açık mum yine atılır
    dolu = bosluk_doldur(out)
    return {s: x if x is out[s] else _kesinlesmemisi_at(x, s, simdi) for s, x in dolu.items()}


@st.cache_data(ttl=3600, show_spinner=False)
def _tek_fiyat(sembol, _gun):
    import yfinance as yf
    try:
        x = yf.Ticker(sembol).history(period="5y", auto_adjust=True)
        x.index = pd.DatetimeIndex(x.index).tz_localize(None).normalize()
        return x[["Open", "High", "Low", "Close", "Volume"]].dropna(subset=["Close"])
    except Exception:
        return None


def _siralar():
    import siralama as S
    k = S.son_siralama_oku()
    if not k or not k.get("son"):
        return {}, None
    return {z["sembol"]: i + 1 for i, z in enumerate(k["son"].get("liste") or [])}, k["son"].get("tarih")


@st.cache_data(ttl=1800, show_spinner="Kurulumlar aranıyor...")
def _tarama(_gun):
    v = _veri(_gun)
    xu = v.get("XU100.IS")
    hisse = {s: x for s, x in v.items() if s != "XU100.IS"}
    sira, _ = _siralar()
    return T.tara(hisse, xu, sira)


# ---------------------------------------------------------------- kayıtlar
# Kişisel kayıtlar kayitlar.py'den geçer (bilgisayarda CSV, sitede kullanıcının kendi veritabanı kayıtları).
# Sitede girişsiz ziyaretçi: okuma boş, kaydetme "giriş yap" uyarısı. Okunamazsa KayitHatasi ekrana hata olarak çıkar.
def _oku(tur, alan):
    try:
        ham = K.oku(tur)
    except K.GirisGerekli:
        return pd.DataFrame(columns=alan)
    tampon = io.StringIO()
    ham.to_csv(tampon, index=False)
    tampon.seek(0)
    df = pd.read_csv(tampon)
    for a in alan:
        if a not in df:
            df[a] = None
    return df[alan]


def _yaz(df, tur):
    """True: kaydedildi. Değilse ekrana nedenini yazar ve False döner (kaydedilmiş gibi gösterilmez)."""
    try:
        K.yaz(tur, df)
        return True
    except K.GirisGerekli:
        st.warning("Kaydetmek için giriş yap (Google). Analizler girişsiz de açık.")
    except K.KayitHatasi as ex:
        st.error(f"Kaydedilemedi: {ex} Değişiklik saklanmadı.")
    return False


def _ayar():
    try:
        return K.ayar_oku("trader_ayar", {"sermaye": 100000.0})
    except (K.GirisGerekli, K.KayitHatasi):
        return {"sermaye": 100000.0}


def _ayar_yaz(a):
    try:
        K.ayar_yaz("trader_ayar", a)
    except K.GirisGerekli:
        pass                                   # girişsiz: sermaye yalnızca bu oturumda kullanılır
    except K.KayitHatasi as ex:
        st.error(f"Sermaye ayarı kaydedilemedi: {ex}")


def sanal_durumlar(veriler):
    """Her sanal işlemin güncel durumu (islem_yonet). Dönüş: DataFrame."""
    df = _oku(SANAL, SANAL_ALAN)
    sat = []
    hz = {}
    for _, r in df.iterrows():
        x = veriler.get(r["sembol"])
        if x is None:
            sat.append({**r.to_dict(), "durum": "veri yok"})
            continue
        if r["sembol"] not in hz:
            hz[r["sembol"]] = T.hazirla(x)
        z = T.sanal_islem_durumu(r, hz[r["sembol"]])
        sat.append({**r.to_dict(), **{k: v for k, v in z.items() if k != "parcalar"}})
    return pd.DataFrame(sat)


def sanal_hesap(sd, sermaye0):
    """Sanal hesabın değeri ve tepeden düşüşü (kapanan + açık işlemlerin şimdiki değeri)."""
    if sd is None or not len(sd):
        return {"deger": sermaye0, "dusus": 0.0, "acik": 0}
    sd = sd.copy()
    for k in ("giris", "getiri", "acik_getiri", "cikis_tarih"):
        if k not in sd:
            sd[k] = np.nan
    kap = sd[sd["durum"] == "kapandi"].sort_values("cikis_tarih")
    kar = (kap["lot"].astype(float) * kap["giris"].astype(float) * kap["getiri"].astype(float)).to_numpy()
    egri = sermaye0 + np.cumsum(kar) if len(kar) else np.array([sermaye0])
    acik = sd[sd["durum"].isin(["acik", "bekliyor"])]
    ak = float((acik["lot"].astype(float) * acik["giris"].astype(float).fillna(0)
                * acik["acik_getiri"].astype(float).fillna(0)).sum()) if len(acik) else 0.0
    deger = float(egri[-1]) + ak
    tepe = max(float(np.max(egri)), sermaye0, deger)
    return {"deger": deger, "dusus": deger / tepe - 1, "acik": int(len(acik))}


# ---------------------------------------------------------------- grafik
def kurulum_grafigi(x, k=None, izle=None, gun=120):
    d = x.tail(gun)
    fig = go.Figure(go.Candlestick(x=d.index, open=d["Open"], high=d["High"], low=d["Low"], close=d["Close"],
                                   increasing_line_color="#22C55E", decreasing_line_color="#EF4444", name="Fiyat"))
    s50 = x["Close"].rolling(50).mean().tail(gun)
    fig.add_trace(go.Scatter(x=d.index, y=s50, line=dict(color="#EAB308", width=1), name="50 günlük ort. (sarı)"))
    cizgi = []
    if k:
        a0, a1 = k["seviye"]
        if k["kod"] in ("K3", "K4") or abs(a1 - a0) < 1e-9:
            a0, a1 = a0 - 0.15 * k["atr"], a0 + 0.15 * k["atr"]
        fig.add_hrect(y0=a0, y1=a1, fillcolor="rgba(34,197,94,0.15)", line_width=0)
        cizgi = [("GİRİŞ", k["giris"], "#E5E7EB"), ("ZARAR KES", k["stop"], "#EF4444"), ("TP1", k["tp1"], "#22C55E")]
        if k.get("tp2"):
            cizgi.append(("TP2", k["tp2"], "#16A34A"))
    elif izle:
        cizgi = [("TETİK", izle["tetik"], "#EAB308")]
    for ad, y, renk in cizgi:
        fig.add_hline(y=y, line=dict(color=renk, width=1.4, dash="dot" if ad != "GİRİŞ" else "solid"),
                      annotation_text=f"{ad} {f_(y)}", annotation_position="right", annotation_font_color=renk)
    fig.update_layout(template="plotly_dark", height=430, margin=dict(l=10, r=90, t=10, b=10), showlegend=False,
                      xaxis_rangeslider_visible=False, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
    fig.update_xaxes(rangebreaks=[dict(bounds=["sat", "mon"])])
    return fig


# ---------------------------------------------------------------- bölümler
def _piyasa_bandi(piy, n, hesap):
    ek = ""
    if hesap["dusus"] <= -T.PORTFOY_DUR:
        ek = (f"<div style='margin-top:6px;color:#FCA5A5;font-weight:700'>Sanal hesap tepeden {_yz(hesap['dusus'])} düştü: "
              "yeni işlem durdu (kural: %10).</div>")
    st.markdown(
        f"<div style='border:1px solid #1F2937;border-radius:10px;padding:10px 14px;margin-bottom:10px'>"
        f"<div style='display:flex;align-items:center;gap:10px'>"
        f"<span style='width:14px;height:14px;border-radius:50%;background:{piy['renk']};display:inline-block'></span>"
        f"<span style='font-size:1.15rem;font-weight:700;color:{piy['renk']}'>{_e(piy['metin'])}</span>"
        f"<span style='color:#E5E7EB;margin-left:auto;font-size:1.05rem'>Bugün <b>{n}</b> temiz kurulum var</span></div>"
        f"<div style='color:#9CA3AF;font-size:.88rem;margin-top:4px'>{_e(piy.get('aciklama', ''))}</div>{ek}</div>",
        unsafe_allow_html=True)


def _rozet_html(k):
    return (f"<span style='border:1px solid {k['rozet_renk']};color:{k['rozet_renk']};border-radius:999px;"
            f"padding:1px 8px;font-size:.78rem'>{_e(k['rozet_etiket'])}</span>")


def _tetik_karti(i, k, piy, sermaye, hesap, sanal_acik_mi):
    risk = piy.get("risk", 0.0)
    lot, lot_not = T.lot_hesapla(k["giris"], k["stop"], sermaye, risk if risk > 0 else T.RISK["yesil"])
    etiket, renk = T.baslik_etiketi(k, piy.get("durum"))
    buyuk = etiket == "ŞİMDİ AL"
    sira = f" · aylık güç sırası {k['sira']}." if k.get("sira") else ""
    with st.container(border=True):
        st.markdown(
            f"<div style='display:flex;justify-content:space-between;align-items:center'>"
            f"<div><span style='font-size:1.2rem;font-weight:700'>{_e(_kod(k['sembol']))}</span> "
            f"<span style='color:#9CA3AF'>· {k['kod']} {_e(k['ad'])}</span></div>"
            f"<div style='color:#E5E7EB'>Güç puanı <b>{k['puan']}</b>/100</div></div>"
            f"<div style='font-size:{'1.15rem' if buyuk else '.92rem'};font-weight:700;color:{renk};margin:4px 0'>{_e(etiket)}</div>"
            f"<div class='mono' style='color:#E5E7EB'>{_e(T.kart_satiri(k, lot))}</div>"
            f"<div style='margin-top:6px'>{_rozet_html(k)} <span style='color:#9CA3AF;font-size:.8rem'>{_e(k['rozet_ek'])}{_e(sira)}</span></div>"
            + (f"<div style='color:#9CA3AF;font-size:.78rem'>{_e(lot_not)}</div>" if lot_not else ""),
            unsafe_allow_html=True)
        c1, c2 = st.columns(2)
        if c1.button("Analiz ve grafik", key=f"tr_sec_{i}", width="stretch"):
            st.session_state["trader_sec"] = ("tetik", i)
        engel = None
        if piy.get("durum") == "kirmizi":
            engel = "Piyasa kötü: yeni alım yok"
        elif hesap["acik"] >= T.MAKS_ISLEM:
            engel = f"Aynı anda en fazla {T.MAKS_ISLEM} işlem"
        elif hesap["dusus"] <= -T.PORTFOY_DUR:
            engel = "Sanal hesap %10 düştü"
        elif sanal_acik_mi(k):
            engel = "Bu kurulum zaten sanal işlemde"
        elif not K.yetkili():
            engel = "Sanal işlem kaydetmek için giriş yap"
        if c2.button("Sanal al", key=f"tr_sanal_{i}", width="stretch", disabled=bool(engel), help=engel):
            df = _oku(SANAL, SANAL_ALAN)
            df.loc[len(df)] = [f"{_simdi():%Y-%m-%d %H:%M}", k["sembol"], k["kod"], f"{k['tarih']:%Y-%m-%d}", k["stop"],
                               k["tp1"], k.get("tp2"), risk, lot, sermaye]
            if _yaz(df, SANAL):
                st.success("Sanal işlem kaydedildi: yarın açılışta alınmış sayılır, kurallarla kendiliğinden yönetilir.")


def bugun_bolumu(tar, veriler, sermaye):
    piy = tar["piyasa"]
    sd = sanal_durumlar(veriler)
    hesap = sanal_hesap(sd, sermaye)
    _piyasa_bandi(piy, len(tar["tetik"]), hesap)

    def sanal_acik_mi(k):
        if not len(sd):
            return False
        m = (sd["sembol"] == k["sembol"]) & (sd["kod"] == k["kod"]) & (sd["sinyal_tarih"].astype(str) == f"{k['tarih']:%Y-%m-%d}")
        return bool(m.any())

    sol, sag = st.columns([1, 1.25])
    with sol:
        st.markdown("#### Bugün tetiklenenler")
        if not tar["tetik"]:
            st.info("Bugün dört kurulumun hiçbiri tetiklenmedi. İyi trader çoğu gün işlem yapmaz; aşağıdaki "
                    "\"Yarın izle\" listesine bak.")
        for i, k in enumerate(tar["tetik"]):
            _tetik_karti(i, k, piy, sermaye, hesap, sanal_acik_mi)
        st.markdown("#### Yarın izle")
        st.caption("Kuruluma bir adım kalanlar. Ölçülmedi; yalnızca yarın neye bakılacağını söyler.")
        if not tar["izle"]:
            st.write("Şu an kuruluma yakın hisse yok.")
        for j, z in enumerate(tar["izle"][:12]):
            c1, c2 = st.columns([5, 1])
            c1.markdown(f"**{_e(_kod(z['sembol']))}** ({f_(z['fiyat'])}) · {z['kod']}: {_e(z['cumle'])}")
            if c2.button("Grafik", key=f"tr_iz_{j}"):
                st.session_state["trader_sec"] = ("izle", j)
    with sag:
        sec = st.session_state.get("trader_sec")
        if sec is None and tar["tetik"]:
            sec = ("tetik", 0)
        elif sec is None and tar["izle"]:
            sec = ("izle", 0)
        if sec and sec[0] == "tetik" and sec[1] < len(tar["tetik"]):
            k = tar["tetik"][sec[1]]
            x = veriler[k["sembol"]]
            st.markdown(f"#### {_e(_kod(k['sembol']))} · {k['kod']} {_e(k['ad'])}")
            st.plotly_chart(kurulum_grafigi(x, k), width="stretch", key="tr_grafik")
            d = T.hazirla(x)
            st.markdown("**Analist anlatımı**")
            for c in T.anlatim(k, d, None, piy):
                st.markdown(f"- {_e(c)}")
            st.caption(T.ACIKLAMA[k["kod"]] + " Güç puanı: " + ", ".join(f"{a} {b}" for a, b in k["puan_parca"].items())
                       + ". Anlatım ve güç puanı ölçülmedi. Yatırım tavsiyesi değildir.")
        elif sec and sec[0] == "izle" and sec[1] < len(tar["izle"]):
            z = tar["izle"][sec[1]]
            st.markdown(f"#### {_e(_kod(z['sembol']))} · yarın izle ({z['kod']})")
            st.plotly_chart(kurulum_grafigi(veriler[z["sembol"]], izle=z), width="stretch", key="tr_grafik_iz")
            st.write(z["cumle"])
            st.caption("Bu henüz kurulum değil; şart gerçekleşirse yarın \"Bugün tetiklenenler\"de çıkar.")


def sanal_bolumu(veriler, sermaye):
    sd = sanal_durumlar(veriler)
    hesap = sanal_hesap(sd, sermaye)
    st.markdown(f"Sanal hesap: **{f_(hesap['deger'])} TL** (başlangıç {f_(sermaye)} TL) · tepeden düşüş "
                f"{_yz(hesap['dusus'])} · açık işlem {hesap['acik']}/{T.MAKS_ISLEM}. Gerçek para yok.")
    if not len(sd):
        st.info("Henüz sanal işlem yok. \"Bugün\" ekranında bir kurulumda \"Sanal al\"a bas.")
        return
    ad = {"bekliyor": "yarın açılışta alınacak", "acilmadi": "açılmadı", "acik": "açık", "kapandi": "kapandı",
          "veri yok": "veri yok"}
    g = pd.DataFrame({
        "Hisse": sd["sembol"].map(_kod), "Kurulum": sd["kod"], "Sinyal günü": sd["sinyal_tarih"],
        "Durum": sd["durum"].map(lambda v: ad.get(v, v)), "Lot": sd["lot"],
        "Giriş": sd.get("giris", pd.Series(np.nan, index=sd.index)).astype(float).map(f_),
        "Zarar kes (şimdi)": [f_(float(r.get("stop_simdi", r["stop"]))) if r["durum"] == "acik" else f_(float(r["stop"]))
                              for _, r in sd.iterrows()],
        "TP1": sd["tp1"].astype(float).map(f_),
        "Sonuç": [_yz(r.get("getiri")) if r["durum"] == "kapandi" else
                  (_yz(r.get("acik_getiri")) + " (açık)" if r["durum"] == "acik" else "—") for _, r in sd.iterrows()],
        "Nasıl kapandı": sd.get("sonuc", pd.Series(None, index=sd.index, dtype=object)).fillna("—"),
    })
    st.dataframe(g, hide_index=True, width="stretch")
    st.caption("Kurallar: yarın açılışta giriş; TP1'de yarısı satılır ve zarar kes girişe çekilir; kalan yarı TP2'de ya da "
               "10 günlük ortalamanın altında kapanışta; en geç 20 iş günü; açılış zarar kesin altındaysa açılıştan çıkış. "
               "Geçmiş ölçümle aynı fonksiyon (trader_kurulum.islem_yonet).")
    if st.button("Son sanal işlemi sil", key="tr_sanal_sil"):
        df = _oku(SANAL, SANAL_ALAN)
        if _yaz(df.iloc[:-1], SANAL):
            st.rerun()


def _karne_goster(baslik, k):
    st.markdown(f"**{baslik}**")
    if not k.get("n"):
        st.write("Kapanmış işlem yok.")
        return
    c = st.columns(6)
    c[0].metric("İşlem", k["n"])
    c[1].metric("Kazanma oranı", _yz(k["kazanma"], 0, False))
    c[2].metric("Ortalama R", "—" if k.get("ort_R") is None else f"{k['ort_R']:.2f}".replace(".", ","))
    c[3].metric("Toplam (1/5 pozisyonla)", _yz(k["toplam"]))
    c[4].metric("En büyük düşüş", _yz(k["en_buyuk_dusus"]))
    c[5].metric("XU100'e göre (işlem başı)", _yz(k.get("xu_fark"), 2))
    if k.get("az"):
        st.caption(f"{k['n']} işlem: henüz karar için az (en az 30).")


def karne_bolumu(veriler, sanal=True):
    xu = veriler.get("XU100.IS")
    if sanal:
        sd = sanal_durumlar(veriler)
        kap = sd[sd["durum"] == "kapandi"] if len(sd) else sd
        _karne_goster("Sanal işlemler", T.karne(kap[["giris_tarih", "cikis_tarih", "getiri", "R"]] if len(kap) else None, xu))
        st.divider()
    st.markdown("**Gerçek işlemlerim** (elle gir; satılmadıysa satış boş kalır)")
    df = _oku(GERCEK, GERCEK_ALAN)
    for a in ("tarih", "satis_tarihi"):
        df[a] = pd.to_datetime(df[a].map(_gun), errors="coerce")
    for a in ("alis", "adet", "zarar_kes", "satis"):
        df[a] = df[a].map(_sayi).astype(float)
    ed = st.data_editor(df, num_rows="dynamic", hide_index=True, width="stretch", key="tr_gercek",
                        column_config={"tarih": st.column_config.DateColumn("Alış tarihi"),
                                       "sembol": st.column_config.TextColumn("Hisse (ör. THYAO)"),
                                       "alis": st.column_config.NumberColumn("Alış fiyatı"),
                                       "adet": st.column_config.NumberColumn("Adet"),
                                       "zarar_kes": st.column_config.NumberColumn("Zarar kes"),
                                       "satis_tarihi": st.column_config.DateColumn("Satış tarihi"),
                                       "satis": st.column_config.NumberColumn("Satış fiyatı")})
    if st.button("Gerçek işlemleri kaydet", key="tr_gercek_kaydet"):
        if _yaz(ed, GERCEK):
            st.success("Kaydedildi.")
    g = ed.dropna(subset=["tarih", "alis", "satis", "satis_tarihi"])
    if len(g):
        g = g.assign(giris_tarih=g["tarih"], cikis_tarih=g["satis_tarihi"],
                     getiri=g["satis"].astype(float) / g["alis"].astype(float) - 1 - 2 * T.MALIYET_TEK)
        risk = (g["alis"].astype(float) - g["zarar_kes"].astype(float)) / g["alis"].astype(float)
        g["R"] = np.where(risk > 0, g["getiri"] / risk, np.nan)
    _karne_goster("Gerçek işlemlerim", T.karne(g if len(g) else None, xu))
    st.caption("XU100 farkı: her işlemin alış ve satış günleri arasında BIST100'e yatırılsaydı ne olurdu. "
               "Maliyet tek yön %0,15 düşülür.")


def analist_bolumu(veriler):
    st.markdown("**YouTube'da gördüğüm çağrılar** · tarih, hisse, kanal, giriş, zarar kes, hedefler")
    df = _oku(CAGRI, CAGRI_ALAN)
    df["tarih"] = pd.to_datetime(df["tarih"].map(_gun), errors="coerce")
    for a in ("giris", "zarar_kes", "hedef1", "hedef2"):
        df[a] = df[a].map(_sayi).astype(float)
    ed = st.data_editor(df, num_rows="dynamic", hide_index=True, width="stretch", key="tr_cagri",
                        column_config={"tarih": st.column_config.DateColumn("Video tarihi"),
                                       "sembol": st.column_config.TextColumn("Hisse (ör. TUPRS)"),
                                       "kanal": st.column_config.TextColumn("Kanal"),
                                       "giris": st.column_config.NumberColumn("Giriş"),
                                       "zarar_kes": st.column_config.NumberColumn("Zarar kes"),
                                       "hedef1": st.column_config.NumberColumn("Hedef 1"),
                                       "hedef2": st.column_config.NumberColumn("Hedef 2")})
    if st.button("Çağrıları kaydet", key="tr_cagri_kaydet"):
        if _yaz(ed, CAGRI):
            st.success("Kaydedildi.")
    ed = ed.dropna(subset=["tarih", "sembol", "giris", "zarar_kes", "hedef1"])
    if not len(ed):
        st.caption("Kural: video tarihinden sonraki 10 iş gününde fiyat girişe gelirse girilmiş sayılır; sonra önce hedef 1 mi "
                   "zarar kes mi (aynı gün olursa zarar kes), en fazla 60 iş günü. Maliyet tek yön %0,15.")
        return
    xu = veriler.get("XU100.IS")
    gun = f"{_simdi():%Y-%m-%d}"
    sat = []
    for _, r in ed.iterrows():
        s = str(r["sembol"]).strip().upper()
        s = s if "." in s or s.startswith("^") else s + ".IS"
        x = veriler.get(s)
        if x is None:
            x = _tek_fiyat(s, gun)
        z = T.cagri_takip({"tarih": r["tarih"], "giris": r["giris"], "stop": r["zarar_kes"], "hedef1": r["hedef1"]},
                          x, xu) if x is not None and len(x) else {"durum": "fiyat yok"}
        try:                                                  # Teknik o gün aynı yeri gösteriyor muydu (yalnız o güne kadarki veriyle)
            from kurum.kiyas import analist_cagrisi
            uk = analist_cagrisi(x, r["tarih"], r["giris"], s) if x is not None and len(x) else {"eslesme": "veri yok", "metin": ""}
        except Exception:
            uk = {"eslesme": "veri yok", "metin": ""}
        sat.append({"Kanal": r["kanal"], "Hisse": _kod(s), "Tarih": f"{pd.Timestamp(r['tarih']):%d.%m.%Y}",
                    "Uygulama o gün": uk["metin"], "_es": uk["eslesme"],
                    "Durum": z.get("sonuc") or z["durum"], "Gün": z.get("gun"), "Sonuç": _yz(z.get("getiri")),
                    "XU100'e göre": _yz(z.get("xu_fark")), "_g": z.get("getiri"), "_r": z.get("R"), "_x": z.get("xu_fark"),
                    "_h": z.get("sonuc") == "hedef", "_k": z["durum"] == "kapandı", "_gun": z.get("gun")})
    t = pd.DataFrame(sat)
    st.dataframe(t[[c for c in t if not c.startswith("_")]], hide_index=True, width="stretch")
    k = t[t["_k"]]
    if len(k):
        kn = k.groupby("Kanal").agg(n=("_g", "size"), hedef=("_h", "mean"), ort=("_g", "mean"), R=("_r", "mean"),
                                    gun=("_gun", "mean"), xu=("_x", "mean")).reset_index()
        kn = pd.DataFrame({"Kanal": kn["Kanal"], "Kapanan çağrı": kn["n"], "Önce hedef": kn["hedef"].map(lambda v: _yz(v, 0, False)),
                           "Ortalama sonuç": kn["ort"].map(_yz), "Ortalama R": kn["R"].map(lambda v: f"{v:.2f}".replace(".", ",")),
                           "Ortalama gün": kn["gun"].map(lambda v: f"{v:.0f}"), "XU100'e göre": kn["xu"].map(lambda v: _yz(v, 2)),
                           "Not": kn["n"].map(lambda n: "henüz karar için az" if n < 30 else "")})
        st.markdown("**Kanal karnesi**")
        st.dataframe(kn, hide_index=True, width="stretch")
        es = k.assign(ayni=k["_es"].isin(["tepki", "tetik", "destek", "direnc"]))        # analist ile uygulama aynı yerdeyken mi kazanıyor
        sat_es = []
        for ad, g in (("Uygulamanın seviyesiyle aynı yer", es[es["ayni"]]), ("Uygulamada seviye yoktu", es[~es["ayni"]])):
            if len(g):
                sat_es.append({"Çağrı": ad, "Kapanan": len(g), "Önce hedef": _yz(g["_h"].mean(), 0, False),
                               "Ortalama R": f"{g['_r'].mean():.2f}".replace(".", ",")})
        if sat_es:
            st.markdown("**Analist ve uygulama karşılaştırması**")
            st.dataframe(pd.DataFrame(sat_es), hide_index=True, width="stretch")
            st.caption("Analist, uygulamanın seviyesi olmayan yerlerde daha çok kazanıyorsa uygulama o tür seviyeleri kaçırıyor demektir; "
                       "30 çağrı dolmadan karar verilmez.")
    st.caption("Kural: video tarihinden sonraki 10 iş gününde fiyat girişe gelirse girilmiş sayılır; sonra önce hedef 1 mi "
               "zarar kes mi (aynı gün olursa zarar kes), en fazla 60 iş günü. Maliyet tek yön %0,15.")


def kayit_ekrani():
    """Araçlar → Analist karnesi: TRADER sekmesinden kalan kişisel kayıtlar. Kurulum taramaz, alım ya da stop önermez."""
    st.markdown("#### Analist karnesi ve işlemlerim")
    st.caption("Analistin sözlerini ve kendi işlemlerini buraya yaz; sonucu fiyatla ölçülür. Alım ya da stop önermez. "
               "Yatırım tavsiyesi değildir.")
    veriler = _veri(f"{_simdi():%Y-%m-%d %H}")
    if not veriler or "XU100.IS" not in veriler:
        st.warning("Fiyat verisi indirilemedi: yazdıkların kaydedilir, sonuçları veri gelince hesaplanır.")
    sanal_var = len(_oku(SANAL, SANAL_ALAN)) > 0
    bol = st.segmented_control("Kayıt", ["Analist çağrıları", "Gerçek işlemlerim", *(["Sanal işlemler"] if sanal_var else [])],
                               default="Analist çağrıları", key="kayit_bolum", label_visibility="collapsed") or "Analist çağrıları"
    if bol == "Analist çağrıları":
        analist_bolumu(veriler)
    elif bol == "Gerçek işlemlerim":
        karne_bolumu(veriler, sanal=False)
    else:
        sanal_bolumu(veriler, float(_ayar().get("sermaye", 100000.0)))


NASIL = """
1. **Akşam (18:30'dan sonra)** TRADER'ı aç. En üstteki ışığa bak: kırmızıysa o gün yeni alım yok, yalnızca izle.
2. **Bugün tetiklenenler:** her kart bir kurulum. Rozet "Geçmişte tuttu" değilse bu yalnızca bir haritadır; büyük "ŞİMDİ AL"
   yazısı yalnızca geçmişte tutan kurulumda çıkar.
3. Karta tıkla → **analist anlatımı ve grafik**: giriş, zarar kes, hedefler, iptal seviyesi.
4. Denemek istiyorsan **Sanal al**: ertesi gün açılışta alınmış sayılır, kurallarla kendiliğinden yönetilir.
5. **Yarın izle:** bir adım kalan hisseler; ertesi akşam tetiklendiler mi diye bak.
6. Haftada bir **Karne**'ye bak: 30 işlem dolmadan hiçbir sonuç "kanıt" değildir.
7. YouTube'da bir çağrı gördüysen **Analist karnesi**'ne yaz; birkaç ay sonra hangi kanalın tuttuğu görünür.
"""


def trader_ekrani():
    st.caption("Birkaç gün – birkaç hafta tutan işlemler. Gün içi işlem yok; yalnızca kapanmış günlük mumlar kullanılır. "
               "Yatırım tavsiyesi değildir.")
    ayar = _ayar()
    gun = f"{_simdi():%Y-%m-%d %H}"
    veriler = _veri(gun)
    if not veriler or "XU100.IS" not in veriler:
        st.error("Veri indirilemedi. Biraz sonra Yenile'ye bas.")
        return
    tar = _tarama(gun)
    son = max(x.index[-1] for x in veriler.values())
    ust1, ust2 = st.columns([3, 1], vertical_alignment="bottom")
    with ust1:
        bol = st.segmented_control("TRADER", ["Bugün", "Sanal işlemler", "Karne", "Analist karnesi", "Nasıl kullanılır"],
                                   default="Bugün", key="trader_bolum", label_visibility="collapsed") or "Bugün"
    with ust2:
        sermaye = st.number_input("Sermaye (TL, lot için)", min_value=0.0, value=float(ayar.get("sermaye", 100000.0)),
                                  step=10000.0, key="tr_sermaye")
        if sermaye != ayar.get("sermaye"):
            _ayar_yaz({**ayar, "sermaye": sermaye})
    st.caption(f"Son kapanış: {son:%d.%m.%Y} · 31 BIST hissesi taranıyor. Risk işlem başı sermayenin %1'i "
               f"(piyasa sarıysa %0,5); aynı anda en fazla {T.MAKS_ISLEM} işlem.")
    if bol == "Bugün":
        bugun_bolumu(tar, veriler, sermaye)
    elif bol == "Sanal işlemler":
        sanal_bolumu(veriler, sermaye)
    elif bol == "Karne":
        karne_bolumu(veriler)
    elif bol == "Analist karnesi":
        analist_bolumu(veriler)
    else:
        st.markdown(NASIL)
        ist = T.kanit_oku()
        if ist:
            st.markdown("**Kurulumların geçmiş sonucu** (2018–2026, 31 BIST hissesi)")
            for k in T.KOD:
                r = T.rozet(k, ist)
                st.markdown(f"- {k} {T.AD[k]}: <span style='color:{r[1][1]}'>{_e(r[1][0])}</span> · {_e(r[2])}",
                            unsafe_allow_html=True)
            st.caption("Ayrıntı: olcum/RAPOR_TRADER.md.")
