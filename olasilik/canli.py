"""Canlı olasılık kartı (Streamlit'e bağımlı değil; test edilebilir). Model: olasilik/model.json.

kart(sembol, d, xu, evren_veri, ilk5, model, ...) → bir hisse için:
  - 10 günde +1R'ye stoptan önce ulaşma olasılığı (kalibre), benzer geçmiş durumların gerçekleşen oranı, taban oran
  - 5 günlük %80 olası fiyat aralığı (kantil modeli)
  - senaryo satırları (+1R üstü kapanış / stop altı) — her zaman HARİTA
  - "İŞLEM YOK" nedenleri
Etiket: model ön kayıtlı şartları geçtiyse ONAYLI, geçmediyse HARİTA. Yatırım tavsiyesi değildir.
"""
import numpy as np
import pandas as pd

from olasilik.ozellik import OZELLIKLER, OZELLIK_AD, hisse_ozellikleri, tek_hisse_sirasi
from olcum.h_kurallar import KURALLAR, yapisal_stop
from olcum.veri_duzelt import duzelt
from olcum.veri_paneli import hisse_hazirla

LIKIT_ALT_TL = 50e6     # yedek eşik: evren listesi yoksa 60 gün medyan işlem hacmi bunun altındaysa düşük likidite


def piyasa_tablosu(xu_ohlc, usdtry_close):
    """veri_paneli.piyasa() ile aynı kolonlar, canlı veriden."""
    from rejim import hizala
    xu = xu_ohlc.copy()
    usd = hizala(usdtry_close, xu.index)
    xu["USD"] = usd
    xu["XU_USD"] = xu["Close"] / usd
    xu["XU_USD_SMA200"] = xu["XU_USD"].rolling(200).mean()
    xu["REJIM_USD"] = (xu["XU_USD"] > xu["XU_USD_SMA200"]).where(xu["XU_USD_SMA200"].notna())
    r = np.log(xu["Close"]).diff()
    xu["VOL20"] = r.rolling(20).std() * np.sqrt(252)
    xu["VOL_YUZDELIK"] = xu["VOL20"].rolling(500, min_periods=250).rank(pct=True)
    xu["USD20"] = usd.pct_change(20)
    return xu


def hazirla(d, xu, ilk5=False):
    """Ham OHLCV → (gösterge tablosu, özellik tablosu). Düzeltilmemiş bedelsizler ölçümdeki gibi düzeltilir."""
    x, _ = duzelt(d[["Open", "High", "Low", "Close", "Volume"]].astype(float))
    x = hisse_hazirla(x, xu)
    m = pd.Series(False, index=x.index)
    m.iloc[-1] = bool(ilk5)
    return x, hisse_ozellikleri(x, xu, m)


def evren_son(evren_veri, xu):
    """Evrendeki hisselerin son gün sıra işaretleri (satır = hisse)."""
    satir = {}
    for s, d in (evren_veri or {}).items():
        try:
            _, f = hazirla(d, xu)
            satir[s] = f.iloc[-1]
        except Exception:
            continue
    return pd.DataFrame(satir).T


def _benzer(model, p):
    b = model.get("benzer") or {}
    if not b.get("sinir"):
        return None, None
    k = int(np.clip(np.searchsorted(b["sinir"][1:-1], p, side="right"), 0, len(b["oran"]) - 1))
    return b["oran"][k], b["net_R"][k]


def kart(sembol, d, xu, model, evren_tablo=None, ilk5=False, likit=True, frenk=None, bilanco_yakin=None):
    """Dönüş: sözlük (bkz. modül açıklaması). d: hissenin ham günlük OHLCV'si (son gün kesinleşmiş)."""
    if model is None or model.get("olasilik") is None:
        return {"hata": "Model dosyası yok (python -m olcum.olasilik_testi çalıştırılmalı)."}
    if d is None or len(d) < 260:
        return {"hata": "Olasılık için en az 1 yıllık veri gerekir."}
    x, f = hazirla(d, xu, ilk5)
    son = f.iloc[-1].copy()
    if evren_tablo is not None and len(evren_tablo):
        son["SIRA_PUAN"], son["SIRA_MOM"] = tek_hisse_sirasi(son, evren_tablo)
    X = son[OZELLIKLER].to_numpy(float)[None, :]
    m = model["olasilik"]
    p = float(m.olasilik(X)[0])
    kar = model.get("karar", {})
    onayli = kar.get("lojistik") == "GEÇTİ"
    benzer_oran, benzer_R = _benzer(model, p)
    c = float(x["Close"].iloc[-1])
    stop = float(yapisal_stop(x).iloc[-1])
    R = c - stop
    hedef = c + R
    out = {"sembol": sembol, "tarih": x.index[-1], "fiyat": c, "p": p, "taban": m.taban, "esik": m.esik,
           "benzer_oran": benzer_oran, "benzer_R": benzer_R, "onayli": onayli, "karar": kar.get("lojistik", "—"),
           "stop": stop, "hedef": hedef, "R_yuzde": R / c if c else np.nan,
           "katki": [(OZELLIK_AD.get(k, "kural: " + KURALLAR[k[2:]][0] if k.startswith("B_") else k), v)
                     for k, v in m.katkilar(X[0])[:3]],
           "kurallar": [KURALLAR[k][0] for k in KURALLAR if son.get(f"B_{k}", 0) == 1]}
    km = (model.get("kantil") or {}).get("HAM5")
    if km is not None:
        q = km.tahmin(X)[0]
        out["aralik"] = (c * (1 + q[0]), c * (1 + q[2]))
        out["aralik_onayli"] = kar.get("HAM5") == "GEÇTİ"
    kf = (model.get("kantil") or {}).get("FAZLA5")
    if kf is not None:
        q = kf.tahmin(X)[0]
        out["fazla_aralik"] = (float(q[0]), float(q[2]))
        out["fazla_onayli"] = kar.get("FAZLA5") == "GEÇTİ"
    # İŞLEM YOK nedenleri
    neden = []
    if son.get("XU_REJIM", 1) == 0:
        neden.append("Piyasa rejimi kötü: BIST100 dolar bazında 200 günlük ortalamasının altında")
    if not onayli:
        neden.append("Olasılık modeli geçmiş testte tabandan ayrışmadı (HARİTA)")
    if m.esik is not None and p < m.esik:
        n_ = next((k for k in (0, 1, 2) if f"{p * 100:.{k}f}" != f"{m.esik * 100:.{k}f}"), 2)      # "%41 < %41" yazılmasın
        neden.append(f"Olasılık eşiğin altında (%{p * 100:.{n_}f} < %{m.esik * 100:.{n_}f})".replace(".", ","))
    if benzer_R is not None and benzer_R <= 0:
        neden.append("Benzer geçmiş durumlarda maliyet sonrası beklenen değer ≤ 0")
    if not likit:
        neden.append("Düşük likidite (bu yılın en likit 50 hissesi dışında)")
    if bilanco_yakin:
        neden.append(bilanco_yakin)
    if frenk:
        neden.append(frenk)
    if not (R > 0):
        neden.append("Yapısal stop fiyatın üstünde: kurulum yok")
    out["islem_yok"] = neden
    out["senaryo"] = [f"{_fy(hedef, 1)} üstünde kapanış → +1R hedefine ulaşıldı (10 gün içinde olasılık %{p * 100:.0f})",
                      f"{_fy(stop, -1)} altında kapanış → plan iptal (stop)"]
    return out


def _tl(x):
    return f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") + " TL"


def _fy(x, yon):
    """Ekranda yazılan fiyat BIST fiyat adımına oturtulur (302,29 TL'ye emir verilemez). Hesap yuvarlanmamış değerle yapılır."""
    from kurum.pazar import ayarla
    from kurum.veri_motoru import adima_yuvarla
    ayarla("bist")
    return _tl(adima_yuvarla(float(x), yon))


def kart_metni(k):
    """Ekran için düz metin satırları (test edilir). HARİTA etiketi model geçmediyse her olasılık satırına eklenir."""
    if "hata" in k:
        return [k["hata"]]
    et = "ONAYLI" if k["onayli"] else "HARİTA"
    y = "—" if k["benzer_oran"] is None else f"%{k['benzer_oran'] * 100:.0f}"
    L = [f"[{et}] 10 günde +1R'ye ({_fy(k['hedef'], 1)}) stoptan ({_fy(k['stop'], -1)}) önce ulaşma olasılığı "
         f"%{k['p'] * 100:.0f} (benzer geçmiş durumların ortalaması {y}, taban %{k['taban'] * 100:.0f})"]
    if "aralik" in k:
        et2 = "ONAYLI" if k.get("aralik_onayli") else "HARİTA"
        L.append(f"[{et2}] 5 günlük %80 olası aralık: {_fy(k['aralik'][0], -1)} – {_fy(k['aralik'][1], 1)}")
    if "fazla_aralik" in k:
        et3 = "ONAYLI" if k.get("fazla_onayli") else "HARİTA"
        a, b = (f"%{v * 100:+.1f}".replace(".", ",").replace("-", "−") for v in k["fazla_aralik"])
        L.append(f"[{et3}] 5 günde BIST100'e göre %80 olası fark aralığı: {a} ile {b} arası")
    L += [f"[HARİTA] {s}" for s in k["senaryo"]]
    return L
