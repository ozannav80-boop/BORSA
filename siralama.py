"""Hisseler arası sıralama (kesitsel momentum/trend) — PLAN.md Aşama 5.2.

Fikir: Tek bir hisse için "bugün al mı?" sorusu yerine "evrendeki hisselerden hangileri şu an en güçlü?" sorusu.
Aşama 2 raporunun gösterge tablosunda 20 günlük getiri; 12-1 aylık momentum, 6 aylık endekse göre güç, 200 günlük
ortalamanın eğimi ve ADX dilimlerinde neredeyse düzenli artıyordu. Bu modül o işaretleri tek puanda toplar.

Kural (ağırlıklar optimize EDİLMEZ, hepsi eşit):
  her ayın son işlem günü kapanışında, her işaret için hisselerin yüzdelik sırası alınır
  (düşük oynaklık için ATR yüzdesinin TERSİ), ortalaması bileşik puandır.
  En yüksek puanlı ILK_N hisse bir ay eşit ağırlıkla tutulur.
Her şey t günü için yalnızca t gününe kadarki veriyle hesaplanır (özellikler ozellikler.hazirla()'dan gelir).

Bu bir sıralamadır, tavsiye değildir. Geçip geçmediği olcum/RAPOR_5_SIRALAMA.md'de yazar.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

FAKTORLER = {            # özellik kolonu: yön (+1 yüksek iyi, -1 düşük iyi)
    "MOM_12_1": +1,      # son 12 ayın getirisi (son 1 ay hariç)
    "RS126": +1,         # son 6 ayda endekse göre fazla getiri
    "EGIM200": +1,       # 200 günlük ortalamanın eğimi
    "ADX": +1,           # trend gücü
    "ATR_YUZDE": -1,     # günlük oynaklık (düşük olan tercih edilir)
}
FAKTOR_AD = {"MOM_12_1": "12 aylık momentum", "RS126": "6 aylık endekse göre güç", "EGIM200": "200 gün ortalama eğimi",
             "ADX": "trend gücü (ADX)", "ATR_YUZDE": "düşük oynaklık"}
ILK_N = 5
MIN_FAKTOR = 3           # bir hisse en az bu kadar işarette değere sahip olmalı
SONUC_DOSYA = Path(__file__).with_name("olcum") / "sonuclar" / "siralama.json"


def puan_tablosu(tablo, faktorler=FAKTORLER):
    """tablo: index=sembol, kolonlar=özellikler (tek bir gün). Dönüş: DataFrame(puan, sira, <faktör>_yuzdelik)
    puan 0–100; sira 1 = en güçlü."""
    out = pd.DataFrame(index=tablo.index)
    yuzdelik = []
    for k, yon in faktorler.items():
        if k not in tablo:
            continue
        s = pd.to_numeric(tablo[k], errors="coerce") * yon
        r = s.rank(pct=True)
        out[f"{k}_yuzdelik"] = r
        yuzdelik.append(r)
    if not yuzdelik:
        out["puan"], out["sira"] = np.nan, np.nan
        return out
    m = pd.concat(yuzdelik, axis=1)
    yeterli = m.notna().sum(axis=1) >= min(MIN_FAKTOR, len(yuzdelik))
    out["puan"] = (m.mean(axis=1) * 100).where(yeterli)
    out["sira"] = out["puan"].rank(ascending=False, method="first")
    return out.sort_values("puan", ascending=False)


def gun_tablosu(ozellikler, tarih, faktorler=FAKTORLER):
    """ozellikler: {sembol: özellik DataFrame}. `tarih` günü (ya da ondan önceki son gün) için faktör tablosu.
    Son veri günü `tarih`ten 5 iş gününden eskiyse hisse dışarıda kalır (eski veriyle sıralanmaz)."""
    t = pd.Timestamp(tarih)
    satir = {}
    for s, x in ozellikler.items():
        x = x[x.index <= t]
        if x.empty or (t - x.index[-1]).days > 7:
            continue
        satir[s] = x.iloc[-1][[k for k in faktorler if k in x]]
    return pd.DataFrame(satir).T


def ay_sonlari(index):
    """Her ayın son işlem günü (index'teki tarihlerden)."""
    idx = pd.DatetimeIndex(index).sort_values()
    s = pd.Series(idx, index=idx)
    return pd.DatetimeIndex(s.groupby(idx.to_period("M")).max().values)


def son_siralama_oku(dosya=SONUC_DOSYA):
    """olcum/gunluk_defter.py'nin yazdığı son sıralama ve sıralama testinin sonucu. Yoksa None."""
    try:
        return json.loads(Path(dosya).read_text(encoding="utf-8"))
    except Exception:
        return None


def sembol_satiri(sembol, kayit=None):
    """Panel/rapor için tek cümle: 'Sıralamada 31 hisse içinde 4. (ilk 5'te).' Kayıt yoksa None."""
    kayit = kayit if kayit is not None else son_siralama_oku()
    if not kayit or not kayit.get("son"):
        return None
    son = kayit["son"]
    liste = son.get("liste") or []
    sira = next((i + 1 for i, x in enumerate(liste) if x["sembol"] == sembol), None)
    if sira is None:
        return None
    ilk = kayit.get("ilk_n", ILK_N)
    cumle = (f"Hisseler arası sıralamada ({son['tarih']}) {len(liste)} hisse içinde {sira}. sırada"
             + (f", ilk {ilk}'te." if sira <= ilk else "."))
    if kayit.get("gecti"):
        cumle += (" Bu kural geçmiş testlerde endeksi maliyet sonrası geçti; ancak test evreni bugünün büyük hisseleri olduğu "
                  "için sonuç iyimser olabilir, canlı defterde doğrulanıyor. Bilgi amaçlıdır, karar değildir.")
    else:
        cumle += " Not: sıralama kuralı testlerde güvenilirlik şartlarını sağlamadı; yalnızca bilgi."
    return cumle
