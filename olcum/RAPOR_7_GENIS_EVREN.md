# Rapor 7: Sıralama kuralı geniş BIST evreninde

Üretim: 2026-12-12 11:12 · `python -m olcum.genis_evren` · verisi olan 417 BIST hissesi.

**Neden:** RAPOR_5'teki sıralama testi bugünün BIST30 hisseleriyle yapıldı (hayatta kalma yanlılığı). Burada her ay sonunda, o güne kadarki veriyle en likit 100 hisse seçilir (o günkü BIST100'e yakın); bugün endekste olmayan hisseler de dahildir. Kural değiştirilmedi. Kote olmaktan tamamen çıkmış hisselerin verisi olmadığı için yanlılık azalır ama sıfırlanmaz.

**Geçme şartı (önceden yazıldı, RAPOR_5 ile aynı):** geliştirme ve doğrulamada aylık fazla getiri hem XU100'e hem eşit ağırlıklı likit-100 evrenine karşı pozitif; doğrulamada yıllık getiri XU100'den yüksek.

## Sonuç: **GEÇTİ**

| Senaryo | Dönem | Yıllık | XU100 yıllık | Eşit ağırlık yıllık | Aylık fazla (XU100'e göre, %90 aralık) | Aylık fazla (eşit ağırlığa göre, %90 aralık) | En büyük düşüş |
|---|---|---|---|---|---|---|---|
| Likit-100, en güçlü 5 (ana test) | Geliştirme (2018–2023) | %+49,8 | %+38,6 | %+41,5 | %+0,81 (%-0,98 … %+2,55) | %+0,51 (%-1,33 … %+2,23) | %-53,0 |
| Likit-100, en güçlü 5 (ana test) | Doğrulama (2024 – 10.12.2025) | %+76,3 | %+15,9 | %+11,2 | %+4,37 (%+0,26 … %+8,76) | %+4,67 (%+0,99 … %+8,50) | %-28,1 |
| Likit-100, en güçlü 5 (ana test) | Son 12 ay | %-25,8 | %-3,0 | %-28,7 | %+2,08 (%-9,03 … %+13,07) | %+4,19 (%-5,47 … %+14,82) | %-74,3 |
| Aynısı, maliyet %0,60 | Geliştirme (2018–2023) | %+46,7 | %+38,6 | %+41,5 | %+0,63 (%-1,15 … %+2,37) | %+0,33 (%-1,50 … %+2,06) | %-54,1 |
| Aynısı, maliyet %0,60 | Doğrulama (2024 – 10.12.2025) | %+72,6 | %+15,9 | %+11,2 | %+4,19 (%+0,07 … %+8,56) | %+4,49 (%+0,81 … %+8,32) | %-29,5 |
| Aynısı, maliyet %0,60 | Son 12 ay | %-27,2 | %-3,0 | %-28,7 | %+1,95 (%-9,19 … %+12,96) | %+4,06 (%-5,65 … %+14,72) | %-74,5 |
| Likit-100, en güçlü 10 | Geliştirme (2018–2023) | %+56,8 | %+38,6 | %+41,5 | %+1,00 (%-0,38 … %+2,42) | %+0,70 (%-0,50 … %+1,82) | %-40,5 |
| Likit-100, en güçlü 10 | Doğrulama (2024 – 10.12.2025) | %+65,2 | %+15,9 | %+11,2 | %+3,50 (%+0,02 … %+7,14) | %+3,81 (%+1,15 … %+6,46) | %-25,1 |
| Likit-100, en güçlü 10 | Son 12 ay | %-24,3 | %-3,0 | %-28,7 | %+0,79 (%-7,30 … %+7,62) | %+2,90 (%-3,01 … %+8,27) | %-65,6 |
| Likit-50, en güçlü 5 | Geliştirme (2018–2023) | %+61,1 | %+38,6 | %+41,4 | %+1,28 (%-0,26 … %+2,87) | %+1,04 (%-0,54 … %+2,49) | %-25,7 |
| Likit-50, en güçlü 5 | Doğrulama (2024 – 10.12.2025) | %+47,3 | %+15,9 | %+13,0 | %+2,51 (%-0,42 … %+5,78) | %+2,70 (%-0,11 … %+5,72) | %-30,2 |
| Likit-50, en güçlü 5 | Son 12 ay | %-40,0 | %-3,0 | %-25,1 | %-0,59 (%-9,06 … %+7,39) | %+1,25 (%-6,07 … %+8,46) | %-65,9 |

Seçilen hisselerin ortalama %68'ı bugünkü BIST30 listemizde (eski test evreni) yok.

## Yıllara göre (ana test, maliyet sonrası, nominal TL)

| Yıl | En güçlü 5 | XU100 | Eşit ağırlık | Fark (XU100'e göre) |
|---|---|---|---|---|
| 2018 | %-46,7 | %-13,3 | %-26,0 | %-33,4 |
| 2019 | %+57,4 | %+14,8 | %+41,4 | %+42,6 |
| 2020 | %+71,4 | %+24,3 | %+59,5 | %+47,0 |
| 2021 | %+42,8 | %+35,6 | %+11,5 | %+7,2 |
| 2022 | %+272,9 | %+148,2 | %+150,4 | %+124,7 |
| 2023 | %+38,2 | %+70,3 | %+72,1 | %-32,1 |
| 2024 | %-6,2 | %+16,5 | %-0,6 | %-22,7 |
| 2025 | %+338,2 | %+37,1 | %+37,9 | %+301,1 |
| 2026 | %-45,1 | %-19,2 | %-34,5 | %-25,9 |

## Bugünkü sıralama (likit-100, 11.12.2026, ilk 20)

| Sıra | Hisse | Puan |
|---|---|---|
| 1 | AHGAZ | 83 |
| 2 | ENERY | 82 |
| 3 | KCHOL | 82 |
| 4 | THYAO | 79 |
| 5 | ENJSA | 79 |
| 6 | AYGAZ | 78 |
| 7 | TUPRS | 77 |
| 8 | BIMAS | 77 |
| 9 | ASELS | 76 |
| 10 | RYSAS | 75 |
| 11 | KRDMD | 75 |
| 12 | TKFEN | 73 |
| 13 | HALKB | 72 |
| 14 | GARAN | 71 |
| 15 | CCOLA | 71 |
| 16 | ALBRK | 71 |
| 17 | ISCTR | 70 |
| 18 | SAHOL | 69 |
| 19 | YKBNK | 69 |
| 20 | AKBNK | 68 |

Son ay sonu seçimi: KCHOL, TUPRS, AHGAZ, THYAO, ENERY

Yatırım tavsiyesi değildir. Geçmiş sonuçlar geleceği garanti etmez.
