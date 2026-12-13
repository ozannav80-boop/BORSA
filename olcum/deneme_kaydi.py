"""Deneme kaydı (Aşama 1): denenen HER kural/parametre/model `olcum/deneme_kaydi.csv` içinde bir satırdır.
Deflated Sharpe ve FDR için deneme sayısı buradan sayılır. Satır SİLİNMEZ.

Aynı ön kayıtlı deneme hata düzeltmesi için yeniden çalıştırılırsa yeni satır açılmaz; o satırın sonuç kolonları
güncellenir ve `calistirma` sayısı bir artar (kaç kez çalıştırıldığı görünsün diye).
13.12.2026 öncesi projede yapılan denemeler (RAPOR_2 … RAPOR_TRADER) ayrıntılı tutulmadığı için rapor başına tek satır
ve `adet` kolonunda yaklaşık deneme sayısıyla girildi; toplam deneme sayısı = adet toplamı.
"""
from datetime import datetime
from pathlib import Path

import pandas as pd

DOSYA = Path(__file__).resolve().parent / "deneme_kaydi.csv"
KOLON = ["kimlik", "tarih", "asama", "aile", "ad", "aciklama", "adet", "calistirma", "donem", "n", "ort_fazla", "p",
         "q", "sharpe", "dsr", "sonuc"]

ONCEKI = [  # (rapor, yaklaşık deneme sayısı, ne)
    ("RAPOR_2_TEKNIK", 28, "14 kurulum × 2 vade"), ("RAPOR_3", 2, "motor kısa/uzun"), ("RAPOR_4_EKLER", 6, "plan, dış etken, iz"),
    ("RAPOR_5_SIRALAMA", 1, "aylık sıralama"), ("RAPOR_6_TRADER", 17, "trader olayları"), ("RAPOR_7_GENIS_EVREN", 1, "geniş evren"),
    ("RAPOR_8_GORUNUM", 1, "görünüm puanı"), ("RAPOR_9_FORMASYON", 8, "formasyonlar"), ("RAPOR_10_STOP", 1, "stop"),
    ("RAPOR_11_HIPOTEZ", 2, "H1–H2"), ("RAPOR_12_ERKEN_SATIS", 2, "erken satış"), ("RAPOR_13_HIPOTEZ2", 4, "H3–H5"),
    ("RAPOR_14_VWAP", 2, "VWAP"), ("RAPOR_15_OKUMALAR", 9, "okumalar"), ("RAPOR_16_REJIM", 3, "rejim"),
    ("RAPOR_17_USTA_PORTFOY", 2, "oynaklık, Minervini"), ("RAPOR_18_TURTLE", 1, "turtle"), ("RAPOR_19_SIRA", 1, "sıra grupları"),
    ("RAPOR_20_SIRALAMA_IYILESTIRME", 3, "sıralama ekleri"), ("RAPOR_21_ABD_SIRALAMA", 1, "ABD"), ("RAPOR_22_SAGLAMLIK", 1, "sağlamlık"),
    ("RAPOR_23_SEKTOR_ROTASYON", 1, "sektör"), ("RAPOR_24_GRAFIK_OKUMA", 2, "v1"), ("RAPOR_25_GRAFIK_OKUMA_V2", 2, "v2"),
    ("RAPOR_26_GRAFIK_OKUMA_V3", 1, "v3"), ("RAPOR_27_PLAN_KARTI", 4, "plan kartı"), ("RAPOR_28_ISLEM_PLANI", 7, "işlem planı"),
    ("RAPOR_TRADER", 16, "K1–K4 × 4 varyant"),
]


def oku():
    if DOSYA.exists():
        return pd.read_csv(DOSYA, encoding="utf-8")
    satir = [{"kimlik": f"onceki:{r}", "tarih": "2026-12-13", "asama": "önceki", "aile": "önceki", "ad": r, "aciklama": n,
              "adet": a, "calistirma": 1, "sonuc": "bkz. rapor"} for r, a, n in ONCEKI]
    df = pd.DataFrame(satir, columns=KOLON)
    df.to_csv(DOSYA, index=False, encoding="utf-8")
    return df


def kaydet(kimlik, **alan):
    """Satır ekler ya da (aynı kimlik) sonuçlarını günceller ve çalıştırma sayısını artırır."""
    df = oku()
    alan = {k: v for k, v in alan.items() if k in KOLON}
    alan["tarih"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    if (df["kimlik"] == kimlik).any():
        i = df.index[df["kimlik"] == kimlik][0]
        for k, v in alan.items():
            df.loc[i, k] = v
        df.loc[i, "calistirma"] = int(df.loc[i, "calistirma"]) + 1
    else:
        alan = {"kimlik": kimlik, "adet": 1, "calistirma": 1, **alan}
        df = pd.concat([df, pd.DataFrame([alan])], ignore_index=True)
    df[KOLON].to_csv(DOSYA, index=False, encoding="utf-8")
    return df


def deneme_sayisi():
    return int(oku()["adet"].fillna(1).sum())
