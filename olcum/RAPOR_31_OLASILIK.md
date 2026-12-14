# RAPOR 31 — Aşama 3: olasılık + aralık motoru

Tarih: 2026-12-13 23:10. Ön kayıt: PLAN.md madde 33 (commit `85e8977`, ölçümden önce). Örnek: 65670 hisse-gün (tarihsel likit-30, geçerli etiket). Model: L2 lojistik (C = 0,1 sabit) + izotonik kalibrasyon; kantil regresyon. Yıllık walk-forward (purge + embargo 10 iş günü). Son sınav: **açıldı**.

Etiket: 10 işlem günü içinde fiyat önce +1R'ye mi (üst bariyer) yoksa stopa mı (−1R, son 10 gün dibi − 0,5 ATR) değiyor. Net R = maliyet sonrası (her yönde %0,15 + fiyat adımı).

## Olasılık modeli

| Dönem | Örnek | Üst önce oranı | Brier beceri | Yüksek dilim örnek | Yüksek dilimde üst önce | Yüksek dilim net R | Yüksek dilim XU100'e göre | Hepsi net R | İlk-5 XU100'e göre |
|---|---|---|---|---|---|---|---|---|---|
| Geliştirme 2018–2022 | 21952 | %36,3 | 0,0372 | 4385 | %47,0 | -0,234 | %-0,76 | 0,009 | %-0,07 |
| Doğrulama 2023–2024 | 14553 | %33,2 | 0,0527 | 3764 | %46,7 | -0,145 | %-0,38 | -0,028 | %-0,80 |
| Son sınav 2025–2026 | 14163 | %31,8 | 0,0850 | 2965 | %46,5 | -0,219 | %-0,55 | -0,126 | %+0,37 |

Sınıflar (üst önce / alt önce / süre doldu): Geliştirme 2018–2022: %36 / %23 / %41; Doğrulama 2023–2024: %33 / %28 / %39; Son sınav 2025–2026: %32 / %30 / %38.

**Karar (olasılık): GEÇMEDİ.** Şart: doğrulamada Brier beceri > 0, yüksek dilimde ≥ 100 örnek, net R > 0 ve XU100'e göre fazla getiri ilk-5 hisse-günlerinden yüksek; son sınavda aynısı.

### Güvenilirlik (kalibrasyon) tablosu

**Geliştirme 2018–2022**

| Kutu (düşük → yüksek) | Örnek | Tahmin ortalaması | Gerçekleşen |
|---|---|---|---|
| 1 | 2169 | %8,1 | %19,2 |
| 2 | 1662 | %16,6 | %23,4 |
| 3 | 2175 | %20,1 | %26,0 |
| 4 | 2770 | %24,5 | %33,3 |
| 5 | 1640 | %29,4 | %32,7 |
| 6 | 2502 | %32,5 | %42,1 |
| 7 | 2302 | %38,2 | %46,3 |
| 8 | 1803 | %43,3 | %41,0 |
| 9 | 2433 | %45,8 | %46,6 |
| 10 | 2496 | %48,3 | %45,8 |

**Doğrulama 2023–2024**

| Kutu (düşük → yüksek) | Örnek | Tahmin ortalaması | Gerçekleşen |
|---|---|---|---|
| 1 | 1160 | %12,0 | %12,3 |
| 2 | 1408 | %23,6 | %18,9 |
| 3 | 1773 | %27,7 | %18,3 |
| 4 | 1475 | %34,3 | %30,2 |
| 6 | 2828 | %38,1 | %34,9 |
| 7 | 352 | %42,6 | %41,8 |
| 9 | 3703 | %44,6 | %45,2 |
| 10 | 1854 | %52,5 | %45,3 |

**Son sınav 2025–2026**

| Kutu (düşük → yüksek) | Örnek | Tahmin ortalaması | Gerçekleşen |
|---|---|---|---|
| 1 | 1366 | %4,1 | %11,6 |
| 2 | 1306 | %11,1 | %10,7 |
| 3 | 859 | %14,6 | %14,8 |
| 4 | 2002 | %21,5 | %21,9 |
| 5 | 1446 | %30,0 | %31,1 |
| 6 | 1499 | %34,6 | %38,1 |
| 7 | 1334 | %39,6 | %44,5 |
| 8 | 1386 | %46,5 | %46,5 |
| 9 | 1120 | %50,8 | %52,9 |
| 10 | 1845 | %52,2 | %42,7 |

### Meta-etiket (kurallar aday üretir, model süzer)

| Dönem | Aday | Aday net R | Aday XU100'e göre | Model 'yap' | 'Yap' net R | 'Yap' XU100'e göre |
|---|---|---|---|---|---|---|
| Geliştirme 2018–2022 | 1931 | 0,059 | %+0,16 | 325 | -0,355 | %-0,93 |
| Doğrulama 2023–2024 | 1112 | -0,054 | %-0,73 | 305 | -0,121 | %-0,24 |
| Son sınav 2025–2026 | 988 | 0,020 | %+0,42 | 165 | 0,037 | %+0,33 |

### En büyük katsayılar (canlı model, standartlaştırılmış)

| Özellik | Katsayı |
|---|---|
| stopa uzaklık (ATR) | -0,716 |
| 6 aylık getiri | -0,361 |
| fiyat / 200 gün ort. | 0,268 |
| 6 ay (son ay hariç) | 0,266 |
| 12 ay (son ay hariç) | 0,238 |
| 12 aylık getiri | -0,209 |
| günlük oynaklık (ATR %) | -0,166 |
| 1 aylık getiri | 0,148 |
| piyasa ($) 200 gün üstü | -0,147 |
| 52 hafta zirvesine uzaklık | -0,143 |
| 3 ay (son ay hariç) | -0,109 |
| dolar 20 gün değişim | 0,100 |

## Aralık (kantil) modeli

| Hedef | Dönem | Örnek | %10–%90 kapsama | Sabit aralık kapsama | Kayıp (model) | Kayıp (sabit) | Medyan genişlik |
|---|---|---|---|---|---|---|---|
| 5 günlük fiyat aralığı (ham) | Geliştirme 2018–2022 | 21952 | %73,6 | %74,1 | 0,01706 | 0,01674 | %13,1 |
| 5 günlük fiyat aralığı (ham) | Doğrulama 2023–2024 | 14553 | %76,0 | %71,9 | 0,01648 | 0,01654 | %14,4 |
| 5 günlük fiyat aralığı (ham) | Son sınav 2025–2026 | 14163 | %74,7 | %79,9 | 0,01622 | 0,01619 | %12,6 |
| 5 günlük fiyat aralığı (ham) | **Karar** |  | **GEÇMEDİ (son sınavda tutmadı)** |  |  |  |  |
| 5 gün XU100'e göre | Geliştirme 2018–2022 | 21952 | %78,8 | %75,3 | 0,01223 | 0,01251 | %10,3 |
| 5 gün XU100'e göre | Doğrulama 2023–2024 | 14553 | %80,7 | %73,7 | 0,01185 | 0,01202 | %11,2 |
| 5 gün XU100'e göre | Son sınav 2025–2026 | 14163 | %76,9 | %80,8 | 0,01201 | 0,01226 | %9,3 |
| 5 gün XU100'e göre | **Karar** |  | **GEÇTİ** |  |  |  |  |
| 10 gün XU100'e göre | Geliştirme 2018–2022 | 21952 | %76,1 | %73,4 | 0,01866 | 0,01878 | %15,0 |
| 10 gün XU100'e göre | Doğrulama 2023–2024 | 14553 | %81,9 | %74,3 | 0,01707 | 0,01710 | %16,7 |
| 10 gün XU100'e göre | Son sınav 2025–2026 | 14163 | %76,5 | %81,1 | 0,01805 | 0,01833 | %13,6 |
| 10 gün XU100'e göre | **Karar** |  | **GEÇTİ** |  |  |  |  |

Şart: kapsama %75–%85 ve kayıp sabit aralıktan düşük, doğrulama ve son sınavda.

Deneme sayısı (deneme_kaydi.csv): 147. LightGBM yalnız lojistik doğrulamada geçerse denenir.