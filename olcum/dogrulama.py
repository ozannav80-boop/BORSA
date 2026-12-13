"""Dönem ayrımı ve purge + embargo'lu yıllık walk-forward (Aşama 1).

Bu modülün dönemleri (kullanıcının 13.12.2026 isteği; olcum/evren.py'deki eski dönemlerden FARKLI):
  geliştirme 2018–2022 · doğrulama 2023–2024 · son sınav 2025 – veri sonu (11.12.2026)
Son sınav yalnızca bir kez, bütün kurallar ve model dondurulduktan sonra açılır (`son_sinav_kilidi`).
Not: 2025–2026 verisi önceki projelerde (RAPOR_24–28, TRADER) "son 12 ay" olarak görüldü; tam temiz değildir.

Walk-forward: her test yılı Y için eğitim = etiketi Y−1'in başından (kalibrasyon yılı) en az `embargo` gün önce
BİTEN örnekler (purge: etiket ufku test/kalibrasyon dönemine taşan örnek atılır); kalibrasyon = Y−1 içindeki ve etiketi
Y başlamadan biten örnekler; test = Y. Örnek zamanı t, etiket bitişi t + ufuk işlem günü.
"""
import json
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

GELISTIRME = (pd.Timestamp("2018-01-01"), pd.Timestamp("2022-12-31"))
DOGRULAMA = (pd.Timestamp("2023-01-01"), pd.Timestamp("2024-12-31"))
SON_SINAV = (pd.Timestamp("2025-01-01"), pd.Timestamp("2026-12-31"))
DONEMLER = {"gelistirme": GELISTIRME, "dogrulama": DOGRULAMA, "son_sinav": SON_SINAV}
DONEM_AD = {"gelistirme": "Geliştirme 2018–2022", "dogrulama": "Doğrulama 2023–2024", "son_sinav": "Son sınav 2025–2026"}
KILIT = Path(__file__).resolve().parent / "sonuclar" / "son_sinav_kilidi.json"


def donem(t):
    t = pd.Timestamp(t)
    for ad, (a, b) in DONEMLER.items():
        if a <= t <= b:
            return ad
    return "isinma"


def donem_dizisi(tarihler):
    t = pd.DatetimeIndex(tarihler)
    out = np.full(len(t), "isinma", dtype=object)
    for ad, (a, b) in DONEMLER.items():
        out[(t >= a) & (t <= b)] = ad
    return out


def walk_forward(t, bitis, test_yillari, embargo_gun=10):
    """t: örnek tarihleri, bitis: etiket bitiş tarihleri. Her test yılı için (yil, egitim, kalibrasyon, test) maskeleri."""
    t, bitis = pd.DatetimeIndex(t), pd.DatetimeIndex(bitis)
    emb = pd.tseries.offsets.BDay(embargo_gun)
    for y in test_yillari:
        test_bas, test_son = pd.Timestamp(f"{y}-01-01"), pd.Timestamp(f"{y}-12-31")
        kal_bas = pd.Timestamp(f"{y - 1}-01-01")
        egitim = (bitis < kal_bas - emb) & (t >= GELISTIRME[0])
        kal = (t >= kal_bas) & (bitis < test_bas - emb)
        test = (t >= test_bas) & (t <= test_son)
        yield y, np.asarray(egitim), np.asarray(kal), np.asarray(test)


def son_sinav_acik_mi():
    return KILIT.exists()


def son_sinav_kilidi(aciklama):
    """Son sınavı açar ve kaydeder. Daha önce açıldıysa hata verir (yalnızca bir kez)."""
    if KILIT.exists():
        k = json.loads(KILIT.read_text(encoding="utf-8"))
        raise RuntimeError(f"Son sınav zaten {k['tarih']} tarihinde açıldı ({k['aciklama']}). Yeniden açılmaz.")
    KILIT.parent.mkdir(parents=True, exist_ok=True)
    KILIT.write_text(json.dumps({"tarih": datetime.now().strftime("%Y-%m-%d %H:%M"), "aciklama": aciklama},
                                ensure_ascii=False), encoding="utf-8")
