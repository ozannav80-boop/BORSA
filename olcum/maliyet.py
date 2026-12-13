"""İşlem maliyeti (Aşama 1): her yönde %0,15 komisyon + BIST fiyat adımı kadar kayma.

Alış: gerçek fiyat + 1 adım; satış: gerçek fiyat − 1 adım. Komisyon alışta ve satışta ayrı ayrı %0,15.
Fiyat adımı GERÇEK (o günkü) fiyata göre bulunur. Ölçüm verisi sonraki bedelsizlere göre küçültülmüş (düzeltilmiş)
olduğundan `carpan` (veri_duzelt.gercek_carpan) ile gerçek fiyata çevrilir, adım eklenir, sonra düzeltilmiş ölçeğe
geri bölünür. carpan verilmezse fiyat gerçek fiyat sayılır.

Fiyat adımı tablosu (Borsa İstanbul pay piyasası):
  0,01–19,99: 0,01 · 20–49,99: 0,02 · 50–99,99: 0,05 · 100–249,99: 0,10 · 250–499,99: 0,25 · 500–999,99: 0,50 ·
  1000–2499,99: 1,00 · 2500 ve üstü: 2,50
"""
import numpy as np

KOMISYON = 0.0015
ADIM_SINIR = np.array([20.0, 50.0, 100.0, 250.0, 500.0, 1000.0, 2500.0])
ADIM_DEGER = np.array([0.01, 0.02, 0.05, 0.10, 0.25, 0.50, 1.00, 2.50])


def fiyat_adimi(fiyat):
    """Gerçek fiyat için fiyat adımı (skaler ya da dizi)."""
    p = np.asarray(fiyat, float)
    a = ADIM_DEGER[np.searchsorted(ADIM_SINIR, p, side="right")]
    return a if a.ndim else float(a)


def alis_fiyati(fiyat, carpan=1.0):
    """Düzeltilmiş ölçekte alış dolum fiyatı (gerçek fiyat + 1 adım)."""
    g = np.asarray(fiyat, float) * np.asarray(carpan, float)
    return (g + fiyat_adimi(g)) / np.asarray(carpan, float)


def satis_fiyati(fiyat, carpan=1.0):
    """Düzeltilmiş ölçekte satış dolum fiyatı (gerçek fiyat − 1 adım, en az bir adım üstünde kalır)."""
    g = np.asarray(fiyat, float) * np.asarray(carpan, float)
    a = fiyat_adimi(g)
    return np.maximum(g - a, a) / np.asarray(carpan, float)


def net_getiri(giris_ham, cikis_ham, carpan_giris=1.0, carpan_cikis=1.0, komisyon=KOMISYON):
    """Uzun işlem: ham giriş (ör. açılış) ve ham çıkış fiyatından maliyet sonrası getiri."""
    al = alis_fiyati(giris_ham, carpan_giris)
    sat = satis_fiyati(cikis_ham, carpan_cikis)
    return sat * (1 - komisyon) / (al * (1 + komisyon)) - 1


def brut_getiri(giris_ham, cikis_ham):
    return np.asarray(cikis_ham, float) / np.asarray(giris_ham, float) - 1


def gidis_donus_maliyet(fiyat_gercek, komisyon=KOMISYON):
    """Bilgi: verilen gerçek fiyatta gidiş-dönüş toplam maliyet oranı (komisyon + iki adım kayma)."""
    p = np.asarray(fiyat_gercek, float)
    return 1 - (p - fiyat_adimi(p)) * (1 - komisyon) / ((p + fiyat_adimi(p)) * (1 + komisyon))
