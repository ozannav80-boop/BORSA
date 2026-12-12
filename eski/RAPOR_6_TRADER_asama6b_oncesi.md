# Rapor 6: Trader analizi olaylarının geçmiş sonuçları

Üretim: 12.12.2026 · `python -m olcum.trader_testi` · evren: 31 BIST ve 10 ABD hissesinde 2018 – 10.12.2025 arasında.

Kural: olay t günü kapanışında bilinir, t+1 açılışında alınır, t+ufuk kapanışında satılır; maliyet sonrası (gidiş-dönüş %0,30). **Taban**: aynı dönemde herhangi bir günde aynı şekilde alıp tutmak. **Endekse göre**: aynı penceredeki XU100 / S&P 500 getirisi düşülmüş hâli. Son 12 ay (11.12.2025 sonrası) kullanılmadı.

Kanıt şartı önceden yazıldı: yukarı olaylarda iki dönemde de tabanı ve endeksi geçmek; aşağı olaylarda (uyarılar) iki dönemde de tabanın ve endeksin altında kalmak; geliştirmede en az 30, doğrulamada en az 10 olay; ana vade 10 gün.

## Özet (10 gün)

| Olay | Beklenen yön | n (gel. / doğ.) | Olay sonrası (gel. / doğ.) | Taban (gel. / doğ.) | Endekse göre (gel. / doğ.) | Doğrulama endekse göre %90 aralık | Kanıtlı | BH (q=%10) |
|---|---|---|---|---|---|---|---|---|
| Yatay bant yukarı kırılımı | yukarı | 2105 / 762 | %+1,40 / %+0,23 | %+1,29 / %+0,54 | %+0,03 / %-0,34 | %-0,71 … %+0,03 | hayır | hayır |
| Hacimli bant yukarı kırılımı | yukarı | 1003 / 319 | %+1,65 / %+0,10 | %+1,29 / %+0,54 | %-0,04 / %-0,64 | %-1,28 … %+0,01 | hayır | hayır |
| Yatay bant aşağı kırılımı | aşağı (uyarı) | 1670 / 625 | %+1,48 / %+0,82 | %+1,29 / %+0,54 | %+0,04 / %-0,61 | %-1,05 … %-0,19 | hayır | hayır |
| Düşüş yapısında yapı değişimi (yukarı) | yukarı | 402 / 158 | %+1,80 / %-0,32 | %+1,29 / %+0,54 | %-0,06 / %-0,75 | %-1,58 … %+0,10 | hayır | hayır |
| Yükseliş yapısında yapı değişimi (aşağı) | aşağı (uyarı) | 432 / 158 | %+1,91 / %+0,50 | %+1,29 / %+0,54 | %-0,14 / %-0,86 | %-1,58 … %-0,15 | hayır | hayır |
| Yükseliş yapısında yeni tepe kırılımı | yukarı | 693 / 201 | %+1,42 / %-0,04 | %+1,29 / %+0,54 | %+0,11 / %-0,62 | %-1,36 … %+0,08 | hayır | hayır |
| Düşüş yapısında yeni dip kırılımı | aşağı (uyarı) | 300 / 144 | %+0,99 / %+1,81 | %+1,29 / %+0,54 | %-0,13 / %-0,31 | %-1,17 … %+0,55 | hayır | hayır |
| Sıkışma sonrası yukarı kırılım | yukarı | 548 / 196 | %+1,17 / %-0,01 | %+1,29 / %+0,54 | %-0,20 / %-0,59 | %-1,34 … %+0,20 | hayır | hayır |
| Sıkışma sonrası aşağı kırılım | aşağı (uyarı) | 385 / 152 | %+0,43 / %+2,33 | %+1,29 / %+0,54 | %-0,50 / %+0,23 | %-0,57 … %+0,97 | hayır | hayır |
| Pozitif RSI uyumsuzluğu | yukarı | 182 / 82 | %+0,51 / %+0,78 | %+1,29 / %+0,54 | %-0,47 / %+0,77 | %-0,48 … %+2,07 | hayır | hayır |
| Negatif RSI uyumsuzluğu | aşağı (uyarı) | 422 / 122 | %+2,16 / %+0,83 | %+1,29 / %+0,54 | %+0,48 / %-0,25 | %-1,23 … %+0,76 | hayır | hayır |

## Vadeye göre (doğrulama)

| Olay | 5 gün | 10 gün | 20 gün |
|---|---|---|---|
| Yatay bant yukarı kırılımı | %+0,03 (taban %+0,06) | %+0,23 (taban %+0,54) | %+1,27 (taban %+1,51) |
| Hacimli bant yukarı kırılımı | %+0,37 (taban %+0,06) | %+0,10 (taban %+0,54) | %+1,26 (taban %+1,51) |
| Yatay bant aşağı kırılımı | %+0,17 (taban %+0,06) | %+0,82 (taban %+0,54) | %+1,43 (taban %+1,51) |
| Düşüş yapısında yapı değişimi (yukarı) | %-0,59 (taban %+0,06) | %-0,32 (taban %+0,54) | %+0,92 (taban %+1,51) |
| Yükseliş yapısında yapı değişimi (aşağı) | %+0,66 (taban %+0,06) | %+0,50 (taban %+0,54) | %+1,24 (taban %+1,51) |
| Yükseliş yapısında yeni tepe kırılımı | %-0,01 (taban %+0,06) | %-0,04 (taban %+0,54) | %+0,83 (taban %+1,51) |
| Düşüş yapısında yeni dip kırılımı | %+1,02 (taban %+0,06) | %+1,81 (taban %+0,54) | %+2,87 (taban %+1,51) |
| Sıkışma sonrası yukarı kırılım | %+0,35 (taban %+0,06) | %-0,01 (taban %+0,54) | %+0,52 (taban %+1,51) |
| Sıkışma sonrası aşağı kırılım | %+0,96 (taban %+0,06) | %+2,33 (taban %+0,54) | %+1,78 (taban %+1,51) |
| Pozitif RSI uyumsuzluğu | %-0,37 (taban %+0,06) | %+0,78 (taban %+0,54) | %+3,00 (taban %+1,51) |
| Negatif RSI uyumsuzluğu | %+1,01 (taban %+0,06) | %+0,83 (taban %+0,54) | %+2,28 (taban %+1,51) |

## Yatay bant kırılımları: ölçülen hedef ve başarısız kırılım

Ölçülen hedef = kırılım seviyesi ± bant yüksekliği. 'Geri döndü' = ilk 5 gün içinde bir kapanış yeniden bandın içinde.

| Olay | Geliştirme: 20 günde hedefe ulaşma / 5 günde geri dönme | Doğrulama: 20 günde hedefe ulaşma / 5 günde geri dönme |
|---|---|---|
| Yatay bant yukarı kırılımı | %65 / %48 | %60 / %52 |
| Hacimli bant yukarı kırılımı | %71 / %43 | %63 / %42 |
| Yatay bant aşağı kırılımı | %45 / %62 | %46 / %56 |

## Sonuç

Hiçbir olay kanıt şartını geçmedi. Kanıtlı olmayan olaylar panelde yalnızca tarif olarak gösterilir ve yanında 'tek başına güvenilir bir sinyal sayılmaz' notu yazar. Hiçbiri motor.karar()'ı değiştirmez.

Not: evren bugün BIST30'da olan hisselerden oluşur (hayatta kalma yanlılığı); sonuçlar iyimser olabilir. Yatırım tavsiyesi değildir.
