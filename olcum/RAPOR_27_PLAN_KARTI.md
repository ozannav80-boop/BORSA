# Rapor 27: Dört durumlu plan kartı, geçmiş veride

Üretim: 13.12.2026 · `python -m olcum.plan_karti_testi` · evren: 41 hisse (31 BIST + 10 ABD), 2018 – bugün.

Kural (PLAN.md madde 28, ön kayıt 5a2c392): her gün yalnızca o güne kadarki veriyle `plan_karti.plan_karti`. Durum 1 ertesi gün açılışta alınır; durum 2 (bekleme emri) ve 3 (kırılımda al) yalnızca sonraki 10 iş gününde tetiklenirse, tetik gününün ertesi açılışında. Çıkış stop / TP1 / en geç 10 gün; maliyet gidiş-dönüş %0,30. Bütün alım durumlarında R/Ö ≥ 2. Taban: RAPOR_26'daki rastgele gün. Aralıklar haftaya göre kümelenmiş bootstrap (%90).

## Durum 1 · Şimdi alınabilir: **GEÇMEDİ**

| Dönem | İşlem (hisse) | Ortalama getiri | Endekse göre | %90 aralık | Rastgele gün | TP1'e stoptan önce | TP1 / stop / süre |
|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 581 (40) | %+0,60 | %-0,13 | %-0,46 … %+0,19 | %-0,26 | %36 | %28 / %50 / %23 |
| Doğrulama (2024 – 10.12.2025) | 175 (39) | %+0,61 | %+0,08 | %-0,51 … %+0,65 | %-0,37 | %36 | %29 / %51 / %20 |
| Son 12 ay | 91 (32) | %-0,99 | %-1,30 | %-2,12 … %-0,57 | %-0,55 | %20 | %16 / %66 / %18 |

## Durum 2 · Şu olursa al (bekleme emri, tetiklenenler): **GEÇMEDİ**

| Dönem | İşlem (hisse) | Ortalama getiri | Endekse göre | %90 aralık | Rastgele gün | TP1'e stoptan önce | TP1 / stop / süre |
|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 22793 (40) | %+0,07 | %-0,32 | %-0,41 … %-0,23 | %-0,26 | %43 | %40 / %52 / %8 |
| Doğrulama (2024 – 10.12.2025) | 7086 (41) | %-0,12 | %-0,34 | %-0,46 … %-0,23 | %-0,37 | %42 | %39 / %55 / %5 |
| Son 12 ay | 3630 (39) | %-0,46 | %-0,45 | %-0,70 … %-0,21 | %-0,55 | %37 | %35 / %60 / %5 |

## Durum 3 · Kırılımda al (tetiklenenler): **GEÇMEDİ**

| Dönem | İşlem (hisse) | Ortalama getiri | Endekse göre | %90 aralık | Rastgele gün | TP1'e stoptan önce | TP1 / stop / süre |
|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 270 (40) | %+0,36 | %-0,71 | %-1,32 … %-0,07 | %-0,26 | %59 | %48 / %34 / %19 |
| Doğrulama (2024 – 10.12.2025) | 122 (34) | %-1,14 | %-1,35 | %-2,12 … %-0,54 | %-0,37 | %42 | %34 / %47 / %19 |
| Son 12 ay | 31 (16) | %-0,02 | %-1,35 | %-2,19 … %-0,39 | %-0,55 | %56 | %48 / %39 / %13 |

## Bilgi: durumların sıklığı ve tetiklenme

| Dönem | 1 gün | 2 gün | 3 gün | 4 gün | 2 tetiklenme | 3 tetiklenme |
|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 581 | 40.472 | 580 | 18.177 | %58 | %48 |
| Doğrulama (2024 – 10.12.2025) | 175 | 12.127 | 232 | 7.375 | %58 | %51 |
| Son 12 ay | 91 | 5.828 | 94 | 4.319 | %63 | %33 |

## Bilgi: "uzak dur" günlerinden sonra 10 gün (endekse göre, maliyetsiz)

| Dönem | Bütün günler | Uzak dur günleri (n · endekse göre) |
|---|---|---|
| Geliştirme (2018–2023) | %+0,32 | 17925 · %+0,19 |
| Doğrulama (2024 – 10.12.2025) | %-0,03 | 7348 · %-0,02 |
| Son 12 ay | %-0,13 | 4017 · %-0,11 |

## Sonuç

Durum 1: **GEÇMEDİ** · Durum 2: **GEÇMEDİ** · Durum 3: **GEÇMEDİ**.

Kart her durumda gösterilir (kullanıcının kuralı); geçmeyen durumun yanında "geçmişte ölçüldü, endeksi geçmedi: tek başına sinyal değil" yazar. "Fikrimi değiştirecek şey", "Elinde varsa" ve lot ölçülmedi. Canlı karne v1'i ölçmeye devam eder; motor.karar() değişmez; ters bulgu kural yapılmaz.

Not: grafik okumasının dördüncü ölçümü (RAPOR_24–27); şansla geçme olasılığı artıyor. Evren bugün BIST30'da olan hisseler (hayatta kalma yanlılığı). Yatırım tavsiyesi değildir.
