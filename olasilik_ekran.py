"""Panelin "Olasılık" görünümü (Streamlit). Hesaplar olasilik/canli.py ve risk/ paketinde; burada yalnız ekran.

Kurallar (PLAN 31–33): ön kayıtlı testi geçmeyen her şey yalnız "HARİTA" etiketiyle, gri ve küçük gösterilir; asla al/sat
önerisi gibi sunulmaz. motor.karar() ve canlı karneye dokunulmaz. Bu bir yatırım tavsiyesi değildir.
"""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

from olasilik import canli as C
from olasilik import model as MD
from olcum.h_kurallar import KURALLAR

KOK = Path(__file__).resolve().parent
EVREN = KOK / "olcum" / "evren_tarihce.csv"
H_SONUC = KOK / "olcum" / "sonuclar" / "h_kurallar.json"
O_SONUC = KOK / "olcum" / "sonuclar" / "olasilik.json"
UYARI = "Bu bir yatırım tavsiyesi değildir."
HARITA_NOT = "HARİTA — geçmiş testte rastgeleden farksız"


def _simdi():
    return datetime.now(timezone.utc) + timedelta(hours=3)


def _yz(x, nd=1):
    return "—" if x is None or not np.isfinite(x) else f"%{x * 100:.{nd}f}".replace(".", ",")


def _isaretli(x, nd=2):
    return "—" if x is None or not np.isfinite(x) else f"%{x * 100:+.{nd}f}".replace(".", ",").replace("-", "−")


def _kucuk(s):
    return s.replace("İ", "i").replace("I", "ı").lower()


def _tl(x):
    return C._tl(x)


# ---------------------------------------------------------------- veri
def evren_listeleri(dosya=EVREN):
    """Son yılın likit-30 (sıra için) ve likit-50 (likidite şartı için) listeleri."""
    try:
        e = pd.read_csv(dosya)
    except Exception:
        return [], []
    e = e[e["yil"] == e["yil"].max()]
    return e[e["bist30"]]["sembol"].tolist(), e[e["bist50"]]["sembol"].tolist()


@st.cache_data(ttl=1800, show_spinner="Olasılık için piyasa ve likit hisseler indiriliyor...")
def _canli_veri(_gun):
    import yfinance as yf
    from olcum.gunluk_defter import _kesinlesmemisi_at
    l30, _ = evren_listeleri()
    sem = sorted(set(l30)) + ["XU100.IS", "USDTRY=X"]
    out = {}
    try:
        df = yf.download(sem, period="3y", auto_adjust=True, group_by="ticker", threads=True, progress=False)
    except Exception:
        return out
    simdi = _simdi()
    for s in sem:
        try:
            x = df[s][["Open", "High", "Low", "Close", "Volume"]].dropna(subset=["Close"])
            x.index = pd.DatetimeIndex(x.index).tz_localize(None).normalize()
            if s.endswith(".IS"):
                x = _kesinlesmemisi_at(x, s, simdi)
            out[s] = x
        except Exception:
            continue
    from veri import bosluk_doldur                    # Yahoo'nun geç ya da eksik verdiği işlem günü; açık mum yine atılır
    dolu = bosluk_doldur(out)
    return {s: x if x is out[s] else _kesinlesmemisi_at(x, s, simdi) for s, x in dolu.items()}


@st.cache_resource(show_spinner=False)
def _model(_mtime):
    return MD.yukle()


@st.cache_data(ttl=1800, show_spinner=False)
def _evren_tablo(gun, anahtar, _veri, _xu):
    return C.evren_son({s: d for s, d in _veri.items() if s.endswith(".IS") and s != "XU100.IS"}, _xu)


def _json(dosya):
    try:
        return json.loads(Path(dosya).read_text(encoding="utf-8"))
    except Exception:
        return None


def _ilk5(sembol):
    from siralama import son_siralama_oku
    k = son_siralama_oku() or {}
    liste = (k.get("son") or {}).get("liste") or []
    return sembol in [x["sembol"] for x in liste[: k.get("ilk_n", 5)]]


# ---------------------------------------------------------------- metinler (test edilir)
def harita_satirlari(h_json, aktif=()):
    """Geçmeyen kurallar: (metin, bugün bu hissede tetiklendi mi). Hepsi HARİTA."""
    if not h_json:
        return []
    out = []
    for kod, k in h_json.get("kurallar", {}).items():
        if k.get("karar") == "GEÇTİ":
            continue
        ad = k.get("ad", kod)
        dg = k.get("donem", {}).get("dogrulama", {})
        n = dg.get("n", 0)
        ek = f"doğrulamada {n} işlem" + (f", XU100'e göre işlem başı {_isaretli(dg.get('ort_fazla'))}" if n else "")
        out.append((f"{ad} — {_kucuk(k.get('karar', '—'))} ({ek})", ad in aktif))
    return out


def risk_metni(p):
    if p.get("engel"):
        return f"Yeni işlem yok: {p['engel']}."
    return (f"Önerilen boyut {p['lot']} lot ≈ {_tl(p['pozisyon_tl'])}; stop olursa kayıp ≈ {_tl(p['risk_tl'])} "
            f"(sermayenin {_yz(p['risk_orani'], 2)})." + ("" if not p["notlar"] else " " + "; ".join(p["notlar"]) + "."))


# ---------------------------------------------------------------- ekran
def olasilik_ekrani(sembol, hist):
    st.caption("Olasılık ve aralık, ölçümü ön kayıtla yapılmış modelden gelir. Testi geçmeyen satırlar gri ve "
               "**HARİTA** etiketlidir: yön gösterir, karar değildir.")
    if not sembol.endswith(".IS"):
        st.info("Olasılık motoru yalnız BIST hisseleri için kuruldu (BIST likit-30 evreninde ölçüldü).")
        st.caption(UYARI)
        return
    m_dosya = MD.MODEL_DOSYA
    model = _model(m_dosya.stat().st_mtime if m_dosya.exists() else 0)
    gun = f"{_simdi():%Y-%m-%d %H}"
    veri = _canli_veri(gun)
    if "XU100.IS" not in veri or "USDTRY=X" not in veri:
        st.warning("BIST100 ya da dolar verisi indirilemedi; biraz sonra Yenile'ye bas.")
        st.caption(UYARI)
        return
    xu = C.piyasa_tablosu(veri["XU100.IS"], veri["USDTRY=X"]["Close"])
    l30, l50 = evren_listeleri()
    evt = _evren_tablo(gun, tuple(sorted(veri)), veri, xu)
    from olcum.gunluk_defter import _kesinlesmemisi_at
    d = _kesinlesmemisi_at(hist[["Open", "High", "Low", "Close", "Volume"]].copy(), sembol, _simdi())
    d.index = pd.DatetimeIndex(d.index).tz_localize(None).normalize() if d.index.tz is not None else d.index.normalize()

    # risk: işlem günlüğü ve düşüş freni
    from risk import gunluk as G
    from risk.boyut import VARSAYILAN_RISK, UST_RISK, dusus_freni, pozisyon
    gdf, g_uyari = G.oku_ekran()
    if g_uyari:
        st.caption(g_uyari)
    bas = st.session_state.get("ol_sermaye", 100_000.0)
    serm, zirve = G.sermaye_egrisi(gdf, bas) if len(gdf) else (bas, bas)
    _, durum, dusus = dusus_freni(serm, zirve)
    fren = None
    if durum == "dur":
        fren = f"Düşüş freni: sermaye zirveden {_yz(dusus)} aşağıda (≥ %15), yeni işlem yok"
    elif durum == "yarim":
        fren = f"Düşüş freni: sermaye zirveden {_yz(dusus)} aşağıda, risk yarıya indi"

    k = C.kart(sembol, d, xu, model, evren_tablo=evt, ilk5=_ilk5(sembol), likit=sembol in l50,
               frenk=fren if durum == "dur" else None)
    if "hata" in k:
        st.warning(k["hata"])
        st.caption(UYARI)
        return

    # İŞLEM YOK kutusu
    if k["islem_yok"]:
        st.error("\n".join(f"- {n}" for n in k["islem_yok"]), title="İŞLEM YOK", icon=":material/block:")
    st.caption("Bilanço / KAP takvimi otomatik okunmuyor: 2 gün içinde bilanço ya da önemli KAP açıklaması varsa işlem yok "
               "sayılır, KAP'ı kendin kontrol et.")

    with st.container(border=True):
        st.markdown(f"**{sembol[:-3]}** · son kapanış {_tl(k['fiyat'])} ({k['tarih']:%d.%m.%Y}) · stop {C._fy(k['stop'], -1)} "
                    f"(son 10 gün dibi − 0,5 ATR, fiyattan {_yz(k['R_yuzde'])} aşağıda) · +1R {C._fy(k['hedef'], 1)}")
        satirlar = C.kart_metni(k)
        for s in satirlar:
            if s.startswith("[ONAYLI]"):
                st.markdown(":green-badge[ONAYLI] " + s[len("[ONAYLI] "):])
            else:
                st.caption(":gray-badge[HARİTA] " + s[len("[HARİTA] "):])
        if not k["onayli"]:
            st.caption("Olasılık modeli doğrulamada (2023–2024) ve son sınavda (2025–2026) maliyet sonrası artı getiri vermedi: yüksek olasılık günleri "
                       "dar stoplu günlerdi, maliyet R'yi yedi. Bu yüzden olasılık yalnız harita olarak gösteriliyor.")
        if k["katki"]:
            st.caption("Olasılığı en çok etkileyenler: " + ", ".join(f"{a} ({'+' if v > 0 else '−'})" for a, v in k["katki"]))

    # risk kartı
    with st.container(border=True):
        st.markdown("**Risk ve boyut**")
        c1, c2 = st.columns(2)
        bas = c1.number_input("Başlangıç sermayesi (TL)", min_value=1_000.0, value=float(bas), step=10_000.0, key="ol_sermaye")
        risk = c2.slider("İşlem başı risk (%)", 0.1, UST_RISK * 100, VARSAYILAN_RISK * 100, 0.1, key="ol_risk") / 100
        acik = [{"sembol": r.sembol, "giris": float(r.giris), "stop": float(r.stop), "lot": float(r.lot or 0)}
                for r in gdf[gdf["cikis"].isna()].itertuples() if pd.notna(r.giris) and pd.notna(r.stop)]
        p = pozisyon(serm, k["fiyat"], k["stop"], risk, zirve=zirve, acik=acik, sembol=sembol)
        (st.warning if p.get("engel") else st.write)(risk_metni(p))
        if fren and durum == "yarim":
            st.caption(fren + ".")
        kr = G.karne(gdf)
        if kr["n"]:
            st.caption(f"İşlem günlüğü: {kr['n']} kapanmış işlem, isabet {_yz(kr['isabet'], 0)}, işlem başı ortalama "
                       f"{kr['beklenti_R']:+.2f}R".replace(".", ",") + (f". {kr['uyari']}" if kr.get("uyari") else "."))
        else:
            st.caption("İşlem günlüğü boş (Araçlar → Diğer → İşlem günlüğü). 30 işlemden önce sonuç anlamlı değildir.")

    # harita
    with st.expander("Harita: testi geçmeyen kurallar"):
        aktif = set(k.get("kurallar") or [])
        for metin, bugun in harita_satirlari(_json(H_SONUC), aktif):
            st.caption(f":gray-badge[HARİTA] {metin}" + (" · **bugün bu hissede var**" if bugun else ""))
        st.caption(HARITA_NOT + ". Bu satırlar al/sat önerisi değildir.")
    o = _json(O_SONUC) or {}
    if o:
        st.caption(f"Model: {o.get('tarih', '—')} · eğitim sonu {o.get('egitim_son', '—')} · son sınav "
                   f"{'açıldı' if o.get('son_sinav_acik') else 'kapalı'} · toplam deneme {o.get('deneme_sayisi', '—')}.")
    st.caption(UYARI)
