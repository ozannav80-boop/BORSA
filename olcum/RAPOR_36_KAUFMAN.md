# Rapor 36 Kaufman: Kaufman 21 çizgisinin üstüne çıkış ve altına iniş

Üretim: 21.12.2026 · `python -m olcum.kaufman_testi` · evren: 31 BIST ve 0 ABD hissesi, 2018 – bugün.

Kural: olay t günü kapanışında bilinir, t+1 açılışında alınır, vade sonunda kapanıştan satılır; maliyet sonrası (gidiş-dönüş %0,30). **Taban**: aynı dönemde herhangi bir günde aynı şekilde alıp tutmak. **Endekse göre**: aynı penceredeki XU100 / S&P 500 getirisi düşülmüş hâli. Geçme şartları ölçümden önce PLAN.md'ye yazıldı (ayrı commit). Aralıklar haftaya göre kümelenmiş bootstrap (%90).

## Kapanış Kaufman 21 ve SMA 50'nin ikisinin de üstüne çıktı (10 gün, beklenen yön: yukarı)

| Dönem | n (hisse) | Olay sonrası | Taban | Endekse göre | Endekse göre %90 aralık | Kârda biten | Kontrol (aynısı, SMA 20 ile): n · endekse göre |
|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 1986 (31) | %+1,34 | %+1,57 | %-0,11 | %-0,46 … %+0,25 | %52 | 2091 · %-0,11 |
| Doğrulama (2024 – 10.12.2025) | 663 (31) | %+0,20 | %+0,45 | %-0,49 | %-1,01 … %+0,03 | %51 | 674 · %-0,41 |
| Son 12 ay | 311 (31) | %-1,56 | %-0,56 | %-1,21 | %-1,96 … %-0,49 | %40 | 328 · %-0,77 |

Vadeye göre (olay sonrası / endekse göre):

| Dönem | 5 gün | 10 gün | 20 gün |
|---|---|---|---|
| Geliştirme (2018–2023) | %+0,42 / %-0,53 | %+1,34 / %-0,11 | %+3,44 / %+0,60 |
| Doğrulama (2024 – 10.12.2025) | %+0,28 / %-0,34 | %+0,20 / %-0,49 | %+1,60 / %-0,40 |
| Son 12 ay | %-0,57 / %-0,81 | %-1,56 / %-1,21 | %-1,41 / %-1,64 |

Sonuç: **GEÇMEDİ** · doğrulamada BH (q=%10): hayır.

## 5 gün üstünde kaldıktan sonra kapanış Kaufman 21'in altına indi (10 gün, beklenen yön: aşağı (uyarı))

| Dönem | n (hisse) | Olay sonrası | Taban | Endekse göre | Endekse göre %90 aralık | Kârda biten | Kontrol (aynısı, SMA 20 ile): n · endekse göre |
|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 1096 (31) | %+2,23 | %+1,57 | %+0,28 | %-0,19 … %+0,73 | %59 | 1221 · %+0,28 |
| Doğrulama (2024 – 10.12.2025) | 367 (31) | %+0,88 | %+0,45 | %+0,08 | %-0,36 … %+0,58 | %53 | 407 · %-0,38 |
| Son 12 ay | 176 (31) | %-1,10 | %-0,56 | %+0,13 | %-1,22 … %+1,63 | %39 | 213 · %-0,54 |

Vadeye göre (olay sonrası / endekse göre):

| Dönem | 5 gün | 10 gün | 20 gün |
|---|---|---|---|
| Geliştirme (2018–2023) | %+0,43 / %-0,03 | %+2,23 / %+0,28 | %+3,79 / %+1,23 |
| Doğrulama (2024 – 10.12.2025) | %-0,17 / %-0,29 | %+0,88 / %+0,08 | %+1,36 / %+0,38 |
| Son 12 ay | %-0,45 / %+0,20 | %-1,10 / %+0,13 | %-1,01 / %+0,58 |

Sonuç: **GEÇMEDİ** · doğrulamada BH (q=%10): hayır.

## Sonuç

Geçen okuma panelde/kurumsal raporda 'testte tuttu', geçmeyen 'ölçüldü, tutmadı' diye yazılır. Hiçbiri motor.karar()'ı değiştirmez. Ters yönde çıkan bulgu sonradan kurala çevrilmez (veriye uydurma olur).

Not: evren bugün BIST30'da olan hisselerden oluşur (hayatta kalma yanlılığı). Yatırım tavsiyesi değildir.
