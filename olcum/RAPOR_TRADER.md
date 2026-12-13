# Rapor: TRADER sekmesi kurulumları (K1–K4), geçmiş veride

Üretim: 13.12.2026 · `python -m olcum.trader_kurulum_testi` · evren: 31 BIST hissesi (29 hissede kurulum çıktı), 2018 – 11.12.2026 · ön kayıt 7c8c292 (PLAN.md madde 30).

Kural: her gün yalnızca o güne kadarki veriyle `trader_kurulum.kurulumlar_t` (panel aynı fonksiyonu kullanır). Giriş ertesi gün açılış; TP1'de yarısı satılır, zarar kes girişe çekilir; kalan yarı TP2'de ya da 10 günlük ortalamanın altında kapanışta; en geç 20 iş günü. Maliyet tek yön %0,15. Endekse göre = getiri − aynı pencerede XU100 (giriş açılışından çıkış kapanışına). Rastgele: her işlem için aynı hisse, aynı dönem, rastgele gün, aynı tutma süresi; 1000 tekrarın ortalaması ve %95 dilimi. Aralık: haftaya göre kümelenmiş bootstrap (%90). Portföy: %1 risk (filtre açıkken sarıda %0,5), pozisyon en fazla sermayenin 1/5'i, aynı anda en fazla 5 işlem, gerçekleşen sonuçla.

**Geçme şartı (ana varyant: filtre açık, bütün hisseler):** doğrulama VE son 12 ayda işlem ≥ 30, endekse göre ortalama > 0 ve rastgele girişin %95 diliminden büyük. İşlem < 30 → karar verilemez.

## Sonuç

- **K1 Geri çekilmede alım: KARAR VERİLEMEZ (işlem < 30)**
- **K2 Sıkışmadan kırılım: KARAR VERİLEMEZ (işlem < 30)**
- **K3 Kırılan direncin testi: KARAR VERİLEMEZ (işlem < 30)**
- **K4 Sahte kırılım (dönüş): KARAR VERİLEMEZ (işlem < 30)**

Denenen varyant sayısı: 16 (4 kurulum × filtre açık/kapalı × bütün hisseler/ilk 5). Bu kadar varyantta birinin şansla geçmesi beklenebilir; yalnızca ana varyant karar verir.

## Kıyaslar (dönemde yıllık)

| Dönem | XU100 al-tut | Aylık ilk 5'i ay sonu almak |
|---|---|---|
| Geliştirme (2018–2023) | %+36,5 | %+83,3 |
| Doğrulama (2024 – 10.12.2025) | %+22,6 | %+42,4 |
| Son 12 ay (11.12.2025 – 11.12.2026) | %-4,0 | %+39,9 |

## K1 Geri çekilmede alım

### Filtre kapalı, bütün hisseler: **KARAR VERİLEMEZ (işlem < 30)**

| Dönem | İşlem (hisse) | Yılda | Kazanma | Ort. R | İşlem başı | Endekse göre | %90 aralık | Rastgele ort. / %95 | TP1'e varan | Portföy yıllık | Portföy en büyük düşüş |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 91 (26) | 15,2 | %41 | 0,32 | %+1,56 | %-0,04 | %-1,25 … %+1,09 | %+0,04 / %+1,10 | %31 | %+2,8 | %-10,5 |
| Doğrulama (2024 – 10.12.2025) | 13 (10) | 6,7 | %23 | -0,23 | %-1,23 | %-1,28 | %-2,85 … %+0,29 | %-0,14 / %+2,28 | %23 | %-1,6 | %-4,8 |
| Son 12 ay (11.12.2025 – 11.12.2026) | 9 (6) | 9,0 | %22 | -0,49 | %-1,67 | %-2,05 | %-3,96 … %-0,05 | %+0,25 / %+2,59 | %11 | %-2,4 | %-4,1 |

### Filtre açık, bütün hisseler (ANA): **KARAR VERİLEMEZ (işlem < 30)**

| Dönem | İşlem (hisse) | Yılda | Kazanma | Ort. R | İşlem başı | Endekse göre | %90 aralık | Rastgele ort. / %95 | TP1'e varan | Portföy yıllık | Portföy en büyük düşüş |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 80 (25) | 13,3 | %42 | 0,40 | %+1,94 | %+0,59 | %-0,62 … %+1,75 | %+0,07 / %+1,20 | %32 | %+2,6 | %-9,8 |
| Doğrulama (2024 – 10.12.2025) | 12 (9) | 6,2 | %25 | -0,16 | %-1,04 | %-1,02 | %-2,60 … %+0,67 | %-0,17 / %+2,35 | %25 | %-0,9 | %-3,7 |
| Son 12 ay (11.12.2025 – 11.12.2026) | 9 (6) | 9,0 | %22 | -0,49 | %-1,67 | %-2,05 | %-3,96 … %-0,05 | %+0,25 / %+2,59 | %11 | %-3,6 | %-4,6 |

### Filtre kapalı, yalnız aylık ilk 5: **KARAR VERİLEMEZ (işlem < 30)**

| Dönem | İşlem (hisse) | Yılda | Kazanma | Ort. R | İşlem başı | Endekse göre | %90 aralık | Rastgele ort. / %95 | TP1'e varan | Portföy yıllık | Portföy en büyük düşüş |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 13 (10) | 2,2 | %38 | 0,19 | %-0,41 | %-1,89 | %-4,29 … %+0,55 | %+0,29 / %+3,48 | %31 | %+0,1 | %-2,4 |
| Doğrulama (2024 – 10.12.2025) | 4 (4) | 2,1 | %25 | 0,34 | %+0,23 | %-1,86 | — … — | %+0,76 / %+6,96 | %25 | %+0,1 | %-1,1 |
| Son 12 ay (11.12.2025 – 11.12.2026) | 4 (2) | 4,0 | %25 | -0,22 | %-2,01 | %-3,51 | — … — | %+0,91 / %+5,01 | %0 | %-0,9 | %-2,6 |

### Filtre açık, yalnız aylık ilk 5: **KARAR VERİLEMEZ (işlem < 30)**

| Dönem | İşlem (hisse) | Yılda | Kazanma | Ort. R | İşlem başı | Endekse göre | %90 aralık | Rastgele ort. / %95 | TP1'e varan | Portföy yıllık | Portföy en büyük düşüş |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 10 (8) | 1,7 | %40 | 0,07 | %-1,25 | %-1,91 | %-4,24 … %+0,79 | %+0,61 / %+4,56 | %30 | %-0,1 | %-1,6 |
| Doğrulama (2024 – 10.12.2025) | 3 (3) | 1,5 | %33 | 0,81 | %+1,48 | %-0,98 | — … — | %+0,90 / %+7,81 | %33 | %+0,6 | %-0,4 |
| Son 12 ay (11.12.2025 – 11.12.2026) | 4 (2) | 4,0 | %25 | -0,22 | %-2,01 | %-3,51 | — … — | %+0,91 / %+5,01 | %0 | %-1,6 | %-2,6 |

Açılış zarar kesin altında ya da TP1'in üstünde olduğu için açılmayan: 1.

## K2 Sıkışmadan kırılım

### Filtre kapalı, bütün hisseler: **KARAR VERİLEMEZ (işlem < 30)**

| Dönem | İşlem (hisse) | Yılda | Kazanma | Ort. R | İşlem başı | Endekse göre | %90 aralık | Rastgele ort. / %95 | TP1'e varan | Portföy yıllık | Portföy en büyük düşüş |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 27 (15) | 4,5 | %48 | 0,28 | %+1,90 | %-1,08 | %-3,02 … %+0,97 | %+0,51 / %+3,05 | %37 | %+0,8 | %-5,2 |
| Doğrulama (2024 – 10.12.2025) | 6 (5) | 3,1 | %50 | 0,29 | %+1,35 | %-1,41 | %-5,66 … %+1,99 | %+0,62 / %+4,94 | %50 | %+1,0 | %-3,9 |
| Son 12 ay (11.12.2025 – 11.12.2026) | 3 (3) | 3,0 | %33 | -0,50 | %-3,13 | %-5,90 | — … — | %-0,13 / %+4,14 | %0 | %-1,5 | %-2,1 |

### Filtre açık, bütün hisseler (ANA): **KARAR VERİLEMEZ (işlem < 30)**

| Dönem | İşlem (hisse) | Yılda | Kazanma | Ort. R | İşlem başı | Endekse göre | %90 aralık | Rastgele ort. / %95 | TP1'e varan | Portföy yıllık | Portföy en büyük düşüş |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 25 (14) | 4,2 | %44 | 0,23 | %+1,39 | %-1,51 | %-3,60 … %+0,53 | %+0,44 / %+2,99 | %32 | %+0,5 | %-6,3 |
| Doğrulama (2024 – 10.12.2025) | 4 (3) | 2,1 | %50 | 0,06 | %+0,84 | %-1,08 | — … — | %-0,02 / %+4,65 | %50 | %+0,2 | %-2,9 |
| Son 12 ay (11.12.2025 – 11.12.2026) | 3 (3) | 3,0 | %33 | -0,50 | %-3,13 | %-5,90 | — … — | %-0,13 / %+4,14 | %0 | %-1,3 | %-1,6 |

### Filtre kapalı, yalnız aylık ilk 5: **KARAR VERİLEMEZ (işlem < 30)**

| Dönem | İşlem (hisse) | Yılda | Kazanma | Ort. R | İşlem başı | Endekse göre | %90 aralık | Rastgele ort. / %95 | TP1'e varan | Portföy yıllık | Portföy en büyük düşüş |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 6 (4) | 1,0 | %67 | 0,87 | %+7,72 | %+5,52 | %+2,83 … %+8,08 | %+1,09 / %+7,02 | %67 | %+0,9 | %-1,0 |
| Doğrulama (2024 – 10.12.2025) | 3 (3) | 1,5 | %33 | -0,18 | %-2,41 | %-2,53 | — … — | %+1,74 / %+8,88 | %33 | %-0,3 | %-3,1 |
| Son 12 ay (11.12.2025 – 11.12.2026) | 0 | — | — | — | — | — | — | — | — | — | — |

### Filtre açık, yalnız aylık ilk 5: **KARAR VERİLEMEZ (işlem < 30)**

| Dönem | İşlem (hisse) | Yılda | Kazanma | Ort. R | İşlem başı | Endekse göre | %90 aralık | Rastgele ort. / %95 | TP1'e varan | Portföy yıllık | Portföy en büyük düşüş |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 5 (3) | 0,8 | %60 | 0,89 | %+8,23 | %+5,01 | %+1,52 … %+7,56 | %+1,18 / %+7,82 | %60 | %+0,8 | %-1,0 |
| Doğrulama (2024 – 10.12.2025) | 1 (1) | 0,5 | %0 | -2,07 | %-12,01 | %-3,47 | — … — | %+1,93 / %+12,93 | %0 | %-1,1 | %-2,1 |
| Son 12 ay (11.12.2025 – 11.12.2026) | 0 | — | — | — | — | — | — | — | — | — | — |

Açılış zarar kesin altında ya da TP1'in üstünde olduğu için açılmayan: 0.

## K3 Kırılan direncin testi

### Filtre kapalı, bütün hisseler: **KARAR VERİLEMEZ (işlem < 30)**

| Dönem | İşlem (hisse) | Yılda | Kazanma | Ort. R | İşlem başı | Endekse göre | %90 aralık | Rastgele ort. / %95 | TP1'e varan | Portföy yıllık | Portföy en büyük düşüş |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 39 (22) | 6,5 | %28 | -0,07 | %-1,42 | %-3,15 | %-4,37 … %-1,98 | %+0,18 / %+2,02 | %23 | %-0,9 | %-11,6 |
| Doğrulama (2024 – 10.12.2025) | 7 (5) | 3,6 | %14 | -0,76 | %-2,42 | %-1,68 | %-2,73 … %-0,28 | %-0,11 / %+2,13 | %14 | %-1,7 | %-3,4 |
| Son 12 ay (11.12.2025 – 11.12.2026) | 7 (6) | 7,0 | %29 | -0,50 | %-2,05 | %-1,63 | %-4,59 … %+1,31 | %+0,29 / %+3,87 | %14 | %-2,6 | %-2,6 |

### Filtre açık, bütün hisseler (ANA): **KARAR VERİLEMEZ (işlem < 30)**

| Dönem | İşlem (hisse) | Yılda | Kazanma | Ort. R | İşlem başı | Endekse göre | %90 aralık | Rastgele ort. / %95 | TP1'e varan | Portföy yıllık | Portföy en büyük düşüş |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 36 (22) | 6,0 | %28 | -0,07 | %-1,44 | %-3,03 | %-4,28 … %-1,76 | %+0,21 / %+2,13 | %22 | %-0,6 | %-10,5 |
| Doğrulama (2024 – 10.12.2025) | 7 (5) | 3,6 | %14 | -0,76 | %-2,42 | %-1,68 | %-2,73 … %-0,28 | %-0,11 / %+2,13 | %14 | %-1,7 | %-3,4 |
| Son 12 ay (11.12.2025 – 11.12.2026) | 7 (6) | 7,0 | %29 | -0,50 | %-2,05 | %-1,63 | %-4,59 … %+1,31 | %+0,29 / %+3,87 | %14 | %-2,6 | %-2,6 |

### Filtre kapalı, yalnız aylık ilk 5: **KARAR VERİLEMEZ (işlem < 30)**

| Dönem | İşlem (hisse) | Yılda | Kazanma | Ort. R | İşlem başı | Endekse göre | %90 aralık | Rastgele ort. / %95 | TP1'e varan | Portföy yıllık | Portföy en büyük düşüş |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 10 (7) | 1,7 | %30 | 0,33 | %-0,21 | %-3,87 | %-5,73 … %-1,90 | %+0,68 / %+5,09 | %30 | %+0,3 | %-7,4 |
| Doğrulama (2024 – 10.12.2025) | 1 (1) | 0,5 | %0 | -1,12 | %-2,88 | %-0,17 | — … — | %+0,15 / %+6,34 | %0 | %-0,3 | %-0,6 |
| Son 12 ay (11.12.2025 – 11.12.2026) | 1 (1) | 1,0 | %0 | -1,05 | %-6,73 | %-11,36 | — … — | %+2,15 / %+18,18 | %0 | %-1,0 | %-1,0 |

### Filtre açık, yalnız aylık ilk 5: **KARAR VERİLEMEZ (işlem < 30)**

| Dönem | İşlem (hisse) | Yılda | Kazanma | Ort. R | İşlem başı | Endekse göre | %90 aralık | Rastgele ort. / %95 | TP1'e varan | Portföy yıllık | Portföy en büyük düşüş |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 8 (5) | 1,3 | %38 | 0,67 | %+0,97 | %-3,00 | %-4,74 … %-0,74 | %+0,84 / %+6,24 | %38 | %+0,7 | %-5,5 |
| Doğrulama (2024 – 10.12.2025) | 1 (1) | 0,5 | %0 | -1,12 | %-2,88 | %-0,17 | — … — | %+0,15 / %+6,34 | %0 | %-0,3 | %-0,6 |
| Son 12 ay (11.12.2025 – 11.12.2026) | 1 (1) | 1,0 | %0 | -1,05 | %-6,73 | %-11,36 | — … — | %+2,15 / %+18,18 | %0 | %-1,0 | %-1,0 |

Açılış zarar kesin altında ya da TP1'in üstünde olduğu için açılmayan: 0.

## K4 Sahte kırılım (dönüş)

### Filtre kapalı, bütün hisseler: **KARAR VERİLEMEZ (işlem < 30)**

| Dönem | İşlem (hisse) | Yılda | Kazanma | Ort. R | İşlem başı | Endekse göre | %90 aralık | Rastgele ort. / %95 | TP1'e varan | Portföy yıllık | Portföy en büyük düşüş |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 6 (6) | 1,0 | %50 | 0,69 | %+1,72 | %-1,84 | %-5,62 … %+1,65 | %-0,04 / %+3,63 | %50 | %+0,3 | %-2,9 |
| Doğrulama (2024 – 10.12.2025) | 2 (2) | 1,0 | %50 | -0,14 | %-1,58 | %+1,10 | — … — | %+0,46 / %+7,76 | %0 | %-0,3 | %-1,1 |
| Son 12 ay (11.12.2025 – 11.12.2026) | 2 (1) | 2,0 | %100 | 1,88 | %+4,59 | %+2,17 | — … — | %+0,47 / %+5,64 | %100 | %+1,8 | %+0,0 |

### Filtre açık, bütün hisseler (ANA): **KARAR VERİLEMEZ (işlem < 30)**

| Dönem | İşlem (hisse) | Yılda | Kazanma | Ort. R | İşlem başı | Endekse göre | %90 aralık | Rastgele ort. / %95 | TP1'e varan | Portföy yıllık | Portföy en büyük düşüş |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 5 (5) | 0,8 | %40 | 0,75 | %+1,89 | %-2,32 | %-6,52 … %+1,79 | %+0,08 / %+4,60 | %40 | %+0,4 | %-2,1 |
| Doğrulama (2024 – 10.12.2025) | 0 | — | — | — | — | — | — | — | — | — | — |
| Son 12 ay (11.12.2025 – 11.12.2026) | 1 (1) | 1,0 | %100 | 3,18 | %+7,39 | %+6,78 | — … — | %+0,92 / %+9,25 | %100 | %+1,5 | %+0,0 |

### Filtre kapalı, yalnız aylık ilk 5: **KARAR VERİLEMEZ (işlem < 30)**

| Dönem | İşlem (hisse) | Yılda | Kazanma | Ort. R | İşlem başı | Endekse göre | %90 aralık | Rastgele ort. / %95 | TP1'e varan | Portföy yıllık | Portföy en büyük düşüş |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 1 (1) | 0,2 | %100 | 2,91 | %+10,39 | %+6,65 | — … — | %-0,16 / %+8,53 | %100 | %+0,3 | %+0,0 |
| Doğrulama (2024 – 10.12.2025) | 0 | — | — | — | — | — | — | — | — | — | — |
| Son 12 ay (11.12.2025 – 11.12.2026) | 1 (1) | 1,0 | %100 | 0,59 | %+1,80 | %-2,43 | — … — | %+0,27 / %+5,67 | %100 | %+0,4 | %+0,0 |

### Filtre açık, yalnız aylık ilk 5: **KARAR VERİLEMEZ (işlem < 30)**

| Dönem | İşlem (hisse) | Yılda | Kazanma | Ort. R | İşlem başı | Endekse göre | %90 aralık | Rastgele ort. / %95 | TP1'e varan | Portföy yıllık | Portföy en büyük düşüş |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 1 (1) | 0,2 | %100 | 2,91 | %+10,39 | %+6,65 | — … — | %-0,16 / %+8,53 | %100 | %+0,2 | %+0,0 |
| Doğrulama (2024 – 10.12.2025) | 0 | — | — | — | — | — | — | — | — | — | — |
| Son 12 ay (11.12.2025 – 11.12.2026) | 0 | — | — | — | — | — | — | — | — | — | — |

Açılış zarar kesin altında ya da TP1'in üstünde olduğu için açılmayan: 0.

## Bütün kurulumlar birlikte (bilgi)

### Filtre kapalı, bütün hisseler

| Dönem | İşlem (hisse) | Yılda | Kazanma | Ort. R | İşlem başı | Endekse göre | %90 aralık | Rastgele ort. / %95 | TP1'e varan | Portföy yıllık | Portföy en büyük düşüş |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 163 (29) | 27,2 | %39 | 0,24 | %+0,91 | %-1,02 | %-1,87 … %-0,21 | %+0,14 / %+1,02 | %31 | %+3,0 | %-12,0 |
| Doğrulama (2024 – 10.12.2025) | 28 (16) | 14,4 | %29 | -0,24 | %-1,00 | %-1,24 | %-2,27 … %-0,10 | %+0,09 / %+1,75 | %25 | %-2,8 | %-9,3 |
| Son 12 ay (11.12.2025 – 11.12.2026) | 21 (13) | 21,0 | %33 | -0,27 | %-1,41 | %-2,06 | %-3,74 … %-0,56 | %+0,19 / %+1,88 | %19 | %-4,6 | %-5,6 |

### Filtre açık, bütün hisseler (ANA)

| Dönem | İşlem (hisse) | Yılda | Kazanma | Ort. R | İşlem başı | Endekse göre | %90 aralık | Rastgele ort. / %95 | TP1'e varan | Portföy yıllık | Portföy en büyük düşüş |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 146 (29) | 24,4 | %39 | 0,27 | %+1,01 | %-0,76 | %-1,70 … %+0,14 | %+0,13 / %+1,08 | %30 | %+3,0 | %-12,0 |
| Doğrulama (2024 – 10.12.2025) | 23 (13) | 11,8 | %26 | -0,30 | %-1,14 | %-1,23 | %-2,01 … %-0,23 | %-0,07 / %+1,62 | %26 | %-2,4 | %-7,3 |
| Son 12 ay (11.12.2025 – 11.12.2026) | 20 (13) | 20,0 | %30 | -0,31 | %-1,57 | %-2,04 | %-3,80 … %-0,51 | %+0,18 / %+2,05 | %15 | %-5,9 | %-6,2 |

### Filtre kapalı, yalnız aylık ilk 5

| Dönem | İşlem (hisse) | Yılda | Kazanma | Ort. R | İşlem başı | Endekse göre | %90 aralık | Rastgele ort. / %95 | TP1'e varan | Portföy yıllık | Portföy en büyük düşüş |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 30 (15) | 5,0 | %43 | 0,46 | %+1,64 | %-0,78 | %-2,77 … %+1,06 | %+0,54 / %+2,89 | %40 | %+1,7 | %-6,3 |
| Doğrulama (2024 – 10.12.2025) | 8 (7) | 4,1 | %25 | -0,04 | %-1,15 | %-1,90 | %-4,83 … %+0,68 | %+1,29 / %+5,48 | %25 | %-0,5 | %-4,7 |
| Son 12 ay (11.12.2025 – 11.12.2026) | 6 (4) | 6,0 | %33 | -0,23 | %-2,16 | %-4,64 | %-7,37 … %-1,88 | %+0,92 / %+4,59 | %17 | %-1,6 | %-2,6 |

### Filtre açık, yalnız aylık ilk 5

| Dönem | İşlem (hisse) | Yılda | Kazanma | Ort. R | İşlem başı | Endekse göre | %90 aralık | Rastgele ort. / %95 | TP1'e varan | Portföy yıllık | Portföy en büyük düşüş |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 24 (12) | 4,0 | %46 | 0,56 | %+1,95 | %-0,48 | %-2,43 … %+1,56 | %+0,73 / %+3,57 | %42 | %+1,6 | %-5,7 |
| Doğrulama (2024 – 10.12.2025) | 5 (5) | 2,6 | %20 | -0,15 | %-2,09 | %-1,32 | %-2,24 … %-0,59 | %+1,06 / %+6,00 | %20 | %-0,8 | %-3,0 |
| Son 12 ay (11.12.2025 – 11.12.2026) | 5 (3) | 5,0 | %20 | -0,39 | %-2,96 | %-5,08 | %-8,36 … %-2,14 | %+1,08 / %+5,23 | %0 | %-2,7 | %-2,7 |

## Notlar

- Evren bugün BIST30'da olan hisseler (hayatta kalma yanlılığı): sonuçlar olduğundan iyi görünebilir.
- Bu fikirlerin yakınları daha önce ölçüldü ve tutmadı (RAPOR_2, 6, 11, 13, 24–28); burada fark sabit işlem yönetimi, trend + hacim + R/Ö ≥ 2 birlikte ve piyasa filtresi.
- Son 12 ayın sonunda süresi dolmamış işlemler sayılmadı.
- Portföy sonucu gerçekleşen (kapanmış) işlemlerle; açık pozisyonların ara değeri en büyük düşüşe girmez. %10 düşüşte durma kuralı ölçülmedi (panelde uyarı).
- Güç puanı, "yarın izle", analist anlatımı ölçülmedi. Yatırım tavsiyesi değildir.
