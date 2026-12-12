# Rapor 8: Trader analizinin görünüm etiketi ölçüldü

Üretim: 2026-12-12 11:20 · `python -m olcum.gorunum_testi` · 17376 örnek gün (41 hisse, her 5. işlem günü).

Kural: etiket t günü kapanışında o güne kadarki veriyle üretilir; t+1 açılışında alınıp 10 gün tutulur, maliyet sonrası. Taban: aynı dönemde örneklenen bütün günler. Endekse göre: aynı penceredeki XU100 / S&P 500 düşülmüş.

Geçme şartı (önceden yazıldı): geliştirme ve doğrulamada OLUMLU günler tabanı ve endeksi geçer, OLUMSUZ günler tabanın altında kalır, OLUMLU − OLUMSUZ farkı pozitiftir.

## Sonuç: **GEÇMEDİ**

| Dönem | Etiket | n | 10 gün sonra | Taban | Endekse göre (%90 aralık) | Kazandıran |
|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | OLUMLU | 6793 | %+1,49 | %+1,26 | %+0,10 (%-0,04 … %+0,23) | %55 |
| Geliştirme (2018–2023) | NÖTR | 1450 | %+0,72 | %+1,26 | %-0,17 (%-0,45 … %+0,11) | %53 |
| Geliştirme (2018–2023) | OLUMSUZ | 3189 | %+1,00 | %+1,26 | %-0,03 (%-0,28 … %+0,23) | %54 |
| Doğrulama (2024 – 10.12.2025) | OLUMLU | 2164 | %+0,34 | %+0,62 | %-0,28 (%-0,51 … %-0,04) | %53 |
| Doğrulama (2024 – 10.12.2025) | NÖTR | 523 | %+0,43 | %+0,62 | %-0,07 (%-0,55 … %+0,39) | %51 |
| Doğrulama (2024 – 10.12.2025) | OLUMSUZ | 1282 | %+1,17 | %+0,62 | %-0,30 (%-0,64 … %+0,04) | %54 |
| Son 12 ay | OLUMLU | 937 | %-0,04 | %-0,46 | %-0,38 (%-0,79 … %+0,04) | %49 |
| Son 12 ay | NÖTR | 263 | %-0,72 | %-0,46 | %-0,59 (%-1,30 … %+0,14) | %38 |
| Son 12 ay | OLUMSUZ | 775 | %-0,87 | %-0,46 | %-0,60 (%-1,31 … %+0,07) | %41 |

## Puan dilimlerine göre (endekse göre fazla getiri)

| Dönem | Puan ≤ -5 | Puan -4…-2 | Puan -1…+1 | Puan +2…+4 | Puan ≥ +5 |
|---|---|---|---|---|---|
| Geliştirme (2018–2023) | %+0,10 (n=1976) | %-0,24 (n=1213) | %-0,17 (n=1450) | %+0,07 (n=1579) | %+0,11 (n=5214) |
| Doğrulama (2024 – 10.12.2025) | %-0,39 (n=797) | %-0,15 (n=485) | %-0,07 (n=523) | %-0,09 (n=539) | %-0,34 (n=1625) |
| Son 12 ay | %-0,44 (n=510) | %-0,92 (n=265) | %-0,59 (n=263) | %-0,17 (n=226) | %-0,44 (n=711) |

## Senaryo 'tercih' satırı: **GEÇMEDİ**

Aynı şart: 'yukarı' tercihli günler tabanı ve endeksi geçmeli ve 'aşağı' tercihli günlerden iyi olmalı (geliştirme ve doğrulama).

| Dönem | Tercih yukarı (10 gün / endekse göre) | Bekle | Tercih aşağı |
|---|---|---|---|
| Geliştirme (2018–2023) | %+1,49 / %+0,10 (n=6793) | %+0,72 / %-0,17 (n=1450) | %+1,00 / %-0,03 (n=3189) |
| Doğrulama (2024 – 10.12.2025) | %+0,34 / %-0,28 (n=2164) | %+0,43 / %-0,07 (n=523) | %+1,17 / %-0,30 (n=1282) |
| Son 12 ay | %-0,04 / %-0,38 (n=937) | %-0,72 / %-0,59 (n=263) | %-0,87 / %-0,60 (n=775) |

Etiket şartı sağlamadı: panelde 'Grafik görünümü (tarif)' olarak nötr renkte gösterilir; al/sat yönü ima etmez.

Yatırım tavsiyesi değildir.
