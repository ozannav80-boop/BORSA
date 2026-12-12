# Rapor 15 Okumalar: Panelde kalan okumalar: hacim bölümü, Keltner sıkışması, rejim

Üretim: 12.12.2026 · `python -m olcum.okumalar_testi` · evren: 31 BIST ve 10 ABD hissesi, 2018 – bugün.

Kural: olay t günü kapanışında bilinir, t+1 açılışında alınır, vade sonunda kapanıştan satılır; maliyet sonrası (gidiş-dönüş %0,30). **Taban**: aynı dönemde herhangi bir günde aynı şekilde alıp tutmak. **Endekse göre**: aynı penceredeki XU100 / S&P 500 getirisi düşülmüş hâli. Geçme şartları ölçümden önce PLAN.md'ye yazıldı (ayrı commit). Aralıklar haftaya göre kümelenmiş bootstrap (%90).

## P1 · Kapanış değer alanının üstüne çıktı (son 120 gün hacim profili) (10 gün, beklenen yön: yukarı)

| Dönem | n (hisse) | Olay sonrası | Taban | Endekse göre | Endekse göre %90 aralık | Kârda biten |
|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 1752 (41) | %+1,43 | %+1,29 | %-0,01 | %-0,32 … %+0,29 | %56 |
| Doğrulama (2024 – 10.12.2025) | 606 (41) | %-0,50 | %+0,54 | %-0,81 | %-1,30 … %-0,29 | %49 |
| Son 12 ay | 273 (41) | %-0,36 | %-0,38 | %-1,11 | %-1,88 … %-0,30 | %47 |

Vadeye göre (olay sonrası / endekse göre):

| Dönem | 5 gün | 10 gün | 20 gün |
|---|---|---|---|
| Geliştirme (2018–2023) | %+0,50 / %-0,24 | %+1,43 / %-0,01 | %+3,38 / %+0,56 |
| Doğrulama (2024 – 10.12.2025) | %-0,29 / %-0,66 | %-0,50 / %-0,81 | %+0,19 / %-0,97 |
| Son 12 ay | %-0,58 / %-1,12 | %-0,36 / %-1,11 | %+1,57 / %-0,29 |

Sonuç: **GEÇMEDİ** · doğrulamada BH (q=%10): hayır.

## P2 · Kapanış değer alanının altına indi (10 gün, beklenen yön: aşağı (uyarı))

| Dönem | n (hisse) | Olay sonrası | Taban | Endekse göre | Endekse göre %90 aralık | Kârda biten |
|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 904 (41) | %+0,92 | %+1,29 | %-0,32 | %-0,71 … %+0,05 | %54 |
| Doğrulama (2024 – 10.12.2025) | 385 (40) | %+1,56 | %+0,54 | %-0,46 | %-1,08 … %+0,18 | %55 |
| Son 12 ay | 228 (39) | %-0,79 | %-0,38 | %-0,03 | %-1,54 … %+1,43 | %43 |

Vadeye göre (olay sonrası / endekse göre):

| Dönem | 5 gün | 10 gün | 20 gün |
|---|---|---|---|
| Geliştirme (2018–2023) | %-0,30 / %-0,62 | %+0,92 / %-0,32 | %+2,97 / %+0,16 |
| Doğrulama (2024 – 10.12.2025) | %+0,59 / %-0,55 | %+1,56 / %-0,46 | %+2,55 / %-0,35 |
| Son 12 ay | %-0,04 / %+0,05 | %-0,79 / %-0,03 | %-1,09 / %-0,62 |

Sonuç: **GEÇMEDİ** · doğrulamada BH (q=%10): hayır.

## B1 · Birikim izi: 20 günde yükselen gün hacmi düşen günün ≥ 1,3 katı (10 gün, beklenen yön: yukarı)

| Dönem | n (hisse) | Olay sonrası | Taban | Endekse göre | Endekse göre %90 aralık | Kârda biten |
|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 2976 (41) | %+0,96 | %+1,29 | %+0,05 | %-0,18 … %+0,28 | %52 |
| Doğrulama (2024 – 10.12.2025) | 965 (41) | %+0,58 | %+0,54 | %-0,19 | %-0,53 … %+0,16 | %53 |
| Son 12 ay | 465 (41) | %-0,45 | %-0,38 | %-0,65 | %-1,38 … %+0,05 | %47 |

Vadeye göre (olay sonrası / endekse göre):

| Dönem | 5 gün | 10 gün | 20 gün |
|---|---|---|---|
| Geliştirme (2018–2023) | %+0,35 / %-0,22 | %+0,96 / %+0,05 | %+2,64 / %+0,43 |
| Doğrulama (2024 – 10.12.2025) | %+0,41 / %-0,23 | %+0,58 / %-0,19 | %+1,34 / %-0,30 |
| Son 12 ay | %-0,65 / %-0,71 | %-0,45 / %-0,65 | %-0,12 / %-0,19 |

Sonuç: **GEÇMEDİ** · doğrulamada BH (q=%10): hayır.

## B2 · Dağıtım: 20 günde düşen gün hacmi yükselen günün ≥ 1,3 katı (10 gün, beklenen yön: aşağı (uyarı))

| Dönem | n (hisse) | Olay sonrası | Taban | Endekse göre | Endekse göre %90 aralık | Kârda biten |
|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 2169 (41) | %+1,03 | %+1,29 | %+0,02 | %-0,22 … %+0,30 | %54 |
| Doğrulama (2024 – 10.12.2025) | 759 (41) | %+0,66 | %+0,54 | %-0,54 | %-0,98 … %-0,11 | %52 |
| Son 12 ay | 448 (41) | %-1,18 | %-0,38 | %-0,86 | %-1,47 … %-0,26 | %42 |

Vadeye göre (olay sonrası / endekse göre):

| Dönem | 5 gün | 10 gün | 20 gün |
|---|---|---|---|
| Geliştirme (2018–2023) | %+0,17 / %-0,20 | %+1,03 / %+0,02 | %+2,51 / %+0,59 |
| Doğrulama (2024 – 10.12.2025) | %+0,04 / %-0,47 | %+0,66 / %-0,54 | %+1,46 / %-0,79 |
| Son 12 ay | %-0,57 / %-0,45 | %-1,18 / %-0,86 | %-0,44 / %-0,56 |

Sonuç: **GEÇMEDİ** · doğrulamada BH (q=%10): hayır.

## O1 · Pozitif OBV uyumsuzluğu (fiyat düşerken OBV yükseldi) (10 gün, beklenen yön: yukarı)

| Dönem | n (hisse) | Olay sonrası | Taban | Endekse göre | Endekse göre %90 aralık | Kârda biten |
|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 2240 (41) | %+0,70 | %+1,29 | %-0,42 | %-0,65 … %-0,20 | %51 |
| Doğrulama (2024 – 10.12.2025) | 733 (41) | %+0,39 | %+0,54 | %-0,48 | %-0,91 … %+0,01 | %50 |
| Son 12 ay | 387 (41) | %-0,57 | %-0,38 | %-0,46 | %-1,20 … %+0,27 | %43 |

Vadeye göre (olay sonrası / endekse göre):

| Dönem | 5 gün | 10 gün | 20 gün |
|---|---|---|---|
| Geliştirme (2018–2023) | %+0,09 / %-0,42 | %+0,70 / %-0,42 | %+1,97 / %-0,09 |
| Doğrulama (2024 – 10.12.2025) | %-0,14 / %-0,59 | %+0,39 / %-0,48 | %+0,66 / %-0,57 |
| Son 12 ay | %-0,58 / %-0,44 | %-0,57 / %-0,46 | %-0,50 / %-0,75 |

Sonuç: **GEÇMEDİ** · doğrulamada BH (q=%10): hayır.

## O2 · Negatif OBV uyumsuzluğu (fiyat yükselirken OBV düştü) (10 gün, beklenen yön: aşağı (uyarı))

| Dönem | n (hisse) | Olay sonrası | Taban | Endekse göre | Endekse göre %90 aralık | Kârda biten |
|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 1441 (41) | %+0,89 | %+1,29 | %-0,11 | %-0,41 … %+0,20 | %53 |
| Doğrulama (2024 – 10.12.2025) | 459 (41) | %+0,54 | %+0,54 | %-0,50 | %-0,98 … %-0,03 | %52 |
| Son 12 ay | 250 (41) | %-0,97 | %-0,38 | %-0,83 | %-1,63 … %-0,06 | %40 |

Vadeye göre (olay sonrası / endekse göre):

| Dönem | 5 gün | 10 gün | 20 gün |
|---|---|---|---|
| Geliştirme (2018–2023) | %+0,17 / %-0,36 | %+0,89 / %-0,11 | %+2,41 / %+0,36 |
| Doğrulama (2024 – 10.12.2025) | %+0,12 / %-0,49 | %+0,54 / %-0,50 | %+1,41 / %-0,60 |
| Son 12 ay | %-0,43 / %-0,48 | %-0,97 / %-0,83 | %-0,64 / %-0,57 |

Sonuç: **GEÇTİ** · doğrulamada BH (q=%10): hayır.

## K1 · Keltner sıkışması bitti, kapanış EMA20 üstünde (10 gün, beklenen yön: yukarı)

| Dönem | n (hisse) | Olay sonrası | Taban | Endekse göre | Endekse göre %90 aralık | Kârda biten |
|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 409 (41) | %+0,94 | %+1,29 | %+0,19 | %-0,47 … %+0,88 | %50 |
| Doğrulama (2024 – 10.12.2025) | 132 (37) | %+0,51 | %+0,54 | %-0,26 | %-1,08 … %+0,54 | %62 |
| Son 12 ay | 79 (32) | %+0,64 | %-0,38 | %+0,16 | %-1,22 … %+1,62 | %52 |

Vadeye göre (olay sonrası / endekse göre):

| Dönem | 5 gün | 10 gün | 20 gün |
|---|---|---|---|
| Geliştirme (2018–2023) | %+0,32 / %-0,22 | %+0,94 / %+0,19 | %+2,59 / %+0,45 |
| Doğrulama (2024 – 10.12.2025) | %+0,51 / %-0,17 | %+0,51 / %-0,26 | %+0,15 / %-0,85 |
| Son 12 ay | %+0,58 / %-0,26 | %+0,64 / %+0,16 | %+0,81 / %-0,00 |

Sonuç: **GEÇMEDİ** · doğrulamada BH (q=%10): hayır.

## K2 · Keltner sıkışması bitti, kapanış EMA20 altında (10 gün, beklenen yön: aşağı (uyarı))

| Dönem | n (hisse) | Olay sonrası | Taban | Endekse göre | Endekse göre %90 aralık | Kârda biten |
|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 413 (41) | %+0,71 | %+1,29 | %-0,19 | %-0,71 … %+0,29 | %53 |
| Doğrulama (2024 – 10.12.2025) | 87 (35) | %+2,43 | %+0,54 | %+0,01 | %-1,16 … %+1,05 | %60 |
| Son 12 ay | 75 (34) | %+1,14 | %-0,38 | %+0,54 | %-1,06 … %+2,14 | %56 |

Vadeye göre (olay sonrası / endekse göre):

| Dönem | 5 gün | 10 gün | 20 gün |
|---|---|---|---|
| Geliştirme (2018–2023) | %-0,29 / %-0,52 | %+0,71 / %-0,19 | %+1,54 / %-0,29 |
| Doğrulama (2024 – 10.12.2025) | %+0,94 / %-0,48 | %+2,43 / %+0,01 | %+2,73 / %+0,36 |
| Son 12 ay | %+1,02 / %+0,60 | %+1,14 / %+0,54 | %+1,61 / %+1,74 |

Sonuç: **GEÇMEDİ** · doğrulamada BH (q=%10): hayır.

## R1 · Rejim 'Trend (yukarı)'ya girdi (10 gün, beklenen yön: yukarı)

| Dönem | n (hisse) | Olay sonrası | Taban | Endekse göre | Endekse göre %90 aralık | Kârda biten |
|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 1284 (41) | %+2,05 | %+1,29 | %+0,69 | %+0,27 … %+1,12 | %56 |
| Doğrulama (2024 – 10.12.2025) | 401 (41) | %+0,04 | %+0,54 | %-0,03 | %-0,60 … %+0,59 | %51 |
| Son 12 ay | 172 (41) | %-0,57 | %-0,38 | %-0,59 | %-1,55 … %+0,32 | %47 |

Vadeye göre (olay sonrası / endekse göre):

| Dönem | 5 gün | 10 gün | 20 gün |
|---|---|---|---|
| Geliştirme (2018–2023) | %+0,69 / %+0,04 | %+2,05 / %+0,69 | %+4,39 / %+1,05 |
| Doğrulama (2024 – 10.12.2025) | %+0,12 / %+0,07 | %+0,04 / %-0,03 | %+0,99 / %+0,57 |
| Son 12 ay | %-0,76 / %-0,64 | %-0,57 / %-0,59 | %-1,06 / %-0,81 |

Sonuç: **GEÇMEDİ** · doğrulamada BH (q=%10): hayır.

## R2 · Rejim 'Trend (aşağı)'ya girdi (10 gün, beklenen yön: aşağı (uyarı))

| Dönem | n (hisse) | Olay sonrası | Taban | Endekse göre | Endekse göre %90 aralık | Kârda biten |
|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 766 (41) | %+1,44 | %+1,29 | %+0,12 | %-0,23 … %+0,49 | %58 |
| Doğrulama (2024 – 10.12.2025) | 305 (41) | %-0,10 | %+0,54 | %-0,81 | %-1,40 … %-0,24 | %45 |
| Son 12 ay | 201 (40) | %-0,95 | %-0,38 | %-0,44 | %-1,49 … %+0,69 | %44 |

Vadeye göre (olay sonrası / endekse göre):

| Dönem | 5 gün | 10 gün | 20 gün |
|---|---|---|---|
| Geliştirme (2018–2023) | %+0,47 / %-0,25 | %+1,44 / %+0,12 | %+2,28 / %+0,48 |
| Doğrulama (2024 – 10.12.2025) | %-0,01 / %-0,56 | %-0,10 / %-0,81 | %+1,05 / %-0,49 |
| Son 12 ay | %-0,54 / %-0,41 | %-0,95 / %-0,44 | %-1,23 / %-0,50 |

Sonuç: **GEÇMEDİ** · doğrulamada BH (q=%10): evet.

## Rejimlerin 10 günlük sonucu (tarif, şart değil)

Rejimde olunan bütün günler (giriş günü değil); endekse göre 10 günlük fazla getiri ve gün sayısı.

| Rejim | Geliştirme (2018–2023) | Doğrulama (2024 – 10.12.2025) | Son 12 ay |
|---|---|---|---|
| Yüksek volatilite | %-0,15 (8284) | %-1,43 (989) | %-2,49 (705) |
| Sıkışmadan genişlemeye geçiş | %+0,15 (5486) | %-0,55 (1998) | %-0,51 (907) |
| Sıkışma | %-0,14 (12725) | %-0,07 (4383) | %-0,15 (1954) |
| Trend (yukarı) | %+0,37 (13134) | %+0,07 (3885) | %-0,19 (1636) |
| Trend (aşağı) | %+0,20 (4419) | %-0,32 (2097) | %-0,15 (1411) |
| Yatay / geçiş | %+0,02 (15208) | %-0,51 (6537) | %-0,39 (3309) |

## Sonuç

Geçen okuma panelde/kurumsal raporda 'testte tuttu', geçmeyen 'ölçüldü, tutmadı' diye yazılır. Hiçbiri motor.karar()'ı değiştirmez. Ters yönde çıkan bulgu sonradan kurala çevrilmez (veriye uydurma olur).

Not: evren bugün BIST30'da olan hisselerden oluşur (hayatta kalma yanlılığı). Yatırım tavsiyesi değildir.
