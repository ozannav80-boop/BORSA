# Rapor 28: İşlem planı motoru v2 (kısa vade ve uzun vade ayrı), geçmiş veride

Üretim: 13.12.2026 · `python -m olcum.islem_plani_testi` · evren: 41 hisse (31 BIST + 10 ABD), 2018 – bugün.

Kural (PLAN.md madde 29, ön kayıt 73ba8e9): her gün yalnızca o güne kadarki veriyle `islem_plani.plan_hesapla`. Şimdi al ertesi gün açılışta; şu olursa al / kırılımda al / açığa satış yalnızca tetiklenirse (kısa 5, uzun 10 iş günü içinde), tetik gününün ertesi açılışında. Kısa çıkış: stop / TP1 / en geç 5. gün. Uzun çıkış: TP1 gün içinde, stop yalnızca haftalık kapanışla, en geç 40. gün. Maliyet gidiş-dönüş %0,30. Açığa satışta endekse göre = getiri + endeks getirisi (endekse karşı korumalı satış). Taban: aynı vadenin en yakın güçlü destekten alım adayı her gün (açığa satış için satış adayı). v1: RAPOR_24'teki "alım düşünülebilir". Aralıklar haftaya göre kümelenmiş bootstrap (%90).

## Kısa vade (1–5 gün)

### Şimdi alınabilir: **GEÇMEDİ**

| Dönem | İşlem (hisse) | Ortalama getiri | Endekse göre | %90 aralık | Rastgele gün | v1 | TP1'e stoptan önce | TP1 / stop / süre |
|---|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 3355 (40) | %-0,02 | %-0,42 | %-0,52 … %-0,33 | %-0,38 | %-0,41 | %35 | %31 / %59 / %10 |
| Doğrulama (2024 – 10.12.2025) | 1217 (41) | %-0,13 | %-0,43 | %-0,58 … %-0,29 | %-0,44 | %-0,40 | %33 | %30 / %59 / %11 |
| Son 12 ay | 566 (41) | %-0,42 | %-0,75 | %-0,95 … %-0,55 | %-0,45 | %-0,70 | %30 | %28 / %63 / %9 |

### Şu olursa al (tetiklenen): **GEÇMEDİ**

| Dönem | İşlem (hisse) | Ortalama getiri | Endekse göre | %90 aralık | Rastgele gün | v1 | TP1'e stoptan önce | TP1 / stop / süre |
|---|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 5978 (40) | %-0,08 | %-0,37 | %-0,45 … %-0,29 | %-0,38 | %-0,41 | %49 | %43 / %44 / %13 |
| Doğrulama (2024 – 10.12.2025) | 2084 (41) | %-0,27 | %-0,40 | %-0,53 … %-0,25 | %-0,44 | %-0,40 | %46 | %41 / %48 / %11 |
| Son 12 ay | 962 (41) | %-0,47 | %-0,43 | %-0,61 … %-0,24 | %-0,45 | %-0,70 | %43 | %39 / %52 / %8 |

### Kırılımda al (tetiklenen): **GEÇMEDİ**

| Dönem | İşlem (hisse) | Ortalama getiri | Endekse göre | %90 aralık | Rastgele gün | v1 | TP1'e stoptan önce | TP1 / stop / süre |
|---|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 1545 (40) | %-0,03 | %-0,43 | %-0,57 … %-0,29 | %-0,38 | %-0,41 | %71 | %66 / %26 / %8 |
| Doğrulama (2024 – 10.12.2025) | 474 (41) | %+0,04 | %-0,31 | %-0,55 … %-0,08 | %-0,44 | %-0,40 | %72 | %66 / %26 / %8 |
| Son 12 ay | 199 (39) | %+0,03 | %-0,44 | %-0,74 … %-0,10 | %-0,45 | %-0,70 | %73 | %68 / %25 / %8 |

### Açığa satış (tetiklenen): **GEÇMEDİ**

| Dönem | İşlem (hisse) | Ortalama getiri | Endekse göre | %90 aralık | Rastgele gün | v1 | TP1'e stoptan önce | TP1 / stop / süre |
|---|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 9008 (30) | %-0,33 | %-0,12 | %-0,21 … %-0,02 | %-0,20 | — | %37 | %32 / %54 / %14 |
| Doğrulama (2024 – 10.12.2025) | 3462 (31) | %-0,25 | %-0,08 | %-0,21 … %+0,06 | %-0,16 | — | %38 | %33 / %54 / %13 |
| Son 12 ay | 1911 (31) | %+0,17 | %-0,02 | %-0,25 … %+0,20 | %-0,14 | — | %46 | %40 / %47 / %13 |

### Bilgi: durumların sıklığı ve tetiklenme

| Dönem | simdi_al gün | bekleme_emri gün | kirilimda_al gün | aciga_satis gün | uzak_dur gün | bekleme_emri tetik | kirilimda_al tetik | aciga_satis tetik |
|---|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 3.379 | 14.963 | 4.197 | 12.860 | 24.411 | %40 | %37 | %71 |
| Doğrulama (2024 – 10.12.2025) | 1.219 | 4.790 | 1.350 | 4.731 | 7.819 | %44 | %35 | %73 |
| Son 12 ay | 572 | 2.200 | 634 | 2.686 | 4.240 | %44 | %31 | %72 |

## Uzun vade (haftalar–aylar)

### Şimdi alınabilir: **GEÇMEDİ**

| Dönem | İşlem (hisse) | Ortalama getiri | Endekse göre | %90 aralık | Rastgele gün | v1 | TP1'e stoptan önce | TP1 / stop / süre |
|---|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 594 (40) | %+3,57 | %+1,01 | %+0,37 … %+1,65 | %-0,04 | %-0,41 | %55 | %48 / %39 / %13 |
| Doğrulama (2024 – 10.12.2025) | 197 (40) | %-0,20 | %-1,27 | %-2,22 … %-0,34 | %-0,50 | %-0,40 | %40 | %35 / %53 / %12 |
| Son 12 ay | 88 (34) | %-3,41 | %-3,53 | %-5,48 … %-1,51 | %-0,58 | %-0,70 | %24 | %22 / %68 / %10 |

### Şu olursa al (tetiklenen): **GEÇMEDİ**

| Dönem | İşlem (hisse) | Ortalama getiri | Endekse göre | %90 aralık | Rastgele gün | v1 | TP1'e stoptan önce | TP1 / stop / süre |
|---|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 3565 (40) | %+2,87 | %+0,67 | %+0,27 … %+1,07 | %-0,04 | %-0,41 | %57 | %50 / %37 / %12 |
| Doğrulama (2024 – 10.12.2025) | 1036 (41) | %+0,78 | %-0,54 | %-1,14 … %+0,07 | %-0,50 | %-0,40 | %52 | %47 / %43 / %11 |
| Son 12 ay | 524 (39) | %-0,20 | %-0,92 | %-2,14 … %+0,41 | %-0,58 | %-0,70 | %46 | %41 / %48 / %11 |

### Kırılımda al (tetiklenen): **GEÇMEDİ**

| Dönem | İşlem (hisse) | Ortalama getiri | Endekse göre | %90 aralık | Rastgele gün | v1 | TP1'e stoptan önce | TP1 / stop / süre |
|---|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 679 (40) | %+2,02 | %-0,47 | %-1,20 … %+0,24 | %-0,04 | %-0,41 | %64 | %58 / %33 / %9 |
| Doğrulama (2024 – 10.12.2025) | 215 (38) | %+1,05 | %-0,44 | %-1,50 … %+0,54 | %-0,50 | %-0,40 | %62 | %58 / %36 / %7 |
| Son 12 ay | 96 (33) | %-1,11 | %-1,14 | %-3,11 … %+1,02 | %-0,58 | %-0,70 | %53 | %50 / %45 / %5 |

### Bilgi: durumların sıklığı ve tetiklenme

| Dönem | simdi_al gün | bekleme_emri gün | kirilimda_al gün | uzak_dur gün | bekleme_emri tetik | kirilimda_al tetik |
|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 635 | 12.461 | 1.278 | 45.436 | %31 | %55 |
| Doğrulama (2024 – 10.12.2025) | 198 | 3.225 | 398 | 16.088 | %32 | %55 |
| Son 12 ay | 97 | 1.491 | 234 | 8.510 | %37 | %44 |

## Sonuç

- Kısa vade (1–5 gün): Şimdi alınabilir **GEÇMEDİ**, Şu olursa al (tetiklenen) **GEÇMEDİ**, Kırılımda al (tetiklenen) **GEÇMEDİ**, Açığa satış (tetiklenen) **GEÇMEDİ**.
- Uzun vade (haftalar–aylar): Şimdi alınabilir **GEÇMEDİ**, Şu olursa al (tetiklenen) **GEÇMEDİ**, Kırılımda al (tetiklenen) **GEÇMEDİ**.

Kart her durumda gösterilir; geçmeyen durumun yanında "ölçüldü, tutmadı – yalnızca harita" yazar. "Fikrimi değiştirecek şey", "Elinde varsa", lot ve analist anlatımı ölçülmedi. Canlı karne v1'i ve ayrı defterde v2 kararlarını ölçer; motor.karar() değişmez; ters bulgu kural yapılmaz.

Not: grafik okumasının beşinci ölçümü (RAPOR_24–28); şansla geçme olasılığı artıyor. Evren bugün BIST30'da olan hisseler (hayatta kalma yanlılığı). VİOP listesi bugünkü liste (geçmişte sözleşmesi olmayan dönemler de sayıldı). Yatırım tavsiyesi değildir.
