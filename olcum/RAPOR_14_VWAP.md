# Rapor 14 Vwap: Çapalı VWAP (son dip / tepeden ortalama maliyet)

Üretim: 12.12.2026 · `python -m olcum.vwap_testi` · evren: 31 BIST ve 10 ABD hissesi, 2018 – bugün.

Kural: olay t günü kapanışında bilinir, t+1 açılışında alınır, vade sonunda kapanıştan satılır; maliyet sonrası (gidiş-dönüş %0,30). **Taban**: aynı dönemde herhangi bir günde aynı şekilde alıp tutmak. **Endekse göre**: aynı penceredeki XU100 / S&P 500 getirisi düşülmüş hâli. Geçme şartları ölçümden önce PLAN.md'ye yazıldı (ayrı commit). Aralıklar haftaya göre kümelenmiş bootstrap (%90).

## V1 · Kapanış son dipten çapalı VWAP'ın altına indi (dipten alanlar zararda) (10 gün, beklenen yön: aşağı (uyarı))

| Dönem | n (hisse) | Olay sonrası | Taban | Endekse göre | Endekse göre %90 aralık | Kârda biten | Kontrol (20 günlük kayan VWAP'ın altına iniş): n · endekse göre |
|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 1755 (41) | %+0,81 | %+1,29 | %-0,20 | %-0,48 … %+0,07 | %54 | 3304 · %+0,04 |
| Doğrulama (2024 – 10.12.2025) | 660 (41) | %+0,86 | %+0,54 | %-0,33 | %-0,75 … %+0,13 | %51 | 1096 · %-0,32 |
| Son 12 ay | 441 (41) | %-1,14 | %-0,38 | %-0,53 | %-1,32 … %+0,23 | %41 | 577 · %-0,18 |

Vadeye göre (olay sonrası / endekse göre):

| Dönem | 5 gün | 10 gün | 20 gün |
|---|---|---|---|
| Geliştirme (2018–2023) | %+0,06 / %-0,31 | %+0,81 / %-0,20 | %+1,99 / %+0,01 |
| Doğrulama (2024 – 10.12.2025) | %-0,26 / %-0,64 | %+0,86 / %-0,33 | %+1,48 / %-0,47 |
| Son 12 ay | %-0,45 / %-0,13 | %-1,14 / %-0,53 | %-0,51 / %-0,05 |

Sonuç: **GEÇMEDİ** · doğrulamada BH (q=%10): hayır.

## V2 · Kapanış son tepeden çapalı VWAP'ın üstüne çıktı (zirveden alanlar kârda) (10 gün, beklenen yön: yukarı)

| Dönem | n (hisse) | Olay sonrası | Taban | Endekse göre | Endekse göre %90 aralık | Kârda biten | Kontrol (20 günlük kayan VWAP'ın üstüne çıkış): n · endekse göre |
|---|---|---|---|---|---|---|---|
| Geliştirme (2018–2023) | 2733 (41) | %+1,24 | %+1,29 | %-0,16 | %-0,41 … %+0,09 | %53 | 3290 · %-0,24 |
| Doğrulama (2024 – 10.12.2025) | 895 (41) | %+0,47 | %+0,54 | %-0,20 | %-0,57 … %+0,17 | %54 | 1113 · %-0,28 |
| Son 12 ay | 423 (41) | %-0,13 | %-0,38 | %-0,14 | %-0,74 … %+0,48 | %44 | 557 · %-0,35 |

Vadeye göre (olay sonrası / endekse göre):

| Dönem | 5 gün | 10 gün | 20 gün |
|---|---|---|---|
| Geliştirme (2018–2023) | %+0,51 / %-0,33 | %+1,24 / %-0,16 | %+3,10 / %+0,25 |
| Doğrulama (2024 – 10.12.2025) | %+0,04 / %-0,41 | %+0,47 / %-0,20 | %+1,14 / %-0,32 |
| Son 12 ay | %-0,19 / %-0,59 | %-0,13 / %-0,14 | %+0,30 / %+0,23 |

Sonuç: **GEÇMEDİ** · doğrulamada BH (q=%10): hayır.

## Sonuç

Geçen okuma panelde/kurumsal raporda 'testte tuttu', geçmeyen 'ölçüldü, tutmadı' diye yazılır. Hiçbiri motor.karar()'ı değiştirmez. Ters yönde çıkan bulgu sonradan kurala çevrilmez (veriye uydurma olur).

Not: evren bugün BIST30'da olan hisselerden oluşur (hayatta kalma yanlılığı). Yatırım tavsiyesi değildir.
