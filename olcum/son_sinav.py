"""Son sınav (2025–2026): yalnız bir kez açılır. Ön kayıtlı H1–H5 kuralları ve olasılık/aralık motoru
değiştirilmeden bu dönemde ölçülür; canlı model 2026 kalibrasyonuyla yeniden kurulur.

Kullanım: python -m olcum.son_sinav
İkinci çalıştırma hata verir (olcum/sonuclar/son_sinav_kilidi.json). Raporu yeniden yazmak için:
python -m olcum.h_testi --rapor
"""
from olcum import h_testi, olasilik_testi
from olcum.dogrulama import son_sinav_kilidi


def main():
    son_sinav_kilidi("H1–H5 (PLAN 32) ve olasılık + aralık motoru (PLAN 33); ön kayıtlar e86a3b8, 85e8977")
    print("Son sınav açıldı. H1–H5…", flush=True)
    h_testi.calistir(son=True)
    print("Olasılık + aralık motoru…", flush=True)
    olasilik_testi.calistir(son=True)
    print("Bitti.", flush=True)


if __name__ == "__main__":
    main()
