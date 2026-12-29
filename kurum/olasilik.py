"""Olasılık: yalnız olcum/kurum_testi.py'de ölçülüp GEÇEN tablolar okunur. Geçmeyen tablo için sayı ÜRETİLMEZ (None döner).

Dosya: olcum/kurum_v2.py (seviye sürümü 2, PLAN.md 50); T1, T2, T6 kurum_testi.py'den taşınır.
T4: 20 günde önce üst mü alt seviyeye mi değer. T5: seviyeye değme ve değince dönme. T6: olağan fiyat bandı.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import numpy as np

from kurum import pazar

DOSYA = Path(__file__).resolve().parent.parent / "olcum" / "sonuclar" / "kurum_v2.json"


@lru_cache(maxsize=1)
def sonuc() -> dict:
    return json.loads(DOSYA.read_text(encoding="utf-8")) if DOSYA.exists() else {}


@lru_cache(maxsize=1)
def yakin_sonuc() -> str:
    """Yakın geri çekilme planının geçmiş sınavı, tek cümle (RAPOR_44). Sayılar sonuç dosyasından gelir."""
    d = DOSYA.with_name("yakin_cekilme.json")
    k = json.loads(d.read_text(encoding="utf-8")).get("t12b", {}).get("kapili", {}) if d.exists() else {}
    q, g = k.get("son_sinav", {}), k.get("gelistirme", {})
    if not q.get("n") or not g.get("n"):
        return "Bu plan türü geçmişte sınanmadı; yalnız gözlem."
    v = lambda z: f"{z:+.2f}".replace(".", ",").replace("-", "−").replace("+0,00", "0").replace("−0,00", "0")
    return (f"Bu plan türü geçmiş sınavını geçmedi. 1 lira riske ortalama sonuç: 2018–2023'te {v(g['ort'])} lira (rastgele günde alım {v(g['kontrol'])}), "
            f"son bir yılda {v(q['ort'])} lira (rastgele {v(q['kontrol'])}); son yılda {q['n']} işlemin yaklaşık %{100 * q['isabet']:.0f} kadarı kazandı. Sınav güçlü hisselerde yapıldı. Yalnız gözlem.")


def _kutu(u: float) -> int:
    k = np.array([0, .25, .5, 1, 1.5, 2, 3, 4, 6, 99.0])
    return int(np.clip(np.digitize(u, k) - 1, 0, len(k) - 2))


def once_hangisi(u: float, d: float) -> dict | None:
    """u, d: üst ve alt seviyeye ATR uzaklığı."""
    t = sonuc().get("t4", {})
    if not t.get("gecti") or not pazar.etkin()["olculdu"]:                       # tablo BIST'ten; başka pazarda yazılmaz
        return None
    p = t["tablo"][_kutu(u)][_kutu(d)]
    return dict(ust=p[0], alt=p[1], hic=p[2])


def degme(u: float, yon: int) -> float | None:
    """20 işlem günü içinde seviyeye değme payı."""
    t = sonuc().get("t5", {})
    r = t.get("degme", {}).get(f"{yon}_{_kutu(u)}")
    return r[0] if t.get("degme_gecti") and r and r[1] >= 200 else None


def deginde(sinif: int, yon: int) -> dict | None:
    """Seviyeye değince 10 gün içinde dönme / kırılma / kararsız payı."""
    t = sonuc().get("t5", {})
    p = t.get("sonuc", {}).get(f"{yon}_{sinif}")
    return dict(doner=p[0], kirar=p[1], kararsiz=p[2]) if t.get("sonuc_gecti") and p else None


def kural_gecti(ad: str) -> bool:
    """ad: 'al' | 'uzak'. T3 sınavı. Sonuç dosyası yoksa geçmemiş sayılır."""
    return bool(sonuc().get("t3", {}).get(f"{ad}_gecti"))


def guc_ise_yarar() -> bool:
    return bool(sonuc().get("t5", {}).get("guclu_daha_cok_doner"))


@lru_cache(maxsize=1)
def kaynaklar() -> dict:
    """Hangi seviye kaynağı sahte çizgiden iyi (olcum/kaynak_testi.py, PLAN.md 51)."""
    f = DOSYA.with_name("kaynak.json")
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


@lru_cache(maxsize=1)
def yorum_sinavi() -> dict:
    """Yorumdaki koşullu cümleler ve yön sözleri geçmişte tuttu mu (olcum/yorum_testi.py, PLAN.md 52)."""
    f = DOSYA.with_name("yorum.json")
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


@lru_cache(maxsize=1)
def plan_denemesi() -> dict:
    """Zayıf direnci orana katmak ve stopu bölgenin dışına almak (olcum/plan_deneme_testi.py, PLAN.md 56-57). Dosya yoksa boş."""
    f = DOSYA.with_name("plan_deneme.json")
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


@lru_cache(maxsize=1)
def erken_sinavi() -> dict:
    """Ana yön yukarıyken kısa yönün aşağı dönmesi (olcum/erken_uyari_testi.py, PLAN.md 59). Dosya yoksa boş."""
    f = DOSYA.with_name("erken_uyari.json")
    return json.loads(f.read_text(encoding="utf-8")).get("E1", {}) if f.exists() else {}


@lru_cache(maxsize=1)
def kirilim_sinavi() -> dict:
    """Yatay bandın yukarı kırılması ve hacimli hali: 5 günde banda geri kapanma oranı (olcum/trader_testi.py, RAPOR_6). {hepsi: [oran], hacimli: [oran], kazandi: bool}; dosya yoksa boş."""
    f = DOSYA.with_name("trader_istatistik.json")
    j = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    g = {ad: [j[k][q] for q in ("gelistirme_geri_donus", "dogrulama_geri_donus", "son_sinav_geri_donus") if j.get(k, {}).get(q) is not None] for ad, k in (("hepsi", "bant_yukari"), ("hacimli", "bant_yukari_hacimli"))}
    return g | dict(kazandi=bool(j["bant_yukari_hacimli"].get("kanitli"))) if all(g.values()) else {}


@lru_cache(maxsize=1)
def destekten_alim_sinavi() -> dict:
    """Desteğe değip yükselerek kapanan günün ertesinde alıp hedefte ya da stopta çıkmak (olcum/tepki_testi.py). Dosya yoksa boş."""
    f = DOSYA.with_name("tepki_testi.json")
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


ARALIK_EMTIA = ("GC=F", "CL=F", "BZ=F", "NG=F")                                  # madde 63'te ölçülen vadeliler; gümüş, platin ve bakırın günlük tablosu bozuktu


@lru_cache(maxsize=1)
def _aralik_dosyasi() -> dict:
    f = DOSYA.with_name("aralik.json")
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def aralik_sinavi(pazar_kodu: str, sembol: str = "") -> dict:
    """Karttaki kısa trade aralığının kendi sınavı: destekte al, ilk dirençte sat, altında kapanırsa çık (olcum/aralik_testi.py, PLAN.md 63). Ölçülmeyen pazarda boş."""
    return _aralik_dosyasi().get("emtia" if sembol in ARALIK_EMTIA else pazar_kodu if pazar_kodu in ("bist", "abd", "kripto") else "", {})


@lru_cache(maxsize=1)
def tepki_sinavi() -> dict:
    """Düşen hissede tepkinin ilk gününde alıp 10 gün tutmak (olcum/tepki_trade_testi.py, PLAN.md 61). Dosya yoksa boş."""
    f = DOSYA.with_name("tepki_trade.json")
    return json.loads(f.read_text(encoding="utf-8")).get("R1", {}) if f.exists() else {}


@lru_cache(maxsize=1)
def destek_donus_sinavi() -> dict:
    """Güçlü destekten dönüş, stoplu ve şişmemiş hissede (olcum/destek_donus_testi.py, PLAN.md 65). Dosya yoksa boş."""
    f = DOSYA.with_name("destek_donus.json")
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


@lru_cache(maxsize=1)
def sebep_sinavi() -> dict:
    """Trend şartı olmadan alım sebepleri: T25 bütün hisseler, T26 ana yönü aşağı olanlar, T27 borsanın sert yükselen günü (olcum/sebep_testi.py, PLAN.md 64). Dosya yoksa boş."""
    f = DOSYA.with_name("sebep.json")
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


@lru_cache(maxsize=1)
def kripto_sinavi() -> dict:
    """Okumaların kriptodaki sınavı (olcum/kurum_kripto_testi.py, PLAN.md 58). Dosya yoksa boş."""
    f = DOSYA.with_name("kurum_kripto.json")
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def seviye_rastgeleden_iyi() -> bool:
    """T8c: gerçek bölge, aynı uzaklıktaki sahte bölgeden belirgin daha çok mu döndü."""
    return bool(sonuc().get("t8c", {}).get("gecti"))


def bant_gecti(gun: int) -> bool:
    return bool(sonuc().get("t6", {}).get(f"gecti{gun}"))
